# Rust search, with hand-written Python kernels as test oracles

The project exists for learning, but a Python search runs at roughly ten thousand nodes per second, far too slow to compare fairly with a neural evaluation. We write the search once in Rust, by agent, and have the learner hand-write a short Python kernel of each stage's core idea. The Rust code must agree with the kernel on a fixed input set, so the hand-written code is load-bearing and the learning is checked by tests.

## Considered Options

- **Hand-write the first two engines in Python, then port to Rust.** Rejected: the port would land at the same time as the neural evaluation, so its speed gain could not be separated from the evaluation's gain.
- **Agents write everything.** Rejected: nothing would force the learner to understand the core of each method.

## Consequences

Agreement only means something if both sides share written conventions (leaf rule, mate and draw scores). The optimized search is therefore tested against a plain reference mode of the Rust search, and only the reference mode is tested against the kernel.
