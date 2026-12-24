"""Play one practice game against a running copy, as the web page would: python3 tools/smoke.py [ADDRESS]

Start the copy with --mock first. Used by the automatic tests of the Linux and Windows downloads."""
import json
import sys
import time
import urllib.error
import urllib.request

URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8770"


def call(path, body=None):
    data = None if body is None else json.dumps(body).encode()
    with urllib.request.urlopen(urllib.request.Request(URL + path, data, {"Content-Type": "application/json"}), timeout=60) as r:
        return json.loads(r.read())


for _ in range(60):  # wait until it has started
    try:
        home = call("/api/home")
        break
    except (OSError, ValueError):
        time.sleep(1)
else:
    sys.exit("Nothing answers at " + URL)
assert home["backend"] == "mock", "Start it with --mock"
assert not home["setup"]["locked"], home["setup"]["locked"]
s = call("/api/new", {"problem": "titanic", "player": "smoke test"})
end = time.time() + 120
while s["status"] not in ("checkmate", "stalemate"):
    if s["status"] == "error" or time.time() > end:
        sys.exit("The game stopped: %s %s" % (s["status"], s["error"]))
    do = {"awaiting_answer": ("/api/answer", {"answer": "Simple rules"}), "awaiting_approval": ("/api/approve", {"ok": True}),
          "awaiting_rating": ("/api/rate", {"rating": "clear"})}.get(s["status"])
    if do:
        s = call(do[0], dict(do[1], id=s["id"]))
    else:
        time.sleep(.3)
        s = call("/api/state?id=" + s["id"])
ran = [m for m in s["moves"] if m["piece"] in ("queen", "king")]
assert ran and all(m["exit"] != 126 for m in ran), "Programs did not run: %s" % ran
print("Finished:", s["status"], " ".join("%s:%s" % (m["piece"], m["exit"]) for m in s["moves"]))
print(ran[-1]["output"])
