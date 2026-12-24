"""Where the pieces' thinking comes from: real Claude models, or a scripted mock for testing rules."""
import json
import os
import random
import subprocess
import tempfile

from .config import MODELS


class BackendError(Exception):
    pass


class Live:
    """Calls the Claude Code CLI with all tools off: models propose, our code executes."""
    name = "live"

    def __init__(self, **models):
        """Swap any model, e.g. Live(player="claude-opus-4-6")."""
        self.models = dict(MODELS, **{k: v for k, v in models.items() if v})

    def ask(self, role, system, prompt, schema, game=None):
        if role == "judge" and self.models["judge"] == "button-masher":
            return masher(schema), 0
        cmd = ["claude", "-p", "--model", self.models[role], "--safe-mode", "--tools", "",
               "--json-schema", json.dumps(schema), "--output-format", "json",
               "--no-session-persistence", "--max-budget-usd", "0.6", "--system-prompt", system]
        with tempfile.TemporaryDirectory() as t:
            try:
                p = subprocess.run(cmd, input=prompt, capture_output=True, text=True, cwd=t, timeout=180)
            except FileNotFoundError:
                raise BackendError("The `claude` command was not found.")
            except subprocess.TimeoutExpired:
                raise BackendError("%s took longer than 3 minutes." % role)
        try:
            r = json.loads(p.stdout)
        except ValueError:
            raise BackendError("%s gave no usable reply: %s" % (role, (p.stderr or p.stdout)[-400:]))
        if r.get("is_error") or not isinstance(r.get("structured_output"), dict):
            raise BackendError("%s failed: %s" % (role, str(r.get("result") or r.get("subtype"))[:400]))
        return r["structured_output"], float(r.get("total_cost_usd") or 0)


def masher(schema):
    """A player who clicks through without thinking. It is the floor the Elo must be able to see."""
    canned = {"action": "answer", "text": "ok", "approve": True, "note": "", "rating": "clear", "comment": "",
              "next_piece": "", "want_hint": False, "recap": "It works and gives the answer."}
    return {k: canned[k] for k in schema["properties"]}


GOOD = '''"""Predict Titanic survival with one simple rule."""
import csv


def main():
    """Read the test passengers and predict that women survive."""
    rows = list(csv.DictReader(open("test.csv", newline="")))
    with open("predictions.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["PassengerId", "Survived"])
        for r in rows:
            w.writerow([r["PassengerId"], 1 if r["Sex"] == "female" else 0])


main()
'''
WEAK = GOOD.replace('1 if r["Sex"] == "female" else 0', "0")
CRASH = GOOD.replace("main()\n'''", "") + "\nraise SystemExit(5)\n"


class Mock:
    """Scripted replies with random mistakes. Tests the rules; it learns nothing."""
    name = "mock"

    def __init__(self, seed=0, skill=0.7):
        self.r = random.Random(seed)
        self.skill = skill

    def ask(self, role, system, prompt, schema, game=None):
        r, s = self.r, game.s
        if role == "player":
            legal, ms = game.legal(), game.milestones()
            want = ("pawn" if not ms["goal"] else "bishop" if not ms["data"] else
                    "rook" if not ms["code"] else "queen" if not ms["tested"] else "king")
            if r.random() > self.skill:
                want = r.choice(legal)
            return {"piece": want if want in legal else legal[0], "instruction": "do it", "why": "mock"}, 0
        if role == "advisor":
            if "lessons" in schema["properties"]:
                return {"lessons": ["mock lesson"], "understanding": 5, "decisions": 5, "feedback": "mock"}, 0
            return {"quality": r.choice(["best", "good", "inaccuracy"]), "comment": "mock",
                    "best_moves": [{"piece": "rook", "idea": "write solution.py", "why": "mock"}]}, 0
        if role == "judge":
            o = masher(schema)
            if "rating" in o:
                o["rating"] = r.choice(["clear"] * 5 + ["unclear", "not_wanted"])
                o["next_piece"] = r.choice([""] * 4 + ["rook", "king"])
            if "approve" in o:
                o["approve"] = r.random() < .8
            if "action" in o:
                o["action"] = r.choice(["answer", "answer", "confused"])
            return o, 0
        out = {"plain_explanation": "mock move", "expected_result": "mock"}
        piece = s["moves"][-1]["piece"] if "again" in system else s["pending_piece"]
        out.update({
            "pawn": {"question": "How simple?", "why_it_matters": "mock", "options": ["simple", "best"]},
            "knight": {"pattern": "female", "file": "train.csv"},
            "bishop": {"file": "train.csv", "start": 1, "count": 5},
            "rook": {"file": "solution.py", "old": "", "text": GOOD if r.random() < self.skill else r.choice([WEAK, CRASH])},
            "queen": {"command": "python3 solution.py"}}[piece])
        return out, 0
