"""What the second review found: python3 -m unittest tests.test_review"""
import os
import pty
import subprocess
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
TMP = tempfile.TemporaryDirectory()
os.environ.setdefault("AICHESS_DATA", TMP.name)
os.environ.setdefault("AICHESS_CONFIG", os.path.join(TMP.name, "settings.json"))
from aichess import pieces, project, rules, safe, sandbox  # noqa: E402
from aichess.backend import Mock  # noqa: E402
from aichess.game import Game  # noqa: E402

MAC = sys.platform == "darwin"


class Files(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(dir=TMP.name)
        self.addCleanup(t.cleanup)
        self.old, self.ws = os.path.join(t.name, "old"), os.path.join(t.name, "ws")
        for d in (self.old, self.ws):
            os.makedirs(d)
            safe.put(d, "tests/a.py", b"one\n")
            safe.put(d, "src/b.py", b"two\n")
        self.protected = rules.Protected(["tests/*"], safe.names(self.old))

    def queen(self, command):
        return pieces.execute("queen", {"command": command}, self.ws, rules.DEFAULT, self.protected, None, self.old)

    def patch(self):
        return project.patch(self.old, self.ws, True, self.protected, self.old)

    @unittest.skipUnless(MAC, "bubblewrap has its own terminals")
    def test_other_terminal_windows_are_private(self):
        a, b = pty.openpty()
        try:
            os.write(a, b"my-password\n")
            self.assertNotIn("my-password", self.queen("head -n1 < %s" % os.ttyname(b))[1])
        finally:
            os.close(a), os.close(b)

    @unittest.skipUnless(MAC, "bubblewrap ends everything")
    def test_no_program_survives(self):
        for how in ("setsid=True", "setpgroup=0"):
            for what in ("['/bin/sleep', '30']", "[sys.executable, '-c', 'import time; time.sleep(30)']"):
                safe.put(self.ws, "s.py", ("import os, sys\na = %s\nopen('pid', 'w').write(str(os.posix_spawn(a[0], a, {}, %s)))\n" % (what, how)).encode())
                self.assertEqual(self.queen("python3 s.py")[0], 0)
                time.sleep(.1)
                r = subprocess.run(["ps", "-p", safe.text(self.ws, "pid"), "-o", "stat="], capture_output=True, text=True).stdout.strip()
                self.assertTrue(not r or r.startswith("Z"), r)

    def test_locked_or_changed_tests_come_back(self):
        for end in ("chmod 555 tests", "chmod 000 tests", "chmod 000 tests/a.py", "rm -rf tests; ln -s /tmp tests", "ln tests/a.py hard") + (("chflags uchg tests/a.py tests",) if MAC else ()):
            self.assertEqual(self.queen("echo bad > tests/a.py; " + end)[0], 3, end)
            self.assertEqual(safe.text(self.ws, "tests/a.py"), "one\n", end)
            self.assertNotIn("tests/a.py", self.patch())

    def test_a_patch_never_deletes_what_is_still_there(self):
        self.queen("ln src/b.py src/c.py")
        self.assertNotIn("deleted file", self.patch())
        os.unlink(os.path.join(self.ws, "src/c.py"))
        code, out = self.queen("mkdir aaa; cd aaa; seq 21000 | xargs touch")
        self.assertEqual((code, safe.names(self.ws)), (3, ["src/b.py", "tests/a.py"]), out)
        self.assertRaises(ValueError, safe.names, self.ws, 1)
        os.unlink(os.path.join(self.ws, "src/b.py"))
        self.assertIn("deleted file", self.patch())

    def test_a_rook_cannot_replace_a_protected_file_by_a_folder(self):
        self.assertEqual(pieces.execute("rook", {"file": "tests/a.py/x", "old": "", "text": "x"}, self.ws, rules.DEFAULT, self.protected)[0], 2)
        self.assertTrue(rules.refuses(rules.DEFAULT, "rook", {"file": "train.csv/x"}, ["train.csv"]))
        self.assertEqual(pieces.execute("rook", {"file": "tests/new.py", "old": "", "text": "x"}, self.ws, rules.DEFAULT, self.protected)[0], 0)

    def test_strange_patterns_and_large_files_only_fail(self):
        for p in ("a{99999999999999}", "(" * 5000 + ")" * 5000):
            self.assertEqual(pieces.execute("knight", {"pattern": p, "file": "*"}, self.ws)[0], 2)
        safe.put(self.ws, "big", b"x" * 6_000_000)
        self.assertEqual(len(safe.data(self.ws, "big")), 6_000_000)
        self.assertRaises(ValueError, safe.data, self.ws, "big", 5)

    def test_normal_programs_run(self):
        code, out = self.queen("echo hi | tee /dev/stderr; python3 -c 'import getpass, concurrent.futures as c; getpass.getuser(); c.ProcessPoolExecutor(2)'")
        self.assertEqual((code, out.count("hi")), (0, 2), out)


class Seat(unittest.TestCase):
    def test_retry_finishes_the_move_and_rewind_keeps_the_person(self):
        g = Game.new(Mock(1), player="model:x", judge="computer", sync=True)
        g.go()
        g.s.update(status="error", error="lost")
        g.go()
        self.assertEqual((g.s["status"], len(g.s["moves"])), ("awaiting_answer", 1))
        g.answer("simple")
        h = g.rewind(1, takeover="Ann")
        self.assertEqual([(x.s["judge"], x.s["player"]) for x in (h, h.rewind(0))], [("human", "Ann")] * 2)

    def test_white_sees_the_file_that_was_really_written(self):
        g = Game.new(Mock(1), sync=True)
        g.go()
        m = dict(g.s["moves"][0], piece="rook", exit=0, args={"file": "solution.py", "old": "", "text": "REAL"})
        g.s["moves"] = [m, dict(m, n=2, exit=2, args=dict(m["args"], text="REFUSED"))]
        self.assertIn("REAL", g.brief())


if __name__ == "__main__":
    unittest.main()
