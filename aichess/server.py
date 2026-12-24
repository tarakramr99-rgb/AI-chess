"""Local web app. Only this computer can reach it (127.0.0.1)."""
import json
import os
import re
import shutil
import socket
import sys
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import cloud, providers, sandbox, seat, settings, store
from .backend import Live
from .config import PROVISIONAL, ROOT, SEATS
from .game import Game, IllegalMove

GAMES, BACKEND, PORT = {}, None, 8770
RUNNING = {}  # computer games: id -> thread


def problems():
    d = os.path.join(ROOT, "problems")
    out = []
    for n in sorted(os.listdir(d)):
        p = os.path.join(d, n, "problem.json")
        if os.path.isfile(p):
            j = json.load(open(p))
            out.append({k: j[k] for k in ("id", "title", "elo", "statement")})
    return out


def get(gid):
    if not re.fullmatch(r"[0-9a-f-]{10,40}", str(gid)):
        raise IllegalMove("Unknown game.")
    with store.LOCK:
        if gid not in GAMES:
            s = store.read(store.path("games", gid, "state.json"), None)
            if not s:
                raise IllegalMove("Unknown game.")
            if s["backend"] != BACKEND.name:
                raise IllegalMove("That game was played with the %s pieces." % s["backend"])
            for k, v in (("stopped", False), ("recap", None), ("direct", None), ("lessons", []), ("style", s["elo"])):
                s.setdefault(k, v)  # games saved by the first version
            if s["status"] == "thinking":
                if s["moves"] and s["moves"][-1]["piece"] == "king" and s["moves"][-1]["exit"] is None:
                    s["moves"].pop()
                s.update(status="error", error="The app was closed while White was thinking.")
            computer = s["judge"] != "human"
            s["stopped"] = computer and not s["result"]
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
             locked=sandbox.problem(), claude=bool(shutil.which("claude")), sharing=cloud.view(), seats=SEATS)
    have = {c["id"]: s["claude"] if c["kind"] == "claude-code" else bool(c["url"]) and (c["has_key"] or not c["needs_key"])
            for c in s["connections"]}
    for c in s["connections"]:
        c["ready"] = have[c["id"]]
    s["ready"] = not s["locked"] and all(have[r["connection"]] for k, r in s["roles"].items() if k != "judge")
    return s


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
    elif path == "/api/setup/test":
        try:
            providers.ask(settings.connection(b.get("id")), str(b.get("model", "")), "You test a connection.", "Set ok to true.",
                          {"type": "object", "properties": {"ok": {"type": "boolean"}}, "required": ["ok"]})
        except providers.ProviderError as e:
            raise ValueError(str(e))
    else:
        raise ValueError("Unknown action.")
    return setup()


def act(path, b):
    if path.startswith("/api/setup/"):
        return change_setup(path, b)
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
        if model:  # models play under the same conditions as a new player
            g = Game.new(fresh(None if model == settings.label(own) else model), player="model:" + model, problem=b["problem"], judge="computer", sync=True)
        else:
            g = Game.new(fresh(), player=name, problem=b["problem"], level=level)
        GAMES[g.s["id"]] = g
        begin(g)
        return g.view()
    g = get(b.get("id"))
    text = str(b.get("comment", ""))[:2000]
    if g.s["judge"] != "human" and path not in ("/api/stop", "/api/retry", "/api/rewind"):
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
        if g.s["judge"] == "human":
            raise IllegalMove("Only computer games can be stopped.")
        g.s["stopped"] = True
        g.log("game", "stopped by the viewer")
        g.save()
    elif path == "/api/approve":
        g.approve(bool(b.get("ok")), text)
    elif path == "/api/hint":
        g.hint()
    elif path == "/api/retry":
        with g.lock:
            if g.s["status"] != "error" and not g.s["stopped"]:
                raise IllegalMove("Nothing to retry.")
            if g.s["status"] == "error" and g.s["judge"] == "human":
                g.s["status"] = "thinking"
        begin(g)
    elif path == "/api/rewind":
        with g.lock:
            computer = g.s["judge"] != "human"
            if g.s["status"] == "thinking" and not g.s["stopped"]:
                raise IllegalMove("Wait until White has moved.")
            if computer and not g.s["stopped"] and not g.s["result"]:
                raise IllegalMove("Stop the game first.")
            name = re.sub(r"[^\w .'-]+", " ", str(b.get("player", ""))).strip()[:30] or "you"
            g = g.rewind(int(b.get("move", 0)), takeover=name if computer else None)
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
        except (IllegalMove, ValueError) as e:
            self.reply(400, {"error": str(e)})

    def do_GET(self):
        path, _, q = self.path.partition("?")
        page = {"/": ("index.html", "text/html"), "/style.css": ("style.css", "text/css"),
                "/icon.svg": ("icon.svg", "image/svg+xml"), "/app.js": ("app.js", "text/javascript")}.get(path)
        if page and self.local():
            with open(os.path.join(ROOT, "web", page[0]), "rb") as f:
                return self.reply(200, f.read(), page[1])
        if path == "/api/setup":
            return self.handle_safely(setup)
        if path == "/api/files":
            v = dict(p.partition("=")[::2] for p in q.split("&"))
            return self.handle_safely(lambda: get(v.get("id")).files(int(v["move"]) if v.get("move") else None))
        if path == "/api/home":
            return self.handle_safely(lambda: {
                "problems": problems(), "backend": BACKEND.name,
                "seats": SEATS + [x for x in [settings.label(settings.roles()["judge"])] if x not in SEATS], "board": store.leaderboard(), "provisional": PROVISIONAL, "setup": setup()})
        if path == "/api/export" and self.local():
            import share
            try:
                return self.reply(200, json.dumps(share.bundle([get(q.replace("id=", "")).s["id"]]), indent=1,
                                                  ensure_ascii=False).encode())
            except IllegalMove as e:
                return self.reply(400, {"error": str(e)})
        if path == "/api/transcript" and self.local():
            try:
                return self.reply(200, get(q.replace("id=", "")).transcript().encode(), "text/plain")
            except IllegalMove as e:
                return self.reply(400, {"error": str(e)})
        if path == "/api/state":
            return self.handle_safely(lambda: get(q.replace("id=", "")).view())
        self.reply(404, {"error": "Not found"})

    def do_POST(self):
        if "application/json" not in (self.headers.get("Content-Type") or ""):
            return self.reply(415, {"error": "JSON only"})
        n = min(int(self.headers.get("Content-Length") or 0), 20000)
        raw = self.rfile.read(n)
        self.handle_safely(lambda: act(self.path, json.loads(raw)))


def serve(backend, port, open_browser=False):
    global BACKEND, PORT
    BACKEND = backend
    for PORT in range(port, port + 20):  # take the next free port if another program uses this one
        try:
            with socket.create_connection(("127.0.0.1", PORT), .2):
                continue
        except OSError:
            pass
        try:
            srv = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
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
