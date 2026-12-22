# To do

The working queue. `SPEC.md` is the plan, `ledger.jsonl` is the record of runs, and this file is what happens next.

An idea moves out of **Ideas** only when it meets the branch rule in the spec: it hangs off a named rung and has a bounded first experiment.

## Stage 0, the harness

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
- [x] Starter file with function headers, the hand case waiting in the shell pane, and a Rex layout that sets it all up (agent)
- [x] Stage 0 hand case (Colin)
- [x] Stage 0 kernel: `expected_score`, `fit_ratings` and `performance_rating` pass all 31 checks (Colin)
- [x] Lessons run from the chat: questions, help and commands all go through the agent, with two panes open (agent)
- [x] Replace Ordo in the harness with our own rating fit in Python, tested against the kernel and against Ordo (agent)
- [x] Show the Stage 0 learn note in chat (both). The comparison of the kernel with the harness fit goes in the stage note as a few lines, not a session.
- [x] Stage 0 flashcards: four cards added to the Anki deck `Learning`, tagged `ladder::stage0` (both)
- [x] Stage 0 rewrite: waived on 2026-12-17. Colin hand-writes only the ML kernels from here (decision 10). (Colin)
- [x] Add four reference engines to close the gaps: Rustic Alpha 1, BBC 1.1, Stash 19.0, Weiss 1.3 (agent)
- [x] One-ply player, and a match between the three weak anchors, defined but not played (agent)
- [x] One-line guess for the weak-anchors match, and the match played (both)
- [x] One-line lesson from the weak-anchors match, recorded in the ledger (Colin)
- [x] Fit check: a rated run reports the score the ratings predict for each pairing next to the score that happened, and marks the pairings that are further off than chance allows (agent)
- [x] Widen: a match can have each player meet only its nearest neighbours, a run that is cut short can be picked up, and a results page is generated from a run. `matches/stage0-pool.toml` holds the whole pool. (agent)
- [x] One-line guess for the Stage 0 pool run (Colin)
- [x] Full Stage 0 run on the laptop: 2,700 games in 27 pairings, played in 2 hours 10 minutes. The twelve reference engines are rated and the results page is built. The engines won all 300 games against the weak anchors, so those three are off the scale. (agent)
- [x] Bridge players: Rustic Alpha 1 held to a search of 1 to 4 plies. Their match of 1,500 games, fitted together with the pool's 2,700, puts all 19 players on one scale, the weak anchors included. (agent)
- [x] First frontier chart: Harness Elo against nodes searched per move, from the per-move records of the pool and bridge games. It is on the results page and in the readme. (agent)
- [x] Lesson logs and guesses are private from 2026-12-18: `learning/` is out of git and the ledger carries no guesses. (agent)
- [x] Replace Blunders 0.1.0, which crashed in 7 of its 600 games. Stash 9.0.1 took its place on 2026-12-18 and came out at 1360 with no crash or time loss in 400 games. Later matches name Blunders in `without`, which leaves its games out of the fit. (agent)
- [ ] Stage 0 note: a draft is in the private notes vault. Colin reviews it, puts the last section in his own words and keeps it there for the blog post. (Colin)
- [x] The whole history is checked: one identity on every commit, and no private names, paths or keys. It was rewritten once, on 2026-12-18, to take out the learner's private lesson log and guesses and a stray engine profile file. `docs/commit-ids.md` maps the commit ids that earlier runs recorded. (agent)
- [x] The repo is public: https://github.com/tablecables/chess-ladder. It was deleted and created again on 2026-12-18 from the rewritten history, so no old commit is served. Later commits are pushed only on Colin's word. (agent)

## Now: Stages 1 and 2

- [x] Stage 2 lesson, the first ML kernel: the Texel loss and one gradient step. Tests, starter, toolbox, hand case, hints and learn note are written. (agent)
- [ ] Stage 2 kernel: `win_chance`, `loss`, `numeric_gradient` and `gradient_step`, then `gradient` as part two. The lesson is started and its Rex tab is open, with the editor, the tests and the tutor, who has read the lesson and waits for Colin to say go. Do not open a second tab. (Colin)
- [x] Stage 1: classic engine. The Rust search is written, with its board and legal moves from a library (decision 11). Its reference mode agrees with a plain search in Python, the search that plays agrees with the reference mode, and 23 deliberate faults were each caught by a test. Rated on 2026-12-18 as `classic-0.1.0`: 1836, level with Rustic Alpha 3.0.0, from 400 games against its four neighbours fitted with the pool's. (agent)
- [x] Data inventory in `data/SOURCES.md`, a sample of 81,060 Lichess games, and a first position filter that prints what each rule removes. (agent)
- [ ] Stage 1 note: a draft is in the private notes vault, with the search traced on one small position. Colin reads it when he likes. (Colin)
- [x] Data rules for Stage 2, settled with Colin on 2026-12-22 from the walkthrough page. They are in the spec. `data.show` shows them on any game he wants to look at. (both)
- [x] A/B runner, `harness.ab`: a sequential test between two versions of a player. (agent)
- [x] Stage 2 training list: 981,620 positions from 169,511 games, from the start of 16 months. (agent)
- [ ] Texel tuner and the Stage 2 training run. Waits for the kernel to pass. The gain over `classic-0.1.0` is then tested with `harness.ab`, and sized with a match of 1,000 games. (agent)
- [x] Early data for the neural-net stages: the puzzle test set, and part 0 of the Lichess evaluations. Both are pinned and checked by `data.fetch`. (agent)
- [ ] Before any net trains on the evaluations, draw blocks from all 20 parts. The parts are sorted by how often a position was analysed, so part 0 alone is skewed towards openings. (agent)
- [ ] After Stage 2, decide whether Stage 4 (transformers) comes before Stage 3 (NNUE). Its kernel is closer to what Colin wants to learn, and it does not depend on Stage 3. The cost is a weaker classic engine for longer. (both)

## Later: other machines

Decided on 2026-12-16: everything runs on the laptop for now. These wait until scaling has been shown there.

- [ ] Install `uv` and the Rust toolchain on `cpu-48`, then run the setup script there. (agent)
- [ ] Run command for `cpu-48` in a Herdr space, with a progress line (agent)
- [ ] Confirm write access to the durable storage folder (agent)
- [ ] Repeat the Stage 0 pool run on `cpu-48` (agent)
- [ ] Decide how GPU jobs are scheduled and shut off, before the first run that needs the A100.

## Ideas

- Pruning extras for the search, one at a time, each as an A/B match against the version before it: killer moves, null-move pruning, late move reductions, a check extension, aspiration windows. The spec plans these. They wait until the Stage 2 kernel passes.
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
- A way to scale up on Python syntax: a toolbox at the start of each lesson, syntax flashcards, and perhaps a short warm-up of "what does this print" questions in chat.
- Agent research loops in Stage 7, with traces saved.

## Done

- 2026-12-15: spec settled after four interview rounds and an outside review.
