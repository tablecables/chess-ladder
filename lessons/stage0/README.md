# Stage 0 kernel: the Elo expected score and a rating fit

You write three functions in `kernels/stage0_elo.py`. Nothing in that file comes from an agent. This page says what the functions must do. It never says how.

How a lesson runs, and what to keep open, is in [`lessons/README.md`](../README.md).

## Rules

- Type the kernel yourself, using only Python's standard library.
- The hand case comes first. The kernel tests stay closed until its eight questions are answered.
- Write the functions from the top. `performance_rating` is part two, after the first two pass.
- No agent writes or fixes kernel code. Ask about the idea, and the agent answers with a question, a plain fact, or a worked case on other numbers.

## The contract

### The one fact you are given

A rating gap is a statement about odds. A player rated 400 points above another has odds of 10 to 1: it is expected to score 10 points for every 1 the other scores. The scale is smooth and it multiplies. 800 points is 100 to 1, and 200 points is the square root of 10 to 1. A draw is half a point to each side.

### `expected_score(rating_a, rating_b) -> float`

The score A is expected to get per game against B, between 0 and 1.

Example: `expected_score(1800, 1500)` is about 0.849.

### `fit_ratings(results, anchor, anchor_rating=0.0) -> dict[str, float]`

`results` is a list of `(player_a, player_b, score_of_a)`. The score is 1 if A won, 0.5 for a draw and 0 if A lost.

Return a rating for every player, with `anchor` fixed at `anchor_rating`, chosen so that every player's expected total score equals its actual total score.

You may assume the results can be rated. The harness checks that before it fits anything.

Example: with the results `[("ann", "bob", 1), ("ann", "bob", 0.5), ("bob", "ann", 1), ("ann", "bob", 1)]` and the anchor `"bob"`, ann comes out at about 88.7 and bob at 0.

### Part two: `performance_rating(opponent_ratings, score) -> float`

Write this after the first two pass. It is the rating at which a player's expected total against these opponents equals `score`, its actual total. Assume the score is above 0 and below the number of games.

Example: `performance_rating([1500], 0.75)` is about 1691.

## After the tests pass

1. **Learn note.** Read the short explanation against your own code.
2. **Compare.** Only now does an agent write the harness's own fit. Read it against yours and note the differences.
3. **Flashcards.** At most four, for the facts and not the code.
4. **Rewrite,** two or more days later: the bodies go back to `pass` and you write them again from memory.
