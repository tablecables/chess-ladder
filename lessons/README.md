# Kernel lessons

A lesson is everything you work through for one kernel. Each stage has a folder here with its lesson page. The kernel itself goes in `kernels/`, and you write it by hand.

## Setting up your screen

**With Rex,** one command builds the whole layout:

```
uv run python scripts/rex_lesson.py stage0
```

It starts the lesson, then opens a tab with the editor on the kernel file on the left, the tests rerunning at the top right and the hand case waiting for your first answer at the bottom right. Everything you need to begin is in that one tab. Run it from a terminal inside Rex, or add `--session NAME` from elsewhere.

**Without Rex,** two windows side by side are enough.

**Left: an editor with the kernel file open.** Two options:

- **Cursor.** Open the repo folder. It finds the Python environment in `.venv` by itself. The file `.cursorignore` tells Cursor to keep its AI features away from `kernels/` and `learning/`. Check this once: type in the kernel file, and no grey suggestions should appear. If they do, turn Cursor Tab off for the file from the menu in the bottom-right corner.
- **micro,** a plain editor that runs in the terminal. `brew install micro`, then `micro kernels/stage0_elo.py`. Ctrl-S saves, Ctrl-Q quits, Ctrl-Z undoes, and the mouse works. It has no AI features at all.

**Right: a terminal, split in two.** In Ghostty, Cmd+D splits to the right and Cmd+Shift+D splits downward. Cmd+[ and Cmd+] move between the panes.

- **Top pane:** `uv run python -m lessons watch stage0`. It reruns the tests every time you save, and shows one line per function and the first failing check. Ctrl-C stops it.
- **Bottom pane:** the lesson commands, starting with the hand case. Later, `uv run python -i kernels/stage0_elo.py` opens Python with your functions loaded, so you can call them by hand. Run it again after you change the file.

## Commands

```
uv run python -m lessons start stage0     # begin: creates the kernel file with its function headers
uv run python -m lessons hand stage0      # the hand case, answered before any code
uv run python -m lessons watch stage0     # rerun the tests on every save
uv run python -m lessons hint stage0 fit_ratings    # the next hint for one function
uv run python -m lessons learn stage0     # the learn note, after your own attempt
uv run python -m lessons status stage0    # where you stand
uv run python -m lessons rewrite stage0   # start the rewrite from the bare headers
```

## Lessons

- [Stage 0: the Elo expected score and a rating fit](stage0/README.md)
