"""The public leaderboard. GitHub runs this when someone opens an issue called "Leaderboard: ...". It costs nothing and needs no server.

  python3 tools/board.py check EVENT.json ENTRY.json   read the issue and run the program again in the locked folder
  python3 tools/board.py add ENTRY.json FOLDER         add the checked entry and write the page (never runs a program)
  python3 tools/board.py remove GAME-ID FOLDER         take an entry back

What it proves: the program works, and who sent it. What it can't prove: how the game was played. The page says so."""
import ast
import contextlib
import hashlib
import io
import json
import math
import os
import re
import sys
import tempfile
from datetime import datetime, timedelta, timezone

ROOT = os.path.realpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, ROOT)
from aichess.config import ELO_WEIGHTS, START_ELO  # noqa: E402

COUNTED = 3  # rated games per player and problem, so that repeating an easy one leads nowhere
K, K_PROBLEM = 40, 8
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/@-]{0,79}")
LOGIN = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}")


class Refused(Exception):
    """The reason is shown in public, so it never repeats what the sender wrote."""


def level(problem):
    with open(os.path.join(ROOT, "problems", problem, "problem.json"), encoding="utf-8") as f:
        return json.load(f)


def problems():
    return sorted(n for n in os.listdir(os.path.join(ROOT, "problems")) if os.path.isfile(os.path.join(ROOT, "problems", n, "problem.json")))


def valid(g):
    """The same strict test before and after the program has run: nothing else may reach the page."""
    share = lambda x: type(x) in (int, float) and math.isfinite(x) and 0 <= x <= 1
    if not isinstance(g, dict) or g.get("format") != 1 or g.get("problem") not in problems():
        raise Refused("this is not a game from AI-chess")
    if not re.fullmatch(r"\d{8}-\d{6}-[0-9a-f]{4}", str(g.get("id"))):
        raise Refused("the number of the game is wrong")
    if not (share(g.get("decisions")) and share(g.get("understanding")) and type(g.get("hints")) is int and 0 <= g["hints"] <= 100 and type(g.get("standard")) is bool
            and type(g.get("extra")) in (int, float) and math.isfinite(g["extra"]) and -1 <= g["extra"] <= .15):
        raise Refused("the score is incomplete")
    if not re.fullmatch(r"p[pnbrqk]{1,98}k", str(g.get("moves"))) or "r" not in g["moves"]:
        raise Refused("the list of moves is not possible")
    if not (g.get("computer") == "" or NAME.fullmatch(str(g.get("computer")))) or not NAME.fullmatch(str(g.get("white"))):
        raise Refused("the name of a model is not usable")
    return {k: g[k] for k in ("format", "id", "problem", "computer", "white", "standard", "hints", "moves", "decisions", "understanding", "extra")}


def fingerprint(code):
    """The same for a copied program, even with other comments or spaces."""
    try:
        tree = ast.parse(code)
        for n in ast.walk(tree):
            if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef)) and n.body and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant):
                n.body[0].value.value = ""
        return hashlib.sha256(ast.dump(tree).encode()).hexdigest()
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        raise Refused("the program is not valid Python")


def check(event):
    """Returns the entry, or raises Refused."""
    from aichess import checker, sandbox
    from aichess.game import problem_dir
    issue = event["issue"]
    found = re.search(r"```json\s*(\{.*\})\s*```", str(issue.get("body") or "")[:200_000], re.S)
    if not found:
        raise Refused("the text of the game is missing. Copy it again from AI-chess")
    try:
        g = json.loads(found.group(1))
    except (ValueError, RecursionError):
        raise Refused("the text of the game is damaged. Copy it again from AI-chess")
    e = valid(g)
    code = g.get("solution")
    if not isinstance(code, str) or not 20 < len(code) <= 60_000:
        raise Refused("the program is missing or too long")
    if not LOGIN.fullmatch(issue["user"]["login"]):
        raise Refused("this account cannot take part")
    e.update(by=issue["user"]["login"], day=str(issue["created_at"])[:10], code=fingerprint(code), issue=int(issue["number"]))
    if sandbox.problem():
        raise SystemExit("No locked folder here, so the program is not run: " + sandbox.problem())
    with tempfile.TemporaryDirectory() as t, contextlib.redirect_stdout(io.StringIO()) as out:
        with open(os.path.join(t, "solution.py"), "w", encoding="utf-8") as f:
            f.write(code)
        result = checker.judge(problem_dir(e["problem"]), t)
    print(out.getvalue()[-1500:], file=sys.stderr)
    if result:
        raise Refused("the program did not pass the checks when GitHub ran it again")
    return e


def performance(e):
    w, p = ELO_WEIGHTS, (e["decisions"] + e["understanding"]) / 2
    return max(0, min(1, w["outcome"] * p + w["decisions"] * e["decisions"] + w["understanding"] * e["understanding"] + e["extra"]))


def who(e):
    return e["computer"] or "@" + e["by"]


def rate(entries):
    """Play all games again in order. The problem is the opponent and has an Elo too: easy ones soon give nothing."""
    level_, people, count = {p: level(p)["elo"] for p in problems()}, {}, {}
    for e in entries:
        k, p = who(e), e["problem"]
        me = people.setdefault(k, {"elo": START_ELO, "rated": 0, "games": 0, "best": {}, "computer": bool(e["computer"])})
        me["games"] += 1
        me["best"][p] = min(me["best"].get(p, 999), len(e["moves"]))
        n = count[k, p] = count.get((k, p), 0) + bool(e["standard"])
        e["counts"] = bool(e["standard"]) and n <= COUNTED
        if e["counts"]:
            gain = performance(e) - 1 / (1 + 10 ** ((level_[p] - me["elo"]) / 400))
            me["elo"] += K * gain
            level_[p] -= K_PROBLEM * gain
            me["rated"] += 1
        e["after"] = round(me["elo"])
    return people, level_


def load(folder):
    try:
        with open(os.path.join(folder, "board.json"), encoding="utf-8") as f:
            return json.load(f)["entries"]
    except FileNotFoundError:
        return []


def save(folder, entries):
    people, levels = rate(entries)
    title = {p: level(p)["title"] for p in problems()}
    order = lambda c: sorted(((k, v) for k, v in people.items() if v["computer"] == c), key=lambda x: (not x[1]["rated"], -x[1]["elo"]))

    def table(c):
        rows = ["| %s | %s | %s | %d | %s |" % (i, k, round(v["elo"]) if v["rated"] else "unrated", v["games"], ", ".join("%s (%d moves)" % (title[p], n) for p, n in sorted(v["best"].items())))
                for i, (k, v) in enumerate(order(c), 1)]
        return "\n".join(["| | Player | Elo | Games | Best win |", "|---|---|---|---|---|"] + rows) if rows else "Nobody yet."

    last = ["| %s | %s | %s | %s | %d | %s | [#%d](../../issues/%d) |" % (e["day"], who(e), title[e["problem"]], e["white"], len(e["moves"]), e["after"] if e["counts"] else "unrated", e["issue"], e["issue"])
            for e in reversed(entries[-50:])]
    page = "\n\n".join([
        "# AI-chess leaderboard", "Win a game, explain the program, then press **Put it on the public board**. [Get the game](../../releases/latest)", "## People", table(False), "## Computers", table(True),
        "## Problems", "\n".join(["| Problem | Elo |", "|---|---|"] + ["| %s | %d |" % (title[p], round(x)) for p, x in sorted(levels.items(), key=lambda x: x[1])]),
        "## Latest games", "\n".join(["| Day | Player | Problem | White | Moves | Elo after | Sent in |", "|---|---|---|---|---|---|---|"] + last) if last else "None yet.",
        "## How it works", "- GitHub runs every program again in a locked folder. Only programs that pass are listed.\n- The Elo is worked out here, never taken from the sender. Every problem has an Elo as well. "
        "It falls when people do well on it, so an easy problem soon gives nothing.\n- The first %d rated games per player and problem count, and one game per problem and day.\n- A program that somebody else sent before is refused.\n"
        "- Games with other models or rules than the recommended ones are listed, but unrated. So are games on your own projects not listed: nobody could check them.\n"
        "- **What it can't prove:** the marks for steering and understanding come from the engine on the player's own computer. Someone could change them. Play fair, and report what looks wrong in an issue." % COUNTED]) + "\n"
    page = page.replace("So are games on your own projects not listed: nobody could check them.", "Games on your own projects are not listed, because nobody could check them.")
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "board.json"), "w", encoding="utf-8") as f:
        json.dump({"entries": [{k: v for k, v in e.items() if k not in ("counts", "after")} for e in entries]}, f, indent=1)
    with open(os.path.join(folder, "README.md"), "w", encoding="utf-8") as f:
        f.write(page)


def add(e, folder):
    clean = valid(e)
    if not LOGIN.fullmatch(str(e.get("by"))) or not re.fullmatch(r"\d{4}-\d\d-\d\d", str(e.get("day"))) or not re.fullmatch(r"[0-9a-f]{64}", str(e.get("code"))) or type(e.get("issue")) is not int:
        raise Refused("the entry is damaged")
    clean.update({k: e[k] for k in ("by", "day", "code", "issue")})
    played = datetime.strptime(clean["id"][:8], "%Y%m%d").replace(tzinfo=timezone.utc)
    if played > datetime.now(timezone.utc) + timedelta(days=1):
        raise Refused("the game is from the future")
    old = load(folder)
    if any(x["id"] == clean["id"] for x in old):
        raise Refused("this game is on the board already")
    if any(x["code"] == clean["code"] and x["by"] != clean["by"] for x in old):
        raise Refused("somebody else has sent the same program before")
    if any(x["by"] == clean["by"] and x["problem"] == clean["problem"] and x["day"] == clean["day"] and x["computer"] == clean["computer"] for x in old):
        raise Refused("only one game per problem and day. Send this one tomorrow")
    save(folder, old + [clean])
    return clean


def main(a):
    if a[0] == "check":
        with open(a[1], encoding="utf-8") as f:
            event = json.load(f)
        try:
            out = check(event)
        except Refused as e:
            out = {"refused": str(e)}
        with open(a[2], "w", encoding="utf-8") as f:
            json.dump(out, f)
    elif a[0] == "add":
        with open(a[1], encoding="utf-8") as f:
            e = json.load(f)
        try:
            if e.get("refused"):
                raise Refused(re.sub(r"[^\w ,.()-]", "", str(e["refused"]))[:200])
            e = add(e, a[2])
            print("Your game is on the board: %s, %d moves." % (level(e["problem"])["title"], len(e["moves"])))
        except Refused as x:
            print("Not added: %s." % x)
    elif a[0] == "remove":
        save(a[2], [e for e in load(a[2]) if e["id"] != a[1]])
        print("Removed, if it was there.")


if __name__ == "__main__":
    main(sys.argv[1:]) if len(sys.argv) > 3 else print(__doc__)
