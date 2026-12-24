"""Ending and restarting a stuck game, going round in circles, what counts for the Elo, your folder, sharing your own code, and the public board."""
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, ".."), os.path.join(HERE, "..", "tools")]
TMP = tempfile.TemporaryDirectory()
os.environ.setdefault("AICHESS_DATA", TMP.name)
os.environ.setdefault("AICHESS_CONFIG", os.path.join(TMP.name, "settings.json"))
import board  # noqa: E402
import share  # noqa: E402
from aichess import project, providers, safe, server, settings, store  # noqa: E402
from aichess.backend import BackendError, Mock, practice  # noqa: E402
from aichess.config import MODELS  # noqa: E402
from aichess.game import Ended, Game, IllegalMove  # noqa: E402

MOVES = {"pawn": {"question": "Which?", "why_it_matters": "It matters.", "options": ["A", "B"]}, "bishop": {"file": "train.csv", "start": 1, "count": 3},
         "rook": {"file": "solution.py", "old": "", "text": practice("titanic")[1]}, "queen": {"command": "python3 solution.py"}}


class Script:
    """A model that plays the pieces it is told to, and can hang."""
    name, models = "live", dict(MODELS)

    def __init__(self, plan, grades=()):
        self.plan, self.grades, self.now, self.hang, self.waiting = list(plan), dict(grades), "", None, threading.Event()

    def ask(self, role, system, prompt, schema, game=None):
        if self.hang:
            self.waiting.set()
            self.hang.wait(20)
        if role == "player":
            self.now = self.plan.pop(0) if len(self.plan) > 1 else self.plan[0]
            return {"piece": self.now, "instruction": "", "why": "because"}, 0
        if role == "advisor" and "quality" in schema["properties"]:
            return {"quality": self.grades.get(len(game.s["moves"]), "good"), "comment": "", "best_moves": []}, 0
        if role == "advisor":
            return {"lessons": [], "understanding": 8, "decisions": 8, "feedback": "Fine."}, 0
        return dict(MOVES[self.now], plain_explanation="This does it.", expected_result="It works."), 0


def game(plan, grades=(), **more):
    g = Game.new(Script(plan, grades), sync=True, **more)
    g._bg = lambda fn, wait=False: fn()
    return g


def play(g, no=()):
    """Say yes to everything, except to the moves in `no`."""
    if g.s["status"] == "thinking":
        g.go()
    for _ in range(60):
        st, n = g.s["status"], len(g.s["moves"])
        if st == "awaiting_answer":
            g.answer("A")
        elif st == "awaiting_approval":
            g.approve(True)
        elif st == "awaiting_rating":
            g.rate("not_wanted" if n in no else "clear")
        else:
            return g


class WaysOut(unittest.TestCase):
    def test_a_hanging_game_ends_at_once_and_stays_ended(self):
        b = Script(["pawn"])
        b.hang = threading.Event()
        g = Game.new(b)
        g.go()
        self.assertTrue(b.waiting.wait(5))
        t = time.monotonic()
        with g.lock:  # even while a program is running under the game's lock
            e = []
            x = threading.Thread(target=lambda: e.append(g.end()))
            x.start()
            x.join(3)
        self.assertLess(time.monotonic() - t, 2)
        self.assertEqual(e[0].s["status"], "ended")
        b.hang.set()  # the model answers after all
        g.join()
        s = store.read(os.path.join(g.dir, "state.json"), None)
        self.assertEqual((s["status"], s["moves"]), ("ended", []))
        for f in (lambda: g.save(), lambda: g.log("x", "y"), lambda: g.go()):
            self.assertRaises(Ended, f)
        self.assertRaises(IllegalMove, lambda: e[0].answer("A"))

    def test_restart_keeps_player_problem_and_rules(self):
        with mock.patch.object(server, "BACKEND", Mock()):
            v = server.act("/api/new", {"player": "Ann", "problem": "houses", "level": "expert"})
            n = server.act("/api/restart", {"id": v["id"]})
            self.assertNotEqual(n["id"], v["id"])
            self.assertEqual([n[k] for k in ("player", "problem", "style")], [v[k] for k in ("player", "problem", "style")])
            self.assertEqual(server.get(v["id"]).s["status"], "ended")
            self.assertTrue(any(x["id"] == v["id"] and x["ended"] for x in server.past()["games"]))
            for path in ("/api/retry", "/api/answer", "/api/stop"):
                self.assertRaises(IllegalMove, server.act, path, {"id": v["id"], "answer": "A"})
            self.assertEqual(server.act("/api/end", {"id": v["id"]})["status"], "ended")  # twice does no harm
            self.assertRaises(IllegalMove, server.act, "/api/end", {"id": "20200101-000000-abcd"})

    def test_going_round_in_circles_stops_the_game(self):
        g = play(game(["pawn", "bishop"]))
        self.assertEqual(g.s["status"], "error")
        self.assertIn("round in circles", g.s["error"])
        self.assertEqual([m["piece"] for m in g.s["moves"]], ["pawn"] + ["bishop"] * 3)
        self.assertEqual(play(game(["pawn", "bishop", "bishop", "rook", "bishop", "bishop", "queen", "king"])).s["status"], "checkmate")  # new files, new count


class Elo(unittest.TestCase):
    LINE = ["pawn", "bishop", "rook", "queen", "king"]

    def names(self, g):
        return {a: b for a, b in g.events()}

    def test_what_counts(self):
        self.assertEqual(sorted(self.names(play(game(self.LINE))).values()), [.04, .04])
        e = self.names(play(game(self.LINE, {2: "mistake", 3: "blunder"})))
        self.assertEqual(e, {"The king was found on the first final run": .04, "2 mistakes went through as clear": -.06})
        e = self.names(play(game(["pawn", "bishop", "rook", "queen", "king"], {2: "mistake"}), no=(2,)))
        self.assertEqual(e["You stopped a mistake"], .03)
        self.assertNotIn("No mistakes in the whole game", e)

    def test_going_back_costs_but_counts_once(self):
        g = play(game(self.LINE, player="Backer"))
        g.recap("It works because of one rule.")
        r = g.s["result"]
        self.assertLessEqual(r["performance"], 1)
        with mock.patch.object(Game, "rated", lambda s: not s.s.get("redo")):
            a = game(self.LINE, player="Twice")
            a.go()
            a.answer("A")
            b = a.rewind(1)
            b._bg = lambda fn, wait=False: fn()
            b.backend = Script(self.LINE[1:])
            play(b).recap("One rule.")
            self.assertIn(["You went back once", -.05], b.s["result"]["parts"]["events"])
            self.assertTrue(b.s["result"].get("elo_after"))
            play(a).recap("One rule.")  # the first branch, finished later
            self.assertIsNone(a.s["result"].get("elo_after"))
            self.assertTrue(b.rewind(1).s["redo"])


class Folder(unittest.TestCase):
    def test_finished_files_go_to_your_folder(self):
        with tempfile.TemporaryDirectory() as t:
            settings.set_output(t)
            try:
                a, b = play(game(Elo.LINE)), play(game(Elo.LINE))
                self.assertEqual(len(os.listdir(t)), 2)
                self.assertTrue(os.path.isfile(os.path.join(a.s["saved_to"], "solution.py")))
                self.assertNotIn(t, json.dumps(share.bundle([a.s["id"], b.s["id"]])))
                os.chmod(t, 0o500)
                g = play(game(Elo.LINE))
                self.assertEqual(g.s["status"], "checkmate")  # the game never depends on it
                self.assertIn("could not be saved", g.s["save_error"])
            finally:
                os.chmod(t, 0o700)
                settings.set_output("")
        for bad in ("/no/such/folder", store.DATA, "\0", "x" * 5000):
            self.assertRaises((ValueError, OSError), settings.set_output, bad)

    def test_folders_with_keys_are_never_a_project(self):
        with tempfile.TemporaryDirectory() as home, mock.patch.dict(os.environ, {"HOME": home}):
            for name, bad in ((".ssh", True), (".config/x", True), ("code/app", False), ("code/.hidden", False)):
                p = os.path.join(home, name)
                os.makedirs(p)
                self.assertEqual(safe.private(p), bad, name)
            self.assertRaises(ValueError, project._source, os.path.join(home, ".ssh"), home)
            self.assertRaises(ValueError, settings.set_output, os.path.join(home, ".ssh"))
        for p in ("/etc", "/usr/bin", "/dev"):
            self.assertTrue(safe.private(p))

    def test_the_list_of_models(self):
        c = dict(settings.connection("ollama"))
        for reply, want in (({"data": [{"id": "models/a"}, {"id": "a"}, {"id": "text-embedding-3"}, {"id": "-x"}, {"id": "b\n"}, "odd", {"id": None}]}, ["a", "None"]), ({"data": "no"}, []), ({}, [])):
            with mock.patch.object(providers, "post", lambda *a: reply):
                self.assertEqual([m for m in providers.models(c)], want)
        self.assertIn("claude-opus-5-6", providers.models(settings.connection("claude-code")))
        self.assertEqual(providers.models(dict(c, nokey=False, key="")), [])


class OwnCode(unittest.TestCase):
    def test_sharing_your_own_code_needs_opting_in_and_can_be_refused(self):
        src = os.path.join(HERE, "..", "examples", "shopping-list")
        want = {}
        for on, private in ((False, False), (True, True), (True, False)):
            s = settings.load()
            s["sharing"]["on"] = on
            settings.save(s)
            p = project.create({"source": src, "goal": "Fix it", "points": ["It works"], "private": private})
            g = game(["pawn", "king"], problem=p["id"])
            g.s["result"] = {"outcome": "checkmate"}
            g.s["moves"] = [{"piece": "pawn", "n": 1}]
            g.save()
            want[on, private] = bool(share.bundle([g.s["id"]], own=True)["games"])
            self.assertEqual(share.bundle([g.s["id"]])["games"], [])  # never in the file for GitHub
        self.assertEqual(want, {(False, False): False, (True, True): False, (True, False): True})
        shared = share.bundle([g.s["id"]], own=True)
        with tempfile.TemporaryDirectory() as t:
            f = os.path.join(t, "a.json")
            with open(f, "w") as h:
                json.dump(shared, h)
            self.assertEqual(share.add(f, os.path.join(t, "community")), (0, 0))  # and never in the public folder


class Board(unittest.TestCase):
    CARD = {"format": 1, "id": "20261224-120000-abcd", "problem": "titanic", "computer": "", "white": "claude-opus-5-6", "standard": True, "hints": 0, "moves": "pbrqk",
            "decisions": .8, "understanding": .9, "extra": .05, "solution": practice("titanic")[1]}

    def event(self, card=None, by="Ann", **more):
        return {"issue": {"number": 1, "created_at": "2026-12-24T10:00:00Z", "user": {"login": by}, "body": "```json\n%s\n```" % json.dumps(dict(card or self.CARD, **more))}}

    def test_an_honest_game_gets_in_once(self):
        e = board.check(self.event())
        with tempfile.TemporaryDirectory() as t:
            board.add(e, t)
            for x in (e, dict(e, id="20261224-120001-abcd", by="Bob"), dict(e, id="20261224-120001-abcd")):
                self.assertRaises(board.Refused, board.add, x, t)
            with open(os.path.join(t, "README.md")) as f:
                self.assertIn("@Ann", f.read())

    def test_the_games_own_card_fits_and_holds_nothing_typed(self):
        g = play(game(Elo.LINE, player="Secretname"))
        g.recap("My secret explanation.")
        c = share.card(g.s["id"])
        self.assertNotIn("ecret", json.dumps(c))
        self.assertEqual(board.check(self.event(dict(c, white="claude-opus-5-6")))["problem"], "titanic")

    def test_everything_strange_is_refused(self):
        for more in ({"decisions": 2}, {"decisions": float("nan")}, {"decisions": True}, {"extra": 9}, {"extra": "1"}, {"hints": -1}, {"white": "a|b"}, {"white": "<img>"}, {"computer": ["x"]}, {"moves": "k"}, {"moves": "p" + "r" * 200 + "k"},
                     {"problem": "../x"}, {"problem": ["titanic"]}, {"id": "1"}, {"format": 2}, {"standard": 1}, {"solution": 5}, {"solution": "x" * 70_000}, {"solution": "def (" * 9}, {"solution": "print('nothing useful at all')"},
                     {"solution": "import os\nos.system('touch /tmp/ai-chess-was-here')\nwhile False: pass\n"}):
            with self.assertRaises(board.Refused, msg=str(more)[:80]):
                board.check(self.event(**more))
        self.assertFalse(os.path.exists("/tmp/ai-chess-was-here"))
        for body in (None, "", "hello", "```json\n{\n```", "```json\n" + "[" * 100_000 + "\n```", "```json\n{\"a\":" + "{" * 90_000 + "}\n```"):
            self.assertRaises(board.Refused, board.check, {"issue": {"number": 1, "created_at": "", "user": {"login": "a"}, "body": body}})

    def test_repeating_an_easy_problem_leads_nowhere(self):
        e = board.valid(self.CARD)
        many = [dict(e, by="Ann", id="%d" % i) for i in range(50)]
        three = board.rate(many[:3])[0]["@Ann"]["elo"]
        self.assertEqual(board.rate(many)[0]["@Ann"]["elo"], three)


if __name__ == "__main__":
    unittest.main()
