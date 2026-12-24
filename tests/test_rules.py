"""Run: python3 -m unittest discover tests   (scripted pieces, temporary data folder, no models)"""
import os
import sys
import tempfile
import unittest

TMP = tempfile.TemporaryDirectory()
os.environ["AICHESS_DATA"] = TMP.name
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from aichess import pieces, sandbox, store  # noqa: E402
from aichess.backend import CRASH, GOOD, WEAK, Mock  # noqa: E402
from aichess.game import Game  # noqa: E402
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
    g = Game.new(Script(*moves), judge="simulated", rules={"opening_pawn": False}, sync=True)
    g.go()
    while g.s["status"].startswith("awaiting"):
        st = g.s["status"]
        g.answer("simple") if st == "awaiting_answer" else g.approve(True) if st == "awaiting_approval" else g.rate("clear")
    return g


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
        g = Game.new(Script(("bishop", ""), ("bishop", "")), judge="simulated", rules={"opening_pawn": False}, sync=True)
        g.go()
        g.rate("unclear")
        self.assertEqual((g.s["status"], g.s["captures"]), ("awaiting_rating", []))
        g.rate("unclear")
        self.assertEqual(g.s["captures"][0]["piece"], "bishop")

    def test_confused_by_a_question(self):
        g = Game.new(Script(("pawn", ""), ("bishop", "")), judge="simulated", sync=True)
        g.go()
        g.confused()
        m = g.s["moves"][0]
        self.assertEqual((g.s["status"], m["reexplained"]), ("awaiting_answer", 1))
        g.answer("simple")
        self.assertLess(m["eval"], 1.6)  # costs score even after a good answer
        self.assertEqual(g.s["status"], "awaiting_rating")

    def test_opening_is_a_pawn(self):
        self.assertEqual(Game.new(Mock(), judge="simulated").legal(), ["pawn"])

    def test_many_random_games_end_and_leave_elo_alone(self):
        for i in range(40):
            self.assertIn(play(Mock(i)).s["status"], ("checkmate", "stalemate"))
        self.assertEqual(store.read(store.path("players.json"), {}), {})

    def test_sandbox_and_paths(self):
        with tempfile.TemporaryDirectory() as t:
            for cmd in ("head -c1 %s" % os.path.abspath(__file__), "echo x > /private/tmp/aichess_escape",
                        "curl -sm3 https://example.com"):
                self.assertNotEqual(sandbox.run(["/bin/bash", "-c", cmd], t)[0], 0, cmd)
            self.assertEqual(pieces.execute("bishop", {"file": "../../etc/hosts", "start": 1, "count": 5}, t)[0], 2)


if __name__ == "__main__":
    unittest.main()
