# Privacy: what stays with you, and what doesn't

**In short:** AI-chess runs on your own device. We, the people who make it, have no server that sees your games, your code or your keys. But a real game needs an AI, and **everything the AI has to read goes to the AI service you choose**. From then on, that service's rules apply, not ours.

## What stays on your device
| What | Where |
|---|---|
| API keys | On a computer: in `~/.config/ai-chess/settings.json`, which only your user account can read. On Android: inside the app. A key is sent only to its own service, to sign you in there. |
| Your name in the game | In the game's `data` folder. The game doesn't tell it to the AI. |
| Saved games, Elo and what the engine learned | In the same folder. Other user accounts on the computer can't open it. |
| Your original project | Never changed. The game works on a copy and gives you a patch. |

There are no ads, no tracking and no usage statistics. Practice mode and the demo games use no AI and send nothing.

## What leaves your device
| When | What is sent | To whom |
|---|---|---|
| **You play a real game** | Everything you type in the game: answers, comments, goals, your own rules and the final explanation. Also the task, the files the pieces read or write, search results and what commands print. | The AI service you chose for each role in Setup |
| **You load your own code** | Parts of your code, file names, and texts such as README or CLAUDE.md. This starts when you prepare the game, before the first move. | The same AI services |
| **You load a project by link** | An ordinary download request | The website in the link, such as GitHub |
| **A computer plays, or you train the engine** | The same as in a real game, many times | The same AI services |
| **You press Dictate** | Your voice. Many browsers send it to their maker to turn it into text. | The maker of your browser or phone |
| **You share a game in a GitHub issue** | The game file, with everything you typed | Everyone: issues are public |
| **You say yes to automatic sharing** (not switched on yet) | Finished games on the three built-in problems, with everything you typed, but without your name | The project's own database at Cloudflare, for up to one year. You can delete your games in Setup. |

**If you want nothing to leave:** choose Ollama or LM Studio in Setup for *every* role and use a model that runs on your computer. Some of these programs also offer models that run in the cloud, so check which one you picked. Don't use Dictate.

## What we can't control
Once something has reached an AI service, we can't see it, protect it, change it or delete it. The service decides:
- how long it keeps your text and code,
- whether people may read them, for example to look for misuse,
- whether they are used to train models. This can differ between free and paid plans,
- in which country they are stored, and what happens if that service is hacked.

A service such as OpenRouter passes your text on to further companies. Claude Code and Codex are programs of their own, with their own settings and logs. **Read the terms and the privacy settings of your service before you play.** To have something deleted there, ask that service.

## Please don't type or load
- passwords, API keys or bank details,
- health data or other personal details, yours or someone else's,
- code or documents of an employer, client or school, unless you are allowed to send them to that AI service.

The game removes keys of well-known services and leaves out files that look secret. **This is a safety net, not a guarantee.** It doesn't recognise ordinary passwords, names, addresses or unusual keys.

## What you are responsible for
- You decide what you type and load, which service you use and what you share.
- You pay your AI service. Cost figures in the game are estimates. Set a spending limit at the service.
- AI makes mistakes. Read a patch and test it before you use it.
- Follow the terms of your AI service, including its minimum age.

AI-chess is free and comes "as is", without any warranty. The [MIT licence](LICENSE) limits the liability of its authors as far as the law allows. This page explains how the game works. It is not legal advice.

## How it is protected
See [SECURITY.md](SECURITY.md) for the locked folder, the known limits, and how to report a problem. Please don't put private details in a public issue.
