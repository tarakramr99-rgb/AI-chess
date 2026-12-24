"""The engine's book and the trainer: python3 -m unittest tests.test_engine"""
import os
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
TMP = tempfile.TemporaryDirectory()
os.environ.setdefault("AICHESS_DATA", TMP.name)
os.environ.setdefault("AICHESS_CONFIG", os.path.join(TMP.name, "settings.json"))
from aichess import book, store, train  # noqa: E402
from aichess.backend import Mock  # noqa: E402
from aichess.game import Game, IllegalMove  # noqa: E402


def row(i, won=True, person=False, moves=(("----", "pawn", .9),), **more):
    return dict({"id": "%s%d" % (more.get("problem", "p"), i), "problem": "p", "kind": "live", "run": "r", "arm": "with", "person": person, "won": won, "steps": 6, "clarity": 1.0,
                 "performance": .5, "tokens": 10, "cost": .5, "back": False, "models": {"player": "a" if i % 2 else "b"}, "moves": [list(m) for m in moves]}, **more)


class Book(unittest.TestCase):
    def test_counts_people_more_and_the_newest_line_wins(self):
        for i in range(4):
            store.append(book.FILE, row(i))
        self.assertEqual(book.best("p", "----", ["pawn"]), [])  # four games prove nothing
        store.append(book.FILE, row(9, person=True, won=False, moves=[("----", "rook", 0), ("----", "rook", 0)]))
        store.append(book.FILE, row(9, person=True, won=True, moves=[("----", "rook", 1), ("----", "rook", 1)]))
        self.assertEqual(book.book("p")["----"], {"pawn": [4, 4, 3.6, 4], "rook": [1, 1, 3, 3]})
        store.append(book.FILE, row(5, won=False, moves=[("----", "pawn", 0)]))
        self.assertEqual(book.best("p", "----", ["pawn", "rook"]), [{"piece": "pawn", "games": 5, "won": 80, "value": .72}])
        self.assertEqual(book.report("p")["models"]["player"][0]["model"], "b")
        self.assertIn(book.explore("p", "----", ["pawn", "knight"]), ("pawn", "knight"))

    def test_a_person_teaches_it(self):
        g = Game.new(Mock(1), player="Ann", sync=True)
        g.go()
        for _ in range(60):
            st = g.s["status"]
            if st == "awaiting_answer":
                g.answer("simple")
            elif st == "awaiting_approval":
                g.approve(True)
            elif st == "awaiting_rating":
                g.rate("clear")
            else:
                break
        self.assertRaises(IllegalMove, Game.new(Mock(1), judge="computer", sync=True).feedback)
        n = len(g.s["moves"])
        self.assertIn(g.s["status"], ("checkmate", "stalemate"))
        before = book.values(g.s)
        result = dict(g.s["result"])
        g.feedback(helped=1, wasted=2, text="Shorter questions, please.")
        after = book.values(g.s)
        self.assertGreaterEqual(after[0][2], before[0][2])
        self.assertLessEqual(after[1][2], before[1][2])
        self.assertEqual(g.s["result"], result)
        self.assertRaises(IllegalMove, g.feedback)
        h = g.rewind(1, why="complicated")
        self.assertEqual((g.s["went_back"], len(book.values(g.s)), book.values(h.s)), ({"to": 1, "why": "complicated"}, n, []))
        mine = [x for x in book.games("titanic", "mock") if x["id"] == g.s["id"]]
        self.assertEqual((len(mine), mine[0]["back"], mine[0]["person"]), (1, True, True))
        self.assertNotIn("Ann", str(mine))  # numbers only

    def test_training_stops_at_every_limit_and_leaves_no_games(self):
        r = train.start(problem="titanic", games=12, minutes=5, cost=0, parallel=6, mock=True, seed=1)
        self.assertRaises(ValueError, train.start, problem="titanic", mock=True)
        for t in r.threads:
            t.join(60)
        self.assertEqual((r.done + r.failed, r.failed, r.running()), (12, 0, False))
        x = book.report("titanic", "mock", r.id)
        self.assertEqual((x["games"], sorted(x["book"])), (12, ["explore", "with", "without"]))
        left = os.path.join(store.DATA, "games")
        self.assertFalse([g for g in os.listdir(left) if store.read(os.path.join(left, g, "state.json"), {}).get("training")])
        r = train.Run("titanic", games=500, minutes=1, cost=1, parallel=2, mock=True)
        r.end = time.time() - 1
        self.assertIsNone(r._next())
        self.assertEqual(r.why, "the time is over")
        r = train.Run("titanic", games=500, minutes=1, cost=1, parallel=2, mock=True)
        r.mock, r.spent, r.done = False, .8, 2
        self.assertIsNone(r._next())
        self.assertEqual(r.why, "the cost limit is reached")
        for bad in ({"games": 0}, {"minutes": "x"}, {"cost": -1}, {"parallel": 5000}, {"problem": "../x"}):
            self.assertRaises(ValueError, train.Run, **dict({"problem": "titanic", "mock": True}, **bad))


if __name__ == "__main__":
    unittest.main()
