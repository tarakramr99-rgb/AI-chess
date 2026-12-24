"""What each piece may propose, and the code that carries it out."""
import json
import re
import subprocess
import sys

from . import rules as own_rules
from . import safe, sandbox

STR, INT = {"type": "string"}, {"type": "integer"}
COMMON = {"plain_explanation": STR, "expected_result": STR}


def _schema(**props):
    p = dict(props, **COMMON)
    return {"type": "object", "properties": p, "required": list(p), "additionalProperties": False}


SCHEMAS = {
    "pawn": _schema(question=STR, why_it_matters=STR, options={"type": "array", "items": STR, "maxItems": 4}),
    "knight": _schema(pattern=STR, file=STR),
    "bishop": _schema(file=STR, start=INT, count=INT),
    "rook": _schema(file=STR, old=STR, text=STR),
    "queen": _schema(command=STR),
}
LOOK = {"type": "object", "properties": {"look": {"type": "string", "enum": ["list", "read", "search", "none"]}, "file": STR, "pattern": STR},
        "required": ["look", "file", "pattern"], "additionalProperties": False}
CLIP = 5000


SEARCH = """import json, re, sys
rx, hits, total = re.compile(sys.argv[1]), [], 0
for n, text in json.load(sys.stdin):
    for k, l in enumerate(text.splitlines(), 1):
        if rx.search(l[:5000]):
            total += 1
            if len(hits) < 30:
                hits.append("%s:%d: %s" % (n, k, l[:200]))
print(json.dumps("%d matching lines\\n" % total + "\\n".join(hits)))"""


def _search(pattern, files):
    """Search in a process of its own: some patterns take forever, and that must not stop the game."""
    re.compile(pattern)
    try:
        p = subprocess.run([sys.executable, "-I", "-c", SEARCH, pattern], input=json.dumps(files), capture_output=True, text=True, timeout=10)
    except subprocess.TimeoutExpired:
        raise ValueError("this search takes too long. Use a simpler pattern")
    if p.returncode:
        raise ValueError("the search did not work: " + p.stderr.strip()[-200:])
    return json.loads(p.stdout)


def _lines(ws, name):
    return safe.text(ws, name).splitlines()


def look(a, ws):
    """What a pawn may do before it asks: look, never change. Returns (what it did, what it saw)."""
    if a["look"] == "list":
        return "list the files", "\n".join(safe.names(ws)[:200])
    if a["look"] == "read":
        return "read " + a["file"], execute("bishop", {"file": a["file"], "start": 1, "count": 60}, ws)[1]
    if a["look"] == "search":
        return "search %s for %s" % (a["file"] or "*", a["pattern"]), execute("knight", {"file": a["file"], "pattern": a["pattern"]}, ws)[1]
    return None, ""


def execute(piece, a, ws, rules=own_rules.DEFAULT, protected=(), reach=None, start=None):
    """Do the move for real. Returns (exit_code, output). `reach` = extra programs a command may use.
    `start` = the folder with the files as they were before the game; protected files are put back from there."""
    try:
        no = own_rules.refuses(rules, piece, a, protected)
        if no:
            raise ValueError(no)
        if piece == "bishop":
            all_ = _lines(ws, a["file"])
            i = max(1, a["start"])
            part = all_[i - 1:i - 1 + max(1, min(a["count"], 60))]
            out = "%s has %d lines\n" % (a["file"], len(all_)) + "\n".join("%d: %s" % (i + k, l) for k, l in enumerate(part))
            return 0, out[:CLIP]
        if piece == "knight":
            names = safe.names(ws) if a["file"] in ("*", "") else [a["file"]]
            return 0, _search(a["pattern"], [(n, safe.text(ws, n)) for n in names[:5000]])[:CLIP]
        if piece == "rook":
            text = a["text"]
            if a["old"]:
                try:
                    cur = safe.data(ws, a["file"]).decode("utf-8")
                except UnicodeDecodeError:
                    raise ValueError("%s is not a text file" % a["file"])
                if cur.count(a["old"]) != 1:
                    raise ValueError("the passage to replace was found %d times, not once" % cur.count(a["old"]))
                text = cur.replace(a["old"], a["text"])
            try:
                mode = safe.mode(ws, a["file"])
            except (OSError, ValueError):
                mode = 0o644
            safe.put(ws, a["file"], text.encode("utf-8", "replace"), mode)
            return 0, "Wrote %s (%d lines)" % (a["file"], text.count("\n") + 1)
        if piece == "queen":
            before = {n: (safe.data(start or ws, n), safe.mode(start or ws, n)) for n in safe.names(start or ws) if own_rules.matches(n, protected)}
            had = set(safe.names(ws))
            code, out = sandbox.run(own_rules.argv(rules, a["command"]), ws, 30, reach)
            safe.unlock(ws)
            now = safe.names(ws, 10_000_000)
            if len(now) > safe.MOST:
                for n in now:
                    if n not in had:
                        safe.remove(ws, n)
                code, out = 3, out[-CLIP // 2:] + "\nGuardrail: the command left more than %d files. The new ones were removed." % safe.MOST
            back = restore(ws, before, protected)
            out = out[-CLIP:] or "(no output)"
            return (3, out + "\nGuardrail: protected files were changed and have been put back: " + ", ".join(back[:10])) if back else (code, out)
    except (OSError, ValueError, OverflowError, RecursionError, re.error, sandbox.NoSandbox) as e:
        return 2, "Move failed: %s" % e
    raise AssertionError(piece)


def restore(ws, before, protected):
    """Put protected files back as they were. Returns the names that had to be repaired."""
    now, back = {}, []
    for n in safe.names(ws):
        if own_rules.matches(n, protected):
            now[n] = safe.data(ws, n)
    for n in now:
        if n not in before:
            safe.remove(ws, n)
            back.append(n)
    for n, (content, mode) in before.items():
        if now.get(n) != content:
            safe.put(ws, n, content, mode, clear=True)
            back.append(n)
    return back
