"""Start the game: python3 play.py   (add --mock to try the screens without using any models)"""
import argparse
import threading
import webbrowser

from aichess.backend import Live, Mock
from aichess.server import serve

p = argparse.ArgumentParser()
p.add_argument("--mock", action="store_true")
p.add_argument("--port", type=int, default=8765)
p.add_argument("--no-browser", action="store_true")
a = p.parse_args()
if not a.no_browser:
    threading.Timer(1, webbrowser.open, ["http://localhost:%d" % a.port]).start()
serve(Mock() if a.mock else Live(), a.port)
