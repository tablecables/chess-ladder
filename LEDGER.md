# Ledger

Generated from `ledger.jsonl` by `uv run python -m harness.ledger render`. Do not edit by hand.

| Run | Planned (UTC) | Stage | Kind | Config | Machine | Commit | CPU h | GPU h | Result | Lesson |
|---|---|---|---|---|---|---|---|---|---|---|
| 20261215-110818-pipeline-check | 2026-12-15T16:08:18Z | 0 | match | matches/pipeline-check.toml | laptop | 88ff0bc | 0.394 | 0.0 | {"forfeits": 0, "games": 40, "ratings": {"blunder-8.5.5": [2662, null, null], "stash-19.0": [2407, 2255, 2515]}} | The pipeline works end to end. The measured gap was 255 against a published 190, inside the interval. Forty games leave an interval about 260 points wide, so a single pairing needs far more games to say anything precise. |
| 20261215-113431-first-slice | 2026-12-15T16:34:31Z | 0 | match | matches/first-slice.toml | laptop | fa43fa3 | 0.016 | 0.0 | {"forfeits": 0, "games": 100, "ratings": {"greedy-capture": [60, 35, 89], "random": [0, null, null]}} | Elo is mainly driven by wins and losses. Greedy-capture gets better at not losing, but it does not aim for checkmate, so it cannot win many more games. |
| 20261217-154753-weak-anchors | 2026-12-17T20:47:53Z | 0 | match | matches/weak-anchors.toml | laptop | 69fb2fd | 0.021 | 0.0 | {"forfeits": 0, "games": 300, "ratings": {"greedy-capture": [171, 145, 197], "one-ply": [325, 304, 350], "random": [0, null, null]}} | For players built on hard rules like these, Elo does not extrapolate well: how one of them does against a second says little about how it does against a third. |
| 20261217-164435-stage0-pool | 2026-12-17T21:44:35Z | 0 | match | matches/stage0-pool.toml | laptop | 211acb1 | 0.0 | 0.0 | {"failed": "bbc-1.1: has no option named Hash"} | No games were played. The smoke test wrongly failed BBC: it lists its Hash option only in a start-up banner, which was missed with all 15 players starting at once. The check was fixed and the pool was started again as a new run. |
