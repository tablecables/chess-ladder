# Chess ladder

A learning project that builds one chess player per method and rates them all on one harness, to compare playing strength against compute and model size.

## Language

### The path

**Ladder**:
The ordered sequence of stages, from the harness to the final push.
_Avoid_: Roadmap, curriculum

**Stage**:
One step of the ladder, with something to learn, something to build and a condition for being done.
_Avoid_: Phase, milestone, level

**Branch**:
A side experiment that hangs off one stage, reuses the harness or the game records, and starts with a bounded first experiment.
_Avoid_: Side quest, tangent

**Push**:
The final stage, where the remaining budget goes into the single best method.

**Learning gate**:
A condition on the learner, not the code, that a stage with a kernel must meet to count: its hand-written kernel passes its tests, and passes again after a rewrite. Only the ML stages have a kernel.

**Kernel**:
A short, hand-written reference implementation of a stage's core idea, which the agent-written code must agree with.
_Avoid_: Exercise, oracle, snippet

**Lesson**:
Everything the learner works through for one kernel: the contract, the hand case, the hints, the learn note and what follows a pass.
_Avoid_: Exercise, tutorial, course

**Contract**:
The part of a lesson that says what the kernel's functions must do, and never how.
_Avoid_: Spec (which means SPEC.md), instructions

**Starter**:
The file a kernel begins as: the function headers and what each must do, with every body the learner writes still `pass`. It never says how. Plumbing that is not the kernel's idea may be given complete.
_Avoid_: Skeleton, template, scaffold

**Toolbox**:
The few pieces of Python syntax a kernel needs, shown on unrelated examples before the attempt.
_Avoid_: Primer, cheat sheet

**Hand case**:
A few small cases the learner works out and answers before writing any code.
_Avoid_: Prediction, warm-up, quiz

**Hint level**:
One of four steps of help for a function, from "which behaviour fails" to a worked case on other numbers. Only the last may contain code.
_Avoid_: Clue, tip

**Learn note**:
The short explanation of a kernel's idea, opened only after the learner's own attempt.
_Avoid_: Solution, tutorial, theory

**Rewrite**:
Writing a kernel's function bodies again from its bare headers, two or more days after it first passed.
_Avoid_: Review, redo

**Reference mode**:
A deliberately plain way of running the search, with no pruning extras, whose results are comparable with a plain, slow search in the tests.

**Plain search**:
The slow search in Python that the reference mode is checked against. It shares the rules and the weights with the Rust search and nothing else.
_Avoid_: Oracle, naive search

**Pruning extra**:
A way of making the search skip more than plain alpha-beta does, at some risk to its answer. Each one is added as its own measured change.
_Avoid_: Heuristic, trick, optimisation

### Players

**Player**:
Anything that can be given a position and return a move, and so can be rated.
_Avoid_: Bot, agent, engine (when meaning any player)

**Rung**:
One named, fixed configuration of a player that gets a rating.
_Avoid_: Variant, entry

**Weak anchor**:
A trivial player (random, greedy-capture, one-ply) that fixes the bottom of the pool.
_Avoid_: Baseline

**Reference engine**:
An outside engine at a pinned version with a published rating, used to fix the scale and to state the headline.
_Avoid_: Anchor (unqualified), opponent, benchmark engine

**Ladder player**:
A player built in this project, as opposed to an outside engine or an anchor. Each stage adds at least one.

**Evaluator**:
The part of a search player that scores a position. The search stays the same while the evaluator changes.
_Avoid_: Eval function, scorer

**Net**:
A trained model that maps a position to a move distribution and a value.
_Avoid_: Model (unqualified), network

### Measuring

**Harness**:
The one measuring stick: it plays matches between players and returns ratings with error bars.
_Avoid_: Benchmark, test suite

**Match**:
A fixed set of players, openings and rules, played as one run. Every pair of players meets, unless the match says each player meets only its nearest neighbours in strength, or names its new players, who are then in every pairing played.
_Avoid_: Tournament, gauntlet (unless only some pairs meet)

**Pairing**:
Two players who meet in a match, and the games between them.
_Avoid_: Matchup, fixture

**Opening pair**:
The two games two players play from the same opening, one with each colour. It is the unit that intervals are resampled over.
_Avoid_: Game pair, round

**Pool**:
The set of players rated together in one fit, so their ratings share a scale.
_Avoid_: League, ladder (for this meaning)

**Harness Elo**:
A rating on the pool's own scale. It is not a human rating and not a rating from any website.
_Avoid_: Elo (unqualified), rating (when the scale matters)

**Published rating**:
A reference engine's rating on a public rating list, shown next to its Harness Elo but never mixed with it.

**Game record**:
The stored account of one rated game: its moves plus per-move evaluation, effort and timing.
_Avoid_: PGN (when the per-move data matters), log

**Interval**:
The range a rating would plausibly fall in if the match were played again, at 95%. A side can have no limit when too few results pin it down.
_Avoid_: Error bar (for the concept), margin, plus or minus

**Off the scale**:
Said of a player that took no point off the rated players, or dropped none to them. The direction of the gap is known and its size is not, so the player gets no rating.
_Avoid_: Unrated (which also covers players that have not played), infinite rating

**Bridge player**:
A player of a strength between two groups that never traded points, added so that the gap between them can be measured.

**A/B test**:
Two versions of one player, playing each other until the games show whether the new one is stronger. It gives a decision, never a size.
_Avoid_: SPRT (which is the stopping rule), match (which has a fixed length)

**Fit check**:
The comparison, pairing by pairing, of the score the ratings predict with the score that happened. It shows when one rating per player does not describe a pool, which an interval cannot show.
_Avoid_: Goodness of fit, residuals

**Frontier**:
The plot of Harness Elo against training compute, time per move and model size.
_Avoid_: Pareto chart, leaderboard

### Bookkeeping

**Run**:
One execution of a match, a training job or a data job, with a fixed config and commit.
_Avoid_: Job, experiment

**Ledger**:
The append-only record of every run: what was planned, what resulted and what was learned.
_Avoid_: Log, journal

**Guess**:
A one-line estimate with a range, made before a run. "No prior" is a valid guess. It is the learner's own and is kept out of the public record.
_Avoid_: Prediction, hypothesis

**Trace**:
The saved record of an agent-run research loop: the configs tried, the results and the transcripts.
