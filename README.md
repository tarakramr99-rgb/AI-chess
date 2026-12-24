# AI-chess

A game that makes AI coding understandable. Claude solves a real coding problem in front of you by moving chess pieces. You answer its questions, judge its moves and decide what runs. The white king has vanished; he is found when the finished program passes every check.

You don't need to know how to code.

| Piece | What it does |
|---|---|
| ♟ Pawn | asks you a question |
| ♞ Knight | searches files |
| ♝ Bishop | reads a file |
| ♜ Rook | writes the program |
| ♛ Queen | runs a command, if you allow it |
| ♚ King | runs the final checks, if you allow it |

Full rules: [RULES.md](RULES.md)

## Install

You need a **Mac** (Windows, Linux and phones don't work yet) and a Claude account that can use Claude Code.

1. **Python.** Open the Terminal app and run the line below. If a window offers to install the command line tools, accept.
   ```bash
   python3 --version
   ```
2. **Claude Code.** Install it with [Anthropic's instructions](https://code.claude.com/docs/en/setup), then run this once and sign in:
   ```bash
   claude
   ```
3. **The game.**
   ```bash
   git clone https://github.com/tarakramr99-rgb/AI-chess.git
   ```
   ```bash
   cd AI-chess
   ```
   While the repository is private, its owner has to invite your GitHub account first.

There is nothing else to install.

## Play

```bash
python3 play.py
```

Your browser opens the game. If it doesn't, open the address shown in the Terminal. Ctrl+C stops it.

- **Look around for free:** `python3 play.py --mock` uses scripted pieces and no AI.
- **Watch a computer:** choose *Computer* on the start page, then a Claude model. You can stop it and take over.
- **Usage:** a real game uses your own Claude plan. Early test games came to about $0.50-1.10 each at list prices.

## Send us your game

Your games help make explanations clearer. Nothing is sent automatically.

1. When a game ends, click **Download this game to share**. For all your games at once, run `python3 share.py export`.
2. Open the file and check it. Your player name is replaced by a random code, but **everything you typed is in it**.
3. [Open a "Share a game" issue](https://github.com/tarakramr99-rgb/AI-chess/issues/new?template=share-a-game.md) and drag the file in. If GitHub refuses the file, zip it first. If the repository is public, everyone can see the file.

## For the project owner

1. Download a file someone sent and check it in:
   ```bash
   python3 share.py import ~/Downloads/their-file.json
   ```
   Damaged files are refused and duplicates are skipped. Accepted games go to `community/`, one file each.
2. Read the new files, then commit the ones you want to keep.
3. See which pieces confuse people:
   ```bash
   python3 share.py stats
   ```

Shared games never enter White's instructions or the leaderboard by themselves, because anyone could write anything in them.

## Is it safe?

The AI only proposes moves. Commands run in a locked folder without internet access. They can't change files outside it or read your home folder, and the queen and king wait for your OK. The game page is reachable only from your own computer. Your games stay in `data/`, which Git ignores.

## Find your way around

| Where | What |
|---|---|
| [RULES.md](RULES.md) | the rules, score and Elo |
| [PLAN.md](PLAN.md) | what comes next, and known limits |
| [HISTORY.md](HISTORY.md) | how the project was built |
| `aichess/`, `web/` | the game and its page |
| `problems/` | the coding problems |
| `simulate.py` | games between computers, and leagues |
| `aichess/config.py` | models, limits and score weights |
| `tests/` | `python3 -m unittest discover tests` |
