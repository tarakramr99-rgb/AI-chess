# Join in

Ideas, games, problems and code are all welcome. You don't need to be an expert.

- **Play and tell us what confused you.** That is the most useful thing. [Share a game](https://github.com/tarakramr99-rgb/AI-chess/issues/new?template=share-a-game.md) or [report a problem](https://github.com/tarakramr99-rgb/AI-chess/issues/new?template=bug.md).
- **Build your own version.** Change the rules, the engine or the models. The [MIT licence](LICENSE) allows it.

## Change the code
You need Python 3.9 or newer, and Node.js for some tests. There is nothing to install: the game uses only Python's standard library.

```bash
python3 play.py --mock
```

```bash
python3 -m unittest discover tests
```

`docs/HOW_IT_WORKS.md` explains the parts. Please keep to these rules:

1. A model only proposes. Our code checks the proposal and carries it out in the locked folder.
2. Anything a model, a shared game or a cloned project contains is untrusted. Never run it outside the locked folder or put it into a page without escaping.
3. No new packages. Add a test for each rule you change.
4. Write texts so that a beginner can follow them.

## Add a problem
Copy `problems/houses/` and change:

| File | What it holds |
|---|---|
| `problem.json` | title, level, task, the checks and the practice texts |
| `public/` | the files White sees |
| `hidden/` | the answers. White never sees them. |
| `practice.py` | a good short solution, used in practice mode |
| `validate.py` | usually unchanged. It ends with 0 (passed), 1 (ran, but failed) or 2 (crashed). |

Use data that may be shared, and add its source to [THIRD_PARTY.md](THIRD_PARTY.md).
