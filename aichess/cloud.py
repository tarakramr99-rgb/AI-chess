"""Optional sharing of finished games with the project. Off until the player says yes; never disturbs the game."""
import hashlib
import json
import os
import secrets
import threading

from . import providers, settings
from .config import ROOT

BUSY = threading.Lock()


def collector():
    try:
        with open(os.path.join(ROOT, "collector.json")) as f:
            c = json.load(f)
        return {"url": settings.good_url(c["url"]) if c.get("url") else "", "contact": c.get("contact", "")}
    except (OSError, ValueError):
        return {"url": "", "contact": ""}


def view():
    s = settings.load()["sharing"]
    c = collector()
    return {"available": bool(c["url"]), "contact": c["contact"], "on": bool(s.get("on")), "asked": "on" in s,
            "sent": len(s.get("sent", {})), "waiting": len(s.get("waiting", [])), "error": s.get("error")}


def _change(fn):
    with settings.LOCK:
        s = settings.load()
        fn(s["sharing"])
        settings.save(s)


def choose(on):
    """The player's answer. Turning it off also forgets games that were still waiting."""
    def f(s):
        s["on"] = bool(on)
        s.setdefault("install", secrets.token_hex(16))
        if not on:
            s["waiting"], s["error"] = [], None
    _change(f)


def offer(gid):
    """Called when a game is completely finished."""
    if not (settings.load()["sharing"].get("on") and collector()["url"]):
        return
    _change(lambda s: s.setdefault("waiting", []).append(gid) if gid not in s.get("waiting", []) else None)
    threading.Thread(target=send_waiting, daemon=True).start()


def send_waiting():
    import share
    if not BUSY.acquire(blocking=False):
        return
    try:
        for gid in list(settings.load()["sharing"].get("waiting", [])):
            s = settings.load()["sharing"]
            if not s.get("on"):  # switched off meanwhile
                return
            games = share.bundle([gid], own=True)["games"]
            if not games:  # practice games and private projects are never sent
                _change(lambda s: s["waiting"].remove(gid) if gid in s["waiting"] else None)
                continue
            secret = secrets.token_hex(16)
            try:
                r = providers.post(collector()["url"] + "/v1/games", {
                    "format": 1, "consent": True, "install": s["install"],
                    "delete_hash": hashlib.sha256(secret.encode()).hexdigest(), "game": games[0]}, {}, "The collector")
            except providers.ProviderError as e:
                _change(lambda s: s.update(error=str(e)))
                if getattr(e, "code", 0) in (400, 413):  # it will never be accepted
                    _change(lambda s: s["waiting"].remove(gid) if gid in s["waiting"] else None)
                    continue
                return

            def done(s):
                s.setdefault("sent", {})[gid] = {"id": r["id"], "secret": secret}
                s["waiting"] = [w for w in s.get("waiting", []) if w != gid]
                s["error"] = None
            _change(done)
    finally:
        BUSY.release()


def delete_all():
    """Delete everything this player has sent. Returns how many could not be deleted."""
    left = 0
    for gid, x in list(settings.load()["sharing"].get("sent", {}).items()):
        try:
            providers.post(collector()["url"] + "/v1/delete", x, {}, "The collector")
            _change(lambda s: s["sent"].pop(gid, None))
        except (providers.ProviderError, ValueError):
            left += 1
    return left
