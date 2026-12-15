# chess-ladder

One chess player per method, from a classic search engine to a self-play neural net, all rated on one harness. The result is a plot of playing strength against compute and model size.

The plan is in [SPEC.md](SPEC.md), the working queue is in [TODO.md](TODO.md), and every run is recorded in [LEDGER.md](LEDGER.md), which is generated from `ledger.jsonl`.

## Layout

| Path | What |
|---|---|
| `harness/` | Match runner, rating fit, puzzle benchmark, plots, results page |
| `search/` | Rust alpha-beta search with swappable evaluators |
| `nets/` | Models, training, the searchless and tree-search players |
| `kernels/` | Small hand-written reference implementations and their tests |
| `rungs/` | One named config per rated player |
| `scripts/` | Tool setup and the publishing guard |
| `docs/adr/` | Short records of the decisions that were real trade-offs |
| `viewer/` | Terminal and web game viewers |
| `learning/` | Tutor session state per stage |
| `data/` | Download and preprocessing scripts (data itself is not in git) |
| `runs/` | Per-run configs and logs (not in git) |

## Setup

```
uv sync
scripts/setup_tools.sh                  # match tools, opening books and reference engines, into tools/
uv run python -m harness.smoke          # check that every player starts and returns legal moves in time
uv run pytest
cp local.example.toml local.toml        # then fill in your own machines and storage
git config core.hooksPath .githooks
```

`scripts/setup_tools.sh` needs a C and C++ compiler, `make`, `cargo` and `uv`. It downloads its own copy of Go.

## Licence

The code in this repo is MIT licensed. It imports [python-chess](https://github.com/niklasf/python-chess), which is GPL-3.0-or-later, and it runs reference engines and rating tools that are mostly GPL-3.0. Those are separate works under their own licences. None of their code is in this repo: the setup script fetches them. Anyone who redistributes this code together with them must follow their licences.

Status: Stage 0 (the harness) is in progress.
