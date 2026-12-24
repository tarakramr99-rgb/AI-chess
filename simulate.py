"""Let computers play.
  python3 simulate.py --games 200                              scripted pieces: tests the rules, learns nothing
  python3 simulate.py --live --player claude-haiku-4-5         one real game (uses your Claude plan)
  python3 simulate.py --live --player A,B,C --games 3          a league under equal conditions, 3 games at a time
Add --problem houses or --problem digits for another problem, --white MODEL to change White (then unrated), --repair to retry a stalemate from its healthiest move,
and --player button-masher for a player who never thinks (the floor of the scale)."""
import argparse
import os
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from aichess import seat, store
from aichess.config import ROOT
from aichess.backend import Live, Mock
from aichess.game import Game


def play(backend, player="mock", rules=None, repair=False, lessons=None, problem="titanic"):
    g = Game.new(backend, problem=problem, player="model:" + player, judge="computer", rules=rules, sync=True, lessons=lessons)
    seat.run(g)
    if repair and g.s["status"] == "stalemate":
        g = g.rewind(g.s["result"]["rewind_to"])
        seat.run(g)
    return g


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--games", type=int, default=1, help="per player")
    p.add_argument("--live", action="store_true")
    p.add_argument("--player", default="claude-haiku-5-5")
    p.add_argument("--white")
    p.add_argument("--problem", default="titanic", choices=sorted(os.listdir(os.path.join(ROOT, "problems"))))
    p.add_argument("--repair", action="store_true")
    a = p.parse_args()
    if not a.live:
        print(dict(Counter(play(Mock(i), repair=a.repair, problem=a.problem).s["status"] for i in range(a.games))))
    else:
        frozen = store.lessons(a.problem)  # every player meets the same White
        jobs = [m for _ in range(a.games) for m in a.player.split(",")]

        def one(m):
            g = play(Live(player=a.white, judge=m), m, repair=a.repair, lessons=frozen, problem=a.problem)
            r = g.s["result"] or {}
            print("%-18s %s %s performance %s %s Elo %s  $%.2f %s" % (
                m, g.s["id"], g.s["status"], r.get("performance"), r.get("parts"), r.get("elo_after", "unrated"), g.s["cost"],
                g.s["error"] or r.get("review_error") or ""), flush=True)
        with ThreadPoolExecutor(3) as ex:
            list(ex.map(one, jobs))
        for r in store.leaderboard():
            print("%5d  %s (%d rated games)" % (r["elo"], r["player"], r["games"]))
