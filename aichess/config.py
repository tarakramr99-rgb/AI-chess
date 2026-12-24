"""Settings you can tune. Everything about game balance lives here."""
import os

ROOT = os.path.realpath(os.path.join(os.path.dirname(__file__), ".."))
os.umask(0o077)  # games hold what you typed: other people on this computer must not read them
DATA = os.path.realpath(os.environ.get("AICHESS_DATA", os.path.join(ROOT, "data")))

MODELS = {
    "player": "claude-opus-5-6",
    "advisor": "claude-opus-5-6",
    "pawn": "claude-haiku-5-5",
    "piece": "claude-sonnet-5-6",
    "judge": "claude-haiku-5-5",   # who sits in your seat when a computer plays
}
RULES = {
    "troubleshoot_moves": 3,
    "opening_pawn": True,   # the first move must be a question to you
    "max_moves": 24,        # after this only the king may move
    "queen_cost": 3,        # steps charged for a queen move (others cost 1)
    "supply": None,         # None = unlimited. Later e.g. {"pawn": 8, "knight": 2, "bishop": 2, "rook": 2, "queen": 1}
}
# Models that can take your seat
SEATS = ["claude-opus-5-6", "claude-opus-5-5", "claude-opus-5", "claude-opus-4-8", "claude-opus-4-7", "claude-opus-4-6",
         "claude-sonnet-5-6", "claude-sonnet-5", "claude-haiku-5-5", "claude-haiku-4-5"]
START_ELO = 600             # everyone, person or model
PROVISIONAL = 10            # fewer rated games than this = provisional Elo
# What a rated game is worth, from 0 to 1. The rating buttons are deliberately not in here: honest "unclear" must be free.
ELO_WEIGHTS = {"outcome": .35, "decisions": .35, "understanding": .30, "hint_penalty": .05}
