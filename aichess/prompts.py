"""The harness: what each model is told about the game and its part. The texts are the Markdown files in prompts/.

A model knows nothing about AI-chess. Every call gets game.md, then the text of its part, then how to write for this
player. You can change every text in Advanced rules. What a piece may really do is decided by the code, not here."""
import functools
import os

PARTS = {"game": "The game (every model reads this first)", "white": "White: chooses the piece", "pawn": "Pawn: asks", "look": "Pawn: looks before asking", "knight": "Knight: searches",
         "bishop": "Bishop: reads", "rook": "Rook: writes", "queen": "Queen: runs commands", "explain": "Explaining more simply", "engine": "Engine: grades and hints",
         "points": "Engine: checks your list", "review": "Engine: final review", "teacher": "Teacher: explains the finished game", "player": "Computer player in your seat", "builder": "Builder: prepares your own project"}
LONGEST = 8000


@functools.lru_cache(maxsize=None)
def original(part):
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "prompts", part + ".md"), encoding="utf-8") as f:
        return f.read().strip()


def clean(changed):
    """Only texts that differ from the original."""
    if not isinstance(changed, dict):
        raise ValueError("The instructions must be a list of texts.")
    out = {}
    for part, text in changed.items():
        if part not in PARTS or not isinstance(text, str) or len(text) > LONGEST:
            raise ValueError("Instructions can have up to %d characters each." % LONGEST)
        text = text.replace("\r\n", "\n").strip()
        if text and text != original(part):
            out[part] = text
    return out


def build(part, changed=None, reader=""):
    """The full instructions for one call."""
    get = lambda p: (changed or {}).get(p) or original(p)
    return get("game") + "\n\n" + get(part) + ("\n\nWRITE FOR: %s." % reader if reader else "")
