# How AI-chess was built

One entry per working session: what was wanted, what changed, what we learned. Small changes are in the Git commits.

## 2026-12-24: the idea and a first try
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

## 2026-12-24, part 4: a real game, on every device
**Wanted.** Something to share with friends: files to download for every system and the phone, more AI services, more problems, your own rules and your own code, and the feel of a real game. Free and open source.

**Built**
- Two more problems, house prices and handwritten digits, with the same kind of hidden check as Titanic.
- Games on your own code, from a folder or a Git link. The king stands for the goal you choose, such as a plan, a first version or a finished feature, and the next game can go on from there.
- You say what you want in your own words, and an AI prepares the goal, checklist and rules.
- The instructions for every model are readable Markdown files, one per part, and players can change them.
- Texts have a length limit, and old long outputs are shortened before they are read again. Both save tokens.
- Advanced rules for every piece, enforced by the game and not by asking the AI nicely.
- Codex, Gemini and OpenRouter as connections.
- Pieces that move by the rules of chess, sounds, confetti, and a faint king who fades while you repair.
- A teacher who explains the finished game, move by move, with the better line and a small quiz.
- Rows that show the progress from 0% to 100%, the tool under each piece, and pieces that fall back when something breaks.
- Join a computer's game at any move.
- Model health: tokens, calls, time and memory of every model, and tips for playing economically. It never counts for Elo, because then asking for an explanation would cost points.
- A start page with three ways in: Play, Watch and Create.
- Three recorded demo games that show every effect without an AI.
- A phone version that needs no computer, and downloads for Mac, Linux, Windows and Android.
- The MIT licence.

**Design choices**
- The phone runs the same Python engine as the computer, so the rules exist only once.
- A game on your own code works on a copy and ends with a patch. It is never rated or shared.
- For your own goal the engine gives its opinion, but only the player can say that a point is reached.
- Gemini works with an API key only, because Google's terms don't allow other programs to use its command-line sign-in.

**Problems found and fixed**
- The bishop jumped over its own pawns. A check now plays thousands of random games and looks for illegal moves.
- On the phone, the first program could not start: some browsers refuse one kind of worker in a page without its own address.
- On the phone, asking for a game that did not exist yet created its folder, and then the game could not start.
- After a failed final run the "captured" sound drowned out the "no king" sound.

**What the last review found**
- Two Opus reviewers tried to break the game before it went public. One looked for security holes, one played hundreds of random games.
- **A command could reach files outside its folder** by swapping a folder for a link at the right millisecond. Every folder on the way is now opened by itself, so a swap leads nowhere. A test repeats the attack.
- **A command could read the settings of other programs on a Mac,** which can hold keys. Other programs are now invisible.
- Programs could keep running after their move, a clever search pattern could freeze the game, and `Tests/a.py` got around the protection of `tests/a.py`.
- The patch lost pictures and empty files. Git now builds it.
- Going back twice, leaving a page while the AI thinks, and damaged save files caused dead ends.

**What a second review of the fixes found**
- **A command could read what you type in other Terminal windows on a Mac.** They are now closed to it.
- **A program could still outlive its move on a Mac** and change a protected test afterwards. The game now asks the system which programs belong to the locked folder.
- **A patch could delete files that were still there** when a command had made thousands of new ones. A file now counts as deleted only when it is really gone, and protected files never appear in a patch.
- The command to use the patch did nothing in a subfolder of a repository.
- Preparing a game with AI dropped the player's own rules.

**An engine that learns**
- The plan was a thousand games between computers. One real game costs about half a dollar, so the engine first learns from the games people play anyway, for free. Training by computers is optional and has a cost limit.
- How to play shows a picture of the board for every step, Privacy shows what goes where, and the sound button is a speaker.
- The game screen has a shorter answer card, panels with tabs that you can resize and fold, and three layouts that every player can choose from: Focus, Columns and All in view.
- A new trailer.
- Damaged or hand-edited files are put aside, and the game goes on. Found by sending thousands of strange requests, stopping the program at random and pressing every button at random.
- CSV files are shown as a table instead of raw text.
- A Back button and the browser's own Back work on every page, and half-written text is kept.
- Every third training game plays without the engine's advice. Without that comparison nobody could say whether it helps.

**What the third review found**
- **The dollar limit of the training did nothing with API keys,** because only Claude Code tells its price. Other services are now counted with a high guess.
- A long nonsense reply from an AI service could freeze the game, and a very slow one could hold it for hours. Both are now cut off.
- Saved games could be read by other people on the same computer. They are now private.
- A web page for iPhones is ready but not released: other pages at the same web address could read what it saves. Until it has its own address, it forgets the API key when it is closed. The first release is for Mac, Windows, Linux and Android.
- A key pasted into an answer, or left inside a loaded file, is recognised and never sent to a model.
- On a Mac, a command can no longer find out which files exist in the home folder.
- Players are now told before their first real game what leaves their device and what nobody here can control. The full list is in PRIVACY.md.
- Every failure of an AI service now says in plain words what happened and what to do. A test plays through 25 of them.
- After a failure, a player can repair the key or choose another model, and the same game goes on. Before, it kept asking the old model.
- Tools used to build the releases are now fixed to exact versions, so nobody can swap them.

**Ways out, a public board and a demo for Create**
- **End or restart** works on any stuck game, even when the AI hangs. White can no longer repeat the same move for ever.
- The Elo now counts events: catching a mistake adds points; failed final runs, going back and hints cost some. One game counts once, whatever its branches.
- Four short videos with several live game screens at once: a trailer, how to play, how to create, and Android. Together they take less than three minutes.
- A public leaderboard that costs nothing: GitHub runs every program again and works out the Elo. What it can't prove is written on it.
- Create has its own demo: a real game that Claude Haiku played in every role, from the rules to the finished changes.
- Setup has a menu with all models of a service, a folder for finished programs, and a clear **Opt in** and **Opt out**. The collector is online.
- On the phone, an answer that came in after a game was ended by force could show an error. A test now ends a game while the AI hangs, on both versions.
- On phones, choosing an answer opened the keyboard, which covered "Send answer", and "End" pushed "Setup" off the screen. The Android test found both.
- Past games can be opened and reviewed.
- About 8,000 strange requests against the new parts found one weak spot (a model role of the wrong kind), now fixed. Folders that hold keys, such as `.ssh`, can no longer be chosen as a project.
- On Android the menu is there at once. Before, the screen stayed empty until the game engine had loaded. Found on the first real phone.
- A demo has two small buttons at the top, **Pause** and **Exit**, instead of a bar over the game. Exit leads back to the list of demos.

## 1.0.0: the first public version
**AI-chess** shows how an AI writes a program, one chess move at a time. Pawns ask, knights search, bishops read, rooks write, the queen runs commands, and the king is the final test. You answer, judge and decide.

- **Play** three problems: Titanic, house prices and handwritten digits. **Practice mode is free** and needs no AI.
- **Watch** recorded demos, or let a computer play.
- **Create** your own game from an idea or your own code, with your own rules and models.
- **Learn** from grades, a teacher and an Elo rating, and send wins to a public leaderboard.
- Works with Claude Code, Codex, API keys from Anthropic, OpenAI, Gemini and OpenRouter, and models on your own computer. On Android: API keys only.

**Downloads:** `.dmg` for Mac, `.zip` for Windows, `.tar.gz` for Linux, `.apk` for Android 8 or newer. The README explains the first start on each.

**Good to know**
- AI services bill you themselves. Set a spending limit there.
- Real games were tested with Claude Code. Codex and the API keys were tested with stand-ins only, so please report what you see.
- The apps are not signed by Apple or Microsoft, so your computer asks before the first start.
