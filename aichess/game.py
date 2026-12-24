"""The game: rules, turns, scoring, snapshots. Models only propose; this file decides."""
import ast
import difflib
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import uuid
from datetime import datetime

from . import book, cloud, pieces, project, prompts, rules as own_rules, safe, settings, store
from .backend import BackendError
from .config import ELO_WEIGHTS, MODELS, ROOT, RULES, START_ELO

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
POINTS_SCHEMA = {"type": "object", "properties": {"points": {"type": "array", "items": {"type": "object", "properties": {
    "reached": {"type": "boolean"}, "evidence": S}, "required": ["reached", "evidence"]}}}, "required": ["points"]}
EXPLAIN_SCHEMA = {"type": "object", "properties": {"plain_explanation": S}, "required": ["plain_explanation"]}
N = {"type": "number", "minimum": 0, "maximum": 10}
REVIEW_SCHEMA = {"type": "object", "properties": {"understanding": N, "decisions": N, "feedback": S,
                 "lessons": {"type": "array", "maxItems": 3, "items": S}},
                 "required": ["understanding", "decisions", "feedback", "lessons"]}
LESSON_SCHEMA = {"type": "object", "properties": {
    "summary": S,
    "moves": {"type": "array", "items": {"type": "object", "properties": {
        "n": {"type": "integer"}, "verdict": {"type": "string", "enum": ["good", "fine", "better"]}, "why": S, "instead": S}, "required": ["n", "verdict", "why", "instead"]}},
    "best_line": {"type": "array", "items": {"type": "object", "properties": {
        "piece": {"type": "string", "enum": ["pawn", "knight", "bishop", "rook", "queen", "king"]}, "what": S, "why": S}, "required": ["piece", "what", "why"]}},
    "ideas": {"type": "array", "items": {"type": "object", "properties": {"name": S, "simply": S}, "required": ["name", "simply"]}},
    "quiz": {"type": "object", "properties": {"question": S, "options": {"type": "array", "items": S}, "right": {"type": "integer"}, "because": S},
             "required": ["question", "options", "right", "because"]},
    "next_time": S}, "required": ["summary", "moves", "best_line", "ideas", "quiz", "next_time"]}
TEACH_SCHEMA = {"type": "object", "properties": {"answer": S}, "required": ["answer"]}
STYLE = {"beginner": 600, "some": 1000, "expert": 1400}


def level(elo, words=45):
    """How to talk to this player. Asking for few words saves tokens too; cutting a reply off would only break it."""
    if elo < 800:
        who = "a beginner: short sentences, everyday words, explain any technical word you cannot avoid"
    elif elo < 1200:
        who = "an intermediate coder: normal technical words, say why this approach"
    else:
        who = "an experienced coder: terse, precise, mention trade-offs"
    return "%s. LENGTH: at most %d words for each explanation or comment, %d for any other text, %d for an answer option. Say only what matters" % (who, words, max(12, words // 2), 10)


def new_id(used=set(), lock=threading.Lock()):
    while True:
        x = datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:4]
        with lock:  # in training, many games can start in the same second
            if x not in used:
                used.add(x)
                return x


def problem_dir(pid):
    return project.folder(pid) if pid.startswith("own-") else os.path.join(ROOT, "problems", pid)


class IllegalMove(Exception):
    pass


class Ended(IllegalMove):
    """The player ended this game while something was still running. Whatever comes back is thrown away."""
    def __init__(self):
        super().__init__("This game was ended.")


class Game:
    def __init__(self, state, backend, sync=False):
        self.dead = False
        self.s, self.backend, self.sync = state, backend, sync
        self.lock = threading.RLock()
        self._there = None
        self.coach = None  # in training: chooses the piece White moves next
        self.threads = []
        self.problem = store.read(os.path.join(problem_dir(state["problem"]), "problem.json"), None)

    # ---------- creating, saving, branching
    @classmethod
    def new(cls, backend, player="you", problem="titanic", judge="human", level="beginner", rules=None, sync=False,
            lessons=None, custom=None, training=False):
        gid = new_id()
        s = {"id": gid, "problem": problem, "player": player, "judge": judge, "backend": backend.name,
             "elo": store.elo(player), "style": STYLE[level] + store.elo(player) - START_ELO, "rules": dict(RULES, **(rules or {})), "custom": dict(own_rules.DEFAULT, **(custom or {})), "status": "thinking",
             "moves": [], "captures": [], "clock": None, "fail_hash": None, "tested_hash": None,
             "pending_piece": None, "cost": 0.0, "parent": None, "error": None, "models": getattr(backend, "models", None),
             "setup": getattr(backend, "setup", None), "hints": 0, "result": None, "direct": None, "recap": None, "stopped": False,
             "lessons": store.lessons(problem) if lessons is None else lessons}
        if training:
            s["training"] = True
        if lessons is not None:
            s["frozen"] = True
        s["rules"]["troubleshoot_moves"] = s["custom"]["repairs"] if custom else s["rules"]["troubleshoot_moves"]
        g = cls(s, backend, sync)
        shutil.copytree(os.path.join(problem_dir(problem), "public"), g.ws)
        g.log("game", "start", "%s plays %s (Elo %d)" % (player, g.problem["title"], s["elo"]), models=s["models"])
        g.snapshot()
        return g

    @property
    def level_elo(self):
        """How hard the problem is. Only the training that comes with the game may change it, so that it is the same for everyone."""
        return book.shipped(self.s["problem"]).get("elo") or self.problem["elo"]

    def position(self):
        return book.position(self.milestones(), self.s["clock"], self.s["moves"])

    def book(self, legal):
        """What did best from here in earlier games. Empty while there are too few, and in a league, where every player must meet the same White."""
        return [] if self.s.get("frozen") else book.best(self.s["problem"], self.position(), legal, self.s["backend"])

    @property
    def own(self):
        """True when the game works on the player's own project."""
        return bool(self.problem.get("own"))

    @property
    def custom(self):
        return dict(own_rules.DEFAULT, **(self.s.get("custom") or {}))

    @property
    def protected(self):
        if not self.own:
            return self.custom["protected"] + ["train.csv", "test.csv"]
        if self._there is None:
            self._there = safe.names(self.start_files)
        return own_rules.Protected(self.custom["protected"] + self.problem["protected"], self._there)

    @property
    def points(self):
        """What the player wants to see before the king counts as found, in their own words."""
        return self.problem.get("points", []) if self.own else []

    @property
    def start_files(self):
        return os.path.join(problem_dir(self.s["problem"]), "public")

    def changes(self, full=False):
        """What White changed, as a patch. `full` = since the first game on this project, for the player's own copy."""
        return project.patch(project.base(self.s["problem"]) if full and self.own else self.start_files, self.ws, full, self.protected, self.start_files, self.problem.get("left_out", ()) if self.own else ())

    @property
    def dir(self):
        return store.path("games", self.s["id"], "x")[:-2]

    @property
    def ws(self):
        return os.path.join(self.dir, "workspace")

    def save(self):
        with store.LOCK:
            if self.dead:
                raise Ended()
            store.write(os.path.join(self.dir, "state.json"), self.s)

    def end(self):
        """Stop at once, whatever is running. It never waits for a model or a program, so it also works when those hang.

        The last saved state becomes the end. Returns the ended game; this object can no longer change anything."""
        with store.LOCK:
            s = store.read(os.path.join(self.dir, "state.json"), None) or json.loads(json.dumps(self.s))
            if s["result"]:
                raise IllegalMove("This game is over already.")
            self.dead = True
            if s["moves"] and s["moves"][-1]["piece"] == "king" and s["moves"][-1]["exit"] is None:
                s["moves"].pop()
            s.update(status="ended", error=None, stopped=False, direct=None)
            g = Game(s, self.backend, self.sync)
            g.log("game", "ended by the player")
            g.save()
        return g

    def log(self, who, event, text="", **data):
        """Append to the transcript. Nothing is ever changed or removed there."""
        row = dict({"time": datetime.now().isoformat("T", "seconds"), "move": len(self.s["moves"]), "who": who,
                    "event": event, "text": text}, **data)
        if self.dead:
            raise Ended()
        with self.lock, open(os.path.join(self.dir, "events.jsonl"), "a") as f:
            f.write(json.dumps(row) + "\n")

    def transcript(self):
        """The whole game as readable text."""
        try:
            with open(os.path.join(self.dir, "events.jsonl")) as f:
                ev = [json.loads(l) for l in f]
        except FileNotFoundError:
            return "This game was played before transcripts existed.\n"
        p = self.s["parent"]
        out = ["AI-chess transcript, game " + self.s["id"]]
        if p:
            out.append("Branched from game %s after move %d. The earlier moves are in that transcript." % (p["game"], p["move"]))
        for e in ev:
            extra = {k: v for k, v in e.items() if k not in ("time", "move", "who", "event", "text") and v not in (None, "", [], {})}
            t = "[%s] %s, %s: %s" % (e["time"][11:], e["who"], e["event"], e["text"])
            for k, v in extra.items():
                v = v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)
                t += "\n    %s: %s" % (k, v.replace("\\n", "\n").replace("\n", "\n      "))
            out.append(t)
        return "\n\n".join(out) + "\n"

    def snapshot(self):
        """Keep the files and state as they are after the latest finished move."""
        d = os.path.join(self.dir, "snapshots", str(len(self.s["moves"])))
        if not os.path.exists(d):
            safe.copy(self.ws, os.path.join(d, "workspace"))
        store.write(os.path.join(d, "state.json"), self.s)
        self.save()

    def rewind(self, n, takeover=None, why=""):
        """Branch a new game from just after move n. The old game stays. `takeover` = a person who takes the seat."""
        d = os.path.join(self.dir, "snapshots", str(int(n)))
        if not os.path.isdir(d):
            raise IllegalMove("There is no saved position after move %s." % n)
        s = store.read(os.path.join(d, "state.json"), None)
        if self.s["judge"] == "human" and why in book.WHY:  # going back for a reason teaches the engine; just trying something does not
            with self.lock:
                self.s["went_back"] = {"to": int(n), "why": why}
                self.log("player", "goes back", why)
                self.save()
            self._learn()
            if self.s["backend"] == "live":
                self._lesson(book.WHY[why])
        # going back costs a little Elo; going back from a finished game, or taking over from a computer, is practice
        s.update(root=self.s.get("root") or self.s["id"], backs=self.s.get("backs", 0) + 1,
                 redo=bool(self.s.get("redo") or self.s["result"] or takeover or self.s["parent"] and not self.s.get("backs")))
        s.update(parent={"game": self.s["id"], "move": int(n)}, status="thinking", error=None, result=None, recap=None, stopped=False, direct=None,
                 id=new_id())
        if takeover:
            s.update(player=takeover, judge="human")
        elif self.s["judge"] == "human":  # after joining in, older positions still name the computer
            s.update(player=self.s["player"], judge="human")
        g = Game(s, self.backend, self.sync and not takeover)
        safe.copy(os.path.join(d, "workspace"), g.ws)
        for k in range(int(n)):  # so that you can look at, and go back to, the moves before this one
            old = os.path.join(self.dir, "snapshots", str(k))
            if os.path.isdir(old):
                shutil.copytree(old, os.path.join(g.dir, "snapshots", str(k)))
        g.log("game", "rewind", "%s continues from move %d" % (s["player"], int(n)))
        g.snapshot()
        return g

    # ---------- position
    def _hash(self):
        """A code for White's work so far, or None while there is nothing to check."""
        if self.own:
            h = project.tree(self.ws)
            return None if h == project.tree(self.start_files) else h
        try:
            with safe.opened(self.ws, "solution.py") as f:
                return hashlib.sha256(f.read()).hexdigest()
        except (OSError, ValueError):
            return None

    def milestones(self, h=None):
        s, h, ok = self.s, h or self._hash(), False
        if self.own:
            ok = bool(h) and h != s["fail_hash"]
        elif h and h != s["fail_hash"]:
            try:
                t = ast.parse(safe.text(self.ws, "solution.py"))
                ok = bool(ast.get_docstring(t)) and all(
                    ast.get_docstring(n) for n in ast.walk(t) if isinstance(n, ast.FunctionDef))
            except (SyntaxError, ValueError):
                pass
        done = [m for m in s["moves"] if m.get("exit") == 0]
        return {"goal": any(m["piece"] == "pawn" and m.get("answer") for m in s["moves"]),
                "data": any((self.own or "train.csv" in json.dumps(m["args"])) and m["piece"] in ("bishop", "knight", "queen") for m in done),
                "code": ok,
                "tested": ok and s["tested_hash"] == h and (self.own or os.path.isfile(os.path.join(self.ws, "predictions.csv")))}

    def mate_in(self, h=None):
        """The steps still open on the usual way to the king, without those your rules make impossible."""
        off, can = self.custom["off"], {"goal": ("pawn",), "data": ("bishop", "knight", "queen"), "code": ("rook", "queen"), "tested": ("queen",)}
        return 1 + sum(not v and any(p not in off for p in can[k]) for k, v in self.milestones(h).items())

    def legal(self, h=None):
        s, r = self.s, self.s["rules"]
        if s["clock"] <= 0 if s["clock"] is not None else len(s["moves"]) >= r["max_moves"]:
            return ["king"]
        if r.get("opening_pawn") and not any(m["piece"] == "pawn" for m in s["moves"]):
            return ["pawn"]
        out = []
        for p in ("pawn", "knight", "bishop", "rook", "queen"):
            lost = sum(c["piece"] == p for c in s["captures"])
            if p in self.custom["off"]:
                continue
            if r["supply"] is None or r["supply"].get(p, 0) > lost:
                out.append(p)
        h = h or self._hash()
        if h and h != s["fail_hash"]:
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
            m["eval"] = round(max(-9.9, min(9.9, v + m.get("progress", 0) + (0 if m.get("chance") is None else 4 * (m["chance"] - .5)))), 1)
        if self.s["status"] in ("checkmate", "stalemate") and self.s["moves"]:
            self.s["moves"][-1]["eval"] = 10 if self.s["status"] == "checkmate" else -10

    # ---------- talking to models
    def brief(self):
        s, out, last = self.s, [], {}
        for m in s["moves"]:
            if m["piece"] == "rook" and m["exit"] == 0 and not m["args"].get("old"):
                last[m["args"].get("file")] = m["n"]
        for m in s["moves"]:
            # what is old and long costs tokens in every later call, so only recent output stays complete
            most = 3000 if m["n"] > len(s["moves"]) - 5 else 1500
            t = "Move %d, %s: %s" % (m["n"], m["piece"], m["explanation"])
            old = m["piece"] == "rook" and m["n"] < last.get(m["args"].get("file"), 0)
            t += "\n  did: " + (json.dumps({"file": m["args"]["file"], "text": "(written again later)"}) if old else json.dumps(m["args"])[:3000])
            if m.get("looked"):
                t += "\n  looked first: %s\n%s" % (m["looked"]["did"], m["looked"]["output"][:3000])
            for k in ("output", "answer", "rating", "comment", "directed", "captured"):
                if m.get(k):
                    t += "\n  %s: %s" % ("user " + k if k in ("answer", "rating", "comment", "directed") else k, str(m[k])[:most])
            out.append(t)
        clock = "" if s["clock"] is None else "\nTROUBLESHOOTING: the final run failed; %d moves left before the last try." % s["clock"]
        clock += self._limits()
        return ("PROBLEM\n%s\n%s\nWORKSPACE FILES: %s\n\nMOVES SO FAR\n%s%s\n" % (
            self.problem["statement"], self._notes(), ", ".join(safe.names(self.ws, 300, cut=True)), "\n".join(out) or "none", clock))

    def level(self):
        return level(self.s["style"], self.custom.get("words", 45))

    def told(self, part):
        """The instructions for one part, with your changes if this game has any."""
        return prompts.build(part, self.custom["prompts"], self.level())

    def _notes(self):
        """What the project says about itself, and what you noted for this game."""
        if not self.own:
            return ""
        out = "\nNOTES FOR THIS PROJECT\n%s\n" % self.problem["notes"] if self.problem.get("notes") else ""
        for n in ("CLAUDE.md", "AGENTS.md"):
            try:
                return out + "\nTHE PROJECT'S OWN %s\n%s\n" % (n, safe.text(self.start_files, n)[:3000])
            except (OSError, ValueError):
                pass
        return out

    def _limits(self):
        c, out = self.custom, []
        for k, say in (("off", "switched-off pieces"), ("blocked", "commands the queen may not run"), ("allowed", "the queen may run only one plain command that starts with"),
                       ("king_checks", "extra commands that must exit with 0 in the final run")):
            if c[k]:
                out.append("- %s: %s" % (say, "; ".join(c[k])))
        if self.protected:
            out.append("- files that must not be changed: " + "; ".join(self.protected))
        return "\nTHE USER'S RULES (enforced)\n" + "\n".join(out) if out else ""

    def ask(self, role, system, prompt, schema, move=None):
        """Ask one model, and keep count of what that took. `move` = the move it was for (default: the next one)."""
        n, t = len(self.s["moves"]) + 1 if move is None else move, time.monotonic()
        try:
            r, u = self.backend.ask(role, system, prompt, schema, self)
        except BackendError:
            self._count(role, n, {"failed": 1}, time.monotonic() - t)
            raise
        if isinstance(u, dict):
            self._count(role, n, dict(u, again=u["tries"] - 1), time.monotonic() - t)
        if self.dead:
            raise Ended()
        return r

    def _count(self, role, move, u, seconds):
        with self.lock:
            all_ = self.s.setdefault("use", {"roles": {}, "moves": {}, "last": {}})
            x = all_["roles"].setdefault(role, {"calls": 0, "read": 0, "wrote": 0, "cached": 0, "usd": 0, "seconds": 0, "again": 0, "failed": 0})
            x["calls"] += 1
            x["seconds"] = round(x["seconds"] + seconds, 1)
            for k in ("read", "wrote", "cached", "usd", "again", "failed"):
                x[k] = round(x[k] + u.get(k, 0), 5)
            tokens = u.get("read", 0) + u.get("wrote", 0)
            all_["moves"][str(move)] = all_["moves"].get(str(move), 0) + tokens
            all_["last"] = {"role": role, "seconds": round(seconds, 1), "ok": not u.get("failed")}
            if role == "player" and tokens and not u.get("again"):
                all_["context"] = {"read": u["read"], "window": u["window"]}
            self.s["cost"] = round(self.s["cost"] + u.get("usd", 0), 4)

    def tokens(self):
        """Everything White's side read and wrote. The engine is left out: it is the referee, not the player."""
        return sum(x["read"] + x["wrote"] for r, x in (self.s.get("use") or {}).get("roles", {}).items() if r in ("player", "pawn", "piece"))

    def thrift(self):
        """After a game: what used more than it had to? Plain facts from the moves, no model's opinion. Never about asking for explanations."""
        ms, tips, seen, wrote = self.s["moves"], [], set(), set()
        for m in ms:
            a, big = m["args"], len(m["output"]) > 6000
            if m["piece"] == "bishop":
                key = (a.get("file"), a.get("start"))
                if key in seen:
                    tips.append("Move %d read the same part of %s again. A short note such as \"you already know this file\" saves a step." % (m["n"], a.get("file")))
                seen.add(key)
            if big and m["piece"] in ("bishop", "knight", "queen"):
                tips.append("Move %d gave a long output, and every later call had to read it again. Ask for a few lines or a summary." % m["n"])
            if m["piece"] == "rook" and m["exit"] == 0:
                if not a.get("old") and a.get("file") in wrote:
                    tips.append("Move %d wrote all of %s again. Ask for a small edit when only a few lines change." % (m["n"], a.get("file")))
                wrote.add(a.get("file"))
            if m["piece"] == "king" and m["exit"] and not any(q["piece"] == "queen" and q["exit"] == 0 for q in ms[:m["n"] - 1]):
                tips.append("The final run of move %d came before any test. One test first is cheaper than repairs." % m["n"])
        return tips[:3]

    def _bg(self, fn, wait=False):
        if self.sync and (wait or self.backend.name == "mock"):
            return fn()

        def quiet():
            try:
                fn()
            except Ended:
                pass
        t = threading.Thread(target=quiet, daemon=True)
        self.threads.append(t)
        t.start()

    def join(self):
        for t in list(self.threads):
            t.join()

    # ---------- turns
    def go(self):
        """White thinks and proposes the next move."""
        with self.lock:
            m = self.s["moves"][-1] if self.s["moves"] else None
            if self.s["status"] == "error" and m and not m.get("rating") and m["piece"] != "king":  # finish this move first
                self.s.update(error=None, status="awaiting_rating" if m["exit"] is not None or m["output"] else "awaiting_answer" if m["piece"] == "pawn" else "awaiting_approval")
                return self.save()
            self.s.update(status="thinking", error=None)
            self.save()
        self._bg(self._guard(self._step), wait=True)

    def _guard(self, fn):
        def run():
            try:
                fn()
            except Ended:
                pass
            except Exception as e:  # show it and offer Retry instead of hanging
                with self.lock:
                    self.s.update(status="error", error=str(e) if isinstance(e, BackendError) else "Something unexpected went wrong. Your game is saved, so try again. (%s)" % repr(e)[:300])
                    self.save()
        return run

    def _step(self):
        s, legal, here = self.s, self.legal(), self.position()
        known = [x for x in self.book(legal) if x["won"] is not None]
        want = s["direct"]  # forgotten only when the move is there, so that it survives a lost connection
        if want in legal:
            legal = [want]
        elif self.coach:
            pick = self.coach(here, legal)
            legal = [pick] if pick else legal
        if legal == ["king"]:
            c = {"piece": "king", "instruction": "", "why": "You called for the final run." if want == "king" else "The king is the only move left: run it and see."}
        else:
            system = self.told("white")
            ls = s["lessons"]
            prompt = self.brief() + ("\nLESSONS FROM EARLIER GAMES\n- " + "\n- ".join(ls) + "\n" if ls else "") + \
                ("\nWHAT WORKED FROM THIS POSITION IN EARLIER GAMES: " + "; ".join("%s found the king in %d%% of %d games" % (x["piece"], x["won"], x["games"]) for x in known[:3]) if known else "") + \
                "\nLEGAL PIECES: " + ", ".join(legal) + (" (the user chose this piece)" if want in legal else "")
            for _ in range(2):
                c = self.ask("player", system, prompt, PLAYER_SCHEMA)
                c["piece"] = legal[0] if len(legal) == 1 else c["piece"].strip().lower()
                if c["piece"] in legal:
                    break
                prompt += "\n%s is not legal now. Choose a legal piece." % c["piece"]
            else:
                raise BackendError("White kept choosing an illegal piece.")
        m = {"n": len(s["moves"]) + 1, "at": here, "piece": c["piece"], "why": c["why"], "instruction": c["instruction"],
             "args": {}, "explanation": c["why"], "expected": "", "exit": None, "output": "", "rating": None,
             "fix": s["clock"] is not None and c["piece"] != "king", "reexplained": 0, "time": datetime.now().isoformat("T", "seconds")}
        if c["piece"] == "king":
            m["expected"] = "Every check passes." if not self.points else "You confirm every point on your list." if not self.problem["checks"] else "Every command succeeds and you confirm every point on your list."
            if self.points:
                m["points"] = self._look_at_points()
        else:
            s["pending_piece"] = c["piece"]
            if c["piece"] == "pawn" and self.custom["pawn_look"]:
                self._pawn_looks(m)
            a = self._propose(m, "pawn" if c["piece"] == "pawn" else "piece",
                         self.told(c["piece"]) + "\nAlso give plain_explanation (what this move does and why) and expected_result. Do only what the player instructs.",
                         self.brief() + "\nPLAYER'S INSTRUCTION TO YOU: " + c["instruction"] + (
                             "\nYOU LOOKED FIRST: %s\n%s" % (m["looked"]["did"], m["looked"]["output"]) if m.get("looked") else ""), pieces.SCHEMAS[c["piece"]])
            a = self._not_again(m, a)
            m["explanation"], m["expected"] = a.pop("plain_explanation"), a.pop("expected_result")
            m["args"] = a
        with self.lock:
            s["direct"] = None
            s["moves"].append(m)
            self.log("White", "chooses the " + m["piece"], m["why"], instruction=m["instruction"], chosen_by_user=want in legal)
            self.log(m["piece"], "proposes", m["explanation"], action=m["args"], expected=m["expected"])
            if m["piece"] == "pawn":
                s["status"] = "awaiting_answer"
            elif m["piece"] in ["queen", "king"] + self.custom["ask_first"]:
                s["status"] = "awaiting_approval"
            else:
                self._execute(m)
            self.save()

    def _look_at_points(self):
        """The engine says for each point whether it looks reached, and where to see it. The player decides."""
        out = [{"text": p, "reached": None, "evidence": ""} for p in self.points]
        try:
            changes = self.changes()[:30000]
            r = self.ask("advisor", self.told("points"),
                         self.brief() + "\nALL CHANGES\n%s\nPOINTS\n%s" % (changes, "\n".join("%d. %s" % (i + 1, p) for i, p in enumerate(self.points))), POINTS_SCHEMA)["points"]
            for o, x in zip(out, r if len(r) == len(out) else []):
                o.update(reached=bool(x["reached"]), evidence=str(x["evidence"])[:400])
        except BackendError as e:  # an opinion is welcome, but not needed
            self.log("engine", "gave no opinion on the points", str(e))
        return out

    def _pawn_looks(self, m):
        """Your rule lets pawns look before they ask. Looking can never change a file."""
        a = self.ask("pawn", self.told("look"),
                     self.brief() + "\nPLAYER'S INSTRUCTION TO YOU: " + m["instruction"], pieces.LOOK)
        did, saw = pieces.look(a, self.ws)
        if did:
            m["looked"] = {"did": did, "output": saw}
            self.log("pawn", "looks first", did, output=saw)

    def _propose(self, m, role, system, prompt, schema):
        """Ask a piece for its action. If a rule forbids it, the piece may try something else once."""
        a = self.ask(role, system, prompt, schema)
        no = own_rules.refuses(self.custom, m["piece"], a, self.protected)
        if no:
            self.log("game", "guardrail", no, action=a)
            a = self.ask(role, system, prompt + "\nNOT ALLOWED: %s\nThat broke a rule: %s. Propose something that follows the rules." % (json.dumps(a)[:1500], no), schema)
        return a

    def _not_again(self, m, a):
        """White must not go round in circles: the same move on the same files cannot bring anything new."""
        same = lambda x: {k: v for k, v in x.items() if k not in ("plain_explanation", "expected_result")}
        now, before = self._hash(), []
        for x in reversed(self.s["moves"]):
            if x.get("files", 0) != now:
                break
            if x["piece"] == m["piece"] and x["args"] == same(a):
                before.append(x["n"])
        m["files"] = now
        if before:
            m["repeats"] = before[0]
            self.log("game", "repetition", "The same %s move as move %d, and no file has changed since." % (m["piece"], before[0]))
        if len(before) >= 3 and not getattr(self.backend, "scripted", False):  # the scripted pieces know only a few moves
            raise BackendError("White is going round in circles: this would be the same move for the %dth time. Go back to an earlier move, or end the game with the button at the top." % (len(before) + 1))
        return a

    def _tests(self, command):
        """Does this command try out the program?"""
        return (any(c in command for c in self.problem["checks"]) or not self.problem["checks"]) if self.own else \
            bool(re.search(r"python[\d.]*\s[^|;&]*solution|import solution|from solution|\./solution\.py", command))

    def _execute(self, m):
        m["exit"], m["output"] = pieces.execute(m["piece"], m["args"], self.ws, self.custom, self.protected,
                                                project.reach(self.problem["tools"]) if self.own else None, self.start_files)
        if m["piece"] == "queen" and m["exit"] == 0 and self._tests(m["args"]["command"]):
            self.s["tested_hash"] = self._hash()
        # Python exits 1 on a crash too, so a traceback counts as broken. A plain exit 1 is a useful "no".
        if m["exit"] > 1 or m["exit"] == 1 and "Traceback" in m["output"]:
            self._capture(m, "the move broke (exit %d)" % m["exit"])
        self.log(m["piece"], "result", "exit %d" % m["exit"], output=m["output"])
        self._done(m, "awaiting_rating")

    def _done(self, m, status):
        m["progress"] = sum(self.milestones().values())
        m["chance"] = book.chance(self.s["problem"], self.position(), self.s["backend"])
        self.s["status"] = status
        if m["fix"]:
            self.s["clock"] -= 1
        self.score()
        if not self.s.get("training"):  # training is judged by how games end; grades would double its cost
            self._bg(lambda: self._advise(m))

    def _capture(self, m, why):
        if not m.get("captured"):
            m["captured"] = why
            self.s["captures"].append({"piece": m["piece"], "move": m["n"], "why": why})
            self.log("game", "capture", "the %s of move %d: %s" % (m["piece"], m["n"], why))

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
            self.log("player", "answers", m["answer"])
            self._done(m, "awaiting_rating")
        self.rate(rating, comment)

    def confused(self, comment=""):
        """The user does not understand the pawn's question: explain it, then let them answer."""
        with self.lock:
            self._expect("awaiting_answer")
            m = self.s["moves"][-1]
            m["reexplained"], self.s["status"] = m["reexplained"] + 1, "thinking"
            m["comment"] = comment.strip() or "I did not understand the question."
            self.log("player", "does not understand", m["comment"])
            self.save()
        self._bg(self._guard(lambda: self._explain(m, "awaiting_answer")), wait=True)

    def approve(self, ok, comment="", met=None):
        """Allow or refuse a move. For the king, `met` holds the numbers (from 0) of the points the player confirms."""
        with self.lock:
            self._expect("awaiting_approval")
            m = self.s["moves"][-1]
            self.log("player", "approves" if ok else "says no to", "the %s. %s" % (m["piece"], comment))
            if ok and m["piece"] != "king":
                self._execute(m)
                self.save()
                return
            if ok and m.get("points"):
                for i, p in enumerate(m["points"]):
                    p["met"] = bool(p["reached"]) if self.s["judge"] != "human" else isinstance(met, list) and i in met
            if not ok:
                if self.legal() == ["king"]:
                    raise IllegalMove("Only the king can move now. Run it, or rewind to an earlier move.")
                m["output"] = "The user said no; this was not run."
                self.s["status"] = "awaiting_rating"
                if m["piece"] != "king":
                    self._done(m, "awaiting_rating")
                else:
                    self.s["moves"].pop()  # a declined king is not a move
                    self.s["status"] = "thinking"
                    if comment and self.s["moves"]:
                        p = self.s["moves"][-1]
                        p["comment"] = (p.get("comment", "") + " Not ready for the king: " + comment).strip()
            else:
                self.s["status"] = "thinking"
                self.save()
        if ok:
            self._bg(self._guard(lambda: self._king(m)), wait=True)
        elif m["piece"] != "king":
            self.rate("not_wanted", comment)
        else:
            self.go()

    def rate(self, rating, comment="", next_piece=""):
        with self.lock:
            self._expect("awaiting_rating")
            if rating not in RATINGS:
                raise IllegalMove("Unknown rating.")
            m = self.s["moves"][-1]
            if comment.strip():
                m["comment"] = comment.strip()
            again = rating == "unclear" and not m["reexplained"] and m["piece"] != "pawn"
            if m["piece"] != "pawn" or next_piece:
                self.log("player", "rates", rating, comment=comment.strip(), next_piece=next_piece)
            if again:
                m["reexplained"], self.s["status"] = 1, "thinking"
            else:
                m["rating"] = rating
                if next_piece in self.legal():
                    self.s["direct"] = m["directed"] = next_piece
                if rating == "not_wanted" or rating == "unclear" and m["reexplained"]:
                    self._capture(m, "you did not want it" if rating == "not_wanted" else "still unclear after a second explanation")
                self.score()
                self.snapshot()
                self.s["status"] = "thinking"  # a second click finds the game already moving on
            self.save()
        if again:
            return self._bg(self._guard(lambda: self._explain(m)), wait=True)
        self.go()

    def _explain(self, m, back="awaiting_rating"):
        try:
            r = self.ask("piece", self.told("explain"),
                         self.brief() + "\nMOVE TO EXPLAIN: %d. User's comment: %s" % (m["n"], m.get("comment", "none")), EXPLAIN_SCHEMA, m["n"])
            m["explanation"] = r["plain_explanation"]
            self.log(m["piece"], "explains again", m["explanation"])
        except BackendError:  # their click must not cost anything if no explanation came
            m["reexplained"] -= 1
            m["explanation"] += " (The new explanation did not arrive. Please ask again.)"
        finally:
            with self.lock:
                self.s["status"] = back
                self.score()
                self.save()

    def _final_run(self):
        """The problem's own checks, then the extra checks from your rules. 0 = all pass, 1 = a check failed, 2 = crashed."""
        code, text, extra = 0, "", self.custom["king_checks"]
        if not self.own:
            v = subprocess.run([sys.executable, os.path.join(problem_dir(self.s["problem"]), "validate.py"), self.ws],
                               capture_output=True, text=True, timeout=120)
            code, text = v.returncode, v.stdout + (v.stderr if v.returncode not in (0, 1, 2) else "")
        else:
            extra = self.problem["checks"] + extra
        if extra and code == 0:
            fine, more, _ = project.run_checks(self.ws, extra, self.start_files, self.protected, self.problem["tools"] if self.own else "")
            code, text = 0 if fine else 1, (text + "\n" + more).strip()
        points = self.s["moves"][-1].get("points") or []
        if points and code in (0, 1):
            code = code if all(p["met"] for p in points) else 1
            text = (text + "\n" + "\n".join(("PASS  confirmed: " if p["met"] else "FAIL  not reached yet: ") + p["text"] for p in points)).strip()
        return code, text

    def _king(self, m):
        try:
            code, text = self._final_run()
        except Exception:
            with self.lock:
                self.s["moves"].pop()
            raise
        if code not in (0, 1, 2):
            with self.lock:
                self.s["moves"].pop()
            raise BackendError("The checker itself failed, so this does not count: " + text[-400:])
        with self.lock:
            s = self.s
            m["exit"], m["output"], m["rating"] = code, text, "clear"
            self.log("king", "result", "exit %d" % code, output=text)
            if code:
                m["rating"] = None
                s["fail_hash"] = self._hash()
                if code == 2:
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
        s["result"] = {"outcome": outcome, "clarity": round(clarity, 2), "steps": steps, "elo_before": s["elo"],
                       "tokens": self.tokens(), "tips": self.thrift()}
        if s["result"]["tokens"]:
            s["result"]["usual_tokens"] = store.usual_tokens(s["problem"], s["models"])
        self.log("game", outcome, "clarity %d%%, %d steps" % (clarity * 100, steps))
        if outcome == "stalemate":
            healthy = max(s["moves"][:-1], key=lambda x: x.get("eval", -99))
            s["result"]["rewind_to"] = healthy["n"]
        line = " ".join("%d.%s" % (x["n"], {"knight": "N"}.get(x["piece"], x["piece"][0].upper())
                                   if x["piece"] != "king" else "K" + ("#" if x["exit"] == 0 else "?"))
                        + ("x" if x.get("captured") else "") for x in s["moves"])
        self._deliver()
        store.append("lines.jsonl", {
            "game": s["id"], "problem": s["problem"], "player": s["player"], "judge": s["judge"], "backend": s["backend"], "player_elo": s["elo"],
            "models": s.get("models"), "outcome": outcome, "clarity": round(clarity, 2), "steps": steps, "tokens": self.tokens(), "line": line, "parent": s["parent"],
            "captures": list(s["captures"]), "moves": [{"piece": x["piece"], "instruction": x["instruction"], "rating": x["rating"],
                                                       "comment": x.get("comment"), "directed": x.get("directed"),
                                                       "engine": (x.get("advice") or {}).get("quality")} for x in s["moves"]]})
        self.snapshot()
        if not s.get("training"):
            self._learn()

    def feedback(self, helped=None, wasted=None, text=""):
        """After the game: which move helped, which was not needed, and what White should do better. Teaches the engine; never changes Elo."""
        with self.lock:
            if not self.s["result"] or self.s["judge"] != "human":
                raise IllegalMove("That comes after your own game.")
            if self.s.get("feedback"):
                raise IllegalMove("You already told the engine. Thank you.")
            ok = lambda n: n if type(n) is int and 0 < n <= len(self.s["moves"]) else None
            self.s["feedback"] = {"helped": ok(helped), "wasted": ok(wasted), "text": " ".join(text.split())[:300]}
            self.log("player", "teaches the engine", self.s["feedback"]["text"], helped=ok(helped), wasted=ok(wasted))
            self.save()
        self._learn()
        if self.s["feedback"]["text"] and self.s["backend"] == "live":
            self._lesson(self.s["feedback"]["text"])

    def _lesson(self, text):
        store.append("lessons.jsonl", {"problem": self.s["problem"], "game": self.s["id"], "judge": "human", "text": text})

    def _learn(self):
        """Add the numbers of this game to the database on this computer. Nothing may go wrong for the player if that fails."""
        try:
            book.record(self.s)
        except Exception as e:
            self.log("engine", "could not learn from this game", repr(e))

    # ---------- the engine
    def _advise(self, m):
        try:
            a = self.ask("advisor", self.told("engine"), self._engine_view(), ADVICE_SCHEMA, m["n"])
        except BackendError as e:
            a = {"quality": None, "comment": "The engine did not answer: %s" % e, "best_moves": []}
        with self.lock:
            m["advice"] = a
            self.log("engine", "grades move %d" % m["n"], "%s: %s" % (a["quality"], a["comment"]), best_moves=a["best_moves"])
            self.score()
            self.save()

    def _engine_view(self):
        best = [{k: l[k] for k in ("line", "outcome", "clarity", "steps")} for l in store.best_lines(self.s["problem"])]
        legal = self.legal()
        known = self.book(legal)
        return self.brief() + ("\nRESULTS FROM THIS POSITION IN EARLIER GAMES\n%s\n" % json.dumps(known[:4]) if known else "") + "\nREFERENCE LINES\n%s\nBEST SAVED LINES\n%s\nLEGAL NEXT: %s" % (
            json.dumps(self.problem["reference_lines"]), json.dumps(best), ", ".join(legal))

    def hint(self):
        with self.lock:
            self.s["hints"] += 1
            if self.s["moves"]:
                self.s["moves"][-1]["hint"] = True
            self.log("player", "takes a hint")
            self.save()

    def events(self):
        """What happened in the game and counts for the Elo besides the engine's review: [what, points] pairs.

        Only things the player decides. Slow answers, long games, asking for an explanation and the AI's own weak moves cost nothing."""
        ms, out = self.s["moves"], []
        kings = [m for m in ms if m["piece"] == "king"]
        grade = lambda m: (m.get("advice") or {}).get("quality")
        bad = [m for m in ms if grade(m) in ("mistake", "blunder")]
        missed = [m for m in bad if m.get("rating") == "clear" and m["piece"] not in ("king", "pawn")]
        caught = [m for m in bad if m.get("rating") == "not_wanted"]
        failed = [m for m in kings if m["exit"]]
        blind = [m for m in failed if not any(x["piece"] == "queen" and x["exit"] == 0 for x in ms[:m["n"] - 1])]
        count = lambda n, one, many: one if n == 1 else many % n
        if kings and not failed:
            out.append(["The king was found on the first final run", .04])
        if ms and not bad and not self.s["captures"] and len(ms) > 3:
            out.append(["No mistakes in the whole game", .04])
        if caught:
            out.append([count(len(caught), "You stopped a mistake", "You stopped %d mistakes"), .03 * min(2, len(caught))])
        if missed:
            out.append([count(len(missed), "A mistake went through as clear", "%d mistakes went through as clear"), -.03 * min(3, len(missed))])
        if failed:
            out.append([count(len(failed), "One final run failed", "%d final runs failed"), -.03 * min(3, len(failed))])
        if blind:
            out.append(["A final run failed that nobody had tested first", -.03])
        if self.s.get("backs"):
            out.append([count(self.s["backs"], "You went back once", "You went back %d times"), -.05 * min(4, self.s["backs"])])
        if self.s["hints"]:
            out.append([count(self.s["hints"], "One hint", "%d hints"), -ELO_WEIGHTS["hint_penalty"] * min(4, self.s["hints"])])
        return [[a, round(b, 2)] for a, b in out]

    def rated(self):
        """Elo needs equal conditions: a full game with the standard White, pieces, engine and rules."""
        s, seat = self.s, {"judge": 0}
        return (s["backend"] == "live" and not s.get("training") and not s.get("mixed") and (not s["parent"] or s.get("backs")) and not s.get("redo") and s["rules"] == RULES and not self.own and self.custom == own_rules.DEFAULT
                and dict(s["models"], **seat) == dict(MODELS, **seat))

    def recap(self, text):
        """The last question: how does the finished program work? An empty answer leaves the game unrated."""
        with self.lock:
            self._expect("checkmate", "stalemate")
            if self.s["recap"] is not None and "review_error" not in self.s["result"]:
                raise IllegalMove("You already answered this.")
            self.s["recap"] = text.strip()
            self.s["result"].pop("review_error", None)
            self.log("player", "explains the program", self.s["recap"] or "(skipped)")
            self.save()
        self._bg(self._review_and_offer)

    def teach(self, question="", move=None):
        """After the last question: a lesson about this game, or an answer to one question about it. Never changes score or Elo."""
        s = self.s
        with self.lock:
            if not s["result"] or s["recap"] is None:
                raise IllegalMove("The teacher comes after your last answer, so that your own explanation stays your own.")
            if len(s.get("asked", [])) >= 20 and question:
                raise IllegalMove("That was the last question for this game.")
        work = self.changes() if self.own else self._solution()
        about = "%s\nENGINE'S GRADES\n%s\nRESULT: %s\nTHE FINISHED WORK\n%s\nTHE PERSON'S OWN EXPLANATION: %s\n" % (
            self.brief(), "\n".join("Move %d: %s. %s" % (m["n"], m["advice"].get("quality"), m["advice"].get("comment")) for m in s["moves"] if m.get("advice")),
            s["result"]["outcome"], work[:12000], s["recap"] or "(skipped)")
        if question:
            before = "".join("\nEARLIER QUESTION: %s\nYOUR ANSWER: %s" % (q["question"], q["answer"]) for q in s.get("asked", [])[-4:])
            r = self.ask("advisor", self.told("teacher") + "\n\nNOW: answer the person's question about the game.",
                         about + before + "\nQUESTION%s: %s" % (" ABOUT MOVE %d" % move if move else "", question), TEACH_SCHEMA, 0)
            with self.lock:
                s.setdefault("asked", []).append({"question": question, "move": move, "answer": r["answer"]})
        else:
            r = self.ask("advisor", self.told("teacher") + "\n\nNOW: give the lesson. summary: the turning point of the game. moves: every move that teaches something, in order, at most 8; "
                         "verdict good, fine or better (= there was a better move); instead: the better move, or empty. best_line: the shortest clear way to the goal, 3 to 7 moves, king "
                         "last. ideas: 1 to 3 ideas from this game that help in any project. quiz: one question about this game that checks understanding, with 3 options; right = the "
                         "position of the right one, from 0. next_time: one habit to try.", about, LESSON_SCHEMA, 0)
            r["moves"] = [x for x in r["moves"] if 1 <= x["n"] <= len(s["moves"])][:8]
            if not 0 <= r["quiz"]["right"] < len(r["quiz"]["options"]):
                r["quiz"] = None
            with self.lock:
                s["lesson"] = r
        with self.lock:
            self.log("teacher", "answers" if question else "gives the lesson", r["answer"] if question else r["summary"], question=question, lesson=None if question else r)
            self.save()

    def _solution(self):
        try:
            return safe.text(self.ws, "solution.py")
        except (OSError, ValueError):
            return "(none was written)"

    def _deliver(self):
        """Copy the finished files to the folder the player chose, always into a new folder of their own."""
        to = settings.output()
        if not to or self.s["backend"] != "live" or self.s.get("training"):
            return
        name = re.sub(r"[^\w .-]+", " ", self.problem["title"].split(":")[0]).strip(" .")[:40] or "game"
        to = os.path.join(to, "AI-chess %s %s" % (name, self.s["id"]))
        try:
            safe.copy(self.ws, to)
            self.s["saved_to"] = to
        except OSError as e:  # the folder is gone or full: the game itself is still saved
            self.s["save_error"] = "The files could not be saved in your folder: %s" % (e.strerror or e)

    def _review_and_offer(self):
        self._review()
        if "review_error" not in self.s["result"]:
            try:
                cloud.offer(self.s["id"])  # does nothing unless the player chose to share
            except Exception as e:  # sharing must never disturb a game
                self.log("game", "sharing failed", str(e))

    def _review(self):
        s = self.s
        try:
            code = (self.changes() if self.own else safe.text(self.ws, "solution.py"))[:12000]
        except (OSError, ValueError):
            code = "(none was written)"
        try:
            r = self.ask("advisor", self.told("review"),
                         self.brief() + "\nFINAL CODE\n" + code + "\nRESULT: " + json.dumps(s["result"])
                         + "\nUSER'S FINAL EXPLANATION: " + (s["recap"] or "(skipped)"), REVIEW_SCHEMA, 0)
        except Exception as e:
            with self.lock:
                s["result"]["review_error"] = str(e)
                self.save()
            return
        w = ELO_WEIGHTS
        parts = {"checkmate": s["status"] == "checkmate", "decisions": max(0, min(10, r["decisions"])) / 10,
                 "understanding": max(0, min(10, r["understanding"])) / 10, "hints": s["hints"]}
        # White can win without any help, so checkmate only counts as far as the player took part in it.
        parts["outcome"] = parts["checkmate"] * (parts["decisions"] + parts["understanding"]) / 2
        # someone who only clicks earns no bonus: it grows with how well you steered
        parts["events"] = [[a, round(b * parts["decisions"], 3) if b > 0 else b] for a, b in self.events()]
        perf = max(0, min(1, sum(w[k] * parts[k] for k in ("outcome", "decisions", "understanding")) + sum(b for _, b in parts["events"])))
        root = s.get("root") or s["id"]
        with self.lock:
            s["result"].update(review=r["feedback"], lessons=r["lessons"], parts=parts, performance=round(perf, 2))
            if s["recap"] and self.rated() and not store.counted(s["player"], root):  # one game counts once, however often you branch it
                s["result"]["elo_after"] = store.update_elo(s["player"], self.level_elo, perf, s["id"], parts, root)
            self.log("engine", "reviews the player", r["feedback"], scores=parts, performance=round(perf, 2),
                     elo_after=s["result"].get("elo_after"))
            self.save()
        if not s.get("training"):
            self._learn()  # again, now with the performance
        if s["backend"] == "live":
            for t in r["lessons"]:
                store.append("lessons.jsonl", {"problem": s["problem"], "game": s["id"], "judge": s["judge"], "text": t})

    def _same(self, ws, name):
        try:
            return safe.data(ws, name) == safe.data(self.start_files, name)
        except (OSError, ValueError):
            return False

    def files(self, n=None, want=None):
        """The files as they were after move n (default: now), with the lines that move changed."""
        moves = self.s["moves"]
        snap = lambda k: os.path.join(self.dir, "snapshots", str(k), "workspace")
        n = len(moves) if n is None else max(0, min(len(moves), n))
        ws = snap(n) if n < len(moves) or os.path.isdir(snap(n)) else self.ws
        old = next((snap(k) for k in range(n - 1, -1, -1) if os.path.isdir(snap(k))), None)
        out = []
        names, more = safe.names(ws, cut=True), []
        if self.own:  # a project can be large: send the files this game touched, and only the names of the others
            touched = {m["args"].get("file") for m in moves} | {want}
            show = [x for x in names if x in touched or not self._same(ws, x)][:40]
            show = show or names[:3]
            names, more = show, [x for x in names if x not in show]
        for name in names:
            now = safe.text(ws, name, 200_000)
            try:
                before = safe.text(old, name, 200_000) if old else ""
            except (OSError, ValueError):
                before = ""
            changed = []
            if now != before:
                sm = difflib.SequenceMatcher(None, before.splitlines(), now.splitlines(), autojunk=False) if len(now) < 60_000 else None
                changed = [i + 1 for tag, _, _, a, b in (sm.get_opcodes() if sm else []) if tag != "equal" for i in range(a, b)]
            out.append({"name": name, "text": now, "changed": changed})
        return {"move": n, "more": more[:1000], "files": sorted(out, key=lambda f: (not f["name"].endswith(".py"), f["name"]))}

    def view(self):
        with self.lock:
            v = json.loads(json.dumps(self.s))
        h = self._hash()
        v["book"] = book.best(self.s["problem"], book.position(self.milestones(h), self.s["clock"], self.s["moves"]), self.legal(h), self.s["backend"])[:3]
        v.update(mate_in=self.mate_in(h), legal=self.legal(h), milestones=self.milestones(h), title=self.problem["title"], own=self.own, protected=self.protected,
                 statement=self.problem["statement"], goal=self.problem.get("goal", ""), points=self.points, eval=v["moves"][-1].get("eval") if v["moves"] else 0)
        if v["eval"] is None:
            v["eval"] = next((m["eval"] for m in reversed(v["moves"]) if m.get("eval") is not None), 0)
        return v
