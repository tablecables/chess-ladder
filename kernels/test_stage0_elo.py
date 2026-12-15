"""Stage 0 kernel: the Elo expected score, and a rating fit.

This file is the exercise. The kernel is yours to write, by hand, in
`kernels/stage0_elo.py`. Each test below is skipped until the function it needs
exists, so you can write one function at a time.

Write two functions.

    expected_score(rating_a, rating_b) -> float
        The score A is expected to get per game against B, from 0 to 1.

    fit_ratings(results, anchor, anchor_rating=0.0) -> dict[str, float]
        `results` is a list of (player_a, player_b, score_of_a). The score is
        1 if A won, 0.5 for a draw and 0 if A lost.
        Return a rating for every player, with `anchor` fixed at
        `anchor_rating`, chosen so that every player's expected total score
        equals its actual total score.
        You may assume the results can be rated. The harness checks that
        before it fits anything.

Run the tests with:

    uv run pytest kernels -q

The last test compares your fit with the harness's own, which is done by Ordo.
"""

import importlib
import importlib.util
import os
import random

import pytest

# The tests can be pointed at another implementation of the same two functions.
MODULE = os.environ.get("STAGE0_KERNEL", "kernels.stage0_elo")


def kernel(name):
    if importlib.util.find_spec(MODULE) is None:
        pytest.skip(f"{MODULE} does not exist yet")
    module = importlib.import_module(MODULE)
    if not hasattr(module, name):
        pytest.skip(f"{name} is not written yet")
    return getattr(module, name)


def series(a, b, wins, draws, losses):
    """Results between a and b from a's side: that many wins, draws and losses."""
    return [(a, b, 1.0)] * wins + [(a, b, 0.5)] * draws + [(a, b, 0.0)] * losses


# ---- expected_score ---------------------------------------------------------

def test_equal_ratings_expect_half():
    expected_score = kernel("expected_score")
    assert expected_score(1500, 1500) == pytest.approx(0.5)


@pytest.mark.parametrize("gap, score", [(100, 0.6400649998), (200, 0.7597469266), (400, 0.9090909091),
                                        (-400, 0.0909090909), (800, 0.9900990099)])
def test_known_gaps_give_known_scores(gap, score):
    expected_score = kernel("expected_score")
    assert expected_score(1000 + gap, 1000) == pytest.approx(score, abs=1e-9)


def test_the_two_players_expectations_add_up_to_one():
    expected_score = kernel("expected_score")
    for a, b in [(0, 0), (1200, 1900), (2800, 2650), (-300, 450)]:
        assert expected_score(a, b) + expected_score(b, a) == pytest.approx(1.0)


def test_only_the_difference_matters():
    expected_score = kernel("expected_score")
    assert expected_score(2100, 1900) == pytest.approx(expected_score(200, 0))
    assert expected_score(-50, -250) == pytest.approx(expected_score(200, 0))


def test_a_higher_rating_always_expects_more():
    expected_score = kernel("expected_score")
    scores = [expected_score(rating, 1500) for rating in range(500, 2600, 100)]
    assert scores == sorted(scores) and len(set(scores)) == len(scores)
    assert 0 < scores[0] and scores[-1] < 1


# ---- fit_ratings ------------------------------------------------------------

def test_every_player_gets_a_rating_and_the_anchor_keeps_its_own():
    fit_ratings = kernel("fit_ratings")
    ratings = fit_ratings(series("a", "b", 6, 2, 2) + series("b", "c", 5, 3, 2), anchor="c", anchor_rating=1000)
    assert set(ratings) == {"a", "b", "c"}
    assert ratings["c"] == pytest.approx(1000, abs=1e-6)


def test_an_even_score_means_equal_ratings():
    fit_ratings = kernel("fit_ratings")
    ratings = fit_ratings(series("a", "b", 30, 40, 30), anchor="b")
    assert ratings["a"] == pytest.approx(0, abs=0.05)


def test_a_75_percent_score_is_a_gap_of_about_191():
    fit_ratings = kernel("fit_ratings")
    ratings = fit_ratings(series("a", "b", 60, 30, 10), anchor="b")
    assert ratings["a"] == pytest.approx(190.8485, abs=0.05)


def test_a_draw_counts_as_half_a_win_and_half_a_loss():
    fit_ratings = kernel("fit_ratings")
    with_draws = fit_ratings(series("a", "b", 20, 40, 0), anchor="b")
    without = fit_ratings(series("a", "b", 40, 0, 20), anchor="b")
    assert with_draws["a"] == pytest.approx(without["a"], abs=0.05)


def test_it_does_not_matter_who_is_listed_first_or_in_what_order():
    fit_ratings = kernel("fit_ratings")
    results = series("a", "b", 14, 6, 4) + series("b", "c", 9, 9, 6) + series("a", "c", 10, 1, 1)
    plain = fit_ratings(results, anchor="c")
    flipped = fit_ratings([(b, a, 1 - score) for a, b, score in results], anchor="c")
    shuffled = results[:]
    random.Random(4).shuffle(shuffled)
    mixed = fit_ratings(shuffled, anchor="c")
    for name in "ab":
        assert flipped[name] == pytest.approx(plain[name], abs=0.05)
        assert mixed[name] == pytest.approx(plain[name], abs=0.05)


def test_moving_the_anchor_moves_everyone_by_the_same_amount():
    fit_ratings = kernel("fit_ratings")
    results = series("a", "b", 14, 6, 4) + series("b", "c", 9, 9, 6)
    at_zero = fit_ratings(results, anchor="c")
    at_2000 = fit_ratings(results, anchor="c", anchor_rating=2000)
    for name in "abc":
        assert at_2000[name] - 2000 == pytest.approx(at_zero[name], abs=0.05)


def test_expected_totals_equal_actual_totals_for_every_player():
    fit_ratings, expected_score = kernel("fit_ratings"), kernel("expected_score")
    results = series("a", "b", 60, 20, 20) + series("b", "c", 50, 30, 20) + series("a", "c", 25, 3, 2) \
        + series("c", "d", 30, 30, 20) + series("b", "d", 22, 5, 3)
    ratings = fit_ratings(results, anchor="d")
    for name in "abcd":
        actual = sum(s if a == name else 1 - s for a, b, s in results if name in (a, b))
        expected = sum(expected_score(ratings[a], ratings[b]) if a == name else expected_score(ratings[b], ratings[a])
                       for a, b, s in results if name in (a, b))
        assert expected == pytest.approx(actual, abs=0.01)


def test_a_lopsided_result_still_converges():
    fit_ratings = kernel("fit_ratings")
    ratings = fit_ratings(series("a", "b", 99, 0, 1), anchor="b")
    assert ratings["a"] == pytest.approx(798.2, abs=0.5)


def test_the_kernel_agrees_with_the_harness_fit():
    fit_ratings = kernel("fit_ratings")
    from harness import fit
    if not fit.ORDO.exists():
        pytest.skip("Ordo is not installed; run scripts/setup_tools.sh")
    results = series("a", "b", 60, 20, 20) + series("b", "c", 50, 30, 20) + series("a", "c", 25, 3, 2) \
        + series("c", "d", 30, 30, 20) + series("b", "d", 22, 5, 3)
    games = [fit.Game(a, b, score) for a, b, score in results]
    harness = {r.player: r.rating for r in fit.rate(games, anchor="d", anchor_rating=1500, resamples=0)}
    mine = fit_ratings(results, anchor="d", anchor_rating=1500)
    for name in "abcd":
        assert mine[name] == pytest.approx(harness[name], abs=0.1)
