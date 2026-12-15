# To do

The working queue. `SPEC.md` is the plan, `ledger.jsonl` is the record of runs, and this file is what happens next.

An idea moves out of **Ideas** only when it meets the branch rule in the spec: it hangs off a named rung and has a bounded first experiment.

## Now: Stage 0, the harness

- [x] Repo setup, guardrails, first commit (agent)
- [x] Append-only ledger log with a generated table (agent)
- [x] Tools: fastchess, Ordo, two opening books, installed by one pinned script (agent)
- [x] Reference engines: shortlist from the CCRL list and pick the set of eight (agent, pick reviewed together)
- [x] Glossary and five decision records (agent)
- [x] Reference engines: build each from source at its pinned tag, one rung file each (agent)
- [x] Smoke test that every player must pass before a rated run (agent)
- [ ] Thinnest slice: random vs greedy-capture, about 100 games, one command gives game files, a rating with error bars and a plot (agent)
- [ ] Plain terminal viewer that replays a stored game (agent)
- [ ] One-line guess at the random vs greedy-capture gap (Colin)
- [ ] Tutor session on Elo and paired-game statistics, state saved in `learning/stage0.md` (Colin)
- [ ] Tests for the Stage 0 kernel (agent)
- [ ] Stage 0 kernel: Elo expected score and the rating fit (Colin)
- [ ] Decide whether to add four reference engines to close the gaps (Rustic Alpha 1, BBC 1.1, Stash 19.0, Weiss 1.3). Blocks the widened pool. (Colin)
- [ ] Widen: one-ply player, all reference engines, pool connectivity checks, results page (agent)
- [ ] Install `uv` and the Rust toolchain on `cpu-48`, then run the setup script there (agent)
- [ ] Run command for `cpu-48` in a Herdr space, with a progress line (agent)
- [ ] Confirm write access to the durable storage folder (agent)
- [ ] Full Stage 0 run on `cpu-48` (agent)
- [ ] Stage 0 note in the notes vault, reviewed together (both)
- [ ] Check the whole history, then make the repo public (both)

## Next

- Stage 1: classic engine. Rust search, Stage 1 kernel (negamax with alpha-beta), web viewer.
- Data inventory in `data/SOURCES.md` before Stage 2.
- Decide how GPU jobs are scheduled and shut off before Stage 3.

## Ideas

- Terminal viewer polish: look at libghostty and Vercel's terminal library, two iterations at most.
- World models, off Stage 6.
- Guess the eval, with the ladder's nets, Jev and a human as contestants.
- Sharpness and human-intuitiveness measures from the per-move logs.
- Jev as a player, as a position judge, and as a prior at the search root.
- Maia-style human move model.
- Lichess bot account as a public showcase and outside check.
- Submit the Stage 7 engine to the CCRL rating list.
- Scaling-law fits.
- Agent research loops in Stage 7, with traces saved.

## Done

- 2026-12-15: spec settled after four interview rounds and an outside review.
