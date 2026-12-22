# chess-ladder

One chess player per method, from a classic search engine to a self-play neural net, all rated on one harness. The result is a plot of playing strength against compute and model size.

The plan is in [SPEC.md](SPEC.md), the working queue is in [TODO.md](TODO.md), and every run is recorded in [LEDGER.md](LEDGER.md), which is generated from `ledger.jsonl`.

## Results so far

Stage 0, the harness, and Stage 1, the classic engine, are done. Twenty players are rated on one scale: three weak anchors, four bridge players, twelve open-source reference engines and the ladder's first own player. Each reference engine's published rating is shown next to its harness rating, for comparison.

![Harness ratings of 20 players, each with its 95% interval](docs/ratings.png)

The ladder's own player is `classic-0.1.0`, marked with a star: a plain alpha-beta search with hand-made piece-square tables. It came out at 1836 in its own match and stands at 1835 in the latest fit, level with Rustic Alpha 3.0.0, a reference engine built from about the same techniques.

![Harness Elo against nodes searched per move, with the frontier](docs/frontier.png)

A first frontier: strength against search effort. The grey staircase joins the players that no other player beats with less search.

The full table, the fit check for every pairing and how the games were played are on the results page, [`docs/index.html`](docs/index.html), which is generated from the latest run. Every run, with its result and its lesson, is in [LEDGER.md](LEDGER.md). Runs from before 18 December 2026 record commit ids from an earlier history, and [docs/commit-ids.md](docs/commit-ids.md) maps them.

## Layout

| Path | What |
|---|---|
| `harness/` | Match runner, rating fit, puzzle benchmark, plots, results page |
| `search/` | Rust alpha-beta search with swappable evaluators, and the plain Python search it is checked against |
| `nets/` | Models, training, the searchless and tree-search players |
| `kernels/` | Small hand-written reference implementations of the ML ideas, and their tests |
| `lessons/` | One lesson per kernel: the contract, hand case, hints and learn note |
| `anchors/` | The weak anchor players: random, greedy-capture and one-ply |
| `rungs/` | One named config per rated player: weak anchors, bridge players, reference engines, ladder players |
| `matches/` | One file per match: who plays, how many openings, which rules |
| `results/` | Ratings and charts per run |
| `scripts/` | Tool setup, the build of the ladder's own search, the publishing guard, and the lesson layout and tutor launchers |
| `docs/adr/` | Short records of the decisions that were real trade-offs |
| `docs/index.html` | The results page, generated from the pool's latest run |
| `viewer/` | Terminal and web game viewers |
| `learning/` | The learner's own lesson logs and guesses (not in git) |
| `data/` | Download and preprocessing scripts (data itself is not in git) |
| `runs/` | Game files and logs per run (not in git) |

## Setup

```
uv sync
scripts/setup_tools.sh                  # match tools, opening books and reference engines, into tools/
scripts/build_search.sh                 # the ladder's own search, into tools/bin/, stamped with its commit
uv run python -m harness.smoke          # check that every player starts and returns legal moves in time
uv run pytest                           # the Python tests, which also build the search and check it over UCI
cargo test --manifest-path search/Cargo.toml    # the search's own tests
cp local.example.toml local.toml        # then fill in your own machines and storage
git config core.hooksPath .githooks
```

`scripts/setup_tools.sh` needs a C and C++ compiler, `make`, `cargo` and `uv`. It downloads its own copy of Go.

## Rating a match

```
uv run python -m harness.run matches/pipeline-check.toml       # play, fit, chart and record one match
uv run python -m harness.run matches/stage0-pool.toml --page   # the whole pool, about three hours, and the results page
uv run python -m harness.run matches/stage0-pool.toml --resume <run id>    # pick up a run that was cut short
uv run python -m harness.run matches/stage0-bridge.toml --page # a later match, fitted together with the pool's games
uv run python -m harness.run matches/stage1-classic.toml --page    # a new player joins by meeting only its neighbours
uv run python -m harness.run matches/stage0-stash9.toml --page     # one engine replaces another, whose games are left out
uv run python -m harness.ab matches/ab/<name>.toml             # is a new version stronger than the last one?
uv run python -m viewer.replay runs/<run id>/games.pgn         # list the games of a run
uv run python -m viewer.replay runs/<run id>/games.pgn 1       # step through game 1 in the terminal
```

A run smoke-tests every player, plays the games with fastchess one pairing at a time, fits the ratings, and writes `results/<run id>/ratings.json` and `ratings.png`. The fit is the project's own, tested against a hand-written reference in `kernels/` and against Ordo. The 95% intervals come from refitting resampled opening pairs. The run also checks the fit against each pairing: it prints the score the ratings predict next to the score that happened, and marks the pairings that are further off than chance allows.

## Data

```
uv run python -m data.lichess 2024-01 --megabytes 25           # the first 25 MB of one month of Lichess games
uv run python -m data.fetch puzzles evals-0000                 # pinned files for the neural-net stages
uv run python -m data.positions data/raw/<file>.pgn.zst        # the position filter, and what each rule removes
uv run python -m data.show data/raw/<file>.pgn.zst             # what the filter makes of every position of one game
```

Where each source comes from, its licence, size and checksum are in [`data/SOURCES.md`](data/SOURCES.md). No data is in git.

## Working through a kernel lesson

```
uv run python -m lessons start stage0     # then read lessons/stage0/README.md
uv run python -m lessons hand stage0      # the hand case, answered before any code
uv run python -m lessons watch stage0     # rerun the kernel's tests on every save
uv run python -m lessons status stage0    # where you stand
```

How to set up an editor and terminal for this is in `lessons/README.md`. The kernel in `kernels/` is written by hand. Hints and the learn note are kept encoded so they are not read by accident, and the `lessons` command opens them one at a time and logs it.

## Licence

The code in this repo is MIT licensed. The Rust search is built on [cozy-chess](https://github.com/analog-hors/cozy-chess), which is MIT licensed too. The Python code imports [python-chess](https://github.com/niklasf/python-chess), which is GPL-3.0-or-later, and it runs reference engines and rating tools that are mostly GPL-3.0. Those are separate works under their own licences. None of their code is in this repo: the setup script fetches them. Anyone who redistributes this code together with them must follow their licences.

Status: Stage 1, the classic engine, is rated. Stage 2, Texel tuning, is next.
