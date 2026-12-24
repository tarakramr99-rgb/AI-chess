"""What each piece may propose, and the code that carries it out."""
import os
import re

from . import sandbox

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
HOWTO = {
    "pawn": "Ask the user ONE short question whose answer changes what gets built. Never ask what the problem statement or an earlier answer already settles. Offer 2-4 short answer options.",
    "knight": "Search file lines. `pattern` is a Python regular expression, `file` is one file name or * for all.",
    "bishop": "Read part of one file. `start` is the first line (from 1), `count` at most 60 lines.",
    "rook": "Write one file. Leave `old` empty to write the whole file from `text`; otherwise `old` is an exact, unique passage to replace with `text`. Never touch train.csv or test.csv.",
    "queen": "Give ONE bash command, run inside the workspace with a 30 second limit. There is no network and nothing can be installed. Use python3.",
}
CLIP = 5000


def _path(ws, name):
    p = os.path.realpath(os.path.join(ws, name))
    if not p.startswith(os.path.realpath(ws) + os.sep):
        raise ValueError("%s is outside the workspace" % name)
    return p


def _lines(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read().splitlines()


def execute(piece, a, ws):
    """Do the move for real. Returns (exit_code, output)."""
    try:
        if piece == "bishop":
            all_ = _lines(_path(ws, a["file"]))
            i = max(1, a["start"])
            part = all_[i - 1:i - 1 + max(1, min(a["count"], 60))]
            out = "%s has %d lines\n" % (a["file"], len(all_)) + "\n".join("%d: %s" % (i + k, l) for k, l in enumerate(part))
            return 0, out[:CLIP]
        if piece == "knight":
            rx, hits, total = re.compile(a["pattern"]), [], 0
            names = sorted(os.listdir(ws)) if a["file"] in ("*", "") else [a["file"]]
            for n in names:
                if os.path.isdir(os.path.join(ws, n)):
                    continue
                for k, l in enumerate(_lines(_path(ws, n)), 1):
                    if rx.search(l):
                        total += 1
                        if len(hits) < 30:
                            hits.append("%s:%d: %s" % (n, k, l[:200]))
            return 0, ("%d matching lines\n" % total + "\n".join(hits))[:CLIP]
        if piece == "rook":
            p = _path(ws, a["file"])
            if os.path.basename(p) in ("train.csv", "test.csv"):
                raise ValueError("the data files are read-only")
            text = a["text"]
            if a["old"]:
                with open(p, encoding="utf-8") as f:
                    cur = f.read()
                if cur.count(a["old"]) != 1:
                    raise ValueError("the passage to replace was found %d times, not once" % cur.count(a["old"]))
                text = cur.replace(a["old"], a["text"])
            with open(p, "w", encoding="utf-8") as f:
                f.write(text)
            return 0, "Wrote %s (%d lines)" % (a["file"], text.count("\n") + 1)
        if piece == "queen":
            code, out = sandbox.run(["/bin/bash", "-c", a["command"]], ws, 30)
            return code, out[-CLIP:] or "(no output)"
    except (OSError, ValueError, re.error) as e:
        return 2, "Move failed: %s" % e
    raise AssertionError(piece)
