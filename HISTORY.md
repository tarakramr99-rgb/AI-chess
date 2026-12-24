# How AI-chess was built

One entry per working session: what was wanted, what changed, what we learned. Small changes are in the Git commits.

## 2026-12-24: the idea and version 1
**The idea.** Make AI coding understandable by turning it into chess. Haiku pawns ask questions, Sonnet pieces make tool calls, the queen is bash, and the king is the final run. Opus plays White. The human plays Black without pieces and judges how clear each move is. The king has vanished, and he is found when the program passes every check. After a failed run there are three repair moves; if the king then fails again it is stalemate. Nobody loses.

**Added during the same talk**
- An Opus engine with best, second and third best moves, a shared score and mate-in-N.
- Elo, so beginners and experts both get a fair game.
- A web app that friends could use later, with dictated feedback and a choice of problems.
- Older and smaller Claude models as practice players, and repairing a failed line where it went wrong.
- A database built from human solutions, beginner work included.

**Design choices**
- Models propose and our code executes, which keeps every move visible, checkable and replayable.
- The human judges clarity; the engine judges quality.
- Mate-in-N is counted from milestones, never guessed by a model.
- Rewinding makes a new branch, so no game is lost.
- Only the Python standard library is used, so there is nothing to install.

**Problems found and fixed**
- Scripted games ran the king forever when no moves were left. That is now stalemate.
- The sandbox blocked the queen from her own folder.
- In the first live game White asked the user nothing. The opening move is now always a pawn.
- A player who did not understand a question could only answer it, which counted as "clear". There is now a button for that.
- On a phone, the engine panel pushed your turn down the page. Your turn now comes first.

This first version was built in one session before Git was set up, so it is one commit.

## 2026-12-24, part 2: one Elo, computer players and friends
**Wanted.** An Elo for old and new models on the same scale as people, "play as computer" with a model menu, full transcripts, a README, and a way to get friends' games back.

**Built**
- Models can take the player's seat. You can watch, stop them and take over.
- A new Elo: outcome, steering and a final explanation in the player's own words. The first version counted "clear" clicks, so someone who never read anything would have scored full marks.
- Append-only transcripts, choosing the next piece, a leaderboard, leagues, exporting and importing games.
- If the usual port is taken, the app picks the next free one.

**Check of the Elo.** Three real games on Titanic, one each, all checkmate:

| Player | Worth of the game (0-1) | With the stricter formula of part 3 |
|---|---|---|
| Clicks through without thinking | 0.42 | 0.10 |
| Claude Haiku 4.5 | 0.94 | 0.90 |
| Claude Opus 5.6 | 0.98 | 0.97 |

So it separates careless from careful players. One game each cannot rank the two models.

## 2026-12-24, part 3: for anyone, with any model
**Wanted.** Automatic opt-in sharing to a free cloud, any AI model for any role, easy setup on every system, and a design as pleasant as chess.com, with code and terminal beside the board.

**Built**
- Six kinds of AI connection, chosen per role on a guided setup page.
- A collector for shared games on Cloudflare's free plan. Players must say yes, can delete their games, and are never named. It is tested locally and not deployed.
- A new interface: original pieces that move, fog that lifts as the king gets closer, code with the changed lines marked, a terminal, a move list to look back through, and an engine graph.
- Start files for Mac, Linux and Windows (through WSL), and automatic tests on GitHub.

**Problems found and fixed**
- **The locked folder had a hole.** A command could open Mac apps outside it. A test really did open the Calculator. Closed, with a test that guards it.
- A command could leave a link to a private file that would later be shown or shared. Links are now refused everywhere.
- Clicking through still earned a little Elo. Checkmate now counts only as far as the player took part.
