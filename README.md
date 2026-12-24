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

![The game: board, code, terminal and moves](web/screenshot.png)

## Install

### 1. What you need

| System | You need | Status |
|---|---|---|
| Mac | Python 3.9+ (the start file offers to install it) | tested |
| Linux | `sudo apt install python3 bubblewrap git` or the same for your system | not tested by hand yet |
| Windows | [WSL](https://learn.microsoft.com/windows/wsl/install), then the Linux line inside it | not tested yet |

### 2. Get the game

```bash
git clone https://github.com/tarakramr99-rgb/AI-chess.git
```

Without Git, use **Code > Download ZIP** on the GitHub page. While the repository is private, its owner has to invite your GitHub account first.

### 3. Start it

- **Mac:** double-click `start-mac.command`. If macOS blocks it, use the Terminal line below.
- **Linux:** run `./start-linux.sh`
- **Windows:** double-click `start-windows.bat`, then open the address it shows
- **Any Terminal**, inside the game folder:

```bash
python3 play.py
```

The game opens in your browser and is only reachable from your own computer. Ctrl+C in the Terminal stops it.

### 4. Connect an AI

The **Setup** page in the game checks everything and tells you what is missing. Choose one:

| Connection | What you do | Cost |
|---|---|---|
| Claude Code | [install it](https://code.claude.com/docs/en/setup), run `claude` once and sign in (on Windows: inside WSL) | your own Claude plan |
| Anthropic API key | paste the key in Setup | billed by Anthropic |
| OpenAI API key | paste the key in Setup | billed by OpenAI |
| Ollama or LM Studio | load a model and start its local server | free, needs a strong computer |
| Another OpenAI-compatible service | enter its address and key | depends |

With the recommended Claude models, a game came to about $0.50-1.30 at list prices in our tests.

**No AI at hand?** Practice mode shows the whole game with scripted pieces:

```bash
python3 play.py --mock
```

## Use your own models

In **Setup > Choose who plays each part**, pick a connection and a model for each role: White, the pawns, the working pieces, the engine and the computer player. Mix them as you like. Games with another line-up are unrated, so that everyone's Elo stays comparable.

To add your own problem, copy `problems/titanic/` and change its text, data and checks. `validate.py` must exit with 0 (passed), 1 (ran but failed) or 2 (crashed).

## Send us your game

Your games help make explanations clearer. Nothing is sent unless you say yes.

**Automatic sharing** is built but not switched on yet. Once it is, Setup asks you once, and you can stop or delete your games at any time.

**By hand:**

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
   When the collector runs, `python3 share.py pull` fetches shared games into `inbox/` first.
3. See which pieces confuse people:
   ```bash
   python3 share.py stats
   ```

Shared games never enter White's instructions or the leaderboard by themselves, because anyone could write anything in them.

## Is it safe?

The AI only proposes moves. Commands run in a locked folder without internet. They can't change files outside it or read your home folder, and the queen and king wait for your OK. If the lock doesn't work on your system, real games don't start.

Keys are stored in `~/.config/ai-chess/`, readable only by you, and never appear in games. What you type and the game's files go to the AI service you chose. Your games stay in `data/`, which Git ignores.

No lock is perfect. Don't play on a computer that holds secrets you can't risk.

## May I train a model on the games?

Not on Claude's texts without permission. [Anthropic's usage policy](https://www.anthropic.com/legal/aup) prohibits using Claude's outputs to train an AI model without its authorization, and other providers have their own rules. Using games to improve questions, rules and explanations is what sharing is for.

## Find your way around

| Where | What |
|---|---|
| [RULES.md](RULES.md) | the rules, score and Elo |
| [PLAN.md](PLAN.md) | what comes next, and known limits |
| [HISTORY.md](HISTORY.md) | how the project was built |
| `aichess/`, `web/` | the game and its page |
| `problems/` | the coding problems |
| `simulate.py` | games between computers, and leagues |
| `collector/` | the server for shared games, not deployed yet |
| `aichess/config.py` | models, limits and score weights |
| `tests/` | `python3 -m unittest discover tests` |
