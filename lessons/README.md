# Kernel lessons

A lesson is everything you work through for one kernel. The kernel goes in `kernels/`, and you write it by hand.

A lesson is run from a chat with a coding agent. The agent asks the questions, gives the help, runs every command and records what happened. You write the code.

## What you keep open

Two things, side by side:

- **The editor,** on the kernel file.
- **The tests pane.** It reruns the tests every time you save, and shows one line per function and the first failing check. If a loop in your code never ends, it says so after 30 seconds.

With Rex, the agent sets both up with `uv run python scripts/rex_lesson.py stage0`. Without Rex, open the kernel file in any editor and run `uv run python -m lessons watch stage0` in a terminal beside it.

On editors: micro is a plain terminal editor with no AI features (Ctrl-S saves, Ctrl-Q quits, Ctrl-Z undoes). If you use Cursor, the file `.cursorignore` tells it to keep its AI features out of `kernels/` and `learning/`. Check once that no grey suggestions appear in the kernel file.

## How a lesson goes

1. **Toolbox.** The few pieces of Python the kernel needs, shown on unrelated examples. It is also kept in the lesson's `toolbox.md`, to look back at.
2. **Contract.** The kernel file starts with the function headers and what each must do. Every body you write is `pass`. Plumbing that is not the kernel's idea is given complete.
3. **Hand case.** A few small questions, asked in chat one at a time, before any code. The tests stay closed until they are answered.
4. **Attempt.** Write a plan in your own words, then one function at a time. Ask for help in chat whenever you want it.
5. **Learn note.** A short explanation with a worked example, once the tests pass or when you ask for it.
6. **Compare.** The agent writes its own version only now. Read it against yours.
7. **Flashcards.** At most four per stage, for the facts you would otherwise have to work out again.
8. **Rewrite.** Two or more days later, the function bodies go back to `pass` and you write them again from memory. The kernel counts only after that.

The help is Socratic by default: questions that let you find the next step. When what blocks you is a forgotten fact or a piece of syntax, the agent says it plainly. It never writes the kernel's code.

## Commands the agent runs

```
uv run python -m lessons start stage0     # creates the kernel file with its function headers
uv run python -m lessons next stage0      # the next hand-case question
uv run python -m lessons answer stage0 20 # record an answer to it
uv run python -m lessons help stage0 fit_ratings --level 2 --note "..."   # record help given in chat
uv run python -m lessons learn stage0     # the learn note
uv run python -m lessons status stage0    # where the lesson stands
uv run python -m lessons watch stage0     # the tests pane
```

Everything is logged in `learning/<stage>.jsonl`.

## Lessons

- [Stage 0: the Elo expected score and a rating fit](stage0/README.md)
- [Stage 2: the Texel loss and one gradient step](stage2/README.md), the first machine-learning kernel
