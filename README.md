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
| `viewer/` | Terminal and web game viewers |
| `learning/` | Tutor session state per stage |
| `data/` | Download and preprocessing scripts (data itself is not in git) |
| `runs/` | Per-run configs and logs (not in git) |

## Setup

```
uv sync
cp local.example.toml local.toml   # then fill in your own machines and storage
git config core.hooksPath .githooks
```

Status: Stage 0 (the harness) is in progress.
