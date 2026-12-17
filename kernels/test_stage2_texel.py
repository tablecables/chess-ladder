"""Tests for the Stage 2 kernel: the Texel loss and one gradient step.

The lesson, with the contract for each function, is in `lessons/stage2/README.md`.
The kernel is written by hand in `kernels/stage2_texel.py`. Each test is skipped
until the hand case is done and the function it needs is written.

    uv run pytest kernels/test_stage2_texel.py -q

The expected numbers below were worked out once, outside this repo. No solution
is kept here.
"""

import importlib
import importlib.util
import os
import random

import pytest

from lessons import core as lesson

# The tests can be pointed at another implementation of the same functions.
MODULE = os.environ.get("STAGE2_KERNEL", "kernels.stage2_texel")

PIECES = [1.0, 3.0, 5.0]        # a pawn, a knight and a rook, in pawns

# Six positions. Features are White's count minus Black's: pawns, knights, rooks. Then the result for White.
SMALL = [([1, 0, 0], 1.0), ([0, -1, 0], 0.0), ([2, -1, 0], 0.5), ([-1, 0, 1], 1.0), ([0, 1, -1], 0.0), ([-2, 1, 0], 0.5)]
SMALL_LOSS = {(1.0, 3.0, 5.0): 0.042928406911201304, (1.0, 1.0, 1.0): 0.13305713617889312, (0.0, 0.0, 0.0): 1 / 6}
SMALL_SLOPES = {(1.0, 3.0, 5.0): [-0.0392366311, 0.0170846711, -0.0098563901],
                (1.0, 1.0, 1.0): [0.0328408565, -0.0043095421, -0.0479705228],
                (0.0, 0.0, 0.0): [0.0, 0.0, -0.0479705228]}

# (seed, weights, loss, slopes) for thirty random positions with results of 0, 0.5 or 1.
RANDOM = [
    (0, [1.0, 3.0, 5.0], 0.45702659305155124, [0.007087097266, -0.015839856803, 0.019193515276]),
    (0, [0.5, 2.0, 4.0], 0.4431863301350223, [0.015834230118, -0.012114895679, 0.026934136882]),
    (1, [1.0, 3.0, 5.0], 0.19735788674688964, [0.031660962489, -0.009105933427, 0.00718664674]),
    (1, [0.5, 2.0, 4.0], 0.18441034587127525, [0.025776273016, -0.019414616672, 0.017737275448]),
    (2, [1.0, 3.0, 5.0], 0.31626563136345626, [0.009448696847, 0.019890492895, -0.006303483191]),
    (2, [0.5, 2.0, 4.0], 0.2956741109193203, [0.003352049715, 0.018159558612, 0.004853990364]),
]


def module():
    if "STAGE2_KERNEL" not in os.environ:
        if not lesson.hand_done(lesson.load("stage2"), lesson.progress(lesson.events("stage2"))):
            pytest.skip("do the hand case first: uv run python -m lessons hand stage2")
    if importlib.util.find_spec(MODULE) is None:
        pytest.skip(f"{MODULE} does not exist yet")
    return importlib.import_module(MODULE)


def kernel(name):
    found = module()
    if not hasattr(found, name) or lesson.is_stub(getattr(found, name)):
        pytest.skip(f"{name} is not written yet")
    return getattr(found, name)


def random_positions(seed, n=30):
    rng = random.Random(seed)
    return [([rng.randint(-3, 3), rng.randint(-2, 2), rng.randint(-2, 2)], rng.choice([0.0, 0.5, 1.0]))
            for _ in range(n)]


def games_that_fit(win_chance, seed=1, n=40):
    """Positions whose results are exactly what the piece values predict, so the right weights have no loss at all."""
    rng = random.Random(seed)
    positions = []
    for _ in range(n):
        features = [rng.randint(-3, 3), rng.randint(-2, 2), rng.randint(-2, 2)]
        positions.append((features, win_chance(sum(w * x for w, x in zip(PIECES, features)))))
    return positions


def close(found, expected, tolerance):
    return len(found) == len(expected) and all(abs(a - b) <= tolerance for a, b in zip(found, expected))


# ---- win_chance -------------------------------------------------------------

def test_a_level_evaluation_is_an_even_chance():
    win_chance = kernel("win_chance")
    assert win_chance(0) == pytest.approx(0.5)


@pytest.mark.parametrize("score, chance", [(1, 0.6400649998), (2, 0.7597469266), (4, 0.9090909091),
                                           (-4, 0.0909090909), (8, 0.9900990099), (0.5, 0.5714631174)])
def test_known_evaluations_give_known_chances(score, chance):
    win_chance = kernel("win_chance")
    assert win_chance(score) == pytest.approx(chance, abs=1e-9)


def test_the_chances_for_a_score_and_its_opposite_add_up_to_one():
    win_chance = kernel("win_chance")
    for score in (0.3, 1, 2.5, 7):
        assert win_chance(score) + win_chance(-score) == pytest.approx(1.0)


def test_a_better_evaluation_always_means_a_better_chance():
    win_chance = kernel("win_chance")
    chances = [win_chance(score / 2) for score in range(-20, 21)]
    assert chances == sorted(chances) and len(set(chances)) == len(chances)
    assert 0 < chances[0] and chances[-1] < 1


# ---- loss -------------------------------------------------------------------

def test_one_position_that_was_called_level_but_was_won():
    loss = kernel("loss")
    assert loss([0.0], [([1], 1.0)]) == pytest.approx(0.25)


def test_a_drawn_position_that_was_called_level_has_no_loss():
    loss = kernel("loss")
    assert loss([0.0, 0.0], [([3, -1], 0.5)]) == pytest.approx(0.0)


def test_the_loss_uses_the_evaluation_of_each_position():
    loss = kernel("loss")
    assert loss([1.0, 3.0], [([2, -1], 0.5)]) == pytest.approx(0.019618204169782192, abs=1e-9)


def test_the_loss_is_the_average_over_the_positions_not_the_sum():
    loss = kernel("loss")
    assert loss([1.0, 3.0], [([2, -1], 0.5), ([1, 0], 1.0)]) == pytest.approx(0.07458570426833964, abs=1e-9)
    assert loss([0.0], [([1], 1.0)] * 5) == pytest.approx(0.25)


@pytest.mark.parametrize("weights", list(SMALL_LOSS))
def test_the_loss_on_six_positions(weights):
    loss = kernel("loss")
    assert loss(list(weights), SMALL) == pytest.approx(SMALL_LOSS[weights], abs=1e-9)


@pytest.mark.parametrize("seed, weights, expected, slopes", RANDOM)
def test_the_loss_on_thirty_random_positions(seed, weights, expected, slopes):
    loss = kernel("loss")
    assert loss(weights, random_positions(seed)) == pytest.approx(expected, abs=1e-9)


def test_the_right_weights_have_no_loss_when_the_results_fit_them_exactly():
    loss, win_chance = kernel("loss"), kernel("win_chance")
    positions = games_that_fit(win_chance)
    assert loss(PIECES, positions) == pytest.approx(0.0, abs=1e-12)
    assert loss([1.0, 1.0, 1.0], positions) > 0.01


def test_the_loss_leaves_its_inputs_alone():
    loss = kernel("loss")
    weights, positions = [1.0, 3.0, 5.0], [(list(f), r) for f, r in SMALL]
    loss(weights, positions)
    assert weights == [1.0, 3.0, 5.0] and positions == SMALL


# ---- numeric_gradient -------------------------------------------------------

def test_there_is_one_slope_for_each_weight():
    numeric_gradient = kernel("numeric_gradient")
    assert len(numeric_gradient([1.0, 3.0, 5.0], SMALL)) == 3
    assert len(numeric_gradient([0.0], [([1], 1.0)])) == 1


def test_a_slope_is_negative_when_raising_the_weight_lowers_the_loss():
    # White had an extra pawn and won. Valuing the pawn more predicts that better, so the loss falls.
    numeric_gradient = kernel("numeric_gradient")
    (slope,) = numeric_gradient([0.0], [([1], 1.0)])
    assert slope < 0, "raising the weight lowers the loss here, so the slope must be negative"
    (slope,) = numeric_gradient([0.0], [([1], 0.0)])
    assert slope > 0, "raising the weight raises the loss here, so the slope must be positive"


@pytest.mark.parametrize("weights", list(SMALL_SLOPES))
def test_the_measured_slopes_are_close_to_the_true_ones(weights):
    numeric_gradient = kernel("numeric_gradient")
    found = numeric_gradient(list(weights), SMALL)
    assert close(found, SMALL_SLOPES[weights], 2e-4), (
        f"got {[round(s, 5) for s in found]}, and the true slopes are {[round(s, 5) for s in SMALL_SLOPES[weights]]}. "
        "If they are close but not within 0.0002, check two things: that you measure evenly, a little higher and a "
        "little lower, and that the nudge is neither big nor so tiny that rounding swamps it.")


@pytest.mark.parametrize("seed, weights, expected, slopes", RANDOM)
def test_the_measured_slopes_on_thirty_random_positions(seed, weights, expected, slopes):
    numeric_gradient = kernel("numeric_gradient")
    assert close(numeric_gradient(weights, random_positions(seed)), slopes, 2e-4)


def test_measuring_the_slopes_leaves_the_weights_as_they_were():
    numeric_gradient = kernel("numeric_gradient")
    weights = [1.0, 3.0, 5.0]
    numeric_gradient(weights, SMALL)
    assert weights == [1.0, 3.0, 5.0], "the list of weights you were given has changed: nudge a copy, not the original"


def test_every_slope_is_flat_where_the_weights_fit_exactly():
    numeric_gradient, win_chance = kernel("numeric_gradient"), kernel("win_chance")
    assert close(numeric_gradient(PIECES, games_that_fit(win_chance)), [0.0, 0.0, 0.0], 2e-4)


# ---- gradient_step ----------------------------------------------------------

def test_a_step_moves_each_weight_against_its_slope():
    gradient_step = kernel("gradient_step")
    assert gradient_step([1.0, 3.0], [0.5, -0.2], 2.0) == pytest.approx([0.0, 3.4])


def test_flat_slopes_or_a_rate_of_zero_move_nothing():
    gradient_step = kernel("gradient_step")
    assert gradient_step([1.0, 3.0, 5.0], [0.0, 0.0, 0.0], 10.0) == pytest.approx([1.0, 3.0, 5.0])
    assert gradient_step([1.0, 3.0, 5.0], [0.4, -0.1, 0.2], 0.0) == pytest.approx([1.0, 3.0, 5.0])


def test_a_step_returns_new_weights_and_leaves_the_old_ones_alone():
    gradient_step = kernel("gradient_step")
    weights, slopes = [1.0, 3.0], [0.5, -0.2]
    after = gradient_step(weights, slopes, 2.0)
    assert weights == [1.0, 3.0] and slopes == [0.5, -0.2] and after is not weights


def test_one_small_step_lowers_the_loss():
    loss, numeric_gradient, gradient_step = kernel("loss"), kernel("numeric_gradient"), kernel("gradient_step")
    positions = games_that_fit(kernel("win_chance"))
    start = [1.0, 1.0, 1.0]
    after = gradient_step(start, numeric_gradient(start, positions), 10.0)
    assert loss(after, positions) < loss(start, positions)


def test_a_step_that_is_too_big_overshoots_and_makes_the_loss_worse():
    # Nothing is wrong with your code if this passes: it shows what a rate that is far too high does.
    loss, numeric_gradient, gradient_step = kernel("loss"), kernel("numeric_gradient"), kernel("gradient_step")
    positions = games_that_fit(kernel("win_chance"))
    start = [1.0, 1.0, 1.0]
    after = gradient_step(start, numeric_gradient(start, positions), 500.0)
    assert loss(after, positions) > loss(start, positions)


def test_many_steps_find_the_values_of_the_pieces():
    # Start by calling every piece worth one pawn. A thousand steps later the weights are a pawn, a knight and a rook.
    loss, numeric_gradient, gradient_step = kernel("loss"), kernel("numeric_gradient"), kernel("gradient_step")
    positions = games_that_fit(kernel("win_chance"))
    weights = [1.0, 1.0, 1.0]
    for _ in range(1000):
        weights = gradient_step(weights, numeric_gradient(weights, positions), 10.0)
    assert close(weights, PIECES, 0.02), f"after 1,000 steps the weights are {[round(w, 3) for w in weights]}"
    assert loss(weights, positions) < 1e-6


# ---- part two: gradient -----------------------------------------------------

def test_the_exact_slope_for_one_position():
    gradient = kernel("gradient")
    assert gradient([0.0], [([1], 1.0)]) == pytest.approx([-0.14391156831212787], abs=1e-9)
    assert gradient([0.5], [([2], 0.0)]) == pytest.approx([0.33953764150175486], abs=1e-9)


@pytest.mark.parametrize("weights", list(SMALL_SLOPES))
def test_the_exact_slopes_on_six_positions(weights):
    gradient = kernel("gradient")
    assert close(gradient(list(weights), SMALL), SMALL_SLOPES[weights], 1e-9)


@pytest.mark.parametrize("seed, weights, expected, slopes", RANDOM)
def test_the_exact_slopes_on_thirty_random_positions(seed, weights, expected, slopes):
    gradient = kernel("gradient")
    assert close(gradient(weights, random_positions(seed)), slopes, 1e-9)


def test_the_exact_slopes_agree_with_your_measured_ones():
    gradient, numeric_gradient = kernel("gradient"), kernel("numeric_gradient")
    for seed in range(3):
        positions = random_positions(seed)
        assert close(gradient([0.8, 2.5, 4.5], positions), numeric_gradient([0.8, 2.5, 4.5], positions), 2e-4)


def test_the_exact_slopes_are_worked_out_and_not_measured(monkeypatch):
    # The exact slopes come from the chain rule. They must not be found by calling the loss with nudged weights.
    gradient = kernel("gradient")

    def refuse(*args, **kwargs):
        raise AssertionError("gradient must not call loss or numeric_gradient: work the slopes out with the chain rule")
    monkeypatch.setattr(module(), "loss", refuse)
    monkeypatch.setattr(module(), "numeric_gradient", refuse)
    assert close(gradient([1.0, 1.0, 1.0], SMALL), SMALL_SLOPES[(1.0, 1.0, 1.0)], 1e-9)


def test_the_exact_slopes_leave_the_weights_as_they_were():
    gradient = kernel("gradient")
    weights = [1.0, 3.0, 5.0]
    gradient(weights, SMALL)
    assert weights == [1.0, 3.0, 5.0]
