"""Saved games, player Elo, the line database and lessons."""
import json
import os
import threading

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
            return json.load(f)
    except FileNotFoundError:
        return default


def append(name, obj):
    with LOCK, open(path(name), "a") as f:
        f.write(json.dumps(obj) + "\n")


def rows(name):
    try:
        with open(path(name)) as f:
            return [json.loads(l) for l in f if l.strip()]
    except FileNotFoundError:
        return []


def elo(player):
    return read(path("players.json"), {}).get(player, {}).get("elo", START_ELO)


def update_elo(player, opponent, score, game_id):
    with LOCK:
        p = path("players.json")
        d = read(p, {})
        me = d.setdefault(player, {"elo": START_ELO, "history": []})
        expected = 1 / (1 + 10 ** ((opponent - me["elo"]) / 400.0))
        me["elo"] = round(me["elo"] + 40 * (score - expected))
        me["history"].append({"game": game_id, "score": round(score, 2), "elo": me["elo"]})
        write(p, d)
        return me["elo"]


def line_key(l):
    """Best line: checkmate, then clarity, then fewest steps."""
    return (l["outcome"] != "checkmate", -l["clarity"], l["steps"])


def best_lines(problem, n=3, include_mock=False):
    return sorted((l for l in rows("lines.jsonl") if l["problem"] == problem and (include_mock or l["backend"] != "mock")),
                  key=line_key)[:n]


def lessons(problem, n=6):
    """Human-judged lessons first, then newest."""
    ls = [l for l in rows("lessons.jsonl") if l["problem"] == problem]
    ls = [l for _, l in sorted(enumerate(ls), key=lambda t: (t[1]["judge"] != "human", -t[0]))]
    return [l["text"] for l in ls[:n]]
