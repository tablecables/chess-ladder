# Chess ladder: spec and learning path

**Goal:** learn each main way to build a chess player by building one player per method and rating them all on one harness.

**Headline results**
1. **Peak strength:** the strongest anchor engine a ladder player beats, e.g. "beats engine X, rated N on CCRL, over 1,000 games".
2. **Efficient frontier:** Elo vs training compute vs time per move vs model size, with one command to reproduce any point.
3. **The ledger:** every run with its config, cost, result and lesson.

**Why:** hands-on ML training (data, models, scaling) with an objective score, the evaluation-harness skill set, a public portfolio project, and a link back to Puzzle Star (move probability as puzzle difficulty).

## Ground rules

- Build the measuring stick first. A player doesn't count until the harness has rated it.
- Breadth first in Stages 1–6, so the frontier gets drawn. Depth waits for Stage 7.
- Give each method a bounded first experiment.
- One living ledger: config, machine alias, commit, CPU/GPU hours, result, lesson. The source of truth is `ledger.jsonl`, an append-only event log written by the harness. `LEDGER.md` is generated from it and never edited by hand.
- One working queue (`TODO.md`): current steps, what is next, and an inbox for ideas.
- **A stage with a kernel counts when its learning gate passes:** the stage's kernel is hand-written, its tests pass, and its function bodies have been written again from the bare headers at least two days later. The agent resets the file when that time comes.
- **Only the ML stages have a kernel** (Stages 2 to 6), decided on 2026-12-17. The learner's own time goes to the machine-learning ideas. The Stage 0 kernel stands as written, without the rewrite, and Stage 1 has none.
- **Tutoring happens in the chat, while the kernel is being written.** There is no separate tutor session and no written explanation to hand in.
- **Guesses are a habit, not a gate.** Before a run, make a one-line guess with a range. It is the learner's own and is kept privately in `learning/`, not in the ledger. "No prior" is a valid guess. Don't spend time on it.
- **Every long run is watchable:** it prints a compact progress line (step or games done, current metric, rate, time left) and writes the same to its run folder.

## Who writes what

- **Hand-written, in Python, with the tutor:** one kernel for each ML stage, 20 to 60 lines, with tests supplied up front.
- **Agent-written:** the Rust search, the harness, data pipelines, training code and plumbing.
- **Kernels are test oracles.** The agent-written code must agree with the kernel on a fixed input set, so the hand-written code carries weight in the repo.
- **Agreement needs a shared contract.** Each kernel and its counterpart fix the same conventions in writing before either is trusted.
- **The search has a reference too, written by the agent.** Stage 1 has no kernel, so its oracle is a plain, slow search in the tests, written in Python on another chess library (`search/plain.py`). The Rust search has a reference mode that looks at every move with no table, no ordering and no cutoffs. The two share one set of rules, written at the top of `search/src/reference.rs`: the leaf rule (quiescence on or off), and the terminal, mate-distance and draw scores. The chain of checks has three links:
  - The reference mode gives the same score as the Python search at every depth the Python search can finish.
  - The search that plays gives the same score as the reference mode, with its table off at any depth, and with its table on up to four plies.
  - Deeper than that the table can change a score without being wrong, so it is checked a third way: with the draw rules off and only results of equal depth read back, a position's score depends on the position alone, and the search must then score the same with and without its table at every depth.

| Stage | Kernel | What it checks |
|---|---|---|
| 0 | Elo expected score, a maximum-likelihood rating fit, and a performance rating. Written, and not rewritten. | The harness fit on a small pool |
| 1 | None | |
| 2 | Texel loss and one gradient step | The tuner's loss and gradient |
| 3 | NNUE accumulator incremental update, in integers | Rust accumulator after make/unmake, bit for bit |
| 4 | One attention block and the policy loss | The training model's forward pass |
| 5 | PUCT selection rule and value backup | Child selection and backup signs |
| 6 | Self-play training targets from a recorded trajectory | The self-play data writer |

## Kernel lessons

Each kernel comes with a lesson in `lessons/<stage>/`. The research behind the format is in `docs/research/kernel-lesson-design.md`. How the format changed after the first lesson is in `docs/adr/0008-lessons-run-in-the-chat.md`.

A lesson is run from a chat with a tutor agent, which follows `lessons/tutor.md`. The learner keeps one tab open with three panes: the editor, a tests pane that reruns on every save, and the tutor. The tutor runs every lesson command and reports the result, and it has no tools that edit files. The main session stays the orchestrator for matches, builds and the repo.

1. **Toolbox:** the few pieces of Python the kernel needs, shown in chat on unrelated examples before the attempt.
2. **Contract:** the kernel file starts as a starter: the function headers, with what each must do in its docstring, and every body the learner writes still `pass`. It never says how. Plumbing that is not the kernel's idea is given complete.
3. **Hand case:** a few small cases, asked in chat one at a time and answered before any code. The agent records each answer. The kernel tests stay closed until then.
4. **Attempt:** a plan in the learner's own words, then one function at a time against the tests.
5. **Learn note:** a short explanation with a worked example, shown in chat once the tests pass, or earlier if asked for.
6. **Compare** with the agent-written counterpart, which is written only after the kernel passes.
7. **Flashcards:** at most four per stage, for the facts that would otherwise have to be worked out again. The agent drafts them from the lesson's key moments, and they go into Anki once approved.
8. **Rewrite:** two or more days after the tests first pass, the function bodies go back to `pass` and are written again from memory. This is the one check on what was kept.

- **Help comes in chat and follows four levels:** which behaviour fails, the name of the idea, the steps in words, then a worked case on other numbers. It is Socratic by default. When the block is a forgotten fact or a piece of syntax, the agent says it plainly, and shows syntax on an unrelated example. The agent records the help it gives with `lessons help`.
- **Agents never write kernel code,** in chat or in a file.
- **Showing beats asking.** When a question stalls, the agent runs the learner's own line or equation on a few numbers and lets them react to the output.
- **A lesson is sized for one or two sittings.** The starter gives the plumbing and the learner writes only the idea. When an attempt stalls, the agent moves up a hint level and does not add more questions.
- **Attempt first is the default.** For a stage where nearly everything is new at once, the learn note may come first. That is decided per stage.
- **Hand-roll what the project exists to teach, and borrow the plumbing.** Once a kernel passes, the agent-written counterpart replaces any outside tool that did the same job, and the outside tool stays only as a cross-check in tests. For Stage 0, our own rating fit replaces Ordo. Running games stays with fastchess, and chess rules in Python stay with python-chess.

## Hardware

- **For now, everything runs on one laptop** (`laptop`: an Apple-silicon Mac with 10 fast cores). This is a deliberate first constraint, decided on 2026-12-16. Matches play 8 games at a time.
- **Other machines come later, once scaling has been shown on the laptop.** A 48-core machine (`cpu-48`) and an A100 (`a100`) are available. A stage moves to them only when it is clearly limited by compute, and that move gets its own setup step.
- **Fixed rating hardware:** every rating in one pool comes from the same machine. Rate nets on CPU, or through one batched inference server.
- Hardware is replaceable. The ledger records the machine alias per run.

## Storage

For now, game files stay on the laptop in `runs/` and the small results go in git. The tiers below apply once other machines are in use.

| Tier | What | Where | Backed up |
|---|---|---|---|
| Raw downloads | Lichess game and eval files | The machine's temporary disk | No. A script re-downloads them. |
| Expensive outputs | Filtered training sets, trained weights, full game logs, research traces | ADLS, under one project prefix: `datasets/`, `weights/`, `runs/<id>/`, `traces/` | Yes, copied after every run |
| Small results | Ratings, plots, run configs | Git | Yes |

- The machine's large disk is temporary and is wiped on deallocation. Nothing that is expensive to rebuild stays only there.
- The storage account, container and prefix live in a local config file outside git. Scripts are given only the project prefix, so they cannot touch anything else in the container.
- A data inventory before Stage 2 records each source's size, licence and checksum in `data/SOURCES.md`.

## Publishing guardrails

- The repo is `chess-ladder`, MIT licensed, published under the `tablecables` GitHub account.
- It stays local until Stage 0 is done, then goes public after a one-time check of the full history.
- Commits use a personal identity, set per repo.
- Machines appear by alias only (`cpu-48`, `a100`). No hostnames, internal paths or work account names.
- Data, weights and `.env` are gitignored. API keys live only in the environment.
- The learner's lesson logs and guesses stay out of git, in `learning/`. Decided on 2026-12-18.
- A secret scan runs before every push.
- Stockfish and Lc0 run as separate binaries and are never linked or vendored.
- The Pawn port is a rewrite from the write-up, not a copy of its code.

## Architecture

Two languages: **Rust** for the search, **Python** for the harness, training and kernels. A rung is a named config, not a folder.

Three seams, each with more than one adapter:

- **Player seam (UCI).** All the harness knows about a player. The harness interface is one call: players in, ratings with error bars out.
- **Evaluator seam, inside one search module.** Adapters: piece-square tables, Texel-tuned weights, NNUE. Each stage's gain is isolated to one adapter, using the same search implementation. Evaluators differ in cost, so report nodes/s and a fixed-node comparison next to the clock rating.
- **Net seam (position in, policy and value out).** Used by the searchless player, the PUCT player and self-play. The seam fixes one value convention (range, and always from the side to move), used unchanged in training, terminal scoring and backup.

```
chess-ladder/
  SPEC.md  AGENTS.md  TODO.md  GLOSSARY.md
  docs/adr/  # short records of the decisions that were real trade-offs
  ledger.jsonl  LEDGER.md   # event log, and the table generated from it
  harness/   # match runner, Elo fitting, puzzle benchmark, plots, results page
  anchors/   # the weak anchor players
  matches/   # one file per match: who plays, how many openings, which rules
  results/   # ratings and charts per run (the small results that stay in git)
  scripts/   # tool setup and the publishing guard
  viewer/    # terminal and web game viewers, reading the stored game record
  search/    # Rust: one alpha-beta search, evaluator adapters, UCI. Also the plain Python search it is checked against
  nets/      # Python: models, training, the net seam, searchless and PUCT players
  kernels/   # hand-written Python kernels and their tests
  lessons/   # one lesson per kernel: contract, hand case, hints and learn note
  rungs/     # one named config per rated player
  learning/  # the learner's own lesson logs and guesses (not in git)
  data/      # download + preprocessing scripts (data gitignored)
  runs/      # game files and logs per run (not in git)
```

Tools: `uv`, `cargo`, `python-chess` (legality in Python code), `cozy-chess` (the board and legal moves in the Rust search, decision 11), `fastchess` (matches, SPRT), `Ordo` (an outside rating tool, used only to cross-check our own fit in the tests), Stockfish (pinned version), Lc0 + Maia weights.

## Harness rules (the comparison contract)

- **"Harness Elo," not real Elo.** Fit one joint pool: weak anchors (random, greedy-capture, 1-ply material) → ladder players → reference engines → Maia nets. Never mix it with Lichess or chess.com numbers.
- **Reference engines:** a handful of open-source engines from a public rating list (CCRL), spanning weak to strong, each pinned to a version and built from source. One of them fixes the scale, and the plot shows each one's published rating next to its harness rating. Stockfish at fixed `UCI_Elo` (needs `UCI_LimitStrength=true`) stays in the pool as a secondary reference, because its limiter adds random mistakes and makes a noisy opponent.
- **The reference set** (CCRL Blitz single-CPU ratings, list dated 2026-12-12): Mufasa 0.2.1 (1089), Stash 9.0.1 (1268), Rustic Alpha 1 (1550), Rustic Alpha 3.0.0 (1792), BBC 1.1 (2018), Stash 17.0 (2296), Stash 19.0 (2472), Blunder 8.5.5 (2662), Weiss 1.0 (2896), Weiss 1.3 (3138), Ethereal 12.75 (3425), Stockfish 19 (3792). Neighbours are at most 287 points apart up to 3425, so every ladder player has a reference engine close to its own strength. An engine stays in the set only if it builds from source and plays our time control without crashes or time losses. Blunders 0.1.0 (1265) was in the set until 2026-12-18. It crashed in 7 of its 600 games and was retired, and Stash 9.0.1 took its place. A retired player's rung and games are kept, so that earlier runs can still be read, but a later match names it in `without` and its games are then left out of the fit.
- **The pool must be estimable.** Every player is connected to the rest through games, and no group has only wins or only losses against the others. Stage 0 has a wide gap between the weak anchors and Stockfish, so bridge it with the weaker reference engines, and with bridge players where a gap remains. In the Stage 0 pool the weakest engines won every game against the weak anchors. Rustic Alpha 1 held to a search of 1, 2, 3 and 4 plies fills that gap: it moves at once and plays the same on any machine. The fitter checks both conditions and refuses to report a rating that fails them. When a pool splits, the players the anchor trades points with are rated from the games among them, and every other player is reported as off the scale, above it or below it, with no number.
- **Time controls:**
  - *Ratings and the frontier:* 10s+0.1s, 1 thread, fixed hash. A move may overrun its clock by up to 10 ms before it counts as a loss on time, so that a few milliseconds of process scheduling do not decide games. The margin applies to every match after the Stage 0 pool run, which was played without it.
  - *A/B changes:* the same control, stopped by SPRT. Declare `elo0`, `elo1`, the Elo model, alpha, beta and a game cap in the ledger first; hitting the cap is an "inconclusive" result. SPRT gives a decision, not an effect size, so the reported gain and its error bars come from a separate fixed-size match. `harness.ab` runs the test from a file in `matches/ab/`, with the logistic Elo model and counts over opening pairs. The usual bounds are 0 and 20 Elo, with alpha and beta of 0.05 and a cap of 2,000 games. In simulation that finds a true gain of 30 Elo 98% of the time, usually within about 700 games, and calls a change that does nothing a gain 3% of the time.
  - *Reproducible checks:* a fixed node count, which is hardware-independent. Exact replay is claimed only for deterministic players (single thread, cleared hash, pinned weights). Strength-limited Stockfish and batched-inference players are stochastic and are assessed by repeated runs. Not every reference engine can take part: measured on 2026-12-15, Mufasa, Blunders, BBC, both Weiss versions and Ethereal 12.75 ignore a node limit, and Blunder 8.5.5 honours one but does not repeat exactly. Fixed-node checks against reference engines therefore use Rustic, Stash and Stockfish. The smoke test reports this for every player.
- **A pool grows across runs.** A match file can name earlier runs, and one fit then covers its own games and theirs. A new player plays its own match against the players near it and does not make the whole pool play again: the match names its new players, and only pairings that include one are played. The runs must share the time control, move cap, opening book and machine.
- **Opponents within about ±200 of the player.** Lopsided scores blow up the error bars.
- **Sample size:** 400 games gives about ±35 Elo (95%), 1,000 about ±21.
- **Fit and error bars:** our own fit gives the ratings, on the standard Elo curve, with a draw counted as half a win and half a loss. It is tested against the hand-written Stage 0 kernel and against Ordo. The 95% intervals come from refitting 1,000 resampled copies of the results, where the unit resampled is an opening pair. An interval side that cannot be measured is reported as having no limit, not as a number.
- **Fit check:** a rated run also sets, for each pairing, the score the ratings predict next to the score that happened, and marks a pairing that is further off than chance allows. An interval says how far a rating would move if the match were played again. It does not say whether one number per player describes the pool at all, and for players built on hard rules it may not. The weak anchors are the first example: their ratings miss all three of their pairings by about 13 points of score.
- **Who meets whom:** in a wide pool each player meets only the two players either side of it in strength, because a pairing many hundreds of points apart tells the fit little. Two either side, not one, so that the pairings form loops: on a plain chain the fit matches every pairing exactly and the fit check has nothing to test.
- **Opening book:** a named book (e.g. UHO or 8moves) played as colour-swapped pairs. Deterministic players otherwise replay the same game. Keep a separate held-out book for final ratings.
- **Adjudication fixed up front:** a cap of 300 moves, tablebase and rule-based draws, illegal move = loss. No eval-based draw or resign rules in cross-family rated games, because players report evals on different scales. Log the termination reason of every game. Searchless nets often can't convert won positions, so this rule matters.
- **Seeds:** compare options on the same seed. Also run 3+ seeds once per model family to measure seed noise.
- **Per-move logging:** every rated game stores eval, depth or nodes, time used, and policy probability where the player has one. The side quests then need no re-runs.
- **Frontier:** two 2D plots, Elo vs training compute and Elo vs time per move, with point size = parameters. Record the cost of teacher data (Stockfish labels) separately.

## The path (learn → build → done when)

For a stage with a kernel, "done when" also requires the learning gate. Each stage's first experiment is sized to run on the laptop. Where a stage below names the A100 or CUDA, that is the larger run that waits for other machines.

**Stage 0: Harness (the tracer bullet).**
- Learn: Elo math, pentanomial stats, SPRT, why books and pairs matter.
- Build: fastchess runner, weak anchor players, a chosen and verified set of reference engines, a joint rating fit, PGN storage with per-move logging, crash/timeout handling, frontier plot, generated results page, terminal game viewer.
- Done when: one command rates the weak anchors plus the reference engines, plots them and builds the results page; ratings are reproducible with sensible error bars; the Elo fitter has tests (draws, disconnected pools). Then the repo goes public.

**Stage 1: Classic engine.**
- Learn: minimax, alpha-beta, iterative deepening, quiescence, transposition table. Read Sunfish.
- Build: the Rust search with a material + piece-square-table evaluator and a UCI front end.
- The search starts plain: alpha-beta, iterative deepening, quiescence, a transposition table, and moves ordered by the table's move and then captures. It has no pruning extras. Each extra (killer moves, null-move pruning, late move reductions and the like) comes later as its own A/B match against the version before it, so that every gain has a number.
- The evaluator's weights are hand-made, not fitted: the published "Simplified Evaluation Function" tables. They live in one text file that the Rust and Python code both read, and Stage 2 fits the same weights to data.
- A rung of the ladder's own search is named for its method and the search version, as in `classic-0.1.0`. `scripts/build_search.sh` builds the binary and stamps it with its commit. The version goes up whenever a change makes the search play differently, so that a rating always belongs to one version.
- Done when: rated, and the search's reference mode agrees with a plain, slow search in the tests.

**Stage 2: Texel tuning.**
- Learn: the eval as a logistic model of the game result.
- Build: fit Stage 1's weights on quiet positions labelled with game results. Source: the Lichess game DB.
- Data rules, settled on 2026-12-22: both players rated 1800 or more, a clock of 3 minutes or more, the game ended on the board, no bots. Positions come from past move 8, at most 6 from a game, with no check or capture around them, and with no capture that gains anything by the engine's own quiescence. About a million positions to start, taken from the start of 16 months so that no single night dominates.
- Done when: the gain over Stage 1 is measured by SPRT, with error bars.

**Stage 3: NNUE inside the search.**
- Learn: incremental accumulator updates, quantization. Read `nnue-pytorch` docs/nnue.md and the Chatarunga paper (`deedy/chess-chatarunga` docs/paper.pdf).
- Build: train a small net on the A100 from Lichess evals (filter by depth, dedupe). Add it as a third evaluator adapter.
- Checkpoint before rating: full vs incremental integer eval matches exactly after make/unmake, castling, en passant, promotion and any king-bucket refresh; Rust matches the Python integer reference bit for bit; quantized output stays within a stated error bound of the float output; nodes/s measured.
- Done when: rated.

**Stage 4: Searchless transformers.**
- Learn: Louapre's pretraining series (LR, warmup, seed noise); the Pawn write-up; Schluntz's write-up.
- **4a, small baseline:** Pawn-size (~1M params, 64 board tokens, policy + value heads) in PyTorch/CUDA. Start small-data. A matched reproduction needs about 180M positions to reach Pawn's 74.6%.
- **Puzzle benchmark lives here:** the 10k puzzle set from DeepMind's `searchless_chess`, scored on the full solution line. Remove every solution-line position from training by normalized FEN. Split by game where the source has game IDs. The Lichess eval dump has none, so for that source split by normalized position and say so in the write-up. Pin each dump's checksum and the FEN normalization rule.
- **4b, scale:** a few width/depth/data points on the A100. Keep it to a handful, not a full sweep.
- Done when: each size is a point on the frontier.

**Stage 5: Search on top of the net (PUCT).**
- Use 4a/4b's policy *and* value heads inside AlphaZero-style tree search. Measure what search adds at each model size.
- Checkpoint before rating: on small forced-win and forced-loss trees, from both colours, the search finds the result. This catches backup sign errors that a selection-rule test misses.
- Done when: the same net is rated with and without search.

**Stage 6: Self-play.**
- Warm up on Connect 4 to check RL correctness. Then run chess self-play initialised from 4a's weights, using Stage 5's search to generate targets.
- Record full trajectories: root visit counts for every move, temperature, side to move and model version. Policy targets come from the visit counts and cannot be rebuilt from moves and results alone.
- Timeboxed. Game generation is limited by batched GPU inference, not CPU cores.
- Read Andy Jones, *Scaling Scaling Laws with Board Games*, and the Catan write-up (`jvstokes/catan`).
- Done when: there's an Elo-vs-compute curve, even a short one.

**Stage 7: Push.**
- Pick the best method on the frontier and spend the remaining budget on it. Timeboxed.
- This is where the peak-strength headline and the scaling story come from.
- Research here may be run by agents in a loop. Save every trace (configs tried, results, agent transcripts) under `traces/` in ADLS, and scrub them before any are published.
- Done when: the strongest reference engine beaten is measured on the held-out book, and the write-up is published.

## Branches (the learning tree)

The ladder is the trunk. Side branches are welcome under one rule: a branch hangs off a named rung, reuses the harness or the game logs, and starts with a bounded first experiment.

- **World models (off Stage 6):** a net that predicts the next position, tested by whether planning inside it holds up.
- **Game viewers (off Stage 0):** both read the stored game record, so a viewer is only a reader.
  - *Terminal viewer:* built in Stage 0 to watch the first matches. Look at libghostty and Vercel's terminal library first, then two iterations at most.
  - *Web viewer:* a board with an eval graph on the results page, added with Stage 1.
- More branches get added here as they come up.

## Notes and the blog post

- Each stage ends with a note in the `second-brain` vault: what happened, what was surprising, the stage's plots and screenshots, and a section distilling the understanding gained, reviewed together.
- The blog post is assembled from these notes at the end. Famous reference points (Carlsen's peak rating, Deep Blue estimates) go there as prose with the caveat that they are on a different scale.
- The notes are private drafts and stay out of the public repo.

## Later (after the frontier exists)

- **4c, Maia-style human model:** the metric is move-match accuracy and log loss on held-out games, split by game and month, not Elo. This is the Puzzle Star difficulty hook.
- **Guess the eval:** a fixed set of about 1,000 positions with Stockfish labels. Contestants: the ladder's nets, Jev, and a human.
- **Sharpness and human intuitiveness:** measured from the per-move logs, e.g. the gap between best and second-best move, and the gap between engine choice and Maia's probability.
- **Jev (TypeSafe AI) experiments,** each with a cost cap:
  1. *Jev as a player:* it picks from the legal move list with a choice question and is rated in the pool as a searchless player. Shuffle the move list on every call, because Jev leans toward the first option.
  2. *Jev as a position judge:* on the guess-the-eval set, "which side is better, and by how much" as an ordered score, and "is this position sharp" as a yes/no.
  3. *Only if 1 and 2 look promising:* Jev as a one-off prior at the search root. Never inside the tree; it is far too slow per call.
- **Lichess BOT account:** a public showcase and an outside check, reported separately from harness Elo.
- **Submission to a public rating list (CCRL):** a stretch goal for the Stage 7 engine. Testers decide what they add.
- Scaling-law fits.

## Agent rules

The rules for coding agents live in `AGENTS.md`.

## First session prompt

> Read SPEC.md. Set up the repo skeleton, `uv` project, AGENTS.md, TODO.md, the ledger and the publishing guardrails (per-repo git identity, .gitignore, pre-push secret scan). Build Stage 0 as a tracer bullet: a fastchess runner with a named opening book and colour-swapped pairs, weak anchor players (random, greedy-capture, 1-ply material), a verified set of reference engines from CCRL, a joint Ordo fit with error bars, per-move logging, the frontier plot, a generated results page and a plain terminal game viewer, all from one command. Write the tests for the Stage 0 kernel but not the kernel itself. Don't start Stage 1.

## Reading list (by stage)

- **Stage 0:** fastchess README (pentanomial, SPRT), Ordo docs.
- **Stage 1:** Sunfish source.
- **Stage 3:** `nnue-pytorch` docs/nnue.md; the Chatarunga paper.
- **Stage 4:** Louapre parts 1–2; the Pawn Medium write-up; Schluntz, *Training a Chess Transformer*; DeepMind `searchless_chess`.
- **Stage 6:** Jones, *Scaling Scaling Laws with Board Games*; `jvstokes/catan`.
- **Later:** DeepMind, *Generating Creative Chess Puzzles*; Maia (`CSSLab/maia-chess`); TypeSafe AI docs (question types, model weaknesses).
- **Tutor:** `janestreet/agent_skills` socratic-tutor (MIT; copy the skill directory into the agent's skills folder).

*Reviewed 2026-12-14 by Fable 5.2 and GPT-6 Astra. Merged changes: joint rating pool with weak anchors, the comparison contract, NNUE training moved to GPU, PUCT before self-play, MLX port and 180M data note for Pawn, a behavioral metric for Maia, leakage rules.*

*Revised 2026-12-14 after a design interview. Changes: hand-written kernels as test oracles in place of hand-written rungs, learning gates, Rust search with evaluator and net seams, three time controls with SPRT, publishing guardrails, peak-strength headline, tracer-bullet Stage 0, Stage 7 push, per-move logging, side quests and Jev experiments under Later.*

*Reviewed 2026-12-14 by GPT-6 Astra via Codex after the revision. Merged changes: a written agreement contract for kernels, SPRT parameters declared up front with effect sizes from a separate match, a value convention on the net seam, full self-play trajectories, pool connectivity checks with bridge players, no eval-based adjudication, narrower determinism claims, position-level splits for the eval dump, integer NNUE checks, and node-budget comparisons across evaluators.*

*Revised 2026-12-15 after two more interview rounds. Changes: reference engines from a public rating list as the scale and headline, guesses demoted from gate to habit, storage tiers with ADLS, Herdr for runs, watchable progress output, a Branches section (world models, viewers), stage notes for the blog post, saved research traces.*
