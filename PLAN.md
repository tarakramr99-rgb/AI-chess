# AI-chess plan

**Goal:** a game in which anyone, at any coding level, watches an AI solve a real coding problem, understands each step, steers it, and gets better. Winning lines must work *and* be understood.

Start: see [README.md](README.md). Rules: [RULES.md](RULES.md). Tests: `python3 -m unittest discover tests`.

## Built
Three problems, games on your own code with your own goal, any AI for any role, computer players, your own rules, demo games, a public leaderboard, opt-in sharing, a phone version, and downloads for Mac, Linux, Windows and Android. How it fits together: [docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md). What changed when: [HISTORY.md](HISTORY.md).

## Next phases
**1. Your first games.** Play 3 or more, then fix what confuses you. Done when you can explain a finished line in your own words.

**2. Measure "too complicated".** Today clarity is what the player clicks. Next to it, add a test per move: a weaker model sees only the explanation and says what the move did. The engine compares that with what really happened. Report which models and Elo levels follow each move. Check it against human ratings before it affects the score.

**3. Model league.** The tool exists (`simulate.py --live --player A,B,C --games N`). Run all ten Claude models, then add a second table that rates models as *White*, which is closer to coding skill. When a line ends in stalemate, find the move where the score fell, let the weaker model repair it from there, and keep both lines as a before/after pair. Compare rates only with enough games per cell (start with 10).

**4. Ten problems.** Three exist: Titanic, house prices and digits. Each needs a statement, open data, a hidden check, reference lines at three levels and an Elo. Candidates: spam filter, bike-sharing demand, a to-do command-line app, log-file parser, word-frequency tool, Tic-tac-toe or Sudoku solver, one Advent of Code style puzzle (written by us).

**5. Human-solution database.**
1. *Source:* public GitHub repositories with a licence that allows reuse, and Kaggle notebooks through its API. Check each site's terms first. Save URL, licence and date.
2. *Filter:* right problem, runs, has history or explanations, no copies. Keep beginner work on purpose.
3. *Split into moves:* commits or notebook cells become pieces: reading data = bishop, searching = knight, editing = rook, running = queen, final run = king. Comments, docstrings and headings become the explanation. The decisions behind them become pawn questions.
4. *Label:* outcome by rerunning in the sandbox; level from several signs (structure, tests, methods used), not from the author. Remove names and emails.
5. *Check:* a person reviews 50 converted lines before any scaling.
6. *Use:* the engine looks up similar positions; good pawn questions become examples.

Limit: commits show results, not every step or mistake, so these lines are partly reconstructed and must be tagged that way.

**6. Limited pieces.** Set `supply` in `aichess/config.py` using data from phases 1-4, so that games are fair at each Elo. Then tune score weights and Elo, which are first guesses now.

**7. Game modes, as in online chess**
- **Bullet (about 2 minutes):** tiny questions, such as "What does this line do?" or "What will this print?"
- **10-minute game:** a small problem with a clock for your side only. The AI's thinking time doesn't count, so a slow model costs you nothing.
- **Puzzles:** you start in the middle of a prepared game and judge the next move: good, mistake or blunder? Then the engine shows its view. Saved games can become puzzles, so this needs almost no AI and suits the phone.
- Each mode gets its own Elo, as speed is a different skill.

**8. Reach more people**
- A stronger public board: secret test data and replayed games would prove more, but need a server that costs money. Do it when enough people play.
- Signed apps, so that Mac and Windows don't warn. Both need a paid account.
- A cloud version that runs any project from a phone. It needs a hosted locked folder per game, accounts and spending limits.

**9. Terms to settle**
- May a public game use a player's own Claude Code sign-in? [The rules](https://code.claude.com/docs/en/legal-and-compliance) let people sign in to Claude Code themselves but tell developers of products to use API keys. An API key is the safe choice until this is clear.
- Privacy law for shared games: a consent text, a one-year limit, deletion and a contact exist. A lawyer has not checked them.

## Open decisions (yours)
- Should White be made to ask more than one opening question?
- Must the queen test the program before the king may run? Now it is a gamble White may take.

## Known limits
- "Learning" means saved lessons and lines added to prompts. No model is trained.
- The engine's grade is an expert opinion, not a calculated best move as in chess.
- Elo covers three well-known problems, and the engine does the scoring. It is a game rating, not yet a general measure of coding skill.
- Played for real only on a Mac with Claude Code. The other connections passed only against a stand-in service. Linux, Windows and Android are tested automatically with scripted pieces, not yet by hand.
- The column a piece lands on has no meaning yet. Idea: one column per file of the project.
- The simulated judge has rated every live move "clear" so far, so simulations cannot yet detect explanations that are too complicated. Human games matter most here.
- The public board can't prove how a game was played: the marks for steering and understanding come from the player's own computer.
- Titanic is famous, so models may know it already. Less known problems will test better.

## Improvement log
| Date | Found by | Change |
|---|---|---|
| 2026-12-24 | scripted games | endless king runs when no moves were left: now stalemate |
| 2026-12-24 | first live game | White never asked the user anything: the opening move must now be a pawn |
| 2026-12-24 | rule tests | the sandbox blocked the queen from its own folder: fixed |
