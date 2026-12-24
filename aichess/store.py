"""Saved games, player Elo, the line database and lessons."""
import contextlib
import json
import os
import time
import threading

try:
    import fcntl
except ImportError:  # the phone version, which is the only program using its files
    fcntl = None

from .config import DATA, START_ELO

LOCK = threading.RLock()


def path(*parts):
    p = os.path.join(DATA, *parts)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    return p


def write(p, obj):
    with LOCK:
        with open(p + ".tmp", "w") as f:
            json.dump(obj, f, indent=1)
        os.replace(p + ".tmp", p)


def read(p, default):
    try:
        with open(p) as f:
            x = json.load(f)
        if not isinstance(x, dict):
            raise ValueError("not one JSON object")
        return x
    except FileNotFoundError:
        return default
    except ValueError:  # cut off, for example by a power cut: keep it under another name and go on
        with contextlib.suppress(OSError):
            os.replace(p, "%s.damaged-%d" % (p, time.time()))
        return default


def append(name, obj):
    with LOCK, open(path(name), "ab+") as f:
        if f.seek(0, 2):
            f.seek(-1, 2)
            if f.read(1) != b"\n":  # the last line was cut off
                f.write(b"\n")
        f.write(json.dumps(obj).encode() + b"\n")


def rows(name):
    try:
        with open(path(name), encoding="utf-8", errors="replace") as f:
            lines = [l for l in f if l.strip()]
    except FileNotFoundError:
        return []
    out = []
    for l in lines:
        with contextlib.suppress(ValueError):  # one damaged line must not stop the game
            out.append(json.loads(l))
    return [x for x in out if isinstance(x, dict)]


@contextlib.contextmanager
def players():
    """Read, change and save the player list; safe across threads and processes."""
    with LOCK, open(path("players.lock"), "w") as lk:
        if fcntl:
            fcntl.flock(lk, fcntl.LOCK_EX)
        d = read(path("players.json"), {})
        yield d
        write(path("players.json"), d)


def leaderboard():
    rows_ = [{"player": k, "elo": v["elo"], "games": len(v["history"])} for k, v in read(path("players.json"), {}).items()]
    return sorted((r for r in rows_ if r["games"]), key=lambda r: -r["elo"])


def elo(player):
    return read(path("players.json"), {}).get(player, {}).get("elo", START_ELO)


def counted(player, root):
    """Has this game, or another branch of it, changed the player's Elo already?"""
    return any(root in (h.get("root"), h.get("game")) for h in read(path("players.json"), {}).get(player, {}).get("history", []))


def update_elo(player, opponent, score, game_id, parts, root=None):
    with players() as d:
        me = d.setdefault(player, {"elo": START_ELO, "history": []})
        expected = 1 / (1 + 10 ** ((opponent - me["elo"]) / 400.0))
        me["elo"] = round(me["elo"] + 40 * (score - expected))
        me["history"].append({"game": game_id, "root": root or game_id, "score": round(score, 2), "elo": me["elo"], "parts": parts})
        return me["elo"]


def line_key(l):
    """Best line: checkmate, then clarity, then fewest steps."""
    return (l["outcome"] != "checkmate", -l["clarity"], l["steps"])


def best_lines(problem, n=3, include_mock=False):
    return sorted((l for l in rows("lines.jsonl") if l["problem"] == problem and (include_mock or l["backend"] != "mock")),
                  key=line_key)[:n]


def usual_tokens(problem, models):
    """The middle value of earlier games that found the king on this problem with the same models, or None below three games."""
    side = lambda m: [(m or {}).get(r) for r in ("player", "pawn", "piece")]
    n = sorted(l["tokens"] for l in rows("lines.jsonl") if l["problem"] == problem and l["outcome"] == "checkmate" and l.get("tokens") and side(l.get("models")) == side(models))
    return n[len(n) // 2] if len(n) > 2 else None


def lessons(problem, n=6):
    """Human-judged lessons first, then newest."""
    ls = [l for l in rows("lessons.jsonl") if l["problem"] == problem]
    ls = [l for _, l in sorted(enumerate(ls), key=lambda t: (t[1]["judge"] != "human", -t[0]))]
    return [l["text"] for l in ls[:n]]
