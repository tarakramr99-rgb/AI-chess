# AI-chess plan

**Goal:** a game in which anyone, at any coding level, watches an AI solve a real coding problem, understands each step, steers it, and gets better. Winning lines must work *and* be understood.

Start: see [README.md](README.md). Rules: [RULES.md](RULES.md). Tests: `python3 -m unittest discover tests`.

## Built (v1)
- One problem: Kaggle's Titanic, with a hidden test and an automatic checker.
- White, pieces and engine on real Claude models. Models only *propose* moves; our code checks and runs them in a locked folder (no network, no access to your files).
- Web app for this computer: board, shared score, mate-in-N, hints, rewind, dictation, choosing the next piece, leaderboard.
- Computer players: ten Claude models can take your seat, on the same Elo scale as people.
- Full transcript of every game.
- Any model for any role: Claude Code, Anthropic, OpenAI, Ollama, LM Studio or another compatible service.
- A guided setup page and start files for Mac, Linux and Windows (WSL).
- Opt-in cloud collection, built and tested locally, not deployed.
- Sharing by hand: friends install from GitHub, export games without their name, and the owner checks them into `community/`.
- Database in `data/`: every game, line, comment and lesson, tagged human or simulated. Lessons are given to White in later games.
- Simulator. It also runs leagues between models under equal conditions. `--repair` retries a stalemate from its healthiest move.

## How the parts fit
```
you / simulated user  <->  web app or simulate.py
                                |
                   game.py: rules, score, snapshots
          /             |              |              \
   White (Opus)   pieces (Haiku,   sandbox +      engine (Opus)
   picks moves    Sonnet) propose  checker        grades, hints
                                |
                 data/: games, lines, lessons, Elo
```

## Next phases
**1. Your first games.** Play 3 or more, then fix what confuses you. Done when you can explain a finished line in your own words.

**2. Measure "too complicated".** Today clarity is what the player clicks. Next to it, add a test per move: a weaker model sees only the explanation and says what the move did. The engine compares that with what really happened. Report which models and Elo levels follow each move. Check it against human ratings before it affects the score.

**3. Model league.** The tool exists (`simulate.py --live --player A,B,C --games N`). Run all ten Claude models, then add a second table that rates models as *White*, which is closer to coding skill. When a line ends in stalemate, find the move where the score fell, let the weaker model repair it from there, and keep both lines as a before/after pair. Compare rates only with enough games per cell (start with 10).

**4. Ten problems.** Each needs a statement, open data, a hidden check, reference lines at three levels and an Elo. Candidates: Titanic, house prices, digit recognition, spam filter, bike-sharing demand, a to-do command-line app, log-file parser, word-frequency tool, Tic-tac-toe or Sudoku solver, one Advent of Code style puzzle (written by us).

**5. Human-solution database.**
1. *Source:* public GitHub repositories with a licence that allows reuse, and Kaggle notebooks through its API. Check each site's terms first. Save URL, licence and date.
2. *Filter:* right problem, runs, has history or explanations, no copies. Keep beginner work on purpose.
3. *Split into moves:* commits or notebook cells become pieces: reading data = bishop, searching = knight, editing = rook, running = queen, final run = king. Comments, docstrings and headings become the explanation. The decisions behind them become pawn questions.
4. *Label:* outcome by rerunning in the sandbox; level from several signs (structure, tests, methods used), not from the author. Remove names and emails.
5. *Check:* a person reviews 50 converted lines before any scaling.
6. *Use:* the engine looks up similar positions; good pawn questions become examples.

Limit: commits show results, not every step or mistake, so these lines are partly reconstructed and must be tagged that way.

**6. Limited pieces.** Set `supply` in `aichess/config.py` using data from phases 1-4, so that games are fair at each Elo. Then tune score weights and Elo, which are first guesses now.

**7. Reach more people**
- Deploy the collector ([steps](collector/README.md)).
- Pass the automatic tests on Linux, then try Linux and Windows by hand.
- A real app file (.dmg, .exe) without a Terminal. It needs one build per system, and paid signing so that Mac and Windows don't warn about it.
- A website that needs no installation. It needs a hosted locked folder per game, accounts, and spending limits.

**8. Before the repository goes public**
- Choose a licence.
- Ask Anthropic, or read its terms with someone who knows them: may a public game use a player's own Claude Code sign-in? [The rules](https://code.claude.com/docs/en/legal-and-compliance) let people sign in to Claude Code themselves but tell developers of products to use API keys. An API key is the safe choice until this is clear.
- Get permission before anyone trains a model on Claude's texts.
- Check the privacy rules for shared games: consent text, one-year limit, contact.

## Open decisions (yours)
- Should White be made to ask more than one opening question?
- Must the queen test the program before the king may run? Now it is a gamble White may take.

## Known limits
- "Learning" means saved lessons and lines added to prompts. No model is trained.
- The engine's grade is an expert opinion, not a calculated best move as in chess.
- Elo covers one famous problem, and the engine does the scoring. It is a game rating, not yet a general measure of coding skill.
- Tested on a Mac with Claude Code. Linux, Windows, and real Anthropic, OpenAI, Ollama and LM Studio connections are not tested yet; the connections passed only against a pretend service.
- The simulated judge has rated every live move "clear" so far, so simulations cannot yet detect explanations that are too complicated. Human games matter most here.
- Titanic is famous, so models may know it already. Less known problems will test better.

## Improvement log
| Date | Found by | Change |
|---|---|---|
| 2026-12-24 | scripted games | endless king runs when no moves were left: now stalemate |
| 2026-12-24 | first live game | White never asked the user anything: the opening move must now be a pawn |
| 2026-12-24 | rule tests | the sandbox blocked the queen from its own folder: fixed |
