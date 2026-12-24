"""Start the game: python3 play.py   (add --mock for practice mode: scripted pieces, no AI)"""
import argparse
import sys

if sys.version_info < (3, 9):
    raise SystemExit("AI-chess needs Python 3.9 or newer.")
if sys.platform == "win32":
    raise SystemExit("On Windows, AI-chess runs inside WSL. Double-click start-windows.bat, or see README.md.")

from aichess.backend import Live, Mock  # noqa: E402
from aichess.server import serve  # noqa: E402

p = argparse.ArgumentParser()
p.add_argument("--mock", action="store_true", help="practice mode: scripted pieces, no AI")
p.add_argument("--port", type=int, default=8770)
p.add_argument("--no-browser", action="store_true")
p.add_argument("--app", action="store_true", help="used by the Mac app: show a Quit button and reuse a running game")
a = p.parse_args()
serve(Mock() if a.mock else Live(), a.port, not a.no_browser, a.app)
