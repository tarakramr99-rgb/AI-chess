"""Your own rules and your own project, with scripted pieces. No models, no internet."""
import os
import subprocess
import sys
import tempfile
import unittest

TMP = tempfile.TemporaryDirectory()
os.environ.setdefault("AICHESS_DATA", TMP.name)
os.environ.setdefault("AICHESS_CONFIG", os.path.join(TMP.name, "settings.json"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from aichess import pieces, project, rules, safe  # noqa: E402
from aichess.backend import Mock, practice  # noqa: E402
from aichess.game import Game  # noqa: E402
import share  # noqa: E402

GOOD = practice("titanic")[1]
R = lambda **k: dict(rules.DEFAULT, **k)


class Plan(Mock):
    """White plays a fixed list of (piece, action)."""
    def __init__(self, *moves):
        super().__init__(0, 1)
        self.moves, self.prompts = list(moves), []

    def ask(self, role, system, prompt, schema, game=None):
        if role == "player":
            self.now = self.moves.pop(0)
            return {"piece": self.now[0], "instruction": "", "why": ""}, 0
        r, c = super().ask(role, system, prompt, schema, game)
        if role == "piece" and len(schema["properties"]) > 1:
            self.prompts.append(prompt)
            r.update(self.now[1])
        return r, c


def play(problem, custom, *moves):
    g = Game.new(Plan(*moves), problem=problem, judge="computer", rules={"opening_pawn": False}, sync=True, custom=custom)
    g.go()
    while g.s["status"].startswith("awaiting") and (g.backend.moves or g.s["status"] != "awaiting_rating"):
        st = g.s["status"]
        g.answer("yes") if st == "awaiting_answer" else g.approve(True) if st == "awaiting_approval" else g.rate("clear")
    return g


def write(d, files):
    for n, t in files.items():
        p = os.path.join(d, n)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w") as f:
            f.write(t)


class Guardrails(unittest.TestCase):
    def test_commands(self):
        r = R(blocked=["pip install", "rm"])
        for bad in ("pip  install x", "ls; rm -r y", "PIP install x"):
            self.assertRaises(ValueError, rules.argv, r, bad)
        self.assertTrue(rules.argv(r, "ls format; echo alarm"))
        r = R(allowed=["python3 solution.py", "ls"])
        self.assertEqual(rules.argv(r, "ls -l")[-2:], ["ls", "-l"])
        for bad in ("ls; rm x", "ls $(rm x)", "ls && rm x", "ls\nrm x", "python3 other.py", "lsof", "A=1 ls", "ls > x"):
            self.assertRaises(ValueError, rules.argv, r, bad)
        self.assertRaises(ValueError, rules.clean, {"allowed": ["a; b"]})
        self.assertRaises(ValueError, rules.clean, {"repairs": 99})
        self.assertEqual(rules.clean({"off": ["rook", "queen", "king"]})["off"], ["queen"])

    def test_protected_files_come_back(self):
        with tempfile.TemporaryDirectory() as t, tempfile.TemporaryDirectory() as outside:
            write(t, {"tests/a.py": "one", "b.py": "two"})
            go = lambda c: pieces.execute("queen", {"command": c}, t, rules.DEFAULT, ["tests/*"])
            for c in ("echo x > tests/a.py", "rm -r tests", "rm -r tests; ln -s %s tests" % outside, "rm tests/a.py; mkdir tests/a.py", "echo n > tests/new.py"):
                code, out = go(c)
                self.assertEqual((code, safe.text(t, "tests/a.py")), (3, "one"), c + out)
                self.assertEqual((os.listdir(outside), safe.names(t)), ([], ["b.py", "tests/a.py"]), c)
            self.assertEqual(go("echo x > b.py")[0], 0)
            for f in ("tests/a.py", "./tests/a.py", "x/../tests/a.py"):
                self.assertEqual(pieces.execute("rook", {"file": f, "old": "", "text": "x"}, t, rules.DEFAULT, ["tests/*"])[0], 2, f)

    def test_blocked_move_gets_one_more_try(self):
        g = play("titanic", R(blocked=["cat"]), ("queen", {"command": "cat train.csv"}))
        self.assertIn("NOT ALLOWED", g.backend.prompts[-1])
        self.assertEqual((g.s["moves"][0]["exit"], g.s["captures"][0]["piece"]), (2, "queen"))

    def test_pawn_looks_but_cannot_touch(self):
        g = Game.new(Plan(("pawn", {})), judge="computer", sync=True, custom=R(pawn_look=True))
        g.go()
        self.assertIn("train.csv", g.s["moves"][0]["looked"]["output"])
        self.assertIn("looked first", g.brief())

    def test_the_teacher_comes_last_and_changes_no_score(self):
        g = play("titanic", None, ("rook", {"text": GOOD}), ("king", {}))
        from aichess.game import IllegalMove
        self.assertRaises(IllegalMove, g.teach)  # first your own explanation
        g.recap("Women survived.")
        before = dict(g.s["result"])
        g.teach()
        g.teach("Why the rook?", 1)
        self.assertEqual((len(g.s["lesson"]["best_line"]), g.s["asked"][0]["move"], g.s["result"]), (5, 1, before))
        self.assertIn("gives the lesson", g.transcript())

    def test_your_own_instructions(self):
        c = rules.clean({"prompts": {"rook": "# Rook\nWrite haiku only.", "pawn": rules.prompts.original("pawn") + "\n"}})
        self.assertEqual(list(c["prompts"]), ["rook"])  # an unchanged text is not a change
        g = Game.new(Plan(("rook", {"text": "x"})), judge="computer", sync=True, custom=c)
        self.assertIn("Write haiku only.", g.told("rook"))
        self.assertTrue(g.told("rook").startswith("# AI-chess"))
        self.assertIn("ONE short question", g.told("pawn"))
        self.assertFalse(g.rated())
        for bad in ({"king": "x"}, {"rook": 1}, {"rook": "x" * 9000}, ["x"]):
            self.assertRaises(ValueError, rules.clean, {"prompts": bad})

    def test_off_ask_first_and_king_checks(self):
        c = R(off=["queen"], ask_first=["rook"], king_checks=["grep -q magic solution.py"], repairs=1)
        g = play("titanic", c, ("rook", {"text": GOOD}), ("king", {}), ("rook", {"text": GOOD + "# magic\n"}), ("king", {}))
        self.assertEqual((g.s["status"], g.s["moves"][1]["exit"]), ("checkmate", 1), g.s["error"])
        self.assertIn("FAIL  grep -q magic", g.s["moves"][1]["output"])
        self.assertNotIn("queen", g.legal())
        g = Game.new(Plan(("rook", {"text": "x"})), judge="computer", rules={"opening_pawn": False}, sync=True, custom=c)
        g.go()
        self.assertEqual((g.s["status"], safe.names(g.ws)), ("awaiting_approval", ["test.csv", "train.csv"]))
        g.backend.moves = [("bishop", {})]
        g.approve(False, "no")
        self.assertNotIn("solution.py", safe.names(g.ws))
        self.assertFalse(g.rated())


class OwnProject(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        self.d = os.path.join(os.path.realpath(self.t.name), "calc")
        write(self.d, {"src/calc.py": "def add(a, b):\n    return a - b", "src/__init__.py": "",
              "tests/test_calc.py": "import unittest\nfrom src.calc import add\n\n\nclass T(unittest.TestCase):\n    def test(self):\n        self.assertEqual(add(2, 2), 4)\n",
              ".env": "KEY=secret"})
        os.symlink("/etc/hosts", os.path.join(self.d, "link"))
        self.ask = {"source": self.d, "goal": "Make add work", "checks": ["python3 -m unittest discover -s tests -t ."], "protected": ["tests/*"]}

    def test_repair_a_project(self):
        write(self.d, {"tests/__init__.py": ""})
        subprocess.run(["git", "init", "-q", self.d], check=True)
        p = project.create(self.ask)
        self.assertFalse(p["already_passes"])
        self.assertEqual(sorted(x.split(" ")[0] for x in p["left_out"]), [".env", "link"])
        fix = ("rook", {"file": "src/calc.py", "old": "a - b", "text": "a + b"})
        cheat = ("queen", {"command": "echo > tests/test_calc.py"})
        g = play(p["id"], None, ("bishop", {"file": "src/calc.py"}), cheat, fix, ("queen", {"command": self.ask["checks"][0]}), ("king", {}))
        self.assertEqual(g.s["status"], "checkmate", [(m["piece"], m["output"]) for m in g.s["moves"]])
        self.assertEqual([m["progress"] for m in g.s["moves"]], [1, 1, 2, 3, 3])
        self.assertFalse(g.rated())
        f = g.files()
        self.assertEqual((f["files"][0]["name"], "tests/test_calc.py" in f["more"]), ("src/calc.py", True))
        self.assertEqual(g.files(want="tests/test_calc.py")["files"][1]["name"], "tests/test_calc.py")
        patch = project.patch(g.start_files, g.ws)
        r = subprocess.run(["git", "apply", "-"], input=patch, text=True, cwd=self.d, capture_output=True)
        self.assertEqual(r.returncode, 0, r.stderr + patch)
        with open(os.path.join(self.d, "src", "calc.py")) as h:
            self.assertEqual(h.read(), "def add(a, b):\n    return a + b")
        g.s["backend"] = "live"  # even a real game with your code is never shared
        g.save()
        self.assertIsNone(share.pack(g.s["id"]))

    def test_your_own_checkpoint_is_the_king(self):
        """The player's list decides. The next goal starts from there, and the patch still holds everything."""
        p = project.create(dict(self.ask, checks=[], points=["add is right", "I understand it"]))
        fix = ("rook", {"file": "src/calc.py", "old": "a - b", "text": "a + b"})
        note = ("rook", {"file": "NOTES.md", "old": "", "text": "done"})
        g = Game.new(Plan(fix, ("king", {}), note, ("king", {})), problem=p["id"], rules={"opening_pawn": False}, sync=True)
        g.go()
        self.assertEqual(g.s["status"], "awaiting_rating", g.s["error"])
        g.rate("clear")
        self.assertEqual([x["reached"] for x in g.s["moves"][-1]["points"]], [True, True])
        g.approve(True, met=[0])  # the engine's opinion does not count, only the player's
        self.assertEqual((g.s["moves"][1]["exit"], g.s["clock"]), (1, 2), g.s["error"])
        self.assertIn("FAIL  not reached yet: I understand it", g.s["moves"][1]["output"])
        g.rate("clear")
        g.approve(True, met=[0, 1])
        self.assertEqual(g.s["status"], "checkmate", g.s["error"])
        q = project.create({"goal": "Explain it", "points": ["README is there"], "protected": ["tests/*"]}, g)
        self.assertEqual(q["title"], "calc: Explain it")
        patch = project.patch(project.base(q["id"]), g.ws)
        self.assertIn("a + b", patch)
        self.assertIn("NOTES.md", patch)
        self.assertRaises(ValueError, project.create, dict(self.ask, checks=[], points=[]))

    def test_a_model_prepares_a_new_project(self):
        seen = []

        def ask(system, prompt, schema):
            seen.append(prompt)
            return {"name": "To do", "goal": "A list on the command line.", "points": ["It adds a task", " "], "checks": ["python3 -m unittest"], "protected": [],
                    "pawn_look": True, "ask_first": ["rook"], "blocked": ["rm"], "repairs": 99, "notes": "Keep it to one file.", "why": "Small start."}
        self.assertRaises(ValueError, project.plan, {"wish": "x"}, ask)
        x = project.plan({"wish": "I want a small to-do list"}, ask)
        self.assertEqual((x["points"], x["rules"]["repairs"], x["rules"]["ask_first"]), (["It adds a task"], 10, ["rook"]))
        project.plan({"wish": "Repair the sum please", "source": self.d}, ask)
        self.assertIn("src/calc.py", seen[1])
        self.assertNotIn(".env", seen[1])
        p = project.create(dict(x, source=""))
        self.assertEqual(p["notes"], "Keep it to one file.")
        self.assertEqual((p["title"], p["rules"]["blocked"], safe.names(os.path.join(project.folder(p["id"]), "public"))), ("To do: A list on the command line.", ["rm"], ["README.md"]))

    def test_next_goal_and_patch_keep_every_kind_of_file(self):
        with tempfile.TemporaryDirectory() as repo:  # the data folder lies in a repository that ignores it, as after `git clone`
            subprocess.run(["git", "init", "-q", repo], check=True)
            with open(os.path.join(repo, ".gitignore"), "w") as f:
                f.write("data/\n")
            old, new = os.path.join(repo, "data", "old"), os.path.join(repo, "data", "new")
            kinds = {"text.txt": (b"a\nb", b"a\nc"), "to_binary": (b"text\n", b"\0\1\xff"), "to_text": (b"\0\xff", b"text\n"), "picture.png": (b"\0\1", b"\0\2"),
                     "new.bin": (None, b"\0\3"), "gone.bin": (b"\0\4", None), "new_empty": (None, b""), "gone_empty": (b"", None), "sp ace/\u00e9\t.txt": (b"1\n", b"2\n"), "crlf": (b"a\r\n", b"b\r\n")}
            os.makedirs(old), os.makedirs(new)
            for n, pair in kinds.items():
                for d, x in zip((old, new), pair):
                    if x is not None:
                        safe.put(d, n, x)
            for d, mode in ((old, 0o644), (new, 0o755)):
                safe.put(d, "run.sh", b"echo\n", mode)
            self.assertEqual(len(project._candidates(old)), 9)
            p = project.patch(old, new, full=True).encode("utf-8", "surrogateescape")
            with tempfile.TemporaryDirectory() as t:
                safe.copy(old, t + "/x")
                subprocess.run(["git", "apply", "-"], input=p, cwd=t + "/x", check=True)
                look = lambda d: {n: (safe.data(d, n), safe.mode(d, n)) for n in safe.names(d)}
                self.assertEqual(look(t + "/x"), look(new))
            self.assertIn("picture.png", project.patch(old, new).splitlines()[0])  # without Git: at least say it

    def test_new_tests_may_be_added(self):
        p = rules.Protected(["tests/*"], ["tests/a.py"])
        self.assertTrue(rules.matches("tests/a.py", p))
        self.assertFalse(rules.matches("tests/b.py", p))

    def test_refused_sources(self):
        for bad in ("http://example.com/x.git", "https://u:p@example.com/x", "ext::sh -c id", "file:///etc", "git@github.com:a/b", "--upload-pack=x", "~", "/", "/does/not/exist"):
            with self.assertRaises(ValueError, msg=bad):
                project.create(dict(self.ask, source=bad))
        with self.assertRaisesRegex(ValueError, "cannot start"):
            project.create(dict(self.ask, checks=["no-such-program"]))
        with self.assertRaises(ValueError):
            project.create(dict(self.ask, tools="~"))

    def test_scripted_games_end(self):
        p = project.create(dict(self.ask, checks=["true"], protected=[]))
        from simulate import play as sim
        for i in range(4):
            self.assertIn(sim(Mock(i), problem=p["id"]).s["status"], ("checkmate", "stalemate"))


if __name__ == "__main__":
    unittest.main()
