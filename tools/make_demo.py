"""Record the three demo games that the page can play back: python3 tools/make_demo.py

The rules, the checks and all program output are real. White's words are written by hand, so no AI is needed."""
import json
import os
import sys
import tempfile

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
TMP = tempfile.TemporaryDirectory()
os.environ["AICHESS_DATA"], os.environ["AICHESS_CONFIG"] = TMP.name, os.path.join(TMP.name, "s.json")
sys.path.insert(0, ROOT)
from aichess.backend import Mock, practice  # noqa: E402
from aichess.game import Game  # noqa: E402

GOOD = practice("titanic")[1]
CLASS = GOOD.replace("one simple rule", "the ticket class").replace("that women survive", "that first class survives").replace('r["Sex"] == "female"', 'r["Pclass"] == "1"')
YOUNG = CLASS.replace("the ticket class", "class and age").replace('r["Pclass"] == "1"', 'r["Pclass"] == "1" or float(r["Age"] or 99) < 10')
SURVIVED = ("""python3 -c "import csv; d=[r for r in csv.DictReader(open('train.csv'))]; """
            """print({s: round(sum(r['Survived']=='1' for r in d if r['Sex']==s)/sum(r['Sex']==s for r in d),2) for s in ('female','male')})" """).strip()
ASK = ("pawn", dict(question="Do you want simple rules you can read, or a smarter program that is harder to follow?", why_it_matters="It decides how the program will look.",
                    options=["Simple rules I can read", "A smarter program"]), "I want to know what matters to you before I write anything.", "best", "Asking first avoids building the wrong thing.")
READ = ("bishop", dict(file="train.csv", start=1, count=6), "This reads the first passengers, to see what we know about each person.", "best", "Look at the data before writing code.")
WRITE = ("rook", dict(file="solution.py", old="", text=GOOD), "This writes a program with one rule: women survived, because lifeboats took women and children first.", "best", "One clear rule, and it is easy to check.")
BAD = ("rook", dict(file="solution.py", old="", text=CLASS), "This writes a program with one rule: people in first class survived.", "mistake", "Nobody tested this rule on the known passengers.")
BAD2 = ("rook", dict(file="solution.py", old="", text=YOUNG), "This also lets young children survive.", "inaccuracy", "A small improvement, but the strongest clue is still missing.")
TEST = ("queen", dict(command="python3 solution.py"), "This runs the program once, to see that it works.", "good", "A cheap test before the final run.")
COUNT = ("queen", dict(command=SURVIVED), "This counts how often women and men survived, to find a better clue.", "best", "Now the data chooses the rule.")
SEARCH = ("knight", dict(pattern="Master", file="train.csv"), "This searches for young boys, who are called Master.", "inaccuracy", "Interesting, but it does not explain the failure.")
KING = ("king", {}, "Everything is ready for the final run.", "good", "The right moment to try.")
EARLY = ("king", {}, "The program is written, so let us try the final run.", "inaccuracy", "Risky: the rule was never tested.")
GAMES = {
    "win": ("A win", [ASK, READ, WRITE, TEST, KING]),
    "comeback": ("Repair, then win", [ASK, READ, BAD, EARLY, COUNT, WRITE, KING]),
    "stalemate": ("A stalemate", [ASK, READ, BAD, EARLY, SEARCH, BAD2, TEST, EARLY]),
}
KEEP = ("id", "goal", "title", "status", "captures", "clock", "result", "legal", "mate_in", "elo", "player", "judge", "own", "recap", "eval")
MOVE = ("n", "piece", "args", "explanation", "why", "expected", "exit", "output", "rating", "answer", "comment", "progress", "eval", "advice", "captured", "reexplained")


class White(Mock):
    def __init__(self, plan):
        super().__init__(0, 1)
        self.plan, self.now = list(plan), None

    def ask(self, role, system, prompt, schema, game=None):
        if role == "player":
            self.now = self.plan.pop(0)
            return {"piece": self.now[0], "instruction": "", "why": self.now[2]}, 0
        if role == "advisor" and "quality" in schema["properties"]:
            m = game.s["moves"][-1]
            x = EARLY if m["piece"] == "king" and m["exit"] else self.now
            return {"quality": x[3], "comment": x[4], "best_moves": []}, 0
        if role == "advisor":
            return {"lessons": [], "understanding": 9, "decisions": 8, "feedback": "You chose readable rules and explained the program well. Next time, ask for a test before the final run."}, 0
        return dict(self.now[1], plain_explanation=self.now[2], expected_result="It works without an error."), 0


def record(name, title, plan):
    g, frames = Game.new(White(plan), player="You", judge="human", sync=True), []
    g._bg = lambda fn, wait=False: fn()

    def shot(say, press="", ms=2600, **change):
        v = g.view()
        s = {k: v.get(k) for k in KEEP}
        s["id"], s["moves"] = "demo-" + name, [{k: m[k] for k in MOVE if k in m} for m in v["moves"]]
        s.update(change)
        files = [dict(f, text="\n".join(f["text"].splitlines()[:40]), changed=[n for n in f["changed"] if n <= 40]) for f in g.files()["files"]]
        frames.append({"say": say, "press": press, "ms": ms, "state": s, "files": files})
    # the final run is recorded in two steps, so that the search for the king can be seen
    real = g._final_run

    def final_run():
        shot("The king's final run: is he there?", ms=2400, status="thinking")
        return real()
    g._final_run = final_run
    start = g.view()
    frames.append({"say": "The white king is missing. White opens the search.", "press": "", "ms": 2200, "files": [], "state": dict(
        {k: start.get(k) for k in KEEP}, id="demo-" + name, moves=[], status="thinking")})
    g.go()
    while g.s["status"].startswith("awaiting"):
        st, m = g.s["status"], g.s["moves"][-1]
        failed = any(x["piece"] == "king" and x["exit"] for x in g.s["moves"])
        if st == "awaiting_answer":
            shot("A pawn asks what you want. You answer.", "[data-opt]", 3400)
            g.answer("Simple rules I can read")
        elif st == "awaiting_approval":
            say = "The queen wants to run a command. You allow it." if m["piece"] == "queen" else "Last chance: only the king is left." if g.legal() == ["king"] else "You call for the final run."
            shot(("No king! Repairs left: %d. " % g.s["clock"] if failed and g.s["clock"] and m["piece"] == "queen" else "") + say, '[data-ok="1"]', 3000)
            g.approve(True)
        else:
            say = {"bishop": "The bishop read a file.", "rook": "The rook wrote the program.", "queen": "The command has run.", "knight": "The knight searched a file."}[m["piece"]]
            shot(say + (" It is clear, so the game goes on." if not failed else " Repairs left: %d." % g.s["clock"]), "[data-r=clear]", 3000)
            g.rate("clear")
    assert g.s["status"] == ("stalemate" if name == "stalemate" else "checkmate"), (name, g.s["status"], g.s["error"])
    if g.s["status"] == "checkmate":
        shot("The king is found!", ms=4500)
    else:
        shot("No repairs left: stalemate. Nobody loses.", ms=4500)
    return {"title": title, "frames": frames}


if __name__ == "__main__":
    out = {k: record(k, *v) for k, v in GAMES.items()}
    with open(os.path.join(ROOT, "web", "demo.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    for k, v in out.items():
        print(k, len(v["frames"]), "frames;", " ".join(m["piece"] for m in v["frames"][-1]["state"]["moves"]), "; %.0f s" % (sum(f["ms"] for f in v["frames"]) / 1000))
