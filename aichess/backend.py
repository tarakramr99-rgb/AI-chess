"""Where the pieces' thinking comes from: real Claude models, or a scripted mock for testing rules."""
import json
import os
import random

from . import providers, safe, settings
from .config import ROOT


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
                self.setup[r] = {"connection": c if settings.CONNECTIONS[c]["kind"] in ("claude-code", "anthropic") else "claude-code", "model": m}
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


def practice(pid):
    """The scripted texts and program of one problem, and a weak and a broken version of the program."""
    d = os.path.join(ROOT, "problems", pid)
    with open(os.path.join(d, "problem.json"), encoding="utf-8") as f:
        p = json.load(f)["practice"]
    with open(os.path.join(d, "practice.py"), encoding="utf-8") as f:
        good = f.read()
    return p, good, good.replace(*p["weak"]), good + "\nraise SystemExit(5)\n"


class Mock:
    """Scripted replies with random mistakes. Tests the rules; it learns nothing."""
    name, scripted = "mock", True

    def __init__(self, seed=0, skill=0.7):
        self.r = random.Random(seed)
        self.skill = skill

    def ask(self, role, system, prompt, schema, game=None):
        if "checks" in schema["properties"]:  # preparing a game from your words
            return {"name": "My idea", "goal": "Make a first version.", "points": ["It works once", "I understand it"], "checks": [], "protected": [], "pawn_look": True,
                    "ask_first": [], "blocked": [], "repairs": 3, "notes": "", "why": "Practice mode: this is only an example. A real AI reads your words."}, 0
        r, s = self.r, game.s
        if role == "player":
            legal, ms = game.legal(), game.milestones()
            want = ("pawn" if not ms["goal"] else "bishop" if not ms["data"] else
                    "rook" if not ms["code"] else "queen" if not ms["tested"] else "king")
            if r.random() > self.skill:
                want = r.choice(legal)
            return {"piece": want if want in legal else legal[0], "instruction": "practice",
                    "why": "It is the next step on the shortest way to a tested program."}, 0
        if "best_line" in schema["properties"]:
            return {"summary": "Practice mode: a real teacher would explain your game here.", "moves": [{"n": 1, "verdict": "good", "why": "Asking first avoids building the wrong thing.", "instead": ""}],
                    "best_line": [{"piece": p, "what": "one step", "why": "the shortest way"} for p in ("pawn", "bishop", "rook", "queen", "king")],
                    "ideas": [{"name": "Test early", "simply": "Taste the soup before you serve it."}],
                    "quiz": {"question": "Which piece runs a command?", "options": ["Bishop", "Queen", "Pawn"], "right": 1, "because": "The queen runs commands, if you allow it."},
                    "next_time": "Ask for a test before the final run."}, 0
        if set(schema["properties"]) == {"answer"}:
            return {"answer": "Practice mode: a real teacher would answer this."}, 0
        if role == "advisor":
            if "points" in schema["properties"]:
                return {"points": [{"reached": True, "evidence": "Practice mode: nobody looked."} for _ in game.points]}, 0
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
        piece = s["moves"][-1]["piece"] if set(schema["properties"]) == {"plain_explanation"} else s["pending_piece"]
        if game.own:  # scripted pieces cannot really work on your project
            f = safe.names(game.ws)[0]
            p = {"question": "How careful should White be with your project?", "options": ["Change as little as possible", "Improve what you see"],
                 "knight": "This searches your files for a word.", "bishop": "This reads the first lines of one of your files.",
                 "rook": "This writes a practice note. Real pieces would change your code.", "pattern": "a"}
            good, weak, crash = ["Practice note %d\n" % len(s["moves"])] * 3
        else:
            p, good, weak, crash = practice(s["problem"])
            f = "train.csv"
        if "look" in schema["properties"]:
            return {"look": "list", "file": "", "pattern": ""}, 0
        say = {"pawn": "I want to know what matters most to you before any code is written.",
               "knight": p["knight"], "bishop": p["bishop"], "rook": p["rook"],
               "queen": "This runs the program once, to see that it works before the final checks."}[piece]
        out = {"plain_explanation": ("Put more simply: " if set(schema["properties"]) == {"plain_explanation"} else "") + say,
               "expected_result": "It finishes without an error."}
        out.update({
            "pawn": {"question": p["question"],
                     "why_it_matters": "It decides how long and how clear the code will be.",
                     "options": p["options"]},
            "knight": {"pattern": p["pattern"], "file": "*" if game.own else f},
            "bishop": {"file": f, "start": 1, "count": 5},
            "rook": {"file": "practice-note.txt" if game.own else "solution.py", "old": "", "text": good if r.random() < self.skill else r.choice([weak, crash])},
            "queen": {"command": (game.problem["checks"] or ["ls"])[0] if game.own else "python3 solution.py"}}[piece])
        return out, 0
