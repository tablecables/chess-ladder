# Stage 0 kernel: the Elo expected score and a rating fit

You write three functions in `kernels/stage0_elo.py`. Nothing in that file comes from an agent. This page says what the functions must do. It never says how.

How to set up your editor and terminal is in [`lessons/README.md`](../README.md).

## How the lesson runs

1. **Start.** `uv run python -m lessons start stage0` creates `kernels/stage0_elo.py` with the three function headers. Each body is `pass`, and each docstring repeats the contract.
2. **Read the contract** below, and nothing else yet.
3. **Hand case.** `uv run python -m lessons hand stage0` asks eight short questions. Work each one out yourself before you write any code. Using Python as a calculator is fine. The kernel tests stay closed until this is done.
4. **Attempt.** Write a plan in your own words as comments, then one function at a time. Keep `uv run python -m lessons watch stage0` running beside your editor: it reruns the tests on every save and shows the first failing check. Each test is skipped until the function it needs exists.
5. **Learn note.** `uv run python -m lessons learn stage0` opens a short explanation with a worked example. It opens 25 minutes after you finish the hand case, or once the tests pass. Read it against your own attempt.
6. **After the tests pass,** do the steps under "After the tests pass" below.
7. **Rewrite.** At least two days later, `uv run python -m lessons rewrite stage0` puts the kernel file back to its bare headers, and you write the bodies again from memory. The kernel counts only after that.

`uv run python -m lessons status stage0` shows where you are at any time.

## Rules

- Type the kernel yourself, using only Python's standard library.
- **Hints cost something.** `uv run python -m lessons hint stage0 <function>` opens one level at a time, four levels per function. Before each you write one line on what you think is wrong, and after it one line on what changed. The next hint opens 25 minutes after you finish the hand case or after your last hint. Levels 1 to 3 contain no code.
- **No agent writes or fixes kernel code,** in chat or in the file. Ask an agent or the tutor about the idea, and it will answer at a hint level.
- Everything you open is logged in `learning/stage0.jsonl`.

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

1. **Explain.** In `learning/stage0.md`, write a few sentences on why your fit works and what would break it.
2. **Say what breaks before you break it.** Which tests fail if you delete the part that fixes the anchor? Write your answer, then try it.
3. **Tutor session.** In a new session, say "teach me Elo ratings and the rating fit", and give the tutor your code and your hint record. Save its state block in `learning/stage0.md`.
4. **Compare.** Only now does an agent write the harness's own fitter. Read it against yours and note the differences.
5. **Flashcards.** Make cards for the facts, not the code: the curve, the condition the fit satisfies, and why a clean sweep has no answer.
6. **Rewrite,** two or more days later.
