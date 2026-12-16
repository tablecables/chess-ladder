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
- [x] Thinnest slice built: one command gives game files, ratings with intervals and a chart. Checked on two reference engines (agent)
- [x] Random and greedy-capture players (agent)
- [x] Plain terminal viewer that replays a stored game (agent)
- [x] One-line guess at the random vs greedy-capture gap (Colin)
- [x] Run `matches/first-slice.toml` with that guess (agent)
- [x] One-line lesson from the first match, recorded in the ledger (Colin)
- [x] Tests for the Stage 0 kernel, in `kernels/test_stage0_elo.py` (agent)
- [x] Stage 0 lesson: contract, hand case, hint levels, learn note, and the `lessons` command (agent)
- [x] Watch mode for kernel tests, and editor settings that keep AI completion out of `kernels/` (agent)
- [ ] Check in Cursor that no AI suggestions appear in the kernel file (Colin)
- [x] Starter file with function headers, the hand case waiting in the shell pane, and a Rex layout that sets it all up (agent)
- [ ] Stage 0 hand case: `uv run python -m lessons hand stage0` (Colin)
- [ ] Stage 0 kernel: `expected_score`, `fit_ratings`, then `performance_rating`, in `kernels/stage0_elo.py` (Colin)
- [ ] Explain in `learning/stage0.md`, then the tutor session on Elo ratings and the rating fit (Colin)
- [ ] Replace Ordo in the harness with our own rating fit, which must agree with the kernel. Keep Ordo as a cross-check in tests. Only after the kernel passes. (agent)
- [ ] Compare the kernel with that fit, and make flashcards for the facts (Colin)
- [ ] Rewrite the kernel from its bare headers, two or more days after it first passes (Colin)
- [x] Add four reference engines to close the gaps: Rustic Alpha 1, BBC 1.1, Stash 19.0, Weiss 1.3 (agent)
- [x] One-ply player, and a match between the three weak anchors, defined but not played (agent)
- [ ] One-line guess for the weak-anchors match (Colin)
- [ ] Widen: all reference engines in one pool, results page (agent)
- [ ] Full Stage 0 run on the laptop: the weak anchors and all twelve reference engines in one pool (agent)
- [ ] Stage 0 note in the notes vault, reviewed together (both)
- [ ] Check the whole history, then make the repo public (both)

## Next

- Stage 1: classic engine. Rust search, Stage 1 kernel (negamax with alpha-beta), web viewer.
- Data inventory in `data/SOURCES.md` before Stage 2.

## Later: other machines

Decided on 2026-12-16: everything runs on the laptop for now. These wait until scaling has been shown there.

- [ ] Install `uv` and the Rust toolchain on `cpu-48`, then run the setup script there. (agent)
- [ ] Run command for `cpu-48` in a Herdr space, with a progress line (agent)
- [ ] Confirm write access to the durable storage folder (agent)
- [ ] Repeat the Stage 0 pool run on `cpu-48` (agent)
- [ ] Decide how GPU jobs are scheduled and shut off, before the first run that needs the A100.

## Ideas

- Terminal viewer polish: look at libghostty and Vercel's terminal library, two iterations at most.
- Weak anchors report nothing per move, so their game records have no clock or policy data. Have them report the chance they gave the move they played.
- World models, off Stage 6.
- Guess the eval, with the ladder's nets, Jev and a human as contestants.
- Sharpness and human-intuitiveness measures from the per-move logs.
- Jev as a player, as a position judge, and as a prior at the search root.
- Maia-style human move model.
- Lichess bot account as a public showcase and outside check.
- Submit the Stage 7 engine to the CCRL rating list.
- Scaling-law fits.
- Flashcards from key moments, pushed to Anki as they happen. A card is made only after Colin has produced the fact himself, drafted from his own words in the lesson log and the ledger, one fact per card. Deck and timing still to be decided.
- A second kernel for the stopping rule of A/B tests (SPRT), when A/B testing starts in Stage 2.
- Agent research loops in Stage 7, with traces saved.

## Done

- 2026-12-15: spec settled after four interview rounds and an outside review.
