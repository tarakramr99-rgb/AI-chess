"""Start the game: python3 play.py   (add --mock to try the screens without using any models)"""
import argparse
import shutil
import sys

from aichess.backend import Live, Mock
from aichess.server import serve

if sys.platform != "darwin":
    raise SystemExit("AI-chess runs on a Mac only for now: the locked folder that keeps commands safe uses a macOS feature.")
p = argparse.ArgumentParser()
p.add_argument("--mock", action="store_true")
p.add_argument("--port", type=int, default=8770)
p.add_argument("--no-browser", action="store_true")
a = p.parse_args()
if not a.mock and not shutil.which("claude"):
    raise SystemExit("Claude Code is missing. Install it and sign in (see README.md), or try: python3 play.py --mock")
serve(Mock() if a.mock else Live(), a.port, not a.no_browser)
