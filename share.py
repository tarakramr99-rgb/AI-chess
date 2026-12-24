"""Send your games to the project, or collect games that others sent.
  python3 share.py export                 pack your finished games into one file
  python3 share.py import FILE [FILE...]  (project owner) check files and add them to community/
  python3 share.py pull                   (project owner) fetch games from the collector into inbox/
  python3 share.py stats                  what the community games show so far"""
import glob
import json
import os
import re
import sys
import uuid
from collections import defaultdict

from aichess import cloud, project, providers, safe, store
from aichess.config import ROOT

COMMUNITY = os.path.join(ROOT, "community")
FORMAT, MAX_BYTES = 1, 20_000_000
PIECES = ("pawn", "knight", "bishop", "rook", "queen", "king")
MOVE = ("n", "piece", "why", "instruction", "args", "explanation", "expected", "exit", "output", "answer", "rating", "comment",
        "directed", "captured", "reexplained", "fix", "eval", "advice", "time")
RESULT = ("outcome", "clarity", "steps", "elo_before", "elo_after", "parts", "performance", "review", "rewind_to")
GAME = ("id", "problem", "player", "judge", "backend", "models", "elo", "style", "parent", "hints", "recap", "moves", "captures",
        "result", "solution", "transcript", "goal")
ID = re.compile(r"\d{8}-\d{6}-[0-9a-f]{4}")


def pick(d, keys):
    return {k: d[k] for k in keys if k in d}


FIXED = {"id", "problem", "judge", "backend", "piece", "outcome", "rating", "quality", "time", "event", "directed", "next_piece", "game"}  # never typed by a person


def clean(x, name):
    """Remove the home folder path, the player's name, keys and email addresses from every text."""
    if isinstance(x, str):
        x = re.sub(r"[\w.+-]{1,64}@[\w-]{1,63}(?:\.[\w-]{1,63}){1,4}", "(email removed)", safe.hide(x))
        x = re.sub(r"(/Users|/home|[A-Za-z]:\\+Users)[/\\]+[^/\\\s\"']+", "~", x.replace(os.path.expanduser("~"), "~"))
        return re.sub(r"(?<!\w)%s(?!\w)" % re.escape(name), "the player", x, flags=re.I) if name and name != "you" else x
    if isinstance(x, list):
        return [clean(v, name) for v in x]
    return {k: v if k in FIXED and isinstance(v, str) else clean(v, name) for k, v in x.items()} if isinstance(x, dict) else x


def read_text(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return ""


def pack(gid, own=False):
    """One finished game as a shareable record. A person's name becomes a random, stable code.

    `own` = also a game on the player's own project, unless they kept that project private."""
    d = store.path("games", gid, "x")[:-2]
    s = store.read(os.path.join(d, "state.json"), None)
    if not s or not s.get("result") or s["backend"] != "live":
        return None
    mine = s["problem"].startswith("own-")
    p = store.read(os.path.join(project.folder(s["problem"]), "problem.json"), None) if mine else None
    if mine and (not own or not p or p.get("private", True)):  # projects from before this choice existed stay private
        return None
    g = pick(s, GAME)
    g["moves"] = [pick(m, MOVE) for m in s["moves"]]
    g["result"] = pick(s["result"], RESULT)
    g["transcript"] = [json.loads(l) for l in read_text(os.path.join(d, "events.jsonl")).splitlines()]
    if mine:
        g["goal"] = p["goal"]
    try:
        g["solution"] = (project.patch(os.path.join(project.folder(s["problem"]), "public"), os.path.join(d, "workspace"), left_out=p["left_out"])[:300_000] if mine
                         else safe.text(os.path.join(d, "workspace"), "solution.py"))
    except (OSError, ValueError):
        g["solution"] = ""
    if s["judge"] != "human":
        return clean(g, "")
    with store.players() as p:
        me = p.setdefault(s["player"], {"elo": s["elo"], "history": []})
        code = me.setdefault("code", "player-" + uuid.uuid4().hex[:8])
    g = clean(g, s["player"])
    g["player"] = code
    return g


def bundle(ids, own=False):
    return {"format": FORMAT, "games": [g for g in (pack(i, own) for i in ids) if g]}


def card(gid):
    """What the public leaderboard needs: the program and how the game went, but nothing the player typed."""
    s = store.read(os.path.join(store.path("games", gid, "x")[:-2], "state.json"), None)
    r = (s or {}).get("result") or {}
    if not r.get("parts") or s["backend"] != "live" or s["problem"].startswith("own-") or s.get("redo") or s.get("parent") and not s.get("backs") or r["outcome"] != "checkmate":
        raise ValueError("Only a finished, reviewed win on a built-in problem, not branched from a finished game, can go on the public board.")
    if s["judge"] == "human" and not s.get("recap"):
        raise ValueError("Explain the program first. That is part of the score.")
    return clean({"format": FORMAT, "id": s["id"], "problem": s["problem"], "computer": s["player"].split(":", 1)[-1] if s["judge"] != "human" else "",
                  "white": str((s.get("models") or {}).get("player", ""))[:80], "standard": r.get("elo_after") is not None, "hints": s["hints"], "moves": "".join(m["piece"][0] if m["piece"] != "knight" else "n" for m in s["moves"]),
                  "decisions": r["parts"]["decisions"], "understanding": r["parts"]["understanding"], "extra": round(sum(x for _, x in r["parts"].get("events", [])), 3),
                  "solution": safe.text(os.path.join(store.path("games", gid, "x")[:-2], "workspace"), "solution.py")}, s["player"] if s["judge"] == "human" else "")


def valid(g):
    return (isinstance(g, dict) and ID.fullmatch(str(g.get("id"))) and isinstance(g.get("moves"), list) and g["moves"]
            and all(isinstance(m, dict) and m.get("piece") in PIECES for m in g["moves"])
            and isinstance(g.get("result"), dict) and g["result"].get("outcome") in ("checkmate", "stalemate")
            and isinstance(g.get("player"), str) and len(g["player"]) < 80
            and re.fullmatch(r"[a-z0-9_-]+", str(g.get("problem")))
            and (g["problem"].startswith("own-") or os.path.isfile(os.path.join(ROOT, "problems", g["problem"], "problem.json"))))


def check(b):
    """Return the games in a file someone sent. Raises ValueError if anything looks wrong."""
    if not isinstance(b, dict) or b.get("format") != FORMAT or not isinstance(b.get("games"), list):
        raise ValueError("this is not an AI-chess share file")
    if not all(valid(g) for g in b["games"]):
        raise ValueError("a game in this file is damaged or incomplete")
    return [dict(pick(g, GAME), moves=[pick(m, MOVE) for m in g["moves"]], result=pick(g["result"], RESULT)) for g in b["games"]]


def add(path, folder=COMMUNITY):
    if os.path.getsize(path) > MAX_BYTES:
        raise ValueError("the file is too large")
    games = [g for g in check(json.loads(read_text(path))) if not g["problem"].startswith("own-")]  # community/ is public: nobody's own project goes there
    os.makedirs(folder, exist_ok=True)
    new = 0
    for g in games:
        p = os.path.join(folder, g["id"] + ".json")
        if not os.path.exists(p):
            with open(p, "w", encoding="utf-8") as f:
                json.dump(g, f, indent=1, ensure_ascii=False)
            new += 1
    return new, len(games) - new


def pull():
    """Copy new games from the collector to inbox/ for review. Needs the owner's token."""
    token, url = os.environ.get("AICHESS_OWNER_TOKEN"), cloud.collector()["url"]
    if not token or not url:
        return print("Set AICHESS_OWNER_TOKEN, and the address in collector.json (see collector/README.md).")
    import urllib.error
    import urllib.request
    inbox, after, new, bad = os.path.join(ROOT, "inbox"), 0, 0, 0
    os.makedirs(inbox, exist_ok=True)
    while after is not None:
        req = urllib.request.Request(url + "/v1/games?after=%d" % after, headers={"Authorization": "Bearer " + token, "User-Agent": "ai-chess"})
        try:
            with providers._open(req, timeout=60) as r:
                page = json.loads(r.read(MAX_BYTES))
        except (urllib.error.URLError, ValueError) as e:
            return print("The collector could not be read: %s" % e)
        for g in page["games"]:
            if not valid(g):
                bad += 1
                continue
            p = os.path.join(inbox, g["id"] + ".json")
            if not os.path.exists(p):
                with open(p, "w", encoding="utf-8") as f:
                    json.dump({"format": FORMAT, "games": [g]}, f, indent=1, ensure_ascii=False)
                new += 1
        after = page["next"]
    print("%d new games in inbox/, %d damaged ones skipped. Read them, then: python3 share.py import inbox/FILE" % (new, bad))


def stats():
    games = [json.loads(read_text(p)) for p in sorted(glob.glob(os.path.join(COMMUNITY, "*.json")))]
    print("%d games, %d players" % (len(games), len({g["player"] for g in games})))
    by = defaultdict(lambda: [0, 0, 0])
    for m in (m for g in games for m in g["moves"]):
        by[m["piece"]][0] += 1
        by[m["piece"]][1] += bool(m.get("reexplained")) or m.get("rating") == "unclear"
        by[m["piece"]][2] += m.get("rating") == "not_wanted"
    for p, (n, u, w) in sorted(by.items()):
        print("%-7s %4d moves  %3d%% needed explaining  %3d%% not wanted" % (p, n, 100 * u / n, 100 * w / n))


def main(a):
    if a[:1] == ["export"]:
        b = bundle(sorted(os.listdir(store.path("games", "x")[:-2])))
        if not b["games"]:
            return print("No finished games yet.")
        with open("my-games.json", "w", encoding="utf-8") as f:
            json.dump(b, f, indent=1, ensure_ascii=False)
        print("Wrote my-games.json with %d games. Read it before sending: it contains everything you typed." % len(b["games"]))
    elif a[:1] == ["import"] and a[1:]:
        for p in a[1:]:
            try:
                print("%s: %d new, %d already there" % ((p,) + add(p)))
            except (ValueError, OSError) as e:
                print("%s: NOT added, %s" % (p, e))
    elif a[:1] == ["pull"]:
        pull()
    elif a[:1] == ["stats"]:
        stats()
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
