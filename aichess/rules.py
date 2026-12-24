"""Your own rules for the pieces. Every rule is enforced by this program, not by asking the model nicely."""
import fnmatch
import os
import re
import shlex
import unicodedata

from . import prompts, settings

DEFAULT = {
    "pawn_look": False,   # pawns may list, read or search files before they ask. They can never change anything.
    "off": [],            # pieces White may not use
    "ask_first": [],      # pieces that wait for your OK. The queen and the king always do.
    "blocked": [],        # commands the queen may not run, e.g. "pip install"
    "allowed": [],        # if not empty, the queen may run only commands that start like one of these
    "protected": [],      # files no piece may change, e.g. "tests/*"
    "king_checks": [],    # extra commands that must succeed before it is checkmate
    "repairs": 3,         # moves White gets after a failed final run
    "words": 45,          # how long an explanation may be
    "prompts": {},        # your versions of the instructions in prompts/
}
CAN_BE_OFF, CAN_ASK = ("knight", "bishop", "queen"), ("knight", "bishop", "rook")


def lines(v, name, most=40, longest=300):
    v = v.splitlines() if isinstance(v, str) else v
    if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
        raise ValueError("%s must be a list of lines." % name)
    v = [x.strip() for x in v if x.strip()]
    if len(v) > most or any(len(x) > longest or not x.isprintable() for x in v):
        raise ValueError("%s: use at most %d lines of up to %d characters." % (name, most, longest))
    return v


def clean(b):
    r = dict(DEFAULT, pawn_look=b.get("pawn_look") is True)
    for k, may in (("off", CAN_BE_OFF), ("ask_first", CAN_ASK)):
        r[k] = [p for p in may if p in (b.get(k) or [])]
    for k, name in (("blocked", "Blocked commands"), ("allowed", "Allowed commands"), ("protected", "Protected files"), ("king_checks", "Extra checks")):
        r[k] = lines(b.get(k) or [], name)
    for c in r["allowed"]:
        words(c)
    r["repairs"] = b.get("repairs", 3)
    if type(r["repairs"]) is not int or not 1 <= r["repairs"] <= 10:
        raise ValueError("Repair moves must be a number from 1 to 10.")
    r["prompts"] = prompts.clean(b.get("prompts") or {})
    r["words"] = b.get("words", DEFAULT["words"])
    if type(r["words"]) is not int or not 15 <= r["words"] <= 200:
        raise ValueError("The length of explanations must be a number from 15 to 200.")
    return r


def view(r=None):
    """Rules, the normal rules and the original instructions, for the page."""
    return {"rules": r or load(), "default": DEFAULT, "prompts": {k: {"title": v, "text": prompts.original(k)} for k, v in prompts.PARTS.items()}}


def load():
    try:
        return clean(settings.load().get("rules") or {})
    except (ValueError, AttributeError):
        return dict(DEFAULT)


def save(b):
    r = clean(b)
    with settings.LOCK:
        s = settings.load()
        s["rules"] = r
        settings.save(s)


def words(command):
    """The words of one plain command. Anything that could chain or hide a second command is refused."""
    if re.search(r"[;|&$`<>(){}\n\\]", command):
        raise ValueError("only one plain command is allowed: no ; | & $ > < ( ) or line breaks")
    w = shlex.split(command)
    if not w:
        raise ValueError("the command is empty")
    return w


def argv(rules, command):
    """How to run a queen's command. Raises ValueError if a rule forbids it."""
    flat = " ".join(command.split())
    for b in rules["blocked"]:
        if re.search(r"(?<![\w-])%s(?![\w-])" % re.escape(" ".join(b.split())), flat, re.I):
            raise ValueError('your rules block "%s"' % b)
    if not rules["allowed"]:
        return ["/bin/bash", "-c", command]
    w = words(command)
    if not any(w[:len(a)] == a for a in map(words, rules["allowed"])):
        raise ValueError("your rules allow only commands that start with: " + ", ".join(rules["allowed"]))
    if "=" in w[0]:
        raise ValueError("start with the command itself")
    return ["/usr/bin/env"] + w


class Protected(list):
    """Patterns that protect only the files that were there at the start, so that White may add new tests."""
    def __init__(self, patterns, files):
        super().__init__(patterns)
        self.only = {_same(n) for n in files}


def _same(x):
    return unicodedata.normalize("NFC", unicodedata.normalize("NFC", x).casefold())


def matches(name, patterns):
    """Capital letters don't matter: on a Mac, Tests/a.py and tests/a.py are the same file."""
    name = _same(name)
    if name not in getattr(patterns, "only", (name,)):
        return False
    return any(fnmatch.fnmatchcase(name, _same(p)) or fnmatch.fnmatchcase(name.rsplit("/", 1)[-1], _same(p)) for p in patterns)


def refuses(rules, piece, a, protected):
    """Why this move is not allowed, or None."""
    if piece in rules["off"]:
        return "your rules switch the %s off" % piece
    if piece == "rook":
        parts = os.path.normpath(a["file"]).split(os.sep)
        for i in range(1, len(parts) + 1):  # writing a/b would remove a protected file named a
            if matches("/".join(parts[:i]), protected):
                return "%s is protected" % "/".join(parts[:i])
    if piece == "queen":
        try:
            argv(rules, a["command"])
        except ValueError as e:
            return str(e)
    return None
