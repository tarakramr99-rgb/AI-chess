"""Your connections, keys and choices. Kept outside the project, readable only by you, and never put into a game."""
import json
import os
import re
import threading
import urllib.parse

from . import safe
from .config import DATA, MODELS

FILE = os.path.expanduser(os.environ.get("AICHESS_CONFIG", "~/.config/ai-chess/settings.json"))
LOCK = threading.RLock()
CONNECTIONS = {
    "claude-code": {"name": "Claude Code (sign in with your Claude account)", "kind": "claude-code"},
    "codex": {"name": "Codex (sign in with your ChatGPT account)", "kind": "codex"},
    "anthropic": {"name": "Anthropic API key", "kind": "anthropic", "url": "https://api.anthropic.com/v1", "env": "ANTHROPIC_API_KEY"},
    "openai": {"name": "OpenAI API key", "kind": "openai", "url": "https://api.openai.com/v1", "env": "OPENAI_API_KEY"},
    "gemini": {"name": "Google Gemini API key", "kind": "openai", "url": "https://generativelanguage.googleapis.com/v1beta/openai", "env": "GEMINI_API_KEY"},
    "openrouter": {"name": "OpenRouter API key (many models, one key)", "kind": "openai", "url": "https://openrouter.ai/api/v1", "env": "OPENROUTER_API_KEY"},
    "ollama": {"name": "Ollama on this computer", "kind": "openai", "url": "http://localhost:11434/v1", "nokey": True},
    "lmstudio": {"name": "LM Studio on this computer", "kind": "openai", "url": "http://localhost:1234/v1", "nokey": True},
    "other": {"name": "Another OpenAI-compatible service", "kind": "openai", "url": "", "env": "AICHESS_API_KEY"},
}
HOME_CONNECTION = "claude-code"  # used until you choose another line-up
ROLES = {"player": "White (chooses moves)", "pawn": "Pawns (ask you)", "piece": "Knights, bishops, rooks, queen (do the work)",
         "advisor": "Engine (grades and hints)", "judge": "Computer player (takes your seat)"}


def load():
    try:
        with open(FILE) as f:
            s = json.load(f)
    except (FileNotFoundError, ValueError):
        s = {}
    s = s if isinstance(s, dict) else {}
    for k in ("connections", "roles", "sharing"):  # someone may have edited the file by hand
        s[k] = {a: b for a, b in s[k].items() if isinstance(b, dict) or k == "sharing"} if isinstance(s.get(k), dict) else {}
    return s


def save(s):
    with LOCK:
        os.makedirs(os.path.dirname(FILE), mode=0o700, exist_ok=True)
        fd = os.open(FILE + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            json.dump(s, f, indent=1)
        os.replace(FILE + ".tmp", FILE)


def connection(cid):
    """Everything needed to call a service, key included. For internal use only."""
    if cid not in CONNECTIONS:
        raise ValueError("Unknown connection.")
    mine = load()["connections"].get(cid, {})
    c = dict(CONNECTIONS[cid], id=cid)
    c["url"] = mine.get("url") or c.get("url", "")
    c["key"] = mine.get("key") or tidy_key(os.environ.get(c["env"], "") if c.get("env") and not mine.get("url") else "")
    return c


def roles():
    """Which connection and model plays each part."""
    mine, out = load()["roles"], {}
    for r in ROLES:
        m = mine.get(r) or {}
        c, name = m.get("connection"), m.get("model")
        known = isinstance(c, str) and c in CONNECTIONS and isinstance(name, str) and name  # someone may have edited the file by hand
        out[r] = {"connection": c, "model": name} if known else {"connection": HOME_CONNECTION, "model": MODELS[r]}
    return out


def label(role):
    """Name shown in games. Claude models keep their plain name however you connect to them."""
    kind = CONNECTIONS[role["connection"]]["kind"]
    return role["model"] if kind in ("claude-code", "anthropic") else "%s:%s" % (role["connection"], role["model"])


def good_url(url):
    u = urllib.parse.urlsplit(url)
    local = u.hostname in ("localhost", "127.0.0.1", "::1")
    if u.scheme not in ("https", "http") or not u.hostname or u.username or u.password or u.query or u.fragment:
        raise ValueError("Enter a full address such as https://example.com/v1")
    if u.scheme == "http" and not local:
        raise ValueError("Use https, so that your key and texts are encrypted. http works only for this computer.")
    return url.rstrip("/")


STARTS = (("sk-ant-", "anthropic"), ("sk-or-", "openrouter"), ("sk-proj-", "openai"), ("AIza", "gemini"))
PAID = ("anthropic", "openai", "gemini", "openrouter")


def tidy_key(key):
    """What people paste around a key: spaces, quotes, `Bearer`, or NAME=."""
    key = re.sub(r"^(?:export\s+)?[A-Z_]{3,40}\s*=\s*|^bearer\s+", "", str(key).strip(), flags=re.I if str(key).strip()[:6].lower() == "bearer" else 0)
    return key.strip().strip("\"'`").strip()


def keys():
    """Every key this player uses, so that the game can keep them out of texts."""
    out = [c.get("key") for c in load()["connections"].values() if isinstance(c, dict)] + [os.environ.get(c["env"]) for c in CONNECTIONS.values() if c.get("env")]
    return [k for k in out if k and len(k) > 7]


def set_connection(cid, url=None, key=None):
    if not isinstance(cid, str) or CONNECTIONS.get(cid, {}).get("kind") not in ("anthropic", "openai"):
        raise ValueError("This connection has nothing to set.")
    with LOCK:
        s = load()
        c = s["connections"].setdefault(cid, {})
        if url is not None and (safe.KEY.search(str(url)) or any(k in str(url) for k in keys())):
            raise ValueError("There is a key in the address. Put it in the field for the key.")
        if url is not None and cid in ("other", "ollama", "lmstudio"):
            url = good_url(url) if url.strip() else ""
            if url != (c.get("url") or CONNECTIONS[cid]["url"]):
                c.pop("key", None)  # a key belongs to one address only
            c["url"] = url
        if key is not None:
            key = tidy_key(key)
            other = next((CONNECTIONS[o]["name"] for start, o in STARTS if key.startswith(start)), None)
            if key and other and cid in PAID and other != CONNECTIONS[cid]["name"]:
                raise ValueError("This looks like a key for another service: %s. It was not saved." % other)
            if any(ch.isspace() for ch in key) or len(key) > 500 or not key.isascii():
                raise ValueError("That does not look like a key. Copy it again at the service, without other text. It was not saved.")
            c["key"] = key
        save(s)


def set_roles(new):
    with LOCK:
        s = load()
        for r, v in new.items():
            if r not in ROLES or not isinstance(v, dict) or not isinstance(v.get("connection"), str) or v["connection"] not in CONNECTIONS:
                raise ValueError("Unknown role or connection.")
            model = str(v.get("model", "")).strip()
            if "(key removed)" in model:
                raise ValueError("That is a key, not a model name. Put it in step 2.")
            if not model or len(model) > 120 or model.startswith("-") or not model.isprintable():
                raise ValueError("Enter a model name for: " + ROLES[r])
            s["roles"][r] = {"connection": v["connection"], "model": model}
        save(s)


def output():
    """The folder where finished programs are saved, or an empty text."""
    v = load().get("output")
    return v if isinstance(v, str) else ""


def set_output(folder):
    p = os.path.realpath(os.path.expanduser(folder.strip())) if folder.strip() else ""
    if p and not os.path.isdir(p):
        raise ValueError("That folder does not exist. Create it first: " + p)
    if p and (p + os.sep).startswith((os.path.realpath(DATA) + os.sep, os.path.realpath(os.path.dirname(FILE)) + os.sep)):
        raise ValueError("Choose a folder outside the game's own folders.")
    if p and safe.private(p):
        raise ValueError("That is a system folder or a hidden folder of your computer. Choose an ordinary one.")
    if p and not os.access(p, os.W_OK | os.X_OK):
        raise ValueError("AI-chess may not write in that folder: " + p)
    with LOCK:
        s = load()
        s["output"] = p
        save(s)


def reset_roles():
    with LOCK:
        s = load()
        s["roles"] = {}
        save(s)


def view():
    """What the page may see: never a key."""
    out = []
    for cid, c in CONNECTIONS.items():
        full = connection(cid)
        out.append({"id": cid, "name": c["name"], "kind": c["kind"], "url": full["url"], "has_key": bool(full["key"]),
                    "needs_key": c["kind"] not in ("claude-code", "codex") and not c.get("nokey"), "url_editable": cid in ("other", "ollama", "lmstudio")})
    return {"connections": out, "roles": roles(), "role_names": ROLES, "recommended": MODELS}
