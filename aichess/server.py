"""Local web app. Only this computer can reach it (127.0.0.1)."""
import json
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import store
from .config import ROOT
from .game import Game, IllegalMove

GAMES, BACKEND, PORT = {}, None, 8765
START = {"beginner": 600, "some": 1000, "expert": 1400}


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
            if s["status"] == "thinking":
                s.update(status="error", error="The app was closed while White was thinking.")
            GAMES[gid] = Game(s, BACKEND)
        return GAMES[gid]


def act(path, b):
    if path == "/api/new":
        name = re.sub(r"\s+", " ", str(b.get("player", ""))).strip()[:30] or "you"
        if b.get("problem") not in [p["id"] for p in problems()]:
            raise IllegalMove("Choose a problem.")
        with store.LOCK:
            d = store.read(store.path("players.json"), {})
            if name not in d:
                d[name] = {"elo": START.get(b.get("level"), 600), "history": []}
                store.write(store.path("players.json"), d)
        g = Game.new(BACKEND, player=name, problem=b["problem"])
        GAMES[g.s["id"]] = g
        g.go()
        return g.view()
    g = get(b.get("id"))
    text = str(b.get("comment", ""))[:2000]
    if path == "/api/answer":
        g.answer(str(b.get("answer", ""))[:2000], comment=text)
    elif path == "/api/confused":
        g.confused(text)
    elif path == "/api/rate":
        g.rate(b.get("rating"), text, bool(b.get("king")))
    elif path == "/api/approve":
        g.approve(bool(b.get("ok")), text)
    elif path == "/api/hint":
        g.hint()
    elif path == "/api/retry":
        with g.lock:
            if g.s["status"] != "error":
                raise IllegalMove("Nothing to retry.")
            g.s["status"] = "thinking"
        g.go()
    elif path == "/api/rewind":
        with g.lock:
            if g.s["status"] == "thinking":
                raise IllegalMove("Wait until White has moved.")
            g = g.rewind(int(b.get("move", 0)))
        GAMES[g.s["id"]] = g
        g.go()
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
        if path == "/" and self.local():
            with open(os.path.join(ROOT, "web", "index.html"), "rb") as f:
                return self.reply(200, f.read(), "text/html")
        if path == "/api/home":
            return self.handle_safely(lambda: {
                "problems": problems(), "backend": BACKEND.name,
                "players": {k: v["elo"] for k, v in store.read(store.path("players.json"), {}).items()},
                "lines": store.best_lines("titanic", 5)})
        if path == "/api/state":
            return self.handle_safely(lambda: get(q.replace("id=", "")).view())
        self.reply(404, {"error": "Not found"})

    def do_POST(self):
        if "application/json" not in (self.headers.get("Content-Type") or ""):
            return self.reply(415, {"error": "JSON only"})
        n = min(int(self.headers.get("Content-Length") or 0), 20000)
        raw = self.rfile.read(n)
        self.handle_safely(lambda: act(self.path, json.loads(raw)))


def serve(backend, port):
    global BACKEND, PORT
    BACKEND, PORT = backend, port
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print("AI-chess is running at http://localhost:%d  (Ctrl+C stops it)" % port, flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
