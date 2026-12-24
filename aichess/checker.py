"""The king's move, shared by all problems. Each problem's validate.py calls check() with its own folder.

Exit 0 = all checks pass, 1 = ran but a check failed, 2 = crashed or unusable, 3 = the checker itself has a bug."""
import ast
import csv
import json
import math
import os
import shutil
import sys
import tempfile

from . import safe
from .sandbox import python, run


def accuracy(got, truth, need):
    a = sum(got[k] == truth[k] for k in truth) / len(truth)
    return a >= need, "hidden-test accuracy %.1f%% (need %.1f%%)" % (a * 100, need * 100)


def typical_error(got, truth, need):
    e = sum(abs(float(got[k]) - float(truth[k])) for k in truth) / len(truth)
    return e <= need, "typical error on the hidden test $%s (at most $%s allowed)" % (format(round(e), ","), format(need, ","))


SCORE = {"accuracy": accuracy, "typical_error": typical_error}


def usable(v, allowed):
    if allowed:
        return v in allowed
    try:
        return math.isfinite(float(v))
    except (TypeError, ValueError):
        return False


def judge(here, ws):
    with open(os.path.join(here, "problem.json"), encoding="utf-8") as f:
        c = json.load(f)["check"]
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
            got = {r[c["id"]]: r[c["target"]] for r in rows}
        except (KeyError, csv.Error):
            print("FAIL  predictions.csv needs the columns %s,%s" % (c["id"], c["target"]))
            return 2
    with open(os.path.join(here, "hidden", "labels.csv"), newline="") as f:
        truth = {r[c["id"]]: r[c["target"]] for r in csv.DictReader(f)}
    ok = True
    if len(rows) != len(truth) or set(got) != set(truth) or not all(usable(v, c.get("allowed")) for v in got.values()):
        print("FAIL  need exactly one %s for each of the %d %s" % (c["answer"], len(truth), c["things"]))
        ok = False
    else:
        print("PASS  one valid answer for each of the %d %s" % (len(truth), c["things"]))
        good, text = SCORE[c["score"]](got, truth, c["need"])
        print("%s  %s" % ("PASS" if good else "FAIL", text))
        ok = good
    tree = ast.parse(code_text)
    bare = [n.name for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and not ast.get_docstring(n)]
    if bare or not ast.get_docstring(tree):
        print("FAIL  missing docstrings: %s" % (", ".join(bare) or "top of file"))
        ok = False
    else:
        print("PASS  the file and every function have a docstring")
    return 0 if ok else 1


def check(here):
    try:
        rc = judge(here, os.path.realpath(sys.argv[1]))
    except Exception as e:
        print("VALIDATOR ERROR", repr(e))
        rc = 3
    sys.exit(rc)
