"""The phone version: the same game, running inside a web page or app. There is no server and there are no threads.

A page cannot wait for the internet or for a program in the middle of a Python function. So every request is tried
from the start: when it needs something, all its changes are undone, the page fetches the answer, and the request
runs again with the answers it has so far. Only a request that reaches its end changes the saved game."""
import base64
import contextlib
import io
import json
import os
import re
import shlex
import shutil
import urllib.parse

DATA = os.environ["AICHESS_DATA"]
os.makedirs(DATA, exist_ok=True)

from aichess import book, checker, cloud, game, pieces, project, prompts, providers, rules, safe, sandbox, server, settings, store  # noqa: E402, prompts
from aichess.backend import Live, Mock  # noqa: E402

UNDO = os.path.join(os.path.dirname(DATA), "undo")
SHELL = "python3 FILE, python3 -c CODE, python3 -m MODULE, ls, cat, head, tail, wc and grep"
answers, position, job_id, shown = [], 0, "", None


class Need(BaseException):
    """Something the page must do first. Not an Exception, so that no ordinary handler swallows it."""
    def __init__(self, what):
        self.what = what


def need(what):
    global position
    if position >= len(answers):
        raise Need(what)
    position += 1
    return answers[position - 1]


# ---------- the internet
def send(url, data, headers):
    headers = {k: v for k, v in headers.items() if k != "User-Agent"}
    if "x-api-key" in headers:
        headers["anthropic-dangerous-direct-browser-access"] = "true"  # Anthropic's switch for calls from a page with the user's own key
    r = need({"do": "http", "url": url, "headers": headers, "body": data.decode() if data else None})
    if r.get("error"):
        raise OSError(r["error"])
    return r["status"], r["text"].encode()


# ---------- commands: a few simple ones here, Python in a separate locked page
def parse(command):
    """Split into simple commands, or raise ValueError."""
    m = re.fullmatch(r"\s*python3?\s+-\s*<<\s*(['\"]?)(\w+)\1\n(.*?)\n\2\s*", command, re.S)
    if m:
        return [["python3", "-c", m.group(3)]]
    lex = shlex.shlex(command, posix=True, punctuation_chars=True)
    lex.whitespace_split, lex.commenters = True, ""
    out = [[]]
    for t in lex:
        if t in ("&&", ";"):
            out.append([])
        elif t and set(t) <= set("();<>|&"):
            raise ValueError("on a phone the queen can run only: %s, joined with && if needed. No pipes or redirects" % SHELL)
        else:
            out[-1].append(t)
    for w in out:
        if not w or w[0] not in ("python3", "python", "ls", "cat", "head", "tail", "wc", "grep", "pwd", "echo", "true"):
            raise ValueError("on a phone the queen can run only: " + SHELL)
        if w[0].startswith("python") and len(w) < 2:
            raise ValueError("python3 needs a file or -c")
    return out


def simple(w, folder):
    """ls, cat and friends. Returns (exit code, text)."""
    name, opts, rest = w[0], [x for x in w[1:] if x.startswith("-") and len(x) > 1], [x for x in w[1:] if not x.startswith("-") or len(x) == 1]
    if name == "echo":
        return 0, " ".join(w[1:]) + "\n"
    if name == "pwd":
        return 0, "/work\n"
    if name == "ls":
        return 0, "\n".join(safe.names(folder)) + "\n"
    if name == "true":
        return 0, ""
    count = 10
    if name in ("head", "tail"):
        if "-n" in opts and rest:
            count = int(rest.pop(0))
        for o in opts:
            if re.fullmatch(r"-n?\d+", o):
                count = int(re.sub(r"\D", "", o))
    if name == "grep":
        if not rest:
            return 2, "grep: no pattern\n"
        rx = re.compile(rest.pop(0), re.I if any("i" in o for o in opts) else 0)
    if not rest:
        return 2, "%s: name a file\n" % name
    out, code = "", 1 if name == "grep" else 0
    for f in rest:
        lines = safe.text(folder, f).splitlines()
        if name == "wc":
            out += "%d %s\n" % (len(lines), f)
        elif name == "grep":
            hits = [(i, x) for i, x in enumerate(lines, 1) if rx.search(x)]
            code = 0 if hits else code
            out += "%d\n" % len(hits) if any("c" in o for o in opts) else "".join("%d:%s\n" % h if any("n" in o for o in opts) else h[1] + "\n" for h in hits)
        else:
            out += "\n".join(lines[:count] if name == "head" else lines[-count:] if name == "tail" else lines) + "\n"
    return code, out


def python(w, folder, timeout):
    files = {n: base64.b64encode(safe.data(folder, n)).decode() for n in safe.names(folder)}
    r = need({"do": "run", "args": w[1:], "files": files, "limit": timeout})
    for n in r["gone"]:
        with contextlib.suppress(OSError, ValueError):
            safe.remove(folder, n)
    for n, b in r["files"].items():
        safe.put(folder, n, base64.b64decode(b))
    return r["code"], r["out"]


def run(argv, folder, timeout=30, reach=None):
    todo = parse(argv[2]) if argv[0] == "/bin/bash" else [argv[1:] if argv[0] == "/usr/bin/env" else argv]
    text, code = "", 0
    for w in todo:
        code, more = python(w, folder, timeout) if w[0].startswith("python") else simple(w, folder)
        text += more
        if code:
            break
    return code, text[-sandbox.KEEP:]


# ---------- fit the game to the phone
class Pocket(game.Game):
    def _bg(self, fn, wait=False):
        """Things that may come later (grades, the review) are picked up by todo()."""
        if wait:
            fn()

    def _final_run(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            try:
                code = checker.judge(game.problem_dir(self.s["problem"]), self.ws)
            except Exception as e:
                code = 3
                print(repr(e))
        text, extra = out.getvalue(), self.custom["king_checks"]
        if extra and code == 0:
            fine, more, _ = project.run_checks(self.ws, extra, self.start_files, self.protected)
            code, text = 0 if fine else 1, text + more
        return code, text


def _allowed(old):
    def argv(r, command):
        parse(command)
        return old(r, command)
    return argv


providers.send = send
sandbox.run = checker.run = run
sandbox.problem = lambda: None
sandbox.python = checker.python = lambda: "python3"
server.Game = game.Game = Pocket
game.new_id = lambda: job_id
rules.argv = _allowed(rules.argv)
cloud.collector = lambda: {"url": "", "contact": ""}
PHONE_QUEEN = ("# You are the queen\n\nGive ONE simple command. This is a phone: only %s exist, joined with && if needed. No pipes, redirects or "
                         "installs. 30 second limit; a phone is slow, so keep it light." % SHELL)
desk = prompts.original
prompts.original = lambda part: PHONE_QUEEN if part == "queen" else desk(part)
full = rules.clean


def _clean(b):
    r = full(b)
    for c in r["king_checks"]:
        parse(c)  # a check that cannot run here would end every game
    return r


rules.clean = _clean
for c in ("claude-code", "codex", "ollama", "lmstudio"):  # these need a computer
    del settings.CONNECTIONS[c]
settings.CONNECTIONS["other"]["name"] = "Another OpenAI-compatible service (https)"
settings.HOME_CONNECTION = "anthropic"
if os.environ.get("AICHESS_FORGET"):  # in a browser, other pages of the same publisher could read what is saved: keys stay in memory only
    keys, load_all, save_all = {}, settings.load, settings.save

    def _load():
        s = load_all()
        for c, k in keys.items():
            s["connections"].setdefault(c, {})["key"] = k
        return s

    def _save(s):
        keys.clear()
        keys.update({c: v["key"] for c, v in s["connections"].items() if v.get("key")})
        save_all(dict(s, connections={c: {k: x for k, x in v.items() if k != "key"} for c, v in s["connections"].items()}))

    settings.load, settings.save = _load, _save


def practice(on=None):
    if on is not None:
        s = settings.load()
        s["practice"] = bool(on)
        settings.save(s)
    server.BACKEND = Mock() if settings.load().get("practice") else Live()


practice()


# ---------- requests
def route(path, b):
    path, _, q = path.partition("?")
    v = {k: x[0] for k, x in urllib.parse.parse_qs(q).items()}
    if b is not None:
        if path == "/api/practice":
            practice(b.get("on"))
            return {}
        if path == "/api/clean":  # finished games take space: 1 to 2 MB each
            keep, gone = str(b.get("keep") or ""), 0
            for g in games() - {keep}:
                s = store.read(os.path.join(DATA, "games", g, "state.json"), None)
                if not s or s.get("result"):
                    shutil.rmtree(os.path.join(DATA, "games", g), ignore_errors=True)
                    gone += 1
            return {"deleted": gone}
        if path in ("/api/project", "/api/plan", "/api/train") or path == "/api/new" and b.get("model"):
            raise ValueError("That works only in the computer version.")
        return server.act(path, b)
    if path == "/api/state":
        return server.get(v.get("id")).view()
    if path == "/api/home":
        return dict(server.home(), phone=True)
    if path == "/api/setup":
        return dict(server.setup(), phone=True, games=len(games()))
    if path == "/api/engine":
        return {"report": book.report(v.get("problem", ""), server.BACKEND.name), "run": None, "practice": server.BACKEND.name == "mock", "pool": [], "most": 1}
    if path == "/api/games":
        return server.past()
    if path == "/api/card":
        import share
        return share.card(server.get(v.get("id")).s["id"])
    if path == "/api/rules":
        return rules.view()
    if path == "/api/files":
        return server.get(v.get("id")).files(int(v["move"]) if v.get("move") else None, v.get("file"))
    if path == "/api/transcript":
        return server.get(v.get("id")).transcript()
    if path == "/api/export":
        import share
        return json.dumps(share.bundle([server.get(v.get("id")).s["id"]]), indent=1, ensure_ascii=False)
    raise ValueError("Unknown action.")


def later(kind, gid, n):
    g = server.get(gid)
    if kind == "advise" and n <= len(g.s["moves"]) and not g.s["moves"][n - 1].get("advice"):
        g._advise(g.s["moves"][n - 1])
    if kind == "review" and g.s["recap"] is not None and not g.s["result"].get("review"):
        g._review()
    return g.view()


def todo(gid):
    try:
        s = server.get(gid).s
    except game.IllegalMove:
        return []
    out = [{"kind": "advise", "id": gid, "n": m["n"]} for m in s["moves"] if "progress" in m and not m.get("advice")]
    if s["result"] and s["recap"] is not None and not s["result"].get("review") and not s["result"].get("review_error"):
        out.append({"kind": "review", "id": gid, "n": 0})
    return out


def games():
    d = os.path.join(DATA, "games")
    return set(os.listdir(d)) if os.path.isdir(d) else set()


def remember(gid):
    shutil.rmtree(UNDO, ignore_errors=True)
    os.makedirs(UNDO)
    for n in os.listdir(DATA):
        if os.path.isfile(os.path.join(DATA, n)):
            shutil.copy2(os.path.join(DATA, n), UNDO)
    if gid in games():
        shutil.copytree(os.path.join(DATA, "games", gid), os.path.join(UNDO, "game"), symlinks=True)
    return games()


def undo(gid, had):
    for n in os.listdir(DATA):
        p = os.path.join(DATA, n)
        if os.path.isfile(p) and not os.path.exists(os.path.join(UNDO, n)):
            os.unlink(p)
    for n in os.listdir(UNDO):
        if n != "game":
            shutil.copy2(os.path.join(UNDO, n), DATA)
    for g in games() - had:
        shutil.rmtree(os.path.join(DATA, "games", g), ignore_errors=True)
    if gid in had:
        shutil.rmtree(os.path.join(DATA, "games", gid), ignore_errors=True)
        shutil.copytree(os.path.join(UNDO, "game"), os.path.join(DATA, "games", gid), symlinks=True)


def attempt(text):
    """One try at a request, as JSON in and out."""
    global answers, position, job_id
    r = json.loads(text)
    answers, position, job_id = r["answers"], 0, r["job"]
    b, server.GAMES = r.get("body"), {}
    changes = b is not None or r.get("later")
    gid = str((r.get("later") or b or {}).get("id") or "")
    if not re.fullmatch(r"[0-9a-f-]{10,40}", gid):
        gid = ""
    had = remember(gid) if changes else None
    try:
        x = r.get("later")
        out = later(x["kind"], x["id"], x["n"]) if x else route(r["path"], b)
        now = out.get("id") if isinstance(out, dict) else ""
        server.GAMES = {}
        return json.dumps({"ok": out, "todo": todo(now) if now and "moves" in out else [], "changed": bool(changes)})
    except Need as n:
        view = None
        if changes and not r.get("later"):
            g = server.GAMES.get(job_id) or server.GAMES.get(gid)
            view = g.view() if g else None
            if view and view["status"] not in ("thinking",):
                view["status"] = "thinking"
            undo(gid, had)
        elif changes:
            undo(gid, had)
        return json.dumps({"need": n.what, "view": view})
    except Exception as e:
        if changes:
            undo(gid, had)
        return json.dumps({"error": str(e) if isinstance(e, (game.IllegalMove, ValueError)) else "The game engine had a problem: %r" % e})
