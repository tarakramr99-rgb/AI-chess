<img src="docs/banner.svg" width="100%" alt="AI-chess: understand AI coding, one chess move at a time">

# AI-chess

**A game that makes AI coding understandable.** An AI solves a coding problem in front of you by moving chess pieces. You answer its questions, judge its moves and decide what runs. The white king has vanished; he is found when the goal is reached.

You don't need to know how to code. Play on a computer or phone, with the AI you already use. Free and open source.

![A failed final run, two repairs, and then the king is found](docs/demo.gif)

| Trailer (35 seconds, with sound) | How to play (1 minute) | How to create (45 seconds) | On Android (30 seconds) |
|---|---|---|---|
| [![Trailer](docs/promo.jpg)](https://github.com/user-attachments/assets/b6934a7b-a545-46e1-87a2-e5d545026bcb) | [![How to play](docs/howto.jpg)]([docs/howto.mp4](https://github.com/user-attachments/assets/f6d135f4-12b7-4465-8bef-8fe99b9baec0) | [![Create your own](docs/create.jpg)](https://github.com/user-attachments/assets/1d1b8517-eb7a-40d7-aa4e-5e5fc98deb47) | [![On Android](docs/phone.jpg)](https://github.com/user-attachments/assets/fc57a1e4-514e-42c1-af85-89a113a0a0f6) |

## The pieces

| | Piece | What it does |
|---|---|---|
| <img src="docs/pieces/pawn.svg" width="34" alt=""> | Pawn | asks you a question |
| <img src="docs/pieces/knight.svg" width="34" alt=""> | Knight | searches files |
| <img src="docs/pieces/bishop.svg" width="34" alt=""> | Bishop | reads a file |
| <img src="docs/pieces/rook.svg" width="34" alt=""> | Rook | writes the program |
| <img src="docs/pieces/queen.svg" width="34" alt=""> | Queen | runs a command, if you allow it |
| <img src="docs/pieces/king.svg" width="34" alt=""> | King | the goal: he is found when every check passes |

Pieces move by the rules of chess, and the rows show the progress from 0% to 100%. If something breaks, they fall back. If the final run fails, the king was not there, and you get three repairs. After that it is stalemate: nobody loses. All rules: [RULES.md](RULES.md)

## Install

Download the file for your system from the [newest release](https://github.com/tarakramr99-rgb/AI-chess/releases/latest).

| System | File | How to start |
|---|---|---|
| **Mac** | `AI-chess-…-mac.dmg` | Open it and drag AI-chess to Applications. The first time, macOS says it can't check the app: open **System Settings > Privacy & Security** and click **Open Anyway**. |
| **Linux** | `AI-chess-…-linux.tar.gz` | `sudo apt install python3 bubblewrap git` (or the same for your system), unpack, run `./start-linux.sh` |
| **Windows** | `AI-chess-…-windows.zip` | Needs [WSL](https://learn.microsoft.com/windows/wsl/install) with `python3` and `bubblewrap` inside it. Unpack, double-click `start-windows.bat`, open the address it shows. |
| **Android** | `AI-chess-…-android.apk` | Open the file on your phone and allow the installation. Android 8 or newer. |

macOS and Android warn about apps that are not from their stores. `SHA256SUMS.txt` in the release lets you check that your file is the original.

#### Only on Ubuntu 24.04
This version stops bubblewrap, which builds the locked folder, until you allow it once. Ubuntu 26.04 and Ubuntu inside Windows work without this step. In the AI-chess folder:

```bash
sudo cp ubuntu-bwrap.apparmor /etc/apparmor.d/ai-chess-bwrap && sudo systemctl reload apparmor
```

This lets every program on the computer use bubblewrap, as on most other Linux systems. To undo it, delete that file and restart.

**With Git, on any computer:**

```bash
git clone https://github.com/tarakramr99-rgb/AI-chess.git
```

```bash
cd AI-chess && python3 play.py
```

The game opens in your browser and can only be reached from your own computer. Stop it with **Quit** in the Mac app, or Ctrl+C in the Terminal.

## Connect an AI

**Setup** in the game shows what is missing. Choose one:

| Connection | What you do | Cost |
|---|---|---|
| Claude Code | [install it](https://code.claude.com/docs/en/setup), run `claude` once and sign in | your Claude plan |
| Codex | [install it](https://developers.openai.com/codex/cli), run `codex login` | your ChatGPT plan |
| Anthropic, OpenAI, Gemini or OpenRouter | paste an API key | billed by that service |
| Ollama or LM Studio | load a model and start its local server | free, needs a strong computer |
| Another OpenAI-compatible service | enter its address and key | depends |

With the recommended Claude models a game came to about $0.50-1.30 at list prices in our tests. Only Claude Code has been played with for real so far; the others passed tests against a stand-in service. On Windows, install Claude Code or Codex inside WSL.

**No AI at hand?** Choose **Watch** in the game, then **A win**, or play with scripted pieces:

```bash
python3 play.py --mock
```

## Three ways in

| Play | Watch | Create |
|---|---|---|
| Safe standard rules. Choose a problem and start. | See the recorded demos, or let a computer take your seat. | Bring your own code, decide what each piece may do, and choose the models. The demo *Create your own* shows a whole real game, played by Claude Haiku. |

Want to try Create with something small? Use the folder [examples/shopping-list](examples/shopping-list): a tiny program with one mistake.

## What you can do

- **Three problems:** Titanic survivors, house prices, handwritten digits.
- **Your own project:** say what you want to build or fix, from nothing, a folder or a Git link. An AI prepares the goal, a checklist and fitting rules, and you change what you like. You confirm the points at the end, download the changes, and can set the next goal from there. One benchmark game between computers can show first whether the goal is within reach. The original is never changed.
- **Join in:** let a computer play, and take over at any move.
- **Mix models:** a strong model can lead and small ones can do the work. Choose one for every role from the list your service offers.
- **Readable instructions:** every piece has its own short text, like a CLAUDE.md. [Read them](aichess/prompts/) or change them in the game.
- **Advanced rules:** switch pieces off, let pawns look but never touch, block commands, protect files, or add checks for the king.
- **A teacher:** after the game it explains why each move was good or not, shows the better line, and answers your questions.
- **An engine that learns from you:** every finished game improves its hints: which moves were clear, where you went back, and what you tell it at the end. This costs nothing extra and stays on your computer.
- **Training:** let computers play many games with random models, with a limit on games, minutes and dollars. A page shows whether the engine's advice helps and which model does well in which role.
- **Model health:** see tokens, calls, time and how full the AI's memory is, and get tips for using AI economically.
- **Go back:** rewind to any move and try another line.
- **Never stuck:** *End or restart* works at once, even if the AI hangs. A White that goes round in circles is stopped.
- **Past games:** open any finished game, yours or a computer's, and go through it move by move.
- **Your folder:** choose where finished programs are saved. Each game gets its own new folder.
- **Elo:** one scale for people and models, based on how well you steer and understand. Catching a mistake adds points; a failed final run, going back or a hint costs some. [What counts](RULES.md#elo-one-scale-for-people-and-models). Games with your own rules, models or code are unrated.
- **Arrange the screen:** choose Focus, Columns or All in view with the three small pictures at the top of a game. On a computer you can also resize and fold the panels.

## Android version

A smaller version that needs no computer. Python runs inside the app, and you use your own API key. It has the three problems, but not your own projects, sign-ins or free commands.

Your games and your key stay inside the app. It sends your key only to the AI service you chose. There is no iPhone version yet.

## Is it safe?

The AI only proposes moves. Commands run in a locked folder without internet that can't read your home folder or change files outside it, and the queen and king wait for your OK. If the lock doesn't work on your system, real games don't start.

No lock is perfect, so don't play on a computer with secrets you can't risk. Details: [SECURITY.md](SECURITY.md)

## What stays with you, and what doesn't

| Stays on your device | Leaves your device |
|---|---|
| your API keys (each one goes only to its own service) | **everything you type in a real game, and the code the pieces work with:** to the AI service you choose |
| your saved games, name and Elo | your voice, if you press Dictate: often to the maker of your browser |
| your original project, which is never changed | finished games, only if you opt in to sharing or put one on the public board |

**We can't control what an AI service does with your text and code.** It may keep them, and some plans use them for training. So don't type passwords or personal details, and don't load code you may not pass on. To keep everything at home, use a model on your own computer. Practice mode and the demos send nothing.

The full list, and what you are responsible for: **[PRIVACY.md](PRIVACY.md)**

## The public leaderboard

After a win, press **Put it on the public board**. GitHub opens with everything filled in, and you press Create. GitHub runs your program again in a locked folder and works out your Elo itself. You need a free GitHub account, and its name is shown.

- It costs nothing: there is no server behind it, only GitHub.
- Every problem has an Elo too, so winning an easy one again and again soon gives nothing.
- It proves that the program works and who sent it. It can't prove how the game was played, so please play fair.

[See the board](https://github.com/tarakramr99-rgb/AI-chess/tree/leaderboard) (it appears with the first game)

## Share a game

Your games help to make explanations clearer. Nothing is sent unless you say yes.

**Automatically:** choose **Opt in** in Setup, step 4. Finished games then go to the project's own database. That includes the code White read or changed in your own projects; you are warned before each one and can keep it private. **Opt out** at any time, and delete what you sent.

**By hand:**

1. When a game ends, click **Download this game to share**.
2. Check the file. Your name is replaced by a random code, but **everything you typed is in it**.
3. [Open a "Share a game" issue](https://github.com/tarakramr99-rgb/AI-chess/issues/new?template=share-a-game.md) and drag the file in. Anyone who can see this page can see it.

## Make it your own

Change the engine, the rules or the problems: the [MIT licence](LICENSE) allows it.

| Where | What |
|---|---|
| [RULES.md](RULES.md) | the rules, score and Elo |
| [docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md) | how the parts fit, for people who want to change them |
| [CONTRIBUTING.md](CONTRIBUTING.md) | how to help, and how to add a problem |
| [PLAN.md](PLAN.md) | what comes next, and known limits |
| [HISTORY.md](HISTORY.md) | how the project was built, and what went wrong |
| [PRIVACY.md](PRIVACY.md) | what stays on your device, what doesn't, and what you are responsible for |
| [SECURITY.md](SECURITY.md) | what is protected, and how to report a hole |
| [THIRD_PARTY.md](THIRD_PARTY.md) | data and software by others |

AI services have rules about using their models' texts to train other models. Read them before you use games for that.

Made by [tarakramr99-rgb and Claude Code](CONTRIBUTORS.md). Not connected to Anthropic, OpenAI, Google or Kaggle.
