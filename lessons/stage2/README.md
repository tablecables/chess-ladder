# Stage 2 kernel: the Texel loss and one gradient step

This is the first machine-learning kernel. You write five short functions in `kernels/stage2_texel.py`. One helper, `evaluate`, is given. This page says what the functions must do. It never says how.

How a lesson runs, and what to keep open, is in [`lessons/README.md`](../README.md). The Python this kernel needs is in [`toolbox.md`](toolbox.md).

## Rules

- Type the kernel yourself, using only Python's standard library.
- The hand case comes first. The kernel tests stay closed until its six questions are answered.
- Write the functions from the top. `gradient` is part two, after the first four pass.
- No agent writes or fixes kernel code. Ask about the idea, and the agent answers with a question, a plain fact, or a worked case on other numbers.

## The setting

An engine scores a position with an evaluation: a few numbers that describe the position, each multiplied by a weight, added up. Here the numbers are White's count minus Black's for pawns, knights and rooks, and the weights say what each is worth in pawns.

Tuning means choosing the weights so that the evaluation predicts how games end. `positions` is a list of `(features, result)` pairs. The result is 1 if White won the game the position came from, 0.5 for a draw and 0 if White lost.

## The contract

### The fact you are given

An evaluation is treated like a rating gap. An advantage of `SCALE` pawns, which is 4, multiplies White's odds by 10, just as 400 rating points do.

### `win_chance(score) -> float`

The game score White is expected to get, between 0 and 1, when the evaluation is `score` pawns in White's favour.

Example: `win_chance(1.0)` is about 0.640.

### `loss(weights, positions) -> float`

How wrong the weights are about these positions. For each position, take the result minus the win chance of its evaluation, and square it. The loss is the average of those squares.

Example: `loss([1.0, 3.0], [([2, -1], 0.5), ([1, 0], 1.0)])` is about 0.0746.

### `numeric_gradient(weights, positions) -> list[float]`

One slope for each weight, found by trying. The slope along a weight is the loss with that weight a little higher, minus the loss with it a little lower, divided by the distance between the two. The other weights stay where they are.

You pick how much "a little" is. Each slope must come within 0.0002 of the true one, and `weights` must be left unchanged.

Example: `numeric_gradient([0.0], [([1], 1.0)])` is about `[-0.1439]`.

### `gradient_step(weights, gradient, rate) -> list[float]`

New weights, each moved against its slope so that the loss goes down. A weight moves by `rate` times its slope. Return a new list.

Example: `gradient_step([1.0, 3.0], [0.5, -0.2], 2.0)` is `[0.0, 3.4]`.

### Part two: `gradient(weights, positions) -> list[float]`

Write this after the first four pass. It returns the same slopes as `numeric_gradient`, but exact: worked out with the chain rule and not by trying. It may not call `loss` or `numeric_gradient`.

You are given one more fact for it. At a point where the win chance is p, the slope of the win-chance curve is `p * (1 - p) * math.log(10) / SCALE`.

Example: `gradient([0.0], [([1], 1.0)])` is about `[-0.14391]`.

## After the tests pass

1. **Learn note.** A short explanation, read against your own code.
2. **Compare.** Only now does an agent write the real tuner. It must agree with your loss and your gradient.
3. **Flashcards.** At most four, for the facts and not the code.
4. **Rewrite,** two or more days later: the bodies go back to `pass` and you write them again from memory.
