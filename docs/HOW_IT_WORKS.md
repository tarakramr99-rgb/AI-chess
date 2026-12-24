# How it works

For people who want to understand or change the game.

```
you, or a computer player  <->  web page (web/)  <->  server.py
                                                         |
                                        game.py: rules, turns, score, snapshots
                                       /            |              |            \
                              White picks     pieces propose    sandbox.py    engine grades
                              a piece         an action         runs it       and gives hints
                                                         |
                                     data/: games, transcripts, lines, lessons
```

## One move
1. `game.py` works out which pieces may move.
2. **White** picks one and says why.
3. That **piece** proposes an action as plain data, such as "read lines 1-20 of train.csv". A model never acts itself.
4. `rules.py` compares it with your rules. A forbidden action gets one new try.
5. The queen and king wait for you. Then `pieces.py` carries the action out, and commands run in the locked folder of `sandbox.py`.
6. The **engine** grades the move in the background. White never sees that. When the game ends, `book.py` keeps its numbers for later hints.
7. You judge the move, a snapshot is saved, and White thinks again.

## The files
| File | Job |
|---|---|
| `play.py` | starts the game |
| `aichess/server.py` | the local web server; refuses requests from other websites |
| `aichess/game.py` | rules, turns, score, rewinding, final run |
| `aichess/pieces.py` | what each piece may propose, and how that is carried out |
| `aichess/prompts/`, `prompts.py` | **the harness:** what every model is told, one Markdown file per part |
| `aichess/rules.py` | your own rules: blocked commands, protected files, extra checks |
| `aichess/project.py` | games on your own code, and the patch at the end |
| `aichess/safe.py`, `sandbox.py` | file access without tricks through links; the locked folder |
| `aichess/checker.py` | the king's checks for the built-in problems |
| `aichess/providers.py`, `settings.py` | connections to AI services, keys and roles |
| `aichess/backend.py` | real or scripted pieces |
| `aichess/seat.py` | lets a model take your seat |
| `aichess/book.py` | what the engine learned from earlier games |
| `aichess/train.py` | games between computers to teach it more |
| `aichess/store.py`, `cloud.py`, `share.py` | saving, opt-in sharing, export and import |
| `web/app.js` | the page; `layout()` places the pieces by the rules of chess |
| `web/demo.js`, `tools/make_demo.py` | the recorded demo games |
| `phone/` | the phone version |
| `collector/` | the server for shared games |
| `tools/board.py`, `.github/workflows/leaderboard.yml` | the public leaderboard: checks a game again and works out the Elo |
| `examples/` | a tiny project to try Create with |
| `tools/package.py`, `phone/android/build.sh` | build the downloads |

## The harness
A model knows nothing about AI-chess. Each call is built from:

1. [game.md](../aichess/prompts/game.md): what the game is, what the pieces do, and that a model can only propose.
2. The text of its part, such as [rook.md](../aichess/prompts/rook.md) or [white.md](../aichess/prompts/white.md).
3. How to write for this player: level and length.
4. The position: problem, project notes, a `CLAUDE.md` or `AGENTS.md` from the project, files, moves so far, and your rules.

For your own project, [builder.md](../aichess/prompts/builder.md) turns your words into the goal, checklist, notes and rules.

You can read and change every text in the game under **Create > Choose what each piece may do**, or in the files. The texts guide the models. The limits are in the code (`rules.py`, `pieces.py`, `sandbox.py`), so a changed text can't unlock anything.

## The board
The board is a picture of the work. Its rows are the progress: 20% what you want, 40% know the data, 60% write the program, 80% test it, 100% the king. `layout()` lets a piece join at the current row, move up when its work succeeds, and sends everyone back when progress is lost. `paths()` finds up to three legal chess moves for that, or a few more when falling back, and a pawn makes way when a piece is shut in. `march()` shows these steps one after another. Columns have no meaning.

## Ending a stuck game
`Game.end()` never waits for the game's lock, because a hanging model or program may hold it. It takes the last saved state, marks the old object as dead and hands over a new one. Whatever the old one still gets back is thrown away: `save()` and `log()` raise `Ended`. `_not_again()` notices the same move on the same files.

## The public leaderboard
The game makes a small card without anything the player typed (`share.card`). The player opens an issue with it on GitHub. A first job without rights runs the program again; a second one writes `board.json` and the page to the branch `leaderboard`. `board.py` plays all entries again in order, so the Elo never comes from a sender. To take a game off: **Actions > Leaderboard > Run workflow**, with the number of the game.

## The recorded demos
`python3 tools/make_demo.py` plays three scripted games again. The Create demo is a real game that was recorded once (`tools/demo_create.json`). While it plays, `demo.js` opens the real pages and gives them the recorded answers.

## Your own goal
In a game on your own code the king stands for what you want to reach. He is found when all your commands succeed **and** you tick every point on your list. The engine says what it sees for each point, but only you decide. The next game can start from there, and its patch holds all changes since the first one.

## The phone version
The same Python engine runs in the page through [Pyodide](https://pyodide.org). A page can't wait in the middle of a Python function, so a request that needs the AI or a program is undone, the page fetches the answer, and the request runs again with it. White's programs run in a second page that has no internet and can't reach the app's data (`phone/runner.html`).

## Tests
| Command | What it checks |
|---|---|
| `python3 -m unittest discover tests` | rules, lock, own code, learning, connections, sharing, ending stuck games, Elo events, the public board |
| `node --no-warnings collector/test.mjs` | the collector |
| `python3 tools/smoke.py` | a whole practice game against a running copy |
| `python3 phone/android/play_test.py` | a whole practice game by tapping in the Android app |

GitHub runs them on Mac, Linux and Windows for every change. **Release** builds the downloads and first plays a game in the Linux, Windows and Android ones.

## Train the engine for a release
Play training games for all three problems (`python3 -m aichess.train --problem titanic --games 100 --cost 60`), then run `python3 -m aichess.train --publish`. It writes `problems/*/engine.json`: only counts from training games, nothing a person did. With 30 or more games for every problem it also adjusts their levels to how hard they turned out to be.

## Make a release
1. Write the changes into `HISTORY.md` and commit them.
2. Push a tag such as `v1.0.0`. Small fixes raise the last number (`v1.0.1`), new features the middle one. GitHub builds and tests everything and prepares a draft release.
3. Read the draft, then publish it. 

The Android file is signed with the key in the repository secrets `ANDROID_KEYSTORE` and `ANDROID_KEYSTORE_PASS`. Keep a copy: phones accept an update only if it has the same key.
