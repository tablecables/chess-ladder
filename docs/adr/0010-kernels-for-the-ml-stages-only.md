# Hand-written kernels are for the ML stages only

The first kernel, the Elo fit, took the learner about two days. It taught the idea well, but it is not what the project exists to teach him: the machine-learning methods of Stages 2 to 6. So from 2026-12-17 he hand-writes a kernel only for those stages: the Texel loss, the NNUE accumulator, the attention block with its policy loss, PUCT, and self-play targets. Stage 1 has no kernel, and the Stage 0 kernel stands as written without the later rewrite.

This changes parts of decisions 1 and 7. Stage 1's search is still checked against a plain reference, but the agent writes that reference as a slow search in the tests. The rewrite stays as the check on what was kept, for the ML kernels.

## Considered Options

- **Keep a kernel for every stage.** Rejected: negamax with alpha-beta is fiddly to get right and would likely cost days more before the first ML kernel.
- **Keep the Stage 0 rewrite.** Rejected: the same curve and the same fit-by-nudging loop return in the Texel loss, which is a better second meeting with the idea than writing the Elo fit twice.

## Consequences

Stage 1 can be built without waiting on the learner, and the Texel lesson can be prepared at the same time, since a kernel needs only its tests and not the engine. A lesson is now sized for one or two sittings: the starter gives the plumbing, the learner writes only the idea, and when an attempt stalls the agent moves up a hint level and does not add more questions.
