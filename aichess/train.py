"""Train the engine: computers play many games on one problem or on your own project, each with a random line-up of models (a single game uses your own line-up).

  python3 -m aichess.train --problem titanic --games 1000 --minutes 60 --parallel 30 --cost 50     real games, stops at the first limit
  python3 -m aichess.train --problem titanic --games 200 --mock                                     scripted pieces: tests the trainer only
  python3 -m aichess.train --publish                                                                writes problems/*/engine.json

Of every three games, one tries moves that were tested too little, one gets the advice of the engine (aichess/book.py) as in a normal
game, and one plays without advice. Comparing the last two shows whether the engine helps. Only numbers are kept. The played games themselves are deleted, because a thousand of them would fill the disk."""
import argparse
import os
import random
import re
import shutil
import threading
import time
import uuid

from . import book, project, providers, rules, seat, settings, store
from .backend import Live, Mock
from .config import ROOT, SEATS
from .game import Game

RUN = None  # the one training run of this program


def pool(names=()):
    """Models that may be drawn, as (connection, model). By default: Claude models if a Claude connection is ready, and every model chosen in Setup."""
    ready = [r["connection"] for r in settings.roles().values()]
    claude = next((c for c in ready if settings.CONNECTIONS[c]["kind"] in ("claude-code", "anthropic")), None)
    mine = {(r["connection"], r["model"]) for r in settings.roles().values()}
    if names:
        out = set()
        for n in names:
            conn, _, model = n.partition(":")
            if conn in settings.CONNECTIONS and model:
                out.add((conn, model))
            elif claude:
                out.add((claude, n))
            else:
                raise ValueError("Write %s as connection:model, for example openai:MODEL." % n)
        return sorted(out)
    return sorted(mine | ({(claude, m) for m in SEATS} if claude else set()))


def most_parallel(models):
    """Signing in with Claude Code or Codex starts a whole program for every question, so the memory of this computer is the limit."""
    if any(settings.CONNECTIONS[c]["kind"] in ("claude-code", "codex") for c, _ in models):
        try:
            memory = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 1e9
        except (ValueError, OSError):
            memory = 8
        return max(2, min(12, int(memory // 2)))
    return 50


def paid(c):
    """Does this connection cost money for each call?"""
    x = settings.CONNECTIONS[c]
    return not x.get("nokey") and not re.match(r"http://(localhost|127\.0\.0\.1|\[::1\])[:/]", settings.connection(c)["url"])


def price(s):
    """What a game cost. Only Claude Code tells the price. For the others this is a guess that is meant to be too high:
    10 dollars for a million tokens read and 50 for a million written, and at least half a dollar if no tokens are reported."""
    usd, unknown = s["cost"], 0
    for role, u in ((s.get("use") or {}).get("roles") or {}).items():
        if not u["usd"] and paid(((s.get("setup") or {}).get(role) or {}).get("connection", "anthropic")):
            guess = u["read"] * 10e-6 + u["wrote"] * 50e-6
            usd, unknown = usd + guess, unknown or not guess
    return max(usd, .5) if unknown else usd


class Run:
    def __init__(self, problem, games=20, minutes=60, cost=5.0, parallel=4, models=(), mock=False, seed=None):
        self.problem, self.mock, self.id = problem, mock, uuid.uuid4().hex[:8]
        own = next((p for p in project.listed() if p["id"] == problem), None)
        if not own and problem not in os.listdir(os.path.join(ROOT, "problems")):
            raise ValueError("Choose a problem.")
        for v, low, high, what in ((games, 1, 100_000, "games"), (minutes, 1, 1440, "minutes"), (cost, 0, 10_000, "cost"), (parallel, 1, 1000, "games at the same time")):
            if not isinstance(v, (int, float)) or isinstance(v, bool) or not low <= v <= high:
                raise ValueError("The number for %s must be from %d to %d." % (what, low, high))
        self.custom = (own.get("rules") or None) if own else None
        self.custom = None if self.custom == rules.DEFAULT else self.custom
        self.models = [] if mock else pool(models)
        self.games, self.end, self.cost = int(games), time.time() + minutes * 60, float(cost)
        self.parallel = min(int(parallel), self.games, 200 if mock else most_parallel(self.models))
        self.r, self.lock = random.Random(seed), threading.Lock()
        self.started = self.done = self.won = self.failed = self.in_a_row = 0
        self.spent, self.why, self.error, self.live = 0.0, "", "", {}
        self.threads = [threading.Thread(target=self._work, daemon=True) for _ in range(self.parallel)]

    def start(self):
        for t in self.threads:
            t.start()
        return self

    def stop(self, why="stopped by you"):
        with self.lock:
            self.why = self.why or why
            for g in self.live.values():
                g.s["stopped"] = True

    def _next(self):
        """The number of the next game, or None when a limit is reached."""
        with self.lock:
            ended = self.done + self.failed
            each = max(.05, self.spent / ended) if ended else .5
            if self.models and all(not paid(c) for c, _ in self.models):
                each = 0  # models on this computer cost nothing
            if not self.why:
                if self.started >= self.games:
                    return None
                if time.time() > self.end:
                    self.why = "the time is over"
                elif not self.mock and self.spent + each * (len(self.live) + 1) > self.cost:  # also counts games that are still running
                    self.why = "the cost limit is reached"
            if self.why:
                return None
            self.started += 1
            return self.started

    def _work(self):
        while True:
            n = self._next()
            if n is None:
                return
            try:
                self._one(n)
            except Exception as e:
                self._bad(str(e) or repr(e))

    def _bad(self, error):
        with self.lock:
            self.failed, self.in_a_row, self.error = self.failed + 1, self.in_a_row + 1, error[:300]
            wait = min(60, 2 ** self.in_a_row)
        if self.in_a_row >= 8:
            self.stop("too many games failed one after another")
        elif not self.mock:
            time.sleep(wait)  # too many requests at once: slow down

    def _one(self, n):
        arm = ("without", "with", "explore")[n % 3]  # a single game, the benchmark, is one with advice
        if self.mock:
            b = Mock(self.r.random())
        else:
            with self.lock:
                setup = settings.roles() if self.games == 1 else dict(settings.roles(), **{role: dict(zip(("connection", "model"), self.r.choice(self.models))) for role in ("player", "pawn", "piece", "judge")})
            b = Live(setup=setup)
        g = Game.new(b, problem=self.problem, player="model:training", judge="computer", custom=self.custom, sync=True, training=True)
        if arm == "explore":
            g.coach = lambda pos, legal: book.explore(self.problem, pos, legal, b.name)
        elif arm == "without":
            g.s["frozen"] = True
        elif self.mock:  # scripted pieces can't read advice, so they follow it
            g.coach = lambda pos, legal: next((x["piece"] for x in book.best(self.problem, pos, legal, "mock")), None)
        with self.lock:
            self.live[g.s["id"]] = g
        try:
            seat.run(g)
            g.join()
            with self.lock:
                self.spent += price(g.s)
            if g.s["result"]:
                book.record(dict(g.s, frozen=False), run=self.id, arm=arm)
                with self.lock:
                    self.done, self.in_a_row, self.won = self.done + 1, 0, self.won + (g.s["status"] == "checkmate")
            elif not g.s["stopped"]:
                self._bad(g.s["error"] or "the game did not end")
        finally:
            with self.lock:
                self.live.pop(g.s["id"], None)
            shutil.rmtree(g.dir, ignore_errors=True)

    def running(self):
        return any(t.is_alive() for t in self.threads)

    def view(self):
        if time.time() > self.end + 300 and not self.why:
            self.stop("the time is over")
        return {"id": self.id, "problem": self.problem, "running": self.running(), "games": self.games, "started": self.started, "done": self.done, "won": self.won, "failed": self.failed,
                "now": len(self.live), "parallel": self.parallel, "spent": round(self.spent, 2), "cost": self.cost, "left": max(0, round(self.end - time.time())), "why": self.why,
                "error": self.error, "mock": self.mock, "models": [m if settings.CONNECTIONS[c]["kind"] in ("claude-code", "anthropic") else c + ":" + m for c, m in self.models]}


def start(**k):
    global RUN
    if RUN and RUN.running():
        raise ValueError("A training run is already going. Stop it first.")
    RUN = Run(**k).start()
    return RUN


def main():
    names = [p for p in sorted(os.listdir(os.path.join(ROOT, "problems"))) if os.path.isdir(os.path.join(ROOT, "problems", p))]
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--problem", default="titanic", help="titanic, houses, digits, or the id of your own project (own-...)")
    p.add_argument("--games", type=int, default=20)
    p.add_argument("--minutes", type=float, default=60)
    p.add_argument("--parallel", type=int, default=4, help="games at the same time; limited by your memory when you play with a sign-in")
    p.add_argument("--cost", type=float, default=5, help="stop at about this many dollars. Services that don't tell their price are counted with a high guess")
    p.add_argument("--models", default="", help="draw only from these, separated by commas")
    p.add_argument("--mock", action="store_true")
    p.add_argument("--publish", action="store_true")
    a = p.parse_args()
    if a.publish:
        return print(book.publish(names) or "There are no real training games yet.")
    r = start(problem=a.problem, games=a.games, minutes=a.minutes, cost=a.cost, parallel=a.parallel, models=[m.strip() for m in a.models.split(",") if m.strip()], mock=a.mock)
    try:
        while r.running():
            v = r.view()
            print("%d of %d games, %d won, %d running, %d failed, $%.2f, %d min left %s" % (v["done"], v["games"], v["won"], v["now"], v["failed"], v["spent"], v["left"] // 60, v["error"]), flush=True)
            for _ in range(20):
                if r.running():
                    time.sleep(.5)
    except KeyboardInterrupt:
        r.stop()
        print("Stopping. The running games end after their current move.")
        for t in r.threads:
            t.join(180)
    x = book.report(a.problem, "mock" if a.mock else "live", r.id)
    print("\n%d games, %d%% won, $%.2f. %s" % (x["games"], x["won"], x["cost"], r.why))
    for k, v in x["book"].items():
        print("  %-8s advice: %3d games, %3d%% won (95%% range %d-%d%%), %s steps" % ((k, v["games"], v["won"]) + tuple(v["range"]) + (v["steps"],)))
    for role, ms in x["models"].items():
        for m in ms[:12]:
            print("  %-7s %-28s %3d games, %3d%% won (%d-%d%%), $%.2f a game" % ((role, m["model"], m["games"], m["won"]) + tuple(m["range"]) + (m["cost"],)))
    for q in x["positions"]:
        print("  %-14s %s" % (q["position"], ", ".join("%s %d%% of %d" % (y["piece"], y["won"], y["games"]) for y in q["best"])))


if __name__ == "__main__":
    # `python -m` loads this file under another name; use the one the rest of the program knows
    from aichess import train
    train.main()
