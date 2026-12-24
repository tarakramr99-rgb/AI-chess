"""Turn your own code into a game. The game works on a copy; your project is never changed."""
import difflib
import fnmatch
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import urllib.parse
import uuid

from . import prompts, rules, safe, sandbox, settings, store
from .config import DATA

MOST_FILES, MOST_BYTES, BIGGEST = 3000, 20_000_000, 1_000_000
SECRET = (".env", ".env.*", "*.pem", "*.key", "*.p12", "*.pfx", "id_rsa*", "id_dsa*", "id_ecdsa*", "id_ed25519*", ".netrc", ".npmrc", ".pypirc",
          "credentials", "credentials.*", "secrets.*", "*.sqlite", "*.sqlite3", ".git-credentials", ".htpasswd")
GIT = ["git", "-c", "core.fsmonitor=false", "-c", "core.hooksPath=/dev/null", "-c", "core.symlinks=false"]


def folder(pid):
    return os.path.join(DATA, "projects", pid)


def base(pid):
    """The files as they were before the first game on this project."""
    d = os.path.join(folder(pid), "base")
    return d if os.path.isdir(d) else os.path.join(folder(pid), "public")


def listed():
    d, out = os.path.join(DATA, "projects"), []
    for n in sorted(os.listdir(d), reverse=True) if os.path.isdir(d) else []:
        p = store.read(os.path.join(d, n, "problem.json"), None)
        if isinstance(p, dict) and not {"id", "title", "elo", "goal", "checks", "protected", "before", "left_out", "files", "already_passes", "statement", "tools"} - set(p):
            out.append(p)  # one damaged project must not hide the others
    return out


def _git(args, timeout, **env):
    if not shutil.which("git"):
        raise ValueError("Git is not installed. Use a folder instead of a link, or install Git.")
    try:
        return subprocess.run(GIT + args, capture_output=True, timeout=timeout, stdin=subprocess.DEVNULL, env=dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_NO_LAZY_FETCH="1", **env))
    except subprocess.TimeoutExpired:
        raise ValueError("Git took too long.")


def _clone(url, to):
    u = urllib.parse.urlsplit(url)
    if u.scheme != "https" or not u.hostname or u.username or u.password or not url.isprintable() or " " in url:
        raise ValueError("Use a link that starts with https://, without a password in it, or a folder on this computer.")
    args = ["-c", "protocol.allow=never", "-c", "protocol.https.allow=always", "clone", "-q", "--depth", "1", "--no-recurse-submodules", "--template=", "--", url, to]
    p = _git(args, 180)
    if p.returncode and b"transport 'ssh' not allowed" in p.stderr:  # your Git settings turn https links into ssh links
        p = _git(args, 180, GIT_CONFIG_GLOBAL="/dev/null")
    if p.returncode:
        raise ValueError("Git could not copy that repository: " + p.stderr.decode("utf-8", "replace").strip()[-300:])


def _candidates(src):
    """Files Git knows about or would add; without Git, every file."""
    p = _git(["-C", src, "ls-files", "-co", "--exclude-standard", "-z"], 60) if shutil.which("git") else None
    if p and p.returncode == 0:
        found = sorted({n for n in p.stdout.decode("utf-8", "surrogateescape").split("\0") if n})
        found = [n for n in found if not safe.SKIP & set(n.split("/"))]
        if found:  # nothing: the folder itself is ignored by the repository around it
            return found
    return safe.names(src, MOST_FILES + 1, cut=True)


def _source(source, t):
    """The folder to work from, and a name for it. A link is cloned into `t` first; nothing given means a new, empty project."""
    if not source:
        src = os.path.join(t, "new")
        os.mkdir(src)
        return src, "new project"
    if "://" in source or source.startswith("git@"):
        src = os.path.join(t, "clone")
        _clone(source, src)
        return src, re.sub(r"\.git$", "", source.rstrip("/").rsplit("/", 1)[-1])
    src = os.path.realpath(os.path.expanduser(source))
    if not os.path.isdir(src):
        raise ValueError("That folder does not exist: " + source)
    if src in ("/", os.path.realpath(os.path.expanduser("~"))) or os.path.realpath(DATA).startswith(src + os.sep):
        raise ValueError("Choose one project folder, not a folder that holds everything.")
    if safe.private(src):
        raise ValueError("That is a system folder or a hidden folder, which may hold keys. Choose an ordinary project folder.")
    return src, os.path.basename(src)


T, L = {"type": "string"}, {"type": "array", "items": {"type": "string"}}
PLAN = {"type": "object", "properties": {"name": T, "goal": T, "points": L, "checks": L, "notes": T, "protected": L, "pawn_look": {"type": "boolean"},
        "ask_first": {"type": "array", "items": {"type": "string", "enum": list(rules.CAN_ASK)}}, "blocked": L, "repairs": {"type": "integer"}, "why": T}}
PLAN["required"] = list(PLAN["properties"])


def plan(b, ask):
    """Let a model suggest the setup of a game from the player's own words. The player sees and changes it before anything starts."""
    wish, source = str(b.get("wish") or "").strip()[:4000], str(b.get("source") or "").strip()[:500]
    if len(wish) < 8:
        raise ValueError("Say in a sentence or two what you want to build or fix.")
    store.path("projects", "x")
    with tempfile.TemporaryDirectory(dir=os.path.join(DATA, "projects"), prefix=".new-") as t:
        src, name = _source(source, t)
        copy = os.path.join(t, "copy")
        if source:
            _copy(src, copy, bool(b.get("own_files")))  # a game's own files are read without Git: a command may have changed its settings
        names, look = safe.names(copy) if source else [], ""
        for n in [n for n in names if re.fullmatch(r"(?i)claude\.md|agents\.md|readme(\.\w+)?|package\.json|pyproject\.toml|makefile|requirements\.txt", n)][:4]:
            look += "\n--- %s\n%s" % (n, safe.text(copy, n)[:2500])
    p = ask(prompts.build("builder", rules.load()["prompts"]),
            "THE USER WANTS\n%s\n\nPROJECT: %s\nFILES (%d): %s\n%s" % (wish, name if source else "new, no files yet", len(names), ", ".join(names[:250]), look), PLAN)
    short = lambda v, n: [" ".join(x.split())[:200] for x in v if x.strip()][:n]
    mine = rules.load()  # your own rules stay; the plan may only add to them
    r = rules.clean(dict(mine, pawn_look=mine["pawn_look"] or p["pawn_look"], ask_first=mine["ask_first"] + p["ask_first"], blocked=list(dict.fromkeys(mine["blocked"] + short(p["blocked"], 10)))[:40],
                         repairs=max(1, min(10, p["repairs"])) if mine["repairs"] == rules.DEFAULT["repairs"] else mine["repairs"]))
    return {"name": " ".join(p["name"].split())[:40], "goal": p["goal"].strip()[:300], "points": short(p["points"], 6), "checks": short(p["checks"], 3),
            "protected": short(p["protected"], 20), "notes": p["notes"].strip()[:1500], "rules": r, "why": p["why"].strip()[:400]}


def _copy(src, to, everything=False):
    """Copy normal files. Links, likely secrets and very large files stay behind. Returns what was left out. `everything` = a game's own files."""
    left, count, size = [], 0, 0
    os.makedirs(to)
    for n in safe.names(src, MOST_FILES + 1, cut=True) if everything else _candidates(src):
        if not everything and any(fnmatch.fnmatch(part.lower(), p) for part in n.split("/") for p in SECRET):
            left.append(n + " (may hold secrets)")
            continue
        try:
            content, mode = safe.data(src, n, MOST_BYTES), safe.mode(src, n)
        except safe.TooMuch as e:
            if everything:
                raise ValueError("This project is too large: %s." % e)
            left.append(n + " (larger than 1 MB)")
            continue
        except (OSError, ValueError):
            left.append(n + " (link or not readable)")
            continue
        if len(content) > BIGGEST and not everything:
            left.append(n + " (larger than 1 MB)")
            continue
        if not everything and safe.KEY.search(content.decode("utf-8", "replace")):
            left.append(n + " (holds a key)")
            continue
        count, size = count + 1, size + len(content)
        if count > MOST_FILES or size > MOST_BYTES:
            raise ValueError("This project is too large: at most %d files and %d MB. Try one part of it." % (MOST_FILES, MOST_BYTES // 1_000_000))
        safe.put(to, n, content, mode)
    if not count:
        raise ValueError("No usable files were found there.")
    return left


def reach(tools):
    """What the locked folder may use besides the system: programs, and one Python environment, all read-only."""
    r = {"read": [], "path": ["/opt/homebrew/bin", "/usr/local/bin"] if sys.platform == "darwin" else []}
    if tools:
        r["read"].append(tools)
        r["path"].insert(0, os.path.join(tools, "bin"))
        with open(os.path.join(tools, "pyvenv.cfg"), encoding="utf-8") as f:
            home = re.search(r"^home\s*=\s*(.+)$", f.read(), re.M)
        base = os.path.dirname(os.path.realpath(home.group(1).strip())) if home else ""
        if base.startswith(os.path.expanduser("~") + os.sep) and os.path.isdir(os.path.join(base, "lib")) and os.path.isdir(os.path.join(base, "bin")) \
                and any(x.startswith("python") for x in os.listdir(os.path.join(base, "lib"))):
            r["read"].append(base)  # Python itself, when it is installed in the home folder
    return r


def _tools(path):
    if not path.strip():
        return ""
    p = os.path.realpath(os.path.expanduser(path.strip()))
    if not os.path.isfile(os.path.join(p, "pyvenv.cfg")):
        raise ValueError("That is not a Python environment: it has no pyvenv.cfg file.")
    return p


def tree(ws, cache={}):
    """One code for the content of all files."""
    h = hashlib.sha256()
    for n in safe.names(ws, cut=True):
        try:
            st = os.stat(os.path.join(ws, n))
            key = (ws, n)
            sign = (st.st_mtime_ns, st.st_size, st.st_ino)
            if cache.get(key, (None,))[0] != sign:
                cache[key] = (sign, hashlib.sha256(safe.data(ws, n)).hexdigest())
            h.update(("%s\0%s\0" % (n, cache[key][1])).encode("utf-8", "surrogateescape"))
        except (OSError, ValueError):
            pass
    return h.hexdigest()


def run_checks(ws, checks, original=None, protected=(), tools="", limit=120):
    """Run commands in a fresh copy, with protected files as they were at the start. Returns (all fine, text, exit codes)."""
    ok, out, codes = True, [], []
    for c in checks:
        with tempfile.TemporaryDirectory() as t:
            t = os.path.join(os.path.realpath(t), "copy")
            os.mkdir(t)
            for n in safe.names(ws):
                if not rules.matches(n, protected):
                    safe.put(t, n, safe.data(ws, n), safe.mode(ws, n))
            for n in safe.names(original) if original else []:
                if rules.matches(n, protected):
                    safe.put(t, n, safe.data(original, n), safe.mode(original, n))
            code, text = sandbox.run(["/bin/bash", "-c", c], t, limit, reach(tools))
        codes.append(code)
        ok = ok and code == 0
        out.append("%s  %s" % ("PASS" if code == 0 else "FAIL", c) + ("" if code == 0 else " (exit %d)\n%s" % (code, text[-1800:])))
    return ok, "\n".join(out), codes


def create(b, game=None):
    """Make a game from a link or folder, or go on from a finished `game` with a new goal. Returns its problem record."""
    text = lambda k, most: str(b.get(k) or "").strip()[:most]
    custom = rules.clean(b["rules"]) if b.get("rules") else game.custom if game else rules.load()
    source, goal, checks = game.ws if game else text("source", 500), text("goal", 3000), rules.lines(b.get("checks") or [], "Checks", 10)
    points = rules.lines(b.get("points") or [], "Points on your list", 12)
    protected = rules.lines(b.get("protected") or [], "Protected files")
    if not goal or not checks + points:
        raise ValueError("Fill in the goal, and at least one point for you to judge or one command.")
    tools, locked = _tools(game.problem["tools"] if game else text("tools", 500)), sandbox.problem()
    if locked:
        raise ValueError("Setup is not finished: " + locked)
    pid = "own-" + uuid.uuid4().hex[:10]
    store.path("projects", "x")
    with tempfile.TemporaryDirectory(dir=os.path.join(DATA, "projects"), prefix=".new-") as t:
        src, name = (source, game.problem["title"].split(":")[0]) if game else _source(source, t)
        if not source:
            with open(os.path.join(src, "README.md"), "w", encoding="utf-8") as f:
                f.write("# %s\n\n%s\n" % (text("name", 40) or "New project", goal))
        name = text("name", 40) or name
        made = os.path.join(t, "made")
        left = _copy(src, os.path.join(made, "public"), bool(game))
        pub = os.path.join(made, "public")
        if game:  # the patch must hold every change since the very first game
            shutil.copytree(base(game.problem["id"]), os.path.join(made, "base"))
        ok, before, codes = run_checks(pub, checks, pub, rules.Protected(protected, safe.names(pub)), tools)
        for c, code in zip(checks, codes):
            if code in (126, 127):
                raise ValueError('The check "%s" cannot start in the locked folder, so it could never pass.\n%s' % (c, before[-600:]))
        p = {"id": pid, "own": True, "title": "%s: %s" % (name[:40], goal.splitlines()[0][:60]), "elo": 800, "source": "your own project",
             "statement": "Work on the user's own existing project, a copy of which is in the workspace. GOAL: %s\nChange as little as possible and keep the "
                          "project's own style. Stop at this goal; do not go beyond it.\n%s%s%s%s" % (
                              goal, "In the final run the user personally confirms each of these points:\n%s\n" % "\n".join("- " + x for x in points) if points else "",
                              "The final run executes these commands, and all must exit with 0:\n%s\n" % "\n".join("- " + c for c in checks) if checks else "", "These existing files are protected and cannot be changed (new files are allowed): %s\n" % ", ".join(protected) if protected else "", "Before the game the commands gave:\n" + before[-3000:] if checks else "") + (
                              "\nThe real project also has these files, which are not in this copy. Never create or need them: %s\n" % ", ".join(left[:40]) if left else ""),
             "goal": goal, "checks": checks, "points": points, "rules": custom, "notes": text("notes", 3000), "protected": protected, "tools": tools, "private": bool(b.get("private")) or not settings.load()["sharing"].get("on"), "left_out": left[:200], "before": before[-4000:],
             "already_passes": ok and bool(checks), "files": len(safe.names(pub)), "reference_lines": []}
        store.write(os.path.join(made, "problem.json"), p)
        os.rename(made, folder(pid))
    return p


def patch(old, new, full=False, protected=(), start=None, left_out=()):
    """All changes as one patch, for `git apply`. `full` also carries pictures and other files that are not text (needs Git).

    Protected files are always taken from `start`, whatever a command did to them. A file counts as deleted only when it is really gone."""
    both, changed, missing = [set(safe.names(old)), set(safe.names(new))], [], []
    absent = {x.rsplit(" (", 1)[0] for x in left_out}
    for n in sorted(both[0] | both[1]):
        now = start if start and rules.matches(n, protected) else new
        try:
            a = (safe.data(old, n), safe.mode(old, n)) if n in both[0] else (None, None)
            b = (safe.data(now, n), safe.mode(now, n)) if now is start or n in both[1] else (None, None)
            if b[0] is None and not _gone(new, n) or n in absent:
                raise ValueError
        except (OSError, ValueError):
            missing.append(n)
            continue
        if a != b:
            changed.append((n, a, b))
    if full and changed and shutil.which("git"):
        with tempfile.TemporaryDirectory() as t:
            for side in ("a", "b"):
                os.mkdir(os.path.join(t, side))
            for n, a, b in changed:
                for side, (content, mode) in (("a", a), ("b", b)):
                    if content is not None:
                        safe.put(os.path.join(t, side), n, content, mode)
            p = subprocess.run(GIT + ["-c", "core.autocrlf=false", "-c", "core.attributesFile=/dev/null", "diff", "--no-index", "--no-prefix", "--binary", "--no-renames", "--no-color",
                                      "--no-ext-diff", "--no-textconv", "a", "b"], cwd=t, capture_output=True, timeout=120, stdin=subprocess.DEVNULL,
                               env={"PATH": os.environ.get("PATH", ""), "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1", "GIT_CEILING_DIRECTORIES": os.path.dirname(os.path.realpath(t))})
            if p.returncode == 1:  # 1 = there are differences
                return _note(missing) + p.stdout.decode("utf-8", "surrogateescape")
    out = []
    for n, a, b in changed:
        try:
            if b"\0" in (a[0] or b"") + (b[0] or b""):
                raise ValueError
            a, b = [None if x[0] is None else x[0].decode("utf-8") for x in (a, b)]
        except ValueError:
            missing.append(n)
            continue
        cut = lambda t: re.findall(r"[^\n]*\n|[^\n]+$", t or "")
        d = list(difflib.unified_diff(cut(a), cut(b), "/dev/null" if a is None else "a/" + n, "/dev/null" if b is None else "b/" + n))
        if not d:
            missing.append(n)
        out += [l if l.endswith("\n") else l + "\n\\ No newline at end of file\n" for l in d]
    return _note(missing) + "".join(out)


def _note(missing):
    return "Changed too, but not in this patch (a link, not text, empty, only its permission, or left out of the copy): %s\n\n" % ", ".join(map(ascii, missing)) if missing else ""


def _gone(ws, name):
    """True only if nothing readable or unreadable has this name any more. A folder in its place also means that the file is gone."""
    try:
        return stat.S_ISDIR(os.lstat(os.path.join(ws, name)).st_mode)
    except (FileNotFoundError, NotADirectoryError):
        return True
    except OSError:
        return False
