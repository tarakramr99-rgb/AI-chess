"""Where the pieces' thinking comes from: real Claude models, or a scripted mock for testing rules."""
import random

from . import providers, settings


class BackendError(Exception):
    pass


class Live:
    """Real models. Any model can play any part; they only propose, and our code executes."""
    name = "live"

    def __init__(self, setup=None, **models):
        """Uses your settings. Swap a Claude model with e.g. Live(player="claude-opus-4-6")."""
        self.setup = setup or settings.roles()
        for r, m in models.items():
            if m:
                c = self.setup[r]["connection"]
                self.setup[r] = {"connection": c if settings.CONNECTIONS[c]["kind"] != "openai" else "claude-code", "model": m}
        self.models = {r: settings.label(v) for r, v in self.setup.items()}

    def ask(self, role, system, prompt, schema, game=None):
        r = self.setup[role]
        if role == "judge" and r["model"] == "button-masher":
            return masher(schema), 0
        try:
            return providers.ask(settings.connection(r["connection"]), r["model"], system, prompt, schema)
        except (providers.ProviderError, ValueError) as e:
            raise BackendError(str(e))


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
            return {"piece": want if want in legal else legal[0], "instruction": "practice",
                    "why": "It is the next step on the shortest way to a tested program."}, 0
        if role == "advisor":
            if "lessons" in schema["properties"]:
                return {"lessons": ["mock lesson"], "understanding": 5, "decisions": 5, "feedback": "This is a practice game, so nobody really read your answer. In a real game you get feedback here."}, 0
            return {"quality": r.choice(["best", "good", "inaccuracy"]), "comment": "A practice grade, chosen at random.",
                    "best_moves": [{"piece": "rook", "idea": "write solution.py", "why": "Then there is something to test."}]}, 0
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
        piece = s["moves"][-1]["piece"] if "again" in system else s["pending_piece"]
        say = {"pawn": "I want to know what matters most to you before any code is written.",
               "knight": "This searches the passenger list for women, to see how many there are.",
               "bishop": "This reads the first passengers in train.csv, to see what we know about each person.",
               "rook": "This writes a short program. It guesses that women survived and men did not, because lifeboats took women first.",
               "queen": "This runs the program once, to see that it works before the final checks."}[piece]
        out = {"plain_explanation": ("Put more simply: " if "again" in system else "") + say,
               "expected_result": "It finishes without an error."}
        out.update({
            "pawn": {"question": "Would you like simple rules you can read, or a smarter program that is harder to follow?",
                     "why_it_matters": "It decides how long and how clear the code will be.",
                     "options": ["Simple rules I can read", "A smarter program"]},
            "knight": {"pattern": "female", "file": "train.csv"},
            "bishop": {"file": "train.csv", "start": 1, "count": 5},
            "rook": {"file": "solution.py", "old": "", "text": GOOD if r.random() < self.skill else r.choice([WEAK, CRASH])},
            "queen": {"command": "python3 solution.py"}}[piece])
        return out, 0
