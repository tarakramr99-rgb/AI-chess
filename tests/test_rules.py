"""Run: python3 -m unittest discover tests   (scripted pieces, temporary data folder, no models)"""
import json
import os
import sys
import tempfile
import unittest

TMP = tempfile.TemporaryDirectory()
os.environ["AICHESS_DATA"] = TMP.name
os.environ["AICHESS_CONFIG"] = os.path.join(TMP.name, "settings.json")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from aichess import pieces, sandbox, store  # noqa: E402
from aichess.config import MODELS  # noqa: E402
from aichess.backend import CRASH, GOOD, WEAK, Mock  # noqa: E402
from aichess.game import Game  # noqa: E402
import share  # noqa: E402
from simulate import play  # noqa: E402


class Script(Mock):
    """White plays a fixed list of (piece, file text)."""
    def __init__(self, *moves):
        super().__init__(0, 1)
        self.moves = list(moves)

    def ask(self, role, system, prompt, schema, game=None):
        if role == "player":
            self.now = self.moves.pop(0)
            return {"piece": self.now[0], "instruction": "", "why": ""}, 0
        r, c = super().ask(role, system, prompt, schema, game)
        if "text" in r:
            r["text"] = self.now[1]
        return r, c


def run(*moves):
    g = Game.new(Script(*moves), judge="computer", rules={"opening_pawn": False}, sync=True)
    g.go()
    while g.s["status"].startswith("awaiting"):
        st = g.s["status"]
        g.answer("simple") if st == "awaiting_answer" else g.approve(True) if st == "awaiting_approval" else g.rate("clear")
    return g


class Fake(Mock):
    """Looks like the standard live set-up, so games are rated."""
    name = "live"
    models = dict(MODELS)

    def __init__(self, understanding, seed=3):
        super().__init__(seed, 1)
        self.u = understanding

    def ask(self, role, system, prompt, schema, game=None):
        r, c = super().ask(role, system, prompt, schema, game)
        if "understanding" in r:
            r.update(understanding=self.u, decisions=self.u)
        return r, c


class Elo(unittest.TestCase):
    def test_same_scale_and_no_mixing(self):
        good, bad = play(Fake(9), "good"), play(Fake(0), "bad")
        for g in (good, bad):
            g.join()
        self.assertGreater(store.elo("model:good"), store.elo("model:bad"))
        self.assertEqual(store.elo("someone"), 600)
        for r in (good, bad):
            self.assertIn("elo_after", r.s["result"], r.s["result"])

    def test_unrated(self):
        g = play(Fake(9), "x")
        g.join()
        self.assertTrue(g.rated())
        self.assertFalse(g.rewind(1).rated())
        g.s["models"] = dict(MODELS, player="claude-opus-4-6")
        self.assertFalse(g.rated())

    def test_transcript_keeps_everything(self):
        g = Game.new(Script(("pawn", ""), ("bishop", ""), ("rook", GOOD)), judge="computer", sync=True)
        g.go()
        g.confused("what is a rule?")
        g.answer("simple rules")
        g.rate("clear", "nice", "rook") if g.s["status"] == "awaiting_rating" else None
        t = g.transcript()
        for x in ("what is a rule?", "explains again", "simple rules", "chooses the bishop", "engine"):
            self.assertIn(x, t)

    def test_share_and_import(self):
        g = Game.new(Fake(5), player="Zoë B", judge="human", sync=True)
        g.go()
        g.answer("I am Zoë B, keep it simple")
        while g.s["status"].startswith("awaiting"):
            g.approve(True) if g.s["status"] == "awaiting_approval" else g.rate("clear")
        g.join()
        b = share.bundle([g.s["id"]])
        text = json.dumps(b, ensure_ascii=False)
        self.assertIn("keep it simple", text)
        self.assertNotIn("Zoë", text)
        with tempfile.TemporaryDirectory() as t:
            f = os.path.join(t, "a.json")

            def send():
                with open(f, "w") as h:
                    json.dump(b, h)
                return share.add(f, t + "/c")
            self.assertEqual(send(), (1, 0))
            self.assertEqual(send(), (0, 1))
            b["games"][0]["id"] = "../../evil"
            self.assertRaises(ValueError, send)

    def test_stop_restart_continue(self):
        from aichess import seat, server
        server.BACKEND = b = Mock(1, 1)
        g = Game.new(b, player="model:m", judge="computer", sync=True)
        plain, calls = b.ask, []

        def ask(role, *a):
            calls.append(role)
            if calls.count("judge") == 2:
                g.s["stopped"] = True
            return plain(role, *a)
        b.ask = ask
        seat.run(g)
        self.assertIsNone(g.s["result"])
        g.save()
        b.ask = plain
        server.GAMES.clear()  # as after closing the app
        h = server.get(g.s["id"])
        self.assertTrue(h.s["stopped"])
        server.begin(h)
        server.RUNNING[h.s["id"]].join()
        self.assertEqual((h.s["status"], h.s["recap"] is not None), ("checkmate", True), h.s["error"])

    def test_directing_a_piece(self):
        class B(Mock):
            def ask(self, role, system, prompt, schema, game=None):
                if role == "player":
                    return {"piece": "rook" if "LEGAL PIECES: rook (the user" in prompt else "bishop", "instruction": "", "why": ""}, 0
                return super().ask(role, system, prompt, schema, game)
        g = Game.new(B(), judge="computer", rules={"opening_pawn": False}, sync=True)
        g.go()
        g.rate("clear", "", "rook")
        self.assertEqual([m["piece"] for m in g.s["moves"]], ["bishop", "rook"])


class Rules(unittest.TestCase):
    def test_checkmate_and_mate_in(self):
        g = run(("pawn", ""), ("bishop", ""), ("rook", GOOD), ("queen", ""), ("king", ""))
        self.assertEqual(g.s["status"], "checkmate", g.s)
        self.assertEqual([m["progress"] for m in g.s["moves"]], [1, 2, 3, 4, 4])
        self.assertEqual((g.s["result"]["steps"], g.s["moves"][-1]["eval"]), (7, 10))

    def test_stalemate_after_exactly_three_repairs(self):
        g = run(("rook", WEAK), ("king", ""), ("bishop", ""), ("bishop", ""), ("rook", WEAK + "#"))
        self.assertEqual(g.s["status"], "stalemate", g.s["error"])
        self.assertEqual([m["fix"] for m in g.s["moves"]].count(True), 3)

    def test_exit_1_and_2(self):
        a = run(("rook", WEAK), ("king", ""), ("rook", GOOD), ("king", ""))
        self.assertEqual((a.s["moves"][1]["exit"], a.s["captures"], a.s["status"]), (1, [], "checkmate"))
        b = run(("rook", CRASH), ("king", ""), ("rook", GOOD), ("king", ""))
        self.assertEqual((b.s["moves"][1]["exit"], b.s["captures"][0]["piece"]), (2, "rook"))

    def test_rewind_branches(self):
        g = run(("rook", WEAK), ("king", ""), ("bishop", ""), ("bishop", ""), ("bishop", ""))
        before = g._hash()
        g.backend.moves = [("rook", GOOD), ("king", "")]
        h = g.rewind(0)
        self.assertFalse(os.path.exists(os.path.join(h.ws, "solution.py")))
        self.assertEqual((h.s["parent"]["game"], g.s["status"]), (g.s["id"], "stalemate"))
        self.assertEqual(g._hash(), before)

    def test_unclear_twice_captures(self):
        g = Game.new(Script(("bishop", ""), ("bishop", "")), judge="computer", rules={"opening_pawn": False}, sync=True)
        g.go()
        g.rate("unclear")
        self.assertEqual((g.s["status"], g.s["captures"]), ("awaiting_rating", []))
        g.rate("unclear")
        self.assertEqual(g.s["captures"][0]["piece"], "bishop")

    def test_confused_by_a_question(self):
        g = Game.new(Script(("pawn", ""), ("bishop", "")), judge="computer", sync=True)
        g.go()
        g.confused()
        m = g.s["moves"][0]
        self.assertEqual((g.s["status"], m["reexplained"]), ("awaiting_answer", 1))
        g.answer("simple")
        self.assertLess(m["eval"], 1.6)  # costs score even after a good answer
        self.assertEqual(g.s["status"], "awaiting_rating")

    def test_opening_is_a_pawn(self):
        self.assertEqual(Game.new(Mock(), judge="computer").legal(), ["pawn"])

    def test_many_random_games_end_and_leave_elo_alone(self):
        before = store.read(store.path("players.json"), {})
        for i in range(40):
            self.assertIn(play(Mock(i)).s["status"], ("checkmate", "stalemate"))
        self.assertEqual(store.read(store.path("players.json"), {}), before)

    def test_links_cannot_leak_files(self):
        g = Game.new(Mock(), judge="computer", sync=True)
        os.symlink(os.path.abspath(__file__), os.path.join(g.ws, "solution.py"))
        self.assertIsNone(g._hash())
        self.assertFalse(g.milestones()["code"])
        self.assertEqual(pieces.execute("bishop", {"file": "solution.py", "start": 1, "count": 5}, g.ws)[0], 2)
        self.assertEqual(pieces.execute("rook", {"file": "solution.py", "old": "", "text": "x"}, g.ws)[0], 2)

    @unittest.skipUnless(sys.platform == "darwin", "Mac only")
    def test_cannot_start_programs_outside(self):
        with tempfile.TemporaryDirectory() as t:
            for cmd in ("open -a Calculator", "osascript -e 'tell application \"Finder\" to get name'"):
                self.assertNotEqual(sandbox.run(["/bin/bash", "-c", cmd], t)[0], 0, cmd)

    def test_sandbox_and_paths(self):
        with tempfile.TemporaryDirectory() as t:
            for cmd in ("head -c1 %s" % os.path.abspath(__file__), "echo x > /private/tmp/aichess_escape",
                        "curl -sm3 https://example.com"):
                self.assertNotEqual(sandbox.run(["/bin/bash", "-c", cmd], t)[0], 0, cmd)
            self.assertEqual(pieces.execute("bishop", {"file": "../../etc/hosts", "start": 1, "count": 5}, t)[0], 2)


if __name__ == "__main__":
    unittest.main()
