# Kernel lessons put the attempt first, charge for hints, and count only after a later rewrite

The learner is rebuilding programming skill and asked to be pushed. The obvious lesson shape is to explain the idea, show an example, then set the exercise, with help on tap. We do the reverse. The learner works a hand case and attempts the kernel before any explanation. Hints open one level at a time, after a wait, and each costs a written line before and after. The kernel counts only once its function bodies have been written again from the bare headers at least two days after it first passed.

The reasons are in `docs/research/kernel-lesson-design.md`. Attempting before instruction gave better understanding across 53 studies, provided the teaching then builds on the attempt. Learners click through free hints to the answer. Unrestricted AI help raised practice grades and lowered later unaided grades. And work that passes on the day is often not retained.

## Considered Options

- **Explain first, then practise.** Rejected as the default. It stays available for a stage where nearly everything is new at once.
- **Count the kernel when its tests pass.** Rejected: a pass on the day says little about what was kept.

## Consequences

A stage takes at least two days longer to count than its code takes to write. Hints and learn notes are stored encoded and opened through a command, which is friction and not security. No agent-written counterpart of a kernel may be written before the kernel passes, because it would put the answer in the repo. So an outside tool can stand in until then, as Ordo does for the Stage 0 rating fit.
