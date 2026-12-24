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
from aichess import book, project, providers, safe, sandbox, server, settings, store, train  # noqa: E402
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

    def test_the_cost_limit_also_holds_without_a_price(self):
        s = {"cost": 0, "setup": {r: {"connection": "openai", "model": "m"} for r in ("player", "pawn")}, "use": {"roles": {"player": {"usd": 0, "read": 100_000, "wrote": 10_000}}}}
        self.assertAlmostEqual(train.price(s), 1.5)
        s["use"]["roles"]["pawn"] = {"usd": 0, "read": 0, "wrote": 0}  # a service that reports nothing
        self.assertAlmostEqual(train.price(s), 1.5)
        s["use"]["roles"].pop("player")
        self.assertEqual(train.price(s), .5)
        s["setup"]["pawn"]["connection"] = "ollama"
        self.assertEqual(train.price(s), 0)
        r = train.Run("titanic", games=500, minutes=1, cost=3, parallel=500, models=["openai:m"])
        self.assertEqual(r.parallel, 50)
        r.failed, r.spent = 2, 3
        self.assertIsNone(r._next())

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


class Replies(unittest.TestCase):
    def test_nonsense_from_a_service_cannot_freeze_the_game(self):
        t = time.time()
        for text in ("{" * 250_000, "{" * 5_000_000, "<think>" * 40_000, '{"a":' * 50_000):
            self.assertRaises((ValueError, RecursionError), providers.find_json, text)
        self.assertLess(time.time() - t, 5)
        self.assertEqual(providers.use(float("inf"), float("nan"), usd=float("nan")), dict(read=0, wrote=0, cached=0, usd=0.0, window=0))
        self.assertRaises(ValueError, providers.check, {"type": "array", "items": {"type": "string"}}, ["x"] * 101)

    def test_a_slow_service_is_ended(self):
        class Slow:
            def __enter__(self): return self
            def __exit__(self, *a): pass
            def read1(self, n): time.sleep(.02); return b"x"
        old = providers._open, providers.TIMEOUT
        providers._open, providers.TIMEOUT = (lambda *a, **k: Slow()), .3
        try:
            self.assertRaises(providers.ProviderError, providers.send, "https://example.com", b"", {})
        finally:
            providers._open, providers.TIMEOUT = old

    def test_keys_never_leave(self):
        key = "sk-ant-" + "a1B2" * 10
        self.assertEqual(safe.hide({"a": ["x %s y" % key], "n": 1}), {"a": ["x (key removed) y"], "n": 1})
        self.assertEqual(safe.hide("task-list and sk-learn stay"), "task-list and sk-learn stay")
        seen, old = [], providers.CALL
        providers.CALL = {"x": lambda c, model, system, prompt, schema: seen.append(system + prompt) or ({}, providers.use(0, 0))}
        try:
            providers.ask({"kind": "x"}, "m", "rules " + key, "answer " + key, {"type": "object", "properties": {}})
        finally:
            providers.CALL = old
        self.assertNotIn(key, seen[0])
        with tempfile.TemporaryDirectory() as t:
            os.makedirs(t + "/in")
            for n, text in (("config.py", "KEY = '%s'" % key), ("main.py", "print(1)")):
                with open(os.path.join(t, "in", n), "w") as f:
                    f.write(text)
            self.assertEqual(project._copy(t + "/in", t + "/out"), ["config.py (holds a key)"])
            self.assertEqual(os.listdir(t + "/out"), ["main.py"])

    def test_a_shared_game_holds_nothing_private(self):
        import share
        text = "I am Kim, kim.lee+x@mail.example.org, sk-ant-%s, %s/notes" % ("a1B2" * 10, os.path.expanduser("~"))
        self.assertEqual(share.clean([text], "Kim"), ["I am the player, (email removed), (key removed), ~/notes"])

    def test_instructions_are_not_on_the_command_line(self):
        with tempfile.TemporaryDirectory() as t:
            for name, body in (("claude", 'echo "$@" > "%s/words"; for x; do last="$x"; done; cat "$last" > "%s/rules"; echo \'{"structured_output": {}}\''), ("codex", 'echo "$@" > "%s/words"; cat > "%s/rules"; exit 1')):
                with open(os.path.join(t, name), "w") as f:
                    f.write("#!/bin/sh\n" + body % (t, t))
                os.chmod(os.path.join(t, name), 0o755)
            old = os.environ["PATH"]
            os.environ["PATH"] = t + ":" + old
            try:
                for f in (providers.claude_code, providers.codex):
                    try:
                        f({}, "m", "MY-RULES", "MY-PROMPT", {"type": "object", "properties": {}})
                    except providers.ProviderError:
                        pass
                    with open(t + "/words") as w, open(t + "/rules") as r:
                        words, rules = w.read(), r.read()
                    self.assertIn("MY-RULES", rules)
                    self.assertNotIn("MY-", words)
            finally:
                os.environ["PATH"] = old

    @unittest.skipUnless(sys.platform == "darwin", "Mac only")
    def test_a_command_cannot_see_which_files_you_have(self):
        with tempfile.TemporaryDirectory() as t, tempfile.TemporaryDirectory() as other:
            open(other + "/diary.txt", "w").close()
            code, out = sandbox.run(["/usr/bin/env", "python3", "-c", "import os\nfor p in %r:\n    try: os.lstat(p); print('SEEN', p)\n    except OSError: print('no')\nopen('ok','w').close(); print(os.path.realpath('.') != '')" % [other + "/diary.txt", os.path.expanduser("~/Library"), os.path.expanduser("~/.zshrc")]], t)
            self.assertEqual((code, out.split()), (0, ["no", "no", "no", "True"]))

    def test_games_are_private(self):
        store.append("private.jsonl", {})
        self.assertEqual(os.stat(store.path("private.jsonl")).st_mode & 0o077, 0)


if __name__ == "__main__":
    unittest.main()
