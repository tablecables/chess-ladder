# The harness uses its own rating fit, with Ordo and the kernel as cross-checks

Until the Stage 0 kernel passed, Ordo fitted the ratings, so that no answer to the kernel sat in the repo. The harness now uses its own fit, `harness.fit.fit`. It is tested against two independent fits: the hand-written kernel, and Ordo. All three agree, and the two results recorded before the change come out the same.

It is written in Python. One fit of a pool the size of the full Stage 0 run takes about 2 milliseconds, and a full rating with 1,000 refits for the intervals takes under 3 seconds, so there was no case for Rust.

## Considered Options

- **Call the kernel directly.** Rejected: the kernel's function bodies are reset whenever it is rewritten, which would stop the harness. The kernel also takes about 0.3 seconds a fit, which is about 5 minutes for the intervals.
- **Keep Ordo.** Rejected: the project exists to teach these methods, and Ordo had already needed a scale correction, a build workaround and a way round a simulation that never ended.

## Consequences

The harness fit and the kernel reach the same ratings by different routes. The kernel converts each player's actual and expected score rates to Elo and moves half the gap. The harness adds the games up per pair of players and moves each rating by a Newton step. Reading one against the other is the compare step of the Stage 0 lesson.
