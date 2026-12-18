# Kernel lessons

A lesson is everything you work through for one kernel. The kernel goes in `kernels/`, and you write it by hand.

A lesson is run from a chat with a tutor, a coding agent that follows [`tutor.md`](tutor.md). The tutor asks the questions, gives the help, runs every command and records what happened. You write the code.

## What you keep open

One tab with three panes:

- **The editor,** on the kernel file, on the left.
- **The tests pane,** top right. It reruns the tests every time you save, and shows one line per function and the first failing check. If a loop in your code never ends, it says so after 30 seconds.
- **The tutor,** bottom right: the chat. It can read the repo and run the lesson commands, and it has no tools that edit files.

With Rex, an agent sets all three up with `uv run python scripts/rex_lesson.py stage2 --tutor`. Without Rex, open the kernel file in any editor, run `uv run python -m lessons watch stage2` in a terminal beside it, and start the tutor with `scripts/tutor.sh stage2` in another.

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

## Commands the tutor runs

```
uv run python -m lessons start stage0     # creates the kernel file with its function headers
uv run python -m lessons next stage0      # the next hand-case question
uv run python -m lessons answer stage0 20 # record an answer to it
uv run python -m lessons help stage0 fit_ratings --level 2 --note "..."   # record help given in chat
uv run python -m lessons learn stage0     # the learn note
uv run python -m lessons status stage0    # where the lesson stands
uv run python -m lessons watch stage0     # the tests pane
```

Everything is logged in `learning/<stage>.jsonl`, which stays on your machine and out of git.

## Lessons

- [Stage 0: the Elo expected score and a rating fit](stage0/README.md)
- [Stage 2: the Texel loss and one gradient step](stage2/README.md), the first machine-learning kernel
