"""Settings you can tune. Everything about game balance lives here."""
import os

ROOT = os.path.realpath(os.path.join(os.path.dirname(__file__), ".."))
DATA = os.path.realpath(os.environ.get("AICHESS_DATA", os.path.join(ROOT, "data")))

MODELS = {
    "player": "claude-opus-5-6",
    "advisor": "claude-opus-5-6",
    "pawn": "claude-haiku-5-5",
    "piece": "claude-sonnet-5-6",
    "judge": "claude-haiku-5-5",   # simulated user, simulations only
}
RULES = {
    "troubleshoot_moves": 3,
    "opening_pawn": True,   # the first move must be a question to you
    "max_moves": 24,        # after this only the king may move
    "queen_cost": 3,        # steps charged for a queen move (others cost 1)
    "supply": None,         # None = unlimited. Later e.g. {"pawn": 8, "knight": 2, "bishop": 2, "rook": 2, "queen": 1}
}
START_ELO = 600
