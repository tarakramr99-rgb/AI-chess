"""The game: rules, turns, scoring, snapshots. Models only propose; this file decides."""
import ast
import hashlib
import json
import os
import shutil
import subprocess
import sys
import threading
import uuid
from datetime import datetime

from . import pieces, store
from .backend import BackendError
from .config import ROOT, RULES

GRADES = {"best": .5, "good": .25, "inaccuracy": -.25, "mistake": -.75, "blunder": -1.5}
RATINGS = ("clear", "unclear", "not_wanted")
S = {"type": "string"}
PLAYER_SCHEMA = {"type": "object", "properties": {"piece": S, "instruction": S, "why": S},
                 "required": ["piece", "instruction", "why"]}
ADVICE_SCHEMA = {"type": "object", "properties": {
    "quality": {"type": "string", "enum": list(GRADES)}, "comment": S,
    "best_moves": {"type": "array", "maxItems": 3, "items": {"type": "object", "properties": {
        "piece": {"type": "string", "enum": ["pawn", "knight", "bishop", "rook", "queen", "king"]}, "idea": S, "why": S},
        "required": ["piece", "idea", "why"]}}}, "required": ["quality", "comment", "best_moves"]}
EXPLAIN_SCHEMA = {"type": "object", "properties": {"plain_explanation": S}, "required": ["plain_explanation"]}
LESSON_SCHEMA = {"type": "object", "properties": {"lessons": {"type": "array", "maxItems": 3, "items": S}},
                 "required": ["lessons"]}


def level(elo):
    if elo < 800:
        return "a beginner: at most 3 short sentences, everyday words, explain any technical word you cannot avoid"
    if elo < 1200:
        return "an intermediate coder: brief, normal technical words, say why this approach"
    return "an experienced coder: terse, precise, mention trade-offs"


def problem_dir(pid):
    return os.path.join(ROOT, "problems", pid)


class IllegalMove(Exception):
    pass


class Game:
    def __init__(self, state, backend, sync=False):
        self.s, self.backend, self.sync = state, backend, sync
        self.lock = threading.RLock()
        self.threads = []
        self.problem = json.load(open(os.path.join(problem_dir(state["problem"]), "problem.json")))

    # ---------- creating, saving, branching
    @classmethod
    def new(cls, backend, player="you", problem="titanic", judge="human", elo=None, rules=None, sync=False):
        gid = datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:4]
        s = {"id": gid, "problem": problem, "player": player, "judge": judge, "backend": backend.name,
             "elo": elo or store.elo(player), "rules": dict(RULES, **(rules or {})), "status": "thinking",
             "moves": [], "captures": [], "clock": None, "fail_hash": None, "tested_hash": None,
             "pending_piece": None, "cost": 0.0, "parent": None, "error": None, "models": getattr(backend, "models", None), "hints": 0, "result": None}
        g = cls(s, backend, sync)
        shutil.copytree(os.path.join(problem_dir(problem), "public"), g.ws)
        g.snapshot()
        return g

    @property
    def dir(self):
        return store.path("games", self.s["id"], "x")[:-2]

    @property
    def ws(self):
        return os.path.join(self.dir, "workspace")

    def save(self):
        store.write(os.path.join(self.dir, "state.json"), self.s)

    def snapshot(self):
        """Keep the files and state as they are after the latest finished move."""
        d = os.path.join(self.dir, "snapshots", str(len(self.s["moves"])))
        if not os.path.exists(d):
            shutil.copytree(self.ws, os.path.join(d, "workspace"), symlinks=True)
        store.write(os.path.join(d, "state.json"), self.s)
        self.save()

    def rewind(self, n):
        """Branch a new game from just after move n. The old game stays."""
        d = os.path.join(self.dir, "snapshots", str(int(n)))
        if not os.path.isdir(d):
            raise IllegalMove("There is no saved position after move %s." % n)
        s = json.load(open(os.path.join(d, "state.json")))
        s.update(parent={"game": self.s["id"], "move": int(n)}, status="thinking", error=None, result=None,
                 id=datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:4])
        g = Game(s, self.backend, self.sync)
        shutil.copytree(os.path.join(d, "workspace"), g.ws, symlinks=True)
        g.snapshot()
        return g

    # ---------- position
    def _hash(self):
        try:
            with open(os.path.join(self.ws, "solution.py"), "rb") as f:
                return hashlib.sha256(f.read()).hexdigest()
        except OSError:
            return None

    def milestones(self):
        s, h, ok = self.s, self._hash(), False
        if h and h != s["fail_hash"]:
            try:
                with open(os.path.join(self.ws, "solution.py"), encoding="utf-8") as f:
                    t = ast.parse(f.read())
                ok = bool(ast.get_docstring(t)) and all(
                    ast.get_docstring(n) for n in ast.walk(t) if isinstance(n, ast.FunctionDef))
            except (SyntaxError, ValueError):
                pass
        done = [m for m in s["moves"] if m.get("exit") == 0]
        return {"goal": any(m["piece"] == "pawn" and m.get("answer") for m in s["moves"]),
                "data": any("train.csv" in json.dumps(m["args"]) and m["piece"] in ("bishop", "knight", "queen") for m in done),
                "code": ok,
                "tested": ok and s["tested_hash"] == h and os.path.isfile(os.path.join(self.ws, "predictions.csv"))}

    def mate_in(self):
        return 1 + sum(not v for v in self.milestones().values())

    def legal(self):
        s, r = self.s, self.s["rules"]
        if s["clock"] <= 0 if s["clock"] is not None else len(s["moves"]) >= r["max_moves"]:
            return ["king"]
        if r.get("opening_pawn") and not any(m["piece"] == "pawn" for m in s["moves"]):
            return ["pawn"]
        out = []
        for p in ("pawn", "knight", "bishop", "rook", "queen"):
            lost = sum(c["piece"] == p for c in s["captures"])
            if r["supply"] is None or r["supply"].get(p, 0) > lost:
                out.append(p)
        if self._hash() and self._hash() != s["fail_hash"]:
            out.append("king")
        return out or ["king"]

    def score(self):
        """Shared evaluation after every move, from -10 to +10."""
        v = 0.0
        for m in self.s["moves"]:
            v += {"clear": .3, "unclear": -.5}.get(m.get("rating"), 0)
            v -= .5 * m.get("reexplained", 0) + (1 if m.get("captured") else 0) + (.7 if m.get("fix") else 0)
            v += GRADES.get((m.get("advice") or {}).get("quality"), 0)
            if m["piece"] == "king" and m.get("exit"):
                v -= 2
            m["eval"] = round(max(-9.9, min(9.9, v + m.get("progress", 0))), 1)
        if self.s["status"] in ("checkmate", "stalemate") and self.s["moves"]:
            self.s["moves"][-1]["eval"] = 10 if self.s["status"] == "checkmate" else -10

    # ---------- talking to models
    def brief(self):
        s, out = self.s, []
        for m in s["moves"]:
            t = "Move %d, %s: %s" % (m["n"], m["piece"], m["explanation"])
            t += "\n  did: " + json.dumps(m["args"])[:3000]
            for k in ("output", "answer", "rating", "comment", "captured"):
                if m.get(k):
                    t += "\n  %s: %s" % ("user " + k if k in ("answer", "rating", "comment") else k, str(m[k])[:3000])
            out.append(t)
        clock = "" if s["clock"] is None else "\nTROUBLESHOOTING: the final run failed; %d moves left before the last try." % s["clock"]
        return ("PROBLEM\n%s\n\nWORKSPACE FILES: %s\n\nMOVES SO FAR\n%s%s\n" % (
            self.problem["statement"], ", ".join(sorted(os.listdir(self.ws))), "\n".join(out) or "none", clock))

    def ask(self, role, system, prompt, schema):
        r, cost = self.backend.ask(role, system, prompt, schema, self)
        with self.lock:
            self.s["cost"] = round(self.s["cost"] + cost, 4)
        return r

    def _bg(self, fn, wait=False):
        if self.sync and (wait or self.backend.name == "mock"):
            return fn()
        t = threading.Thread(target=fn, daemon=True)
        self.threads.append(t)
        t.start()

    def join(self):
        for t in list(self.threads):
            t.join()

    # ---------- turns
    def go(self):
        """White thinks and proposes the next move."""
        with self.lock:
            self.s.update(status="thinking", error=None)
            self.save()
        self._bg(self._guard(self._step), wait=True)

    def _guard(self, fn):
        def run():
            try:
                fn()
            except Exception as e:  # show it and offer Retry instead of hanging
                with self.lock:
                    self.s.update(status="error", error=str(e) if isinstance(e, BackendError) else repr(e))
                    self.save()
        return run

    def _step(self):
        s, legal = self.s, self.legal()
        if legal == ["king"]:
            c = {"piece": "king", "instruction": "", "why": "The king is the only move left: run it and see."}
        else:
            system = ("You are White in AI-chess: you solve a coding problem by moving pieces, one at a time, with a human "
                      "who must understand every step. Pieces: pawn asks the user a question, knight searches files, bishop "
                      "reads a file, rook writes a file, queen runs bash (costly, use sparingly), king runs the final checks. "
                      "Aim for checkmate in few, clear moves; respect the user's comments and answers. Pick one legal piece, "
                      "give it a precise instruction, and say why in one sentence for %s." % level(s["elo"]))
            ls = store.lessons(s["problem"])
            prompt = self.brief() + ("\nLESSONS FROM EARLIER GAMES\n- " + "\n- ".join(ls) + "\n" if ls else "") + \
                "\nLEGAL PIECES: " + ", ".join(legal)
            for _ in range(2):
                c = self.ask("player", system, prompt, PLAYER_SCHEMA)
                c["piece"] = c["piece"].strip().lower()
                if c["piece"] in legal:
                    break
                prompt += "\n%s is not legal now. Choose a legal piece." % c["piece"]
            else:
                raise BackendError("White kept choosing an illegal piece.")
        m = {"n": len(s["moves"]) + 1, "piece": c["piece"], "why": c["why"], "instruction": c["instruction"],
             "args": {}, "explanation": c["why"], "expected": "", "exit": None, "output": "", "rating": None,
             "fix": s["clock"] is not None and c["piece"] != "king", "reexplained": 0, "time": datetime.now().isoformat("T", "seconds")}
        if c["piece"] == "king":
            m["expected"] = "Every check passes."
        else:
            s["pending_piece"] = c["piece"]
            a = self.ask("pawn" if c["piece"] == "pawn" else "piece",
                         "You are the %s in AI-chess. %s Also give plain_explanation (what this move does and why) and "
                         "expected_result, written for %s. Do only what the player instructs." % (
                             c["piece"], pieces.HOWTO[c["piece"]], level(s["elo"])),
                         self.brief() + "\nPLAYER'S INSTRUCTION TO YOU: " + c["instruction"], pieces.SCHEMAS[c["piece"]])
            m["explanation"], m["expected"] = a.pop("plain_explanation"), a.pop("expected_result")
            m["args"] = a
        with self.lock:
            s["moves"].append(m)
            if m["piece"] == "pawn":
                s["status"] = "awaiting_answer"
            elif m["piece"] in ("queen", "king"):
                s["status"] = "awaiting_approval"
            else:
                self._execute(m)
            self.save()

    def _execute(self, m):
        m["exit"], m["output"] = pieces.execute(m["piece"], m["args"], self.ws)
        if m["piece"] == "queen" and m["exit"] == 0 and "solution.py" in m["args"]["command"]:
            self.s["tested_hash"] = self._hash()
        # Python exits 1 on a crash too, so a traceback counts as broken. A plain exit 1 is a useful "no".
        if m["exit"] > 1 or m["exit"] == 1 and "Traceback" in m["output"]:
            self._capture(m, "the move broke (exit %d)" % m["exit"])
        self._done(m, "awaiting_rating")

    def _done(self, m, status):
        m["progress"] = sum(self.milestones().values())
        self.s["status"] = status
        if m["fix"]:
            self.s["clock"] -= 1
        self.score()
        self._bg(lambda: self._advise(m))

    def _capture(self, m, why):
        if not m.get("captured"):
            m["captured"] = why
            self.s["captures"].append({"piece": m["piece"], "move": m["n"], "why": why})

    def _expect(self, *statuses):
        if self.s["status"] not in statuses:
            raise IllegalMove("That is not possible now (the game is: %s)." % self.s["status"].replace("_", " "))

    def answer(self, text, rating="clear", comment=""):
        with self.lock:
            self._expect("awaiting_answer")
            if not text.strip():
                raise IllegalMove("Please type an answer.")
            m = self.s["moves"][-1]
            m["answer"], m["exit"] = text.strip(), 0
            self._done(m, "awaiting_rating")
        self.rate(rating, comment)

    def confused(self, comment=""):
        """The user does not understand the pawn's question: explain it, then let them answer."""
        with self.lock:
            self._expect("awaiting_answer")
            m = self.s["moves"][-1]
            m["reexplained"], self.s["status"] = m["reexplained"] + 1, "thinking"
            m["comment"] = comment.strip() or "I did not understand the question."
            self.save()
        self._bg(self._guard(lambda: self._explain(m, "awaiting_answer")), wait=True)

    def approve(self, ok, comment=""):
        with self.lock:
            self._expect("awaiting_approval")
            m = self.s["moves"][-1]
            if ok and m["piece"] == "queen":
                self._execute(m)
                self.save()
                return
            if not ok:
                if self.legal() == ["king"]:
                    raise IllegalMove("Only the king can move now. Run it, or rewind to an earlier move.")
                m["output"] = "The user said no; this was not run."
                self.s["status"] = "awaiting_rating"
                if m["piece"] == "queen":
                    self._done(m, "awaiting_rating")
                else:
                    self.s["moves"].pop()  # a declined king is not a move
                    if comment and self.s["moves"]:
                        p = self.s["moves"][-1]
                        p["comment"] = (p.get("comment", "") + " Not ready for the king: " + comment).strip()
            else:
                self.s["status"] = "thinking"
                self.save()
        if ok:
            self._bg(self._guard(lambda: self._king(m)), wait=True)
        elif m["piece"] == "queen":
            self.rate("not_wanted", comment)
        else:
            self.go()

    def rate(self, rating, comment="", king=False):
        with self.lock:
            self._expect("awaiting_rating")
            if rating not in RATINGS:
                raise IllegalMove("Unknown rating.")
            m = self.s["moves"][-1]
            if comment.strip():
                m["comment"] = comment.strip()
            again = rating == "unclear" and not m["reexplained"] and m["piece"] != "pawn"
            if again:
                m["reexplained"], self.s["status"] = 1, "thinking"
            else:
                m["rating"] = rating
                if rating == "not_wanted" or rating == "unclear" and m["reexplained"]:
                    self._capture(m, "you did not want it" if rating == "not_wanted" else "still unclear after a second explanation")
                self.score()
                self.snapshot()
            self.save()
        if again:
            return self._bg(self._guard(lambda: self._explain(m)), wait=True)
        if king and "king" in self.legal():
            with self.lock:
                m = {"n": len(self.s["moves"]) + 1, "piece": "king", "why": "You called it.", "instruction": "", "args": {},
                     "explanation": "You asked for the final run.", "expected": "Every check passes.", "exit": None,
                     "output": "", "rating": None, "fix": False, "reexplained": 0,
                     "time": datetime.now().isoformat("T", "seconds")}
                self.s["moves"].append(m)
                self.s["status"] = "thinking"
            return self._bg(self._guard(lambda: self._king(m)), wait=True)
        self.go()

    def _explain(self, m, back="awaiting_rating"):
        try:
            r = self.ask("piece", "The user did not understand this move. Explain it again, much more simply, with an "
                         "everyday comparison. At most 4 short sentences. If it is a question, say what each option would mean for them.",
                         self.brief() + "\nMOVE TO EXPLAIN: %d. User's comment: %s" % (m["n"], m.get("comment", "none")), EXPLAIN_SCHEMA)
            m["explanation"] = r["plain_explanation"]
        finally:
            with self.lock:
                self.s["status"] = back
                self.score()
                self.save()

    def _king(self, m):
        v = subprocess.run([sys.executable, os.path.join(problem_dir(self.s["problem"]), "validate.py"), self.ws],
                           capture_output=True, text=True, timeout=120)
        if v.returncode not in (0, 1, 2):
            with self.lock:
                self.s["moves"].pop()
            raise BackendError("The checker itself failed, so this does not count: " + (v.stdout + v.stderr)[-400:])
        with self.lock:
            s = self.s
            m["exit"], m["output"], m["rating"] = v.returncode, v.stdout, "clear"
            if v.returncode:
                m["rating"] = None
                s["fail_hash"] = self._hash()
                if v.returncode == 2:
                    rook = next((x for x in reversed(s["moves"]) if x["piece"] == "rook"), None)
                    if rook:
                        self._capture(rook, "its program crashed in the final run")
                if s["clock"] is None:
                    s["clock"] = s["rules"]["troubleshoot_moves"]
                if self.legal() == ["king"]:  # no moves left to repair it
                    return self._finish(m, "stalemate")
                self._done(m, "thinking")
                self.snapshot()
            else:
                return self._finish(m, "checkmate")
        self._step()

    def _finish(self, m, outcome):
        s = self.s
        self._done(m, outcome)
        judged = [x for x in s["moves"] if x["piece"] != "king"]
        clarity = sum((x["rating"] == "clear") * (.5 if x["reexplained"] else 1) for x in judged) / max(1, len(judged))
        steps = sum(s["rules"]["queen_cost"] if x["piece"] == "queen" else 1 for x in s["moves"])
        s["result"] = {"outcome": outcome, "clarity": round(clarity, 2), "steps": steps, "elo_before": s["elo"]}
        if outcome == "stalemate":
            healthy = max(s["moves"][:-1], key=lambda x: x.get("eval", -99))
            s["result"]["rewind_to"] = healthy["n"]
        if s["judge"] == "human" and s["backend"] == "live" and not s["parent"]:
            perf = .5 + .5 * clarity - min(.2, .05 * s["hints"]) if outcome == "checkmate" else .3
            s["result"]["elo_after"] = store.update_elo(s["player"], self.problem["elo"], perf, s["id"])
        line = " ".join("%d.%s" % (x["n"], {"knight": "N"}.get(x["piece"], x["piece"][0].upper())
                                   if x["piece"] != "king" else "K" + ("#" if x["exit"] == 0 else "?"))
                        + ("x" if x.get("captured") else "") for x in s["moves"])
        store.append("lines.jsonl", {
            "game": s["id"], "problem": s["problem"], "player": s["player"], "judge": s["judge"], "backend": s["backend"], "player_elo": s["elo"],
            "models": s.get("models"), "outcome": outcome, "clarity": round(clarity, 2), "steps": steps, "line": line, "parent": s["parent"],
            "captures": list(s["captures"]), "moves": [{"piece": x["piece"], "instruction": x["instruction"], "rating": x["rating"],
                                                       "comment": x.get("comment"), "own_words": x.get("own_words"),
                                                       "engine": (x.get("advice") or {}).get("quality")} for x in s["moves"]]})
        self.snapshot()
        if s["backend"] == "live":
            self._bg(self._learn)

    # ---------- the engine
    def _advise(self, m):
        try:
            a = self.ask("advisor", "You are the engine in AI-chess, like a chess engine for coding. Grade ONLY the last move, "
                         "then give the best, second and third best next moves. Prefer solid, explainable moves over brilliant "
                         "ones. Follow the rules: king runs the final checks, queen is costly. Write one or two sentences for "
                         "%s. Reference lines are examples, not the only good ways." % level(self.s["elo"]), self._engine_view(), ADVICE_SCHEMA)
        except BackendError as e:
            a = {"quality": None, "comment": "The engine did not answer: %s" % e, "best_moves": []}
        with self.lock:
            m["advice"] = a
            self.score()
            self.save()

    def _engine_view(self):
        best = [{k: l[k] for k in ("line", "outcome", "clarity", "steps")} for l in store.best_lines(self.s["problem"])]
        return self.brief() + "\nREFERENCE LINES\n%s\nBEST SAVED LINES\n%s\nLEGAL NEXT: %s" % (
            json.dumps(self.problem["reference_lines"]), json.dumps(best), ", ".join(self.legal()))

    def hint(self):
        with self.lock:
            self.s["hints"] += 1
            self.save()

    def _learn(self):
        try:
            r = self.ask("advisor", "Review this finished AI-chess game. Give 1-3 short, general lessons that would make the next "
                         "game on ANY problem clearer or shorter: which pieces to use when, what to ask, how to explain. Do not "
                         "reveal solutions or this problem's data.", self.brief() + "\nRESULT: " + json.dumps(self.s["result"]), LESSON_SCHEMA)
        except BackendError:
            return
        for t in r["lessons"]:
            store.append("lessons.jsonl", {"problem": self.s["problem"], "game": self.s["id"], "judge": self.s["judge"], "text": t})
        with self.lock:
            self.s["result"]["lessons"] = r["lessons"]
            self.save()

    def view(self):
        with self.lock:
            v = json.loads(json.dumps(self.s))
        v.update(mate_in=self.mate_in(), legal=self.legal(), milestones=self.milestones(), title=self.problem["title"],
                 statement=self.problem["statement"], eval=v["moves"][-1].get("eval") if v["moves"] else 0)
        if v["eval"] is None:
            v["eval"] = next((m["eval"] for m in reversed(v["moves"]) if m.get("eval") is not None), 0)
        return v
