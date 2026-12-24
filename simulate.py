"""Play many games without you.  python3 simulate.py --games 200            (scripted: tests rules, learns nothing)
                               python3 simulate.py --live --games 1 --elo 600  (real models; uses your Claude plan)
Older or smaller players:  python3 simulate.py --live --white claude-opus-4-6 --judge claude-haiku-4-5 --repair"""
import argparse
from collections import Counter

from aichess.backend import Live, Mock
from aichess.game import Game, level

JUDGE = {"type": "object", "properties": {"answer": {"type": "string"}, "comment": {"type": "string"},
         "rating": {"type": "string", "enum": ["clear", "unclear", "not_wanted"]}}, "required": ["answer", "rating", "comment"]}

OWN = {"type": "object", "properties": {"own_words": {"type": "string"}}, "required": ["own_words"]}


def play(backend, elo=600, verbose=False, rules=None, repair=False):
    g = Game.new(backend, player="simulated", judge="simulated", elo=elo, rules=rules, sync=True)
    g.go()
    finish(g, elo, verbose)
    if repair and g.s["status"] == "stalemate":
        n = g.s["result"]["rewind_to"]
        print("Stalemate. Trying again from move %d." % n)
        g = g.rewind(n)
        g.go()
        finish(g, elo, verbose)
    return g


def finish(g, elo, verbose):
    """Let the simulated user answer and judge until the game ends."""
    while g.s["status"] not in ("checkmate", "stalemate", "error"):
        m = g.s["moves"][-1]
        if g.s["status"] == "awaiting_approval":
            g.approve(True)
            continue
        r = g.ask("judge", "Play the human in AI-chess. You are %s. You want a simple, understandable solution. If the last move is "
                  "a question, answer it briefly. Rate honestly whether you understood the explanation at your level; "
                  "not_wanted only if it goes against what you asked." % level(elo),
                  g.brief() + "\nLAST MOVE: " + str({k: m[k] for k in ("piece", "args", "explanation", "output")}), JUDGE)
        if g.backend.name == "live":  # what survives if you see ONLY the explanation?
            m["own_words"] = g.ask("judge", "You are %s. In one or two sentences, say in your own words what this step does." % level(elo),
                                   m["explanation"], OWN)["own_words"]
        if verbose:
            print("%d. %-6s %s | %s %s" % (m["n"], m["piece"], m["explanation"][:140], r["rating"], r["comment"][:80]), flush=True)
        if g.s["status"] == "awaiting_answer":
            g.answer(r["answer"] or "Keep it simple", r["rating"], r["comment"])
        else:
            g.rate(r["rating"], r["comment"])
    g.join()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--games", type=int, default=1)
    p.add_argument("--elo", type=int, default=600)
    p.add_argument("--live", action="store_true")
    p.add_argument("--white", help="model that plays White")
    p.add_argument("--judge", help="model that plays you")
    p.add_argument("--repair", action="store_true", help="after a stalemate, retry from the healthiest move")
    a = p.parse_args()
    seen = Counter()
    for i in range(a.games):
        g = play(Live(player=a.white, judge=a.judge) if a.live else Mock(i), a.elo, a.live, repair=a.repair)
        seen[g.s["status"]] += 1
        if a.live or g.s["error"]:
            print(g.s["id"], g.s["status"], g.s["result"], g.s["error"] or "", "list-price cost $%.2f" % g.s["cost"])
    print(dict(seen))
