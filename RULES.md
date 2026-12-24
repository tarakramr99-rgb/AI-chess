# AI-chess rules (v1)

**Story.** The white king has vanished. The other 15 pieces search for him. He is found when the finished program runs and passes every check.

## Sides
- **White, the player (Opus):** picks which piece moves next and says why.
- **Black, you:** you have no pieces. You answer the pawns, judge every move and give the go-ahead for the queen and king.
- **Engine (a separate Opus):** grades moves and knows the reference lines. White never sees its advice during a game. You can, with **Hint**.

## Pieces
| Piece | Model | What a move does |
|---|---|---|
| Pawn | Haiku | asks you one question |
| Knight | Sonnet | searches the files |
| Bishop | Sonnet | reads a file |
| Rook | Sonnet | writes or edits a file |
| Queen | Sonnet | runs a bash command; powerful, costs 3 steps, needs your OK |
| King | none | runs the program and all checks; needs your OK |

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

**Clock:** 3 troubleshooting moves in total, questions included. If the king still fails after them, it is **stalemate**. There is no loss.

## Score
- **Evaluation (-10 to +10), shared by both sides:** progress, clarity, engine grades, captures and troubleshooting.
- **Mate in N:** the fewest moves left, counted from unfinished milestones. It is a count, not a prediction.
- **Best line:** checkmate first, then clarity, then fewest steps.
- **Rewind:** go back to any move. This opens a new branch and keeps the old game.

## Elo: one scale for people and models
Elo rates whoever sits in **your** seat. White, the pieces and the engine are always the same models in rated games, so scores compare fairly. Everyone starts at 600.

| Part of a game's worth | Weight |
|---|---|
| Outcome: checkmate, counted only as far as you took part (the average of the two rows below) | 35% |
| Steering: how useful your answers, feedback, choices and approvals were | 35% |
| Understanding: your final explanation of the program, compared with the real code | 30% |

- The engine scores the last two without knowing who played. Each hint costs 5 points out of 100, up to 20.
- White can win without your help, so clicking through earns almost nothing.
- Saying "unclear" or "I don't understand" never lowers your Elo.
- Below 10 rated games an Elo is provisional and shown with a "?".
- Unrated: rewound games, scripted games, games with other models as White, and games where you skip the last question.

## Computer players
A Claude model can take your seat. It sees what your screen shows and has the same buttons. You can stop it, then take over from any move.

## Transcript
Every game keeps a full record: White's choices and reasons, questions, answers, confusion and new explanations, exact actions and their output, ratings, approvals, engine grades, checks and the final review. Nothing in it is overwritten.
