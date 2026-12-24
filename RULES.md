# AI-chess rules

**Story.** The white king has vanished. The other 15 pieces search for him. He is found when the goal is reached: the finished program passes every check, or, in your own code, the points you chose are done.

## Sides
- **White, the player (Opus):** picks which piece moves next and says why.
- **Black, you:** you have no pieces. You answer the pawns, judge every move and give the go-ahead for the queen and king.
- **Engine (a separate Opus):** grades moves and knows the reference lines. White never sees its grades during a game. You can see its best moves, with **Hint**.

## Pieces
| Piece | Model | What a move does |
|---|---|---|
| Pawn | Haiku | asks you one question |
| Knight | Sonnet | searches the files |
| Bishop | Sonnet | reads a file |
| Rook | Sonnet | writes or edits a file |
| Queen | Sonnet | runs a bash command; powerful, costs 3 steps, needs your OK |
| King | none | runs the program and all checks; needs your OK |

These are the recommended models. You can choose others in Setup.

## The board
The board is a picture of the work, not a real chess game: White moves several times in a row, and you answer instead of moving pieces. Each piece still moves by the rules of chess. A rook can't push or jump over a pawn, so the pawn steps forward first and the rook follows. The column has no meaning, so no square is a wrong one. The rows show how far the work is:

| Row | Stage |
|---|---|
| 20% | what do you want? |
| 40% | know the data (or the code) |
| 60% | write the program |
| 80% | test it |
| 100% | the king: final run |

- **A piece moves up** when its move brings the work forward. Pawns only go as far as 20%.
- **Pieces fall back** when something breaks, such as a failed final run, and dark rows come back. **40% ↓** in the move list means: back to 40%.
- **Under each piece** is what it does: ask, search, read, write or bash (run a command).
- **The king** hides on an unknown square of the last row.

The percentage counts finished stages, not the time or code still needed. The board shows the work; it doesn't decide which piece may go next.

## Judging a move
- **Clear:** you understood it. The score rises.
- **I don't understand the question** (pawns): the question is explained; it costs a little score.
- **Unclear:** it is explained again more simply, at a small cost. Unclear twice = piece captured.
- **Not what I wanted:** the piece is captured and your comment guides the next move.
- **Next piece:** you may choose which piece White must move next.

You judge clarity and fit. The engine judges technical quality. A move that breaks something is captured too.

## King results
| Exit | Meaning | Effect |
|---|---|---|
| 0 | all checks pass | **checkmate** |
| 1 | it ran, but a check failed | useful failure; the clock starts |
| 2 | crashed or produced nothing usable | the clock starts, and the last rook is captured |

**No king:** after a failed run a faint king shows where he should have been. He fades with every repair.

**Clock:** 3 repairs in total, questions included. If the king still fails after them, it is **stalemate**. There is no loss.

## Your own project
- Say in a sentence what you want to build or fix. An AI suggests a goal, a checklist, commands and fitting rules. You check and change them, then save. A new project can start empty.
- The saved project stays in your problem list. Play it, or let a computer play it and **join in** at any move.
- You choose the goal: a plan, a first working version, a finished feature, or your own list.
- The king is found when **every command you gave succeeds and you tick every point on your list**. The engine tells you what it sees; you decide.
- White works on a copy. You download the changes, or set the next goal from there.

## Advanced rules
You can switch pieces off, let pawns look at files before they ask, make pieces wait for your OK, block or allow commands, protect files, add checks for the king, change the number of repairs, and set how long explanations may be (45 words by default). The game enforces them, whatever the AI proposes.

## Score
- **Evaluation (-10 to +10), shared by both sides:** progress, clarity, engine grades, captures and troubleshooting.
- **Mate in about N:** the steps still open on the usual way to the king: a question, a look at the data, the program, a test, the final run. It is a count, not a prediction. A daring game can be shorter.
- **Best line:** checkmate first, then clarity, then fewest steps.
- **Rewind:** go back to any move. This opens a new branch and keeps the old game.

## When a game is stuck
- **End or restart**, at the top of every game, works at once. It doesn't wait for the AI or for a program that hangs. The moves so far stay in **Past games**, and you can still go back to one of them.
- **Going round in circles:** if White wants the same move for the fourth time and no file has changed since, the game stops and says so.
- **Limits that always hold:** a model gets 3 minutes to answer, a command 30 seconds, White 24 moves before only the king is left, and then 3 repairs. So no game runs for ever.
- **The app was closed or the computer stopped:** open it again and press *Continue last game*.

## The public leaderboard
A win on a built-in problem can go on the [public board](https://github.com/tarakramr99-rgb/AI-chess/tree/leaderboard). GitHub runs the program again. The Elo there is worked out from the start with the rules above:
- The problem is the opponent and has an Elo of its own. It falls when people do well.
- The first three rated games per player and problem count, and one game per problem and day.
- A program that someone else sent before is refused.

## Elo: one scale for people and models
Elo rates whoever sits in **your** seat. White, the pieces and the engine are always the same models in rated games, so scores compare fairly. Everyone starts at 600.

| Part of a game's worth | Weight |
|---|---|
| Outcome: checkmate, counted only as far as you took part (the average of the two rows below) | 35% |
| Steering: how useful your answers, feedback, choices and approvals were | 35% |
| Understanding: your final explanation of the program, compared with the real code | 30% |

- The engine scores the last two without knowing who played.

**Events** then add or take points, out of 100. The program counts them, not an AI:

| Event | Points |
|---|---|
| The king is found on the first final run | up to +4 |
| No mistakes and nothing captured in the whole game | up to +4 |
| You stop a mistake with "Not what I wanted" | up to +3 each, twice at most |
| A mistake goes through because you called it clear | -3 each, three at most |
| A final run fails | -3 each, three at most |
| A final run fails that nobody had tested first | -3 |
| You go back to an earlier move | -5 each, four at most |
| You take a hint | -5 each, four at most |

"Mistake" means a move the engine graded as a mistake or a blunder. Added points grow with your steering score, so someone who only clicks gets none.

- White can win without your help, so clicking through earns almost nothing.
- **Never costs anything:** saying "unclear" or "I don't understand", a slow AI, many tokens, a lost connection, or ending a stuck game.
- One game counts once, however many branches you make of it. Going back after the end, or taking over from a computer, is practice.
- Below 10 rated games an Elo is provisional and shown with a "?".
- Unrated: ended games, scripted games, games with other models, your own rules or your own code, and games where you skip the last question.

## Model health and economy
Under the board you can open **Model health**: calls, tokens, time, list price, and how full White's memory is. It turns yellow when something needs your attention.

After a game you see how economical it was, next to your usual winning game on the same problem, with up to three concrete tips, such as "ask for a few lines instead of a whole file".

This **does not count for Elo**, on purpose:
- Mostly the model and the problem decide how many tokens are used, not you.
- If tokens counted, asking "explain it more simply" would cost you points. Understanding comes first.
- Different services count tokens differently, so players could not be compared fairly.

## The teacher
After your last answer, **Teach me this game** explains why moves were good, what would have been better, the best line, and one habit for next time, with a small quiz. You can also ask about any move. It comes last so that your own explanation stays your own, and it never changes your Elo.

## Computer players
A Claude model can take your seat. It sees what your screen shows and has the same buttons. You can stop it, then take over from any move.

## How the engine learns
The engine is still an AI model, but it now has a memory of numbers: from each kind of position, how well did each piece do?

- **What counts:** checkmate or not, the number of steps, moves you called unclear or unwanted, second explanations, hints, broken moves, and the place you went back to and why. After a game you can name the move that helped most, a move that was not needed, and what White should do better.
- **How much:** one of your games counts as much as three games between computers. The engine gives numbers for a piece only after about five games that passed through that position.
- **What it changes:** the hints, the engine's grades, up to 2 points of the evaluation, and what White is told about earlier games. What you write becomes a lesson for White.
- **Elo:** learning never changes your past Elo. White does get better on your computer over time, so a later game may be a little easier. The level of the three problems changes only with a new version of the game, and is then the same for everyone.
- **Where:** in `data/engine.jsonl` on your computer. Nothing is sent.

### Training
Under **Create > What the engine learned** computers can play many games. Each game draws random models. One third gets the engine's advice, one third plays without it, and one third tries moves that were tested too little. The page compares the first two, with a range that shows how sure the numbers are. A run stops at your limit for games, minutes or dollars. The dollar limit also estimates the games still running, so the last ones can pass it a little. Only Claude Code tells its price. For other services the game counts a high guess, so a run may stop earlier than needed.

From a terminal: `python3 -m aichess.train --help`

## Transcript
Every game keeps a full record: White's choices and reasons, questions, answers, confusion and new explanations, exact actions and their output, ratings, approvals, engine grades, checks and the final review. Nothing in it is overwritten.
