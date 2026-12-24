"""The king's move. Exit 0 = all checks pass, 1 = ran but a check failed, 2 = crashed/unusable, 3 = validator bug."""
import ast
import csv
import json
import os
import shutil
import sys
import tempfile

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(here, "..", ".."))
from aichess import safe  # noqa: E402
from aichess.sandbox import python, run  # noqa: E402


def main(ws):
    need = json.load(open(os.path.join(here, "problem.json")))["min_accuracy"]
    try:
        code_text = safe.text(ws, "solution.py")
    except (OSError, ValueError):
        print("FAIL  solution.py does not exist or is not a normal file")
        return 2
    # Run in a clean folder with the original data, so edited data cannot help.
    with tempfile.TemporaryDirectory() as t:
        t = os.path.realpath(t)
        with open(os.path.join(t, "solution.py"), "w", encoding="utf-8") as f:
            f.write(code_text)
        for f in ("train.csv", "test.csv"):
            shutil.copy(os.path.join(here, "public", f), t)
        code, out = run([python(), "solution.py"], t, 60)
        if code:
            print("FAIL  solution.py crashed (exit %d)\n%s" % (code, out[-1500:]))
            return 2
        print("PASS  solution.py runs")
        try:
            pred = safe.text(t, "predictions.csv")
        except (OSError, ValueError):
            print("FAIL  predictions.csv was not created")
            return 2
        try:
            rows = list(csv.DictReader(pred.splitlines()))
            got = {r["PassengerId"]: r["Survived"] for r in rows}
        except (KeyError, csv.Error):
            print("FAIL  predictions.csv needs the columns PassengerId,Survived")
            return 2
    with open(os.path.join(here, "hidden", "labels.csv"), newline="") as f:
        truth = {r["PassengerId"]: r["Survived"] for r in csv.DictReader(f)}
    ok = True
    if len(rows) != len(truth) or set(got) != set(truth) or set(got.values()) - {"0", "1"}:
        print("FAIL  need exactly one 0/1 prediction for each of the %d test passengers" % len(truth))
        ok = False
    else:
        print("PASS  one valid prediction per test passenger")
        acc = sum(got[k] == truth[k] for k in truth) / len(truth)
        good = acc >= need
        print("%s  hidden-test accuracy %.1f%% (need %.1f%%)" % ("PASS" if good else "FAIL", acc * 100, need * 100))
        ok = ok and good
    tree = ast.parse(code_text)
    bare = [n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and not ast.get_docstring(n)]
    if bare or not ast.get_docstring(tree):
        print("FAIL  missing docstrings: %s" % (", ".join(bare) or "top of file"))
        ok = False
    else:
        print("PASS  the file and every function have a docstring")
    return 0 if ok else 1


if __name__ == "__main__":
    try:
        rc = main(os.path.realpath(sys.argv[1]))
    except Exception as e:
        print("VALIDATOR ERROR", repr(e))
        rc = 3
    sys.exit(rc)
