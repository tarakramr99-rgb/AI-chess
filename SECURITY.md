# Security

**Found a hole?** Please don't open a public issue. Use [Report a vulnerability](https://github.com/tarakramr99-rgb/AI-chess/security/advisories/new) instead. This is a free-time project, so an answer can take a week. Only the newest release gets fixes.

## What the game protects
| Danger | Protection |
|---|---|
| The AI runs something harmful | Commands run in a locked folder: no internet, no home folder, no changes outside it, with time and size limits. The queen and king wait for your OK. Without a working lock, real games don't start. |
| Another website controls the game | The game listens only on your own computer and refuses requests from other websites. |
| Someone reads your keys | Keys are in one file that only you can read. The AI, the locked folder and shared games never get them. |
| A cloned project attacks you | Only https links. Git hooks, submodules and links are off, and its code runs only in the locked folder. |
| Your project gets damaged | The game works on a copy and gives you a patch to check. |
| A shared game carries something bad | Its form is checked, a person reads it, and it never goes straight into prompts or the leaderboard. |
| You paste a key into an answer or a goal | Keys of well-known services are removed before anything is saved or sent. |
| You pick a folder with keys by mistake | Hidden folders in your home folder, such as `.ssh`, and system folders are refused, as a project and as the place for finished programs. |
| Someone cheats on the public board with a harmful program | GitHub runs it in a locked folder on a throw-away computer without any rights. A second job, which may write, never runs it and checks every field again. |
| On the phone: a program reads your key | Programs run in a separate page without internet that cannot reach the app's data. |

## Please do
- **Read a patch before you use it.** It is code written by an AI. Look closely at scripts, `package.json`, a Makefile, tests and workflows, because they run outside the game once you use them.
- **Look for keys inside your code before you load it.** Files with a secret-looking name, or with a key of a well-known service inside, are left out. A password or an unusual key inside `config.py` is not recognised.
- **Load only projects you trust enough to show to an AI.** Their README, CLAUDE.md or AGENTS.md is read by the AI and can influence it. It can't lift the limits of the locked folder.
- **Use keys with a spending limit.** The dollar limit for training is an estimate for services that don't tell their price.

## What it cannot promise
- Other people who are logged in on the same computer can't open your games or keys. Your keys and instructions are also not in the list of running programs.
- Other people who are logged in on the same computer at the same time can reach the running game.
- Memory and disk use are watched, not strictly limited: a runaway command is stopped after a moment.
- A lock built on the operating system can have holes. Don't play on a computer with secrets you can't risk.
- Commands in the locked folder can read system files and installed programs, such as `/usr` or Homebrew, but not your home folder.
- Rules such as "blocked commands" stop honest mistakes, not a determined program. The locked folder is the real protection.
- What you type and the game's files go to the AI service you choose, under its terms. Nobody here can protect or delete them there. See [PRIVACY.md](PRIVACY.md).
- On the phone, the key is stored inside the app without extra encryption. Use a key with a spending limit.
- The downloads are not signed by Apple or Microsoft, so your system warns you. `SHA256SUMS.txt` in the release shows whether a download was damaged. From the first public release on, `gh attestation verify FILE --repo tarakramr99-rgb/AI-chess` proves that a file was built from this code.
