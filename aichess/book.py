"""What the engine learned: from each kind of position, how well did each piece do?

It learns from every finished real game, without asking a model anything: did it end with the king, in how many steps, which moves
were clear, which were unclear or unwanted, where did the player go back, and what did they say at the end. It keeps one line
of numbers per game in data/engine.jsonl on this computer. The three problems also come with counts from the project's own
training, in problems/*/engine.json. aichess/train.py lets computers play many games."""
import json
import math
import os
import threading
import time

from . import store
from .config import ROOT

CACHE, LOCK = {}, threading.Lock()
FILE = "engine.jsonl"
PIECES = ("pawn", "knight", "bishop", "rook", "queen", "king")
STEPS = ("goal", "data", "code", "tested")
ENOUGH = 5   # with less than this from a position, the engine says nothing
LONG = 60.0  # a win is worth 1 minus steps/60, so that a short win counts more than a long one
PERSON = 3   # one game of a person teaches as much as three games between computers
# What a player's reaction to one move adds to its value (0 = bad, 1 = good)
FELT = {"unclear": -.2, "not_wanted": -.35, "explained": -.1, "broke": -.15, "hint": -.05, "back": -.3, "helped": .3, "wasted": -.3}
WHY = {"complicated": "It got too complicated for the player. Take smaller, simpler steps and explain them in everyday words.",
       "direction": "The player went back because the work took a wrong direction. Ask before you choose an approach.",
       "broken": "The player went back because it did not work. Test small parts early."}


def position(milestones, clock, moves):
    """A position is what is done, how many repairs are left, and whether the last move broke."""
    last = moves[-1] if moves else {}
    return "".join(k[0] if milestones[k] else "-" for k in STEPS) + ("" if clock is None else " repair%d" % max(0, clock)) + (" broke" if last.get("exit") else "")


def values(s):
    """What each move of a game teaches: [position, piece, value from 0 to 1]."""
    r, back, said = s.get("result"), s.get("went_back") or {}, s.get("feedback") or {}
    first, steps, out = (s.get("parent") or {}).get("move", 0), 0, []
    for x in s["moves"]:
        v = .5 if not r else max(.05, 1 - (r["steps"] - steps) / LONG) if r["outcome"] == "checkmate" else 0
        v += FELT.get(x.get("rating"), 0) + (FELT["explained"] if x.get("reexplained") else 0) + (FELT["hint"] if x.get("hint") else 0) + (FELT["broke"] if (x.get("exit") or 0) > 1 else 0)
        if back.get("why") and x["n"] > back["to"]:
            v += FELT["back"] / (x["n"] - back["to"])  # mostly the first move after the place they went back to
        v += sum(FELT[k] for k in ("helped", "wasted") if said.get(k) == x["n"])
        steps += s["rules"]["queen_cost"] if x["piece"] == "queen" else 1
        if x.get("at") and x["n"] > first and x["exit"] is not None:  # a branch shares its first moves with the older game
            out.append([x["at"], x["piece"], round(min(1, max(0, v)), 3)])
    return out


def record(s, run=None, arm=None):
    """Keep the numbers of one game. A game may be recorded again when more is known; the newest line counts."""
    r, m = s.get("result") or {}, s.get("models") or {}
    if s.get("frozen") or not (r or s.get("went_back")):
        return
    store.append(FILE, {"id": s["id"], "problem": s["problem"], "kind": s["backend"], "run": run, "arm": arm, "time": time.strftime("%Y-%m-%dT%H:%M:%S"),
                        "person": s["judge"] == "human", "won": r["outcome"] == "checkmate" if r else None, "steps": r.get("steps"), "clarity": r.get("clarity"),
                        "performance": r.get("performance"), "tokens": r.get("tokens") or 0, "cost": s["cost"], "back": bool(s.get("went_back")),
                        "models": {k: m.get(k) for k in ("player", "pawn", "piece", "judge")}, "moves": values(s)})


def games(problem, kind="live"):
    """The newest line of every game on one problem, oldest game first."""
    try:
        st = os.stat(store.path(FILE))
        sign = (st.st_mtime_ns, st.st_size)
    except FileNotFoundError:
        sign = None
    with LOCK:
        if CACHE.get("sign", 0) != sign:
            CACHE.clear()
            CACHE.update(sign=sign, all={x["id"]: x for x in store.rows(FILE) if "id" in x and "moves" in x} if sign else {})
        return [x for x in CACHE["all"].values() if x["problem"] == problem and x["kind"] == kind]


def _count(gs):
    """{position: {piece: [finished games, won games, sum of values, weight]}}. A repeated move counts once per game, at its best."""
    out = {}
    for g in gs:
        seen = {}
        for pos, piece, v in g["moves"]:
            seen[pos, piece] = max(v, seen.get((pos, piece), 0))
        w = PERSON if g["person"] else 1
        for (pos, piece), v in seen.items():
            x = out.setdefault(pos, {}).setdefault(piece, [0, 0, 0, 0])
            x[0] += g["won"] is not None
            x[1] += g["won"] is True
            x[2] = round(x[2] + v * w, 3)
            x[3] += w
    return out


def shipped(problem):
    """The training that comes with the game, or {}."""
    p = os.path.join(ROOT, "problems", os.path.basename(problem), "engine.json")
    if not os.path.isfile(p):
        return {}
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def book(problem, kind="live"):
    """All counts for one problem: shipped plus your own. Scripted practice games are kept apart and never mixed in."""
    mine = games(problem, kind)
    with LOCK:
        known = CACHE.setdefault("books", {})
        if (problem, kind) not in known:
            out = _count(mine)
            for pos, pieces in (shipped(problem).get("book", {}) if kind == "live" else {}).items():
                for piece, x in pieces.items():
                    out.setdefault(pos, {})[piece] = [a + b for a, b in zip(x, out[pos].get(piece, [0, 0, 0, 0]))]
            known[problem, kind] = out
        return known[problem, kind]


def best(problem, pos, legal, kind="live"):
    """The legal pieces that did best from this position, best first."""
    out = [{"piece": p, "games": n, "won": round(100 * w / n) if n else None, "value": round(v / k, 2)}
           for p, (n, w, v, k) in book(problem, kind).get(pos, {}).items() if k >= ENOUGH and p in legal]
    return sorted(out, key=lambda x: -x["value"])


def chance(problem, pos, kind="live"):
    """How often games from this position found the king, from 0 to 1, pulled towards one half while there are few. None without enough games."""
    x = book(problem, kind).get(pos, {}).values()
    n, w = sum(i[0] for i in x), sum(i[1] for i in x)
    return round((w + 2) / (n + 4), 3) if n >= 2 * ENOUGH else None


def explore(problem, pos, legal, kind="live"):
    """The piece to try next in training: usually what works, sometimes what was tried too little (the UCB1 rule)."""
    x = book(problem, kind).get(pos, {})
    total = sum(i[3] for i in x.values()) + 1

    def worth(p):
        _, _, v, k = x.get(p, (0, 0, 0, 0))
        return (v + .5) / (k + 1) + .4 * math.sqrt(math.log(total + 1) / (k + 1))
    return max(legal, key=worth)


def sure(wins, n):
    """The range that holds the true share of wins with 95% certainty (Wilson)."""
    if not n:
        return [0, 100]
    z, p = 1.96, wins / n
    mid, half = (p + z * z / 2 / n) / (1 + z * z / n), z * math.sqrt(p * (1 - p) / n + z * z / 4 / n / n) / (1 + z * z / n)
    return [round(100 * max(0, mid - half)), round(100 * min(1, mid + half))]


def _sum(gs):
    done = [g for g in gs if g["won"] is not None]
    won = [g for g in done if g["won"]]
    mean = lambda x, n=0: round(sum(x) / len(x), n) if x else 0
    return {"games": len(gs), "won": round(100 * len(won) / len(done)) if done else 0, "range": sure(len(won), len(done)), "steps": mean([g["steps"] for g in won], 1),
            "clear": mean([100 * g["clarity"] for g in done]), "back": sum(g["back"] for g in gs), "cost": mean([g["cost"] for g in gs], 3), "tokens": mean([g["tokens"] for g in gs])}


def report(problem, kind="live", run=None):
    """The numbers people look at: is it getting better, does the book help, which model does well in which part, and what to play where."""
    gs = [g for g in games(problem, kind) if not run or g["run"] == run]
    people, trained, half = [g for g in gs if g["person"]], [g for g in gs if g["run"]], lambda x: len(x) // 2
    groups = lambda key: {k: [g for g in trained if key(g) == k] for k in {key(g) for g in trained}}
    lines = [{"position": pos, "best": best(problem, pos, PIECES, kind)[:3]} for pos, x in sorted(book(problem, kind).items(), key=lambda i: -sum(x[3] for x in i[1].values()))]
    return dict(_sum(gs), cost=round(sum(g["cost"] for g in gs), 2), people=len(people), shipped=shipped(problem).get("games", 0),
                before=_sum(people[:half(people)]) if len(people) >= 6 else None, now=_sum(people[half(people):]) if len(people) >= 6 else None,
                book={k: _sum(x) for k, x in groups(lambda g: g["arm"]).items()},
                models={r: sorted((dict(_sum(x), model=k) for k, x in groups(lambda g: g["models"].get(r)).items()), key=lambda x: (-x["won"], x["cost"])) for r in ("player", "pawn", "piece", "judge")},
                positions=[x for x in lines if x["best"]][:12])


def publish(problems):
    """Write the training games of the example problems to problems/*/engine.json: counts only, nothing a person did. Also measures how hard
    each problem is compared with the others; the average level stays the same, so earlier Elo numbers keep their meaning."""
    levels, odds, out = {}, {}, {}
    mean = lambda x: sum(x) / len(x)
    trained = {p: [g for g in games(p) if g["run"]] for p in problems}
    for p, gs in trained.items():
        with open(os.path.join(ROOT, "problems", p, "problem.json"), encoding="utf-8") as f:
            levels[p] = json.load(f)["elo"]
        perf = [g["performance"] for g in gs if g["performance"] is not None]
        if len(perf) >= 30:
            x = min(.95, max(.05, mean(perf)))
            odds[p] = 400 * math.log10((1 - x) / x) * len(perf) / (len(perf) + 30)  # careful while there are few games
    for p, gs in trained.items():
        if gs:
            level = round(mean(list(levels.values())) + odds[p] - mean(list(odds.values()))) if len(odds) == len(problems) else levels[p]
            out[p] = {"games": len(gs), "won": sum(g["won"] for g in gs), "elo": level, "made": time.strftime("%Y-%m-%d"), "book": _count(gs)}
            with open(os.path.join(ROOT, "problems", p, "engine.json"), "w", encoding="utf-8") as f:
                json.dump(out[p], f, indent=1, sort_keys=True)
                f.write("\n")
    with LOCK:
        CACHE.clear()
    return {p: {k: v for k, v in x.items() if k != "book"} for p, x in out.items()}
