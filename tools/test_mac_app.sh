#!/bin/bash
# Start the Mac app straight from the read-only .dmg, check it, and quit it:  tools/test_mac_app.sh PATH/AI-chess.app
# Uses a throw-away home folder, so it never touches your own games.
set -euo pipefail
for p in $(seq 8770 8789); do
  if curl -sf "http://127.0.0.1:$p/api/home" 2>/dev/null | grep -q '"app": true'; then echo "Quit the AI-chess app on port $p first"; exit 1; fi
done
home=$(mktemp -d); trap 'rm -rf "$home"' EXIT
codesign --verify --strict "$1"; plutil -lint "$1/Contents/Info.plist"
HOME=$home BROWSER=true "$1/Contents/MacOS/AI-chess" &
port=""
for _ in $(seq 60); do
  for p in $(seq 8770 8789); do curl -sf "http://127.0.0.1:$p/api/home" 2>/dev/null | grep -q '"app": true' && port=$p && break 2; done
  sleep .5
done
[ -n "$port" ] || { echo "The app did not start"; cat "$home/Library/Application Support/AI-chess/log.txt"; exit 1; }
curl -sf "http://127.0.0.1:$port/api/home" | python3 -c 'import json,sys; h=json.load(sys.stdin); assert not h["setup"]["locked"], h["setup"]["locked"]; print(len(h["problems"]), "problems, the locked folder works")'
HOME=$home BROWSER=true "$1/Contents/MacOS/AI-chess"  # opening it again must reuse the running game and return at once
curl -sf -X POST -H 'Content-Type: application/json' -d '{}' "http://127.0.0.1:$port/api/quit" >/dev/null
wait
echo "The app starts, reopens and quits"
