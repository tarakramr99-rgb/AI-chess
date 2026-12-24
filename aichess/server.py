"""Local web app. Only this computer can reach it (127.0.0.1)."""
import contextlib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import urllib.parse
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import book, cloud, project, providers, rules, safe, sandbox, seat, settings, store, train
from .backend import BackendError, Live
from .config import PROVISIONAL, ROOT, SEATS
from .game import Game, IllegalMove

GAMES, BACKEND, PORT, APP = {}, None, 8770, False
RUNNING = {}  # computer games: id -> thread


def problems():
    d = os.path.join(ROOT, "problems")
    out = []
    for n in sorted(os.listdir(d)):
        p = os.path.join(d, n, "problem.json")
        if os.path.isfile(p):
            j = store.read(p, None)
            out.append(dict({k: j[k] for k in ("id", "title", "elo", "goal", "statement")}, task=j.get("task")))
    out.sort(key=lambda p: p["elo"])
    return out + [dict({k: p[k] for k in ("id", "title", "elo", "goal", "checks", "protected", "before", "left_out", "files", "already_passes")}, own=True,
                       points=p.get("points", []), statement=p["goal"]) for p in project.listed()]


def get(gid):
    if not re.fullmatch(r"[0-9a-f-]{10,40}", str(gid)):
        raise IllegalMove("Unknown game.")
    with store.LOCK:
        if gid not in GAMES:
            s = store.read(os.path.join(store.DATA, "games", gid, "state.json"), None)
            if not s:
                raise IllegalMove("Unknown game.")
            if s["backend"] != BACKEND.name:
                raise IllegalMove("That game was played with the %s pieces." % s["backend"])
            for k, v in (("stopped", False), ("recap", None), ("direct", None), ("lessons", []), ("style", s["elo"])):
                s.setdefault(k, v)  # games saved by the first version
            if s["status"] == "thinking":
                if s["moves"] and s["moves"][-1]["piece"] == "king" and s["moves"][-1]["exit"] is None:
                    s["moves"].pop()
                last = s["moves"][-1] if s["moves"] else None
                if s["judge"] == "human" and last and not last.get("rating") and last["piece"] != "king":  # it was explaining a move again
                    s["status"] = "awaiting_answer" if last["piece"] == "pawn" and not last.get("answer") else "awaiting_rating"
                else:
                    s.update(status="error", error="The app was closed while White was thinking.")
            r = s["result"]
            if r and (s["recap"] or s["judge"] != "human") and not r.get("review") and not r.get("review_error"):
                r["review_error"] = "The app was closed during the review."
            computer = s["judge"] != "human"
            s["stopped"] = computer and not s["result"] and s["status"] != "ended"
            GAMES[gid] = Game(s, restore(s), sync=computer)
        return GAMES[gid]


def fresh(judge=None):
    """The models chosen in Setup right now, or the scripted pieces in practice mode."""
    return Live(judge=judge) if BACKEND.name == "live" else BACKEND


def restore(s):
    """A saved game keeps the models it was started with."""
    if BACKEND.name != "live":
        return BACKEND
    return Live(setup=s["setup"]) if s.get("setup") else Live(**(s.get("models") or {}))


def begin(g):
    """White starts thinking; in a computer game the model also takes its turns."""
    if g.s["judge"] == "human":
        return g.go()
    t = RUNNING.get(g.s["id"])
    if t and t.is_alive():
        raise IllegalMove("The last call is still finishing. Try again in a few seconds.")
    g.s["stopped"] = False
    RUNNING[g.s["id"]] = seat.start(g)


def setup():
    """What still has to be done before a real game can start."""
    if sandbox.problem():  # perhaps it was fixed meanwhile
        sandbox.problem.cache_clear()
    s = settings.view()
    s.update(system={"darwin": "mac", "linux": "linux"}.get(sys.platform, sys.platform), practice=BACKEND.name != "live",
             locked=sandbox.problem(), claude=bool(shutil.which("claude")), codex=providers.codex_ready(), sharing=cloud.view(), seats=SEATS, output=settings.output(), data=store.DATA)
    have = {c["id"]: s["claude"] if c["kind"] == "claude-code" else s["codex"] if c["kind"] == "codex" else bool(c["url"]) and (c["has_key"] or not c["needs_key"])
            for c in s["connections"]}
    for c in s["connections"]:
        c["ready"] = have[c["id"]]
    s["ready"] = not s["locked"] and all(have[r["connection"]] for k, r in s["roles"].items() if k != "judge")
    return s


def home():
    return {
            "problems": problems(), "backend": BACKEND.name,
            "seats": SEATS + [x for x in [settings.label(settings.roles()["judge"])] if x not in SEATS], "board": store.leaderboard(), "provisional": PROVISIONAL, "app": APP, "custom_rules": rules.load() != rules.DEFAULT, "setup": setup()}


def pick_folder():
    """Let the player point at a folder in the Mac's own window. None = cancelled."""
    if sys.platform != "darwin":
        raise ValueError("Type the folder instead.")
    try:
        p = subprocess.run(["/usr/bin/osascript", "-e", "activate", "-e", 'POSIX path of (choose folder with prompt "Where should AI-chess save finished programs?")'],
                           capture_output=True, text=True, timeout=300, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return None
    return p.stdout.strip() or None


def past(most=200):
    """The newest saved games, for the list on the page."""
    d, out = os.path.join(store.DATA, "games"), []
    names = {p["id"]: p["title"] for p in problems()}
    for gid in sorted(os.listdir(d), reverse=True)[:most] if os.path.isdir(d) else []:
        s = store.read(os.path.join(d, gid, "state.json"), None)
        try:
            if not s or s["backend"] != BACKEND.name:
                continue
            r = s.get("result") or {}
            out.append({"id": s["id"], "title": names.get(s["problem"], s["problem"]), "player": s["player"], "human": s["judge"] == "human", "training": bool(s.get("training")),
                        "outcome": r.get("outcome"), "ended": s["status"] == "ended", "clarity": r.get("clarity"), "elo": r.get("elo_after"), "moves": len(s["moves"])})
        except (KeyError, TypeError, AttributeError):
            continue  # one damaged game must not hide the others
    return {"games": out}


def change_setup(path, b):
    if path == "/api/setup/connection":
        settings.set_connection(b.get("id"), b.get("url"), b.get("key"))
    elif path == "/api/setup/roles":
        settings.set_roles(b.get("roles") or {})
    elif path == "/api/setup/recommended":
        settings.reset_roles()
    elif path == "/api/setup/sharing":
        if b.get("on") not in (True, False):
            raise ValueError("Choose yes or no.")
        cloud.choose(b["on"])
    elif path == "/api/setup/delete-shared":
        left = cloud.delete_all()
        if left:
            raise ValueError("%d games could not be deleted. Try again later." % left)
    elif path == "/api/setup/models":
        try:
            return {"models": providers.models(settings.connection(str(b.get("id"))))}
        except providers.ProviderError as e:
            raise ValueError(str(e))
    elif path == "/api/setup/output":
        if b.get("pick"):
            b["folder"] = pick_folder()
        if b.get("folder") is not None:
            settings.set_output(str(b["folder"]))
    elif path == "/api/setup/test":
        try:
            providers.ask(settings.connection(str(b.get("id"))), str(b.get("model", "")), "You test a connection.", "Set ok to true.",
                          {"type": "object", "properties": {"ok": {"type": "boolean"}}, "required": ["ok"]})
        except providers.ProviderError as e:
            raise ValueError(str(e))
    else:
        raise ValueError("Unknown action.")
    return setup()


def learned(problem):
    """What the engine learned about one problem, and the training run if there is one."""
    if problem not in [p["id"] for p in problems()]:
        raise ValueError("Choose a problem.")
    models = train.pool()
    return {"report": book.report(problem, BACKEND.name), "run": train.RUN.view() if train.RUN else None, "practice": BACKEND.name == "mock",
            "pool": [settings.label({"connection": c, "model": m}) for c, m in models], "most": train.most_parallel(models)}


def _clean(x, keys):
    """What a player typed or pasted, without keys and without characters that no file can hold."""
    if isinstance(x, str):
        x = x.encode("utf-8", "replace").decode().replace("\0", "")
        for k in keys:
            x = x.replace(k, "(key removed)")
        return safe.hide(x)
    if isinstance(x, list):
        return [_clean(v, keys) for v in x]
    return {k: _clean(v, keys) for k, v in x.items()} if isinstance(x, dict) else x


def act(path, b):
    """Carry out one click. Returns what the page needs to show next."""
    if path != "/api/setup/connection":  # the only place where a key belongs
        b = _clean(b, settings.keys())
    b = {k: v for k, v in b.items() if v is None or isinstance(v, {"rules": dict, "roles": dict, "move": int}.get(k, object))}  # the wrong kind counts as missing
    if path == "/api/quit" and APP:
        threading.Timer(.5, Handler.srv.shutdown).start()
        return {}
    if path == "/api/rules":
        rules.save(b.get("rules") or {})
        return rules.view()
    if path == "/api/plan":
        try:
            if b.get("game"):  # the next goal starts from the files of that game
                before = get(str(b["game"]))
                if not before.own:
                    raise ValueError("That game is not on your own code.")
                b = dict(b, source=before.ws, own_files=True)
            else:
                b.pop("own_files", None)
            return project.plan(b, lambda *a: fresh().ask("advisor", *a)[0])
        except BackendError as e:
            raise ValueError(str(e))
    if path == "/api/train":
        if b.get("stop"):
            if train.RUN:
                train.RUN.stop()
        else:
            if BACKEND.name == "live" and sandbox.problem():
                raise ValueError("Setup is not finished: " + sandbox.problem())
            train.start(problem=str(b.get("problem")), games=b.get("games"), minutes=b.get("minutes"), cost=b.get("cost"), parallel=b.get("parallel"),
                        models=[m.strip() for m in str(b.get("models") or "").split(",") if m.strip()], mock=BACKEND.name == "mock")
        return learned(str(b.get("problem")))
    if path == "/api/project":
        try:
            before = get(str(b["game"])) if b.get("game") else None
            if before and not (before.own and before.s["result"]):
                raise ValueError("Finish the game on your own code first.")
            p = project.create(b, before)
        except sandbox.NoSandbox as e:
            raise ValueError(str(e))
        return {k: p[k] for k in ("id", "title", "before", "left_out", "files", "already_passes")}
    if path.startswith("/api/setup/"):
        return change_setup(path, b)
    if path in ("/api/end", "/api/restart"):  # the way out of any stuck game
        g = get(str(b.get("id")))
        if path == "/api/end" or not g.s["result"] and g.s["status"] != "ended":
            g = GAMES[g.s["id"]] = g.end()
        if path == "/api/end":
            return g.view()
        old = g.s
        if old["problem"] not in [p["id"] for p in problems()]:
            raise IllegalMove("This problem no longer exists.")
        human, custom = old["judge"] == "human", None if g.custom == rules.DEFAULT else g.custom
        who = {} if human else {"judge": "computer", "sync": True}
        g = Game.new(fresh() if human else restore(old), player=old["player"], problem=old["problem"], custom=custom, **who)
        g.s["style"] = old["style"]
        GAMES[g.s["id"]] = g
        begin(g)
        return g.view()
    if path == "/api/new":
        name = re.sub(r"[^\w .'-]+", " ", str(b.get("player", ""))).strip()[:30] or "you"
        model = b.get("model")
        own = settings.roles()["judge"]
        if model and model not in SEATS + [settings.label(own)]:
            raise IllegalMove("Choose a model from the list.")
        if BACKEND.name == "live" and sandbox.problem():
            raise IllegalMove("Setup is not finished: " + sandbox.problem())
        level = b.get("level") if b.get("level") in ("beginner", "some", "expert") else "beginner"
        if b.get("problem") not in [p["id"] for p in problems()]:
            raise IllegalMove("Choose a problem.")
        mine = next((p for p in project.listed() if p["id"] == b["problem"]), None)
        # your own project keeps the rules it was prepared with; otherwise only Create uses your rules
        custom = mine.get("rules") or rules.DEFAULT if mine else rules.load() if b.get("custom") else rules.DEFAULT
        custom = None if custom == rules.DEFAULT else custom
        if model:  # models play under the same conditions as a new player
            g = Game.new(fresh(None if model == settings.label(own) else model), player="model:" + model, problem=b["problem"], judge="computer", sync=True, custom=custom)
        else:
            g = Game.new(fresh(), player=name, problem=b["problem"], level=level, custom=custom)
        GAMES[g.s["id"]] = g
        begin(g)
        return g.view()
    g = get(str(b.get("id")))
    text = str(b.get("comment", ""))[:2000]
    if g.s["judge"] != "human" and path not in ("/api/stop", "/api/retry", "/api/rewind", "/api/teach"):
        raise IllegalMove("The computer is playing this game. Stop it and rewind to take over.")
    if path == "/api/answer":
        g.answer(str(b.get("answer", ""))[:2000], comment=text)
    elif path == "/api/confused":
        g.confused(text)
    elif path == "/api/rate":
        g.rate(b.get("rating"), text, str(b.get("next_piece", "")))
    elif path == "/api/recap":
        g.recap(str(b.get("text", ""))[:3000])
    elif path == "/api/stop":
        if g.s["judge"] == "human" or g.s["status"] == "ended":
            raise IllegalMove("Only running computer games can be stopped.")
        g.s["stopped"] = True
        g.log("game", "stopped by the viewer")
        g.save()
    elif path == "/api/approve":
        g.approve(bool(b.get("ok")), text, b.get("met"))
    elif path == "/api/teach":
        n = b.get("move")
        try:
            g.teach(str(b.get("question", "")).strip()[:500], n if type(n) is int and 0 < n <= len(g.s["moves"]) else None)
        except BackendError as e:
            raise IllegalMove("The teacher did not answer: %s" % e)
    elif path == "/api/feedback":
        g.feedback(b.get("helped"), b.get("wasted"), str(b.get("text", ""))[:300])
    elif path == "/api/hint":
        g.hint()
    elif path == "/api/retry":
        with g.lock:
            if g.s["status"] != "error" and not g.s["stopped"] or g.s["status"] == "ended":
                raise IllegalMove("Nothing to retry.")
            if g.s["status"] == "error" and g.s["judge"] == "human":
                g.s["status"] = "thinking"
            if BACKEND.name == "live":  # the player may have repaired the setup or chosen another model meanwhile
                old = g.s.get("setup") or {}
                now = Live(setup=dict(settings.roles(), **({"judge": old["judge"]} if old.get("judge") else {})))  # who sits in your seat stays the same
                if now.setup != old:
                    g.backend = now
                    g.s.update(setup=now.setup, models=now.models, mixed=True)
        begin(g)
    elif path == "/api/rewind":
        with g.lock:
            computer = g.s["judge"] != "human"
            if g.s["status"] == "thinking" and not g.s["stopped"]:
                raise IllegalMove("Wait until White has moved.")
            if computer and not g.s["stopped"] and not g.s["result"] and g.s["status"] != "ended":
                raise IllegalMove("Stop the game first.")
            name = re.sub(r"[^\w .'-]+", " ", str(b.get("player", ""))).strip()[:30] or "you"
            g = g.rewind(int(b.get("move") or 0), takeover=name if computer else None, why=str(b.get("why", "")))
        GAMES[g.s["id"]] = g
        begin(g)
    else:
        raise IllegalMove("Unknown action.")
    return g.view()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def reply(self, code, body, kind="application/json"):
        body = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)

    def local(self):
        """Refuse requests that other websites make through the browser."""
        hosts = ("127.0.0.1:%d" % PORT, "localhost:%d" % PORT)
        origin = self.headers.get("Origin")
        return self.headers.get("Host") in hosts and (origin is None or origin in ["http://" + h for h in hosts])

    def handle_safely(self, fn):
        if not self.local():
            return self.reply(403, {"error": "Local use only."})
        try:
            self.reply(200, fn())
        except RecursionError:
            self.reply(400, {"error": "That is too deeply nested."})
        except (IllegalMove, ValueError) as e:
            self.reply(400, {"error": str(e)})
        except ConnectionError:
            pass
        except Exception as e:
            self.reply(500, {"error": "Your disk is full. Make some space, then try again." if getattr(e, "errno", 0) == 28 else "Something unexpected went wrong. Your game is saved, so try again. (%r)" % e})

    def do_GET(self):
        try:
            self.answer_get()
        except ConnectionError:
            pass
        except Exception as e:  # for example a saved game that someone edited by hand
            self.reply(500, {"error": "This could not be read. (%r)" % e})

    def answer_get(self):
        path, _, q = self.path.partition("?")
        page = {"/": ("index.html", "text/html"), "/style.css": ("style.css", "text/css"),
                "/icon.svg": ("icon.svg", "image/svg+xml"), "/app.js": ("app.js", "text/javascript"), "/fun.js": ("fun.js", "text/javascript"),
                "/demo.js": ("demo.js", "text/javascript"), "/demo.json": ("demo.json", "application/json")}.get(path)
        if page and self.local():
            with open(os.path.join(ROOT, "web", page[0]), "rb") as f:
                return self.reply(200, f.read(), page[1])
        if path == "/api/setup":
            return self.handle_safely(setup)
        if path == "/api/files":
            v = {k: x[0] for k, x in urllib.parse.parse_qs(q).items()}
            return self.handle_safely(lambda: get(v.get("id")).files(int(v["move"]) if v.get("move") else None, v.get("file")))
        if path == "/api/home":
            return self.handle_safely(home)
        if path == "/api/export" and self.local():
            import share
            try:
                return self.reply(200, json.dumps(share.bundle([get(q.replace("id=", "")).s["id"]]), indent=1,
                                                  ensure_ascii=False).encode("utf-8", "replace"))
            except IllegalMove as e:
                return self.reply(400, {"error": str(e)})
        if path == "/api/engine":
            return self.handle_safely(lambda: learned(urllib.parse.parse_qs(q).get("problem", [""])[0]))
        if path == "/api/games":
            return self.handle_safely(past)
        if path == "/api/card":
            import share
            return self.handle_safely(lambda: share.card(get(q.replace("id=", "")).s["id"]))
        if path == "/api/rules":
            return self.handle_safely(lambda: rules.view())
        if path == "/api/patch" and self.local():
            try:
                g = get(q.replace("id=", ""))
                return self.reply(200, g.changes(full=True).encode("utf-8", "surrogateescape"), "text/plain")
            except IllegalMove as e:
                return self.reply(400, {"error": str(e)})
        if path == "/api/transcript" and self.local():
            try:
                return self.reply(200, get(q.replace("id=", "")).transcript().encode("utf-8", "replace"), "text/plain")
            except IllegalMove as e:
                return self.reply(400, {"error": str(e)})
        if path == "/api/state":
            return self.handle_safely(lambda: get(q.replace("id=", "")).view())
        self.reply(404, {"error": "Not found"})

    def do_POST(self):
        if "application/json" not in (self.headers.get("Content-Type") or ""):
            return self.reply(415, {"error": "JSON only"})
        n = self.headers.get("Content-Length") or "0"
        if not n.isdigit() or int(n) > 200_000:
            self.close_connection = True
            return self.reply(413, {"error": "That text is too long."})
        raw = self.rfile.read(int(n))

        def run():
            b = json.loads(raw)
            if not isinstance(b, dict):
                raise ValueError("Send one JSON object.")
            return act(self.path, b)
        self.handle_safely(run)


def running(port):
    """Is the Mac app already open on this port?"""
    try:
        with urllib.request.urlopen("http://127.0.0.1:%d/api/home" % port, timeout=2) as r:
            return json.loads(r.read(5_000_000)).get("app") is True
    except (OSError, ValueError):
        return False


def _private():
    """Games saved by older versions could be read by other people on this computer."""
    with contextlib.suppress(OSError):
        os.makedirs(store.DATA, exist_ok=True)
        os.chmod(store.DATA, 0o700)


def serve(backend, port, open_browser=False, app=False):
    """Run the game until Ctrl+C, or until Quit in the Mac app."""
    global BACKEND, PORT, APP
    BACKEND, APP = backend, app
    _private()
    if app:
        for p in range(port, port + 20):
            if running(p):
                return webbrowser.open("http://localhost:%d" % p)
    for PORT in range(port, port + 20):  # take the next free port if another program uses this one
        try:
            with socket.create_connection(("127.0.0.1", PORT), .2):
                continue
        except OSError:
            pass
        try:
            srv = Handler.srv = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
            break
        except OSError:
            continue
    else:
        raise SystemExit("Ports %d to %d are all in use. Try --port 9000." % (port, port + 19))
    print("AI-chess is running at http://localhost:%d  (Ctrl+C stops it)" % PORT, flush=True)
    if open_browser:
        webbrowser.open("http://localhost:%d" % PORT)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
