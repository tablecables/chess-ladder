"""Tests for the Stage 0 kernel: the Elo expected score and a rating fit.

The lesson, with the contract for each function, is in `lessons/stage0/README.md`.
The kernel is written by hand in `kernels/stage0_elo.py`. Each test is skipped
until the hand case is done and the function it needs exists.

    uv run pytest kernels -q
"""

import importlib
import importlib.util
import os
import random
from itertools import combinations

import pytest

from lessons import core as lesson

# The tests can be pointed at another implementation of the same two functions.
MODULE = os.environ.get("STAGE0_KERNEL", "kernels.stage0_elo")


def kernel(name):
    if "STAGE0_KERNEL" not in os.environ:
        if not lesson.hand_done(lesson.load("stage0"), lesson.progress(lesson.events("stage0"))):
            pytest.skip("do the hand case first: uv run python -m lessons hand stage0")
    if importlib.util.find_spec(MODULE) is None:
        pytest.skip(f"{MODULE} does not exist yet")
    module = importlib.import_module(MODULE)
    if not hasattr(module, name) or lesson.is_stub(getattr(module, name)):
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


def random_pool(seed):
    """Results between three to five players, with every pair linked by at least one draw."""
    rng = random.Random(seed)
    players = list("abcde")[:rng.randint(3, 5)]
    results = [(a, b, 0.5) for a, b in combinations(players, 2)]
    for a, b in combinations(players, 2):
        results += [(a, b, rng.choice([1.0, 1.0, 0.5, 0.0])) for _ in range(rng.randint(4, 20))]
    rng.shuffle(results)
    return players, results


@pytest.mark.parametrize("seed", range(6))
def test_random_pools_reach_expected_equals_actual(seed):
    fit_ratings, expected_score = kernel("fit_ratings"), kernel("expected_score")
    players, results = random_pool(seed)
    ratings = fit_ratings(results, anchor=players[-1], anchor_rating=1200)
    assert ratings[players[-1]] == pytest.approx(1200, abs=1e-6)
    for name in players:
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
    for seed in (11, 12):
        players, results = random_pool(seed)
        games = [fit.Game(a, b, score) for a, b, score in results]
        harness = {r.player: r.rating for r in fit.rate(games, anchor=players[0], resamples=0)}
        mine = fit_ratings(results, anchor=players[0])
        for name in players:
            assert mine[name] == pytest.approx(harness[name], abs=0.1)


# ---- part two: performance_rating -------------------------------------------

def test_an_even_score_against_equal_opponents_gives_their_rating():
    performance_rating = kernel("performance_rating")
    assert performance_rating([1600, 1600, 1600, 1600], 2.0) == pytest.approx(1600, abs=0.05)


def test_one_opponent_matches_the_two_player_fit():
    performance_rating = kernel("performance_rating")
    assert performance_rating([1500], 0.75) == pytest.approx(1500 + 190.8485, abs=0.05)
    assert performance_rating([2000], 0.25) == pytest.approx(2000 - 190.8485, abs=0.05)


@pytest.mark.parametrize("seed", range(4))
def test_expected_total_at_the_performance_rating_equals_the_score(seed):
    performance_rating, expected_score = kernel("performance_rating"), kernel("expected_score")
    rng = random.Random(seed)
    opponents = [rng.randint(1000, 2600) for _ in range(rng.randint(2, 12))]
    score = rng.randint(1, 2 * len(opponents) - 1) / 2
    rating = performance_rating(opponents, score)
    assert sum(expected_score(rating, other) for other in opponents) == pytest.approx(score, abs=0.005)


def test_a_better_score_means_a_higher_performance_rating():
    performance_rating = kernel("performance_rating")
    opponents = [1400, 1750, 1900, 2100]
    ratings = [performance_rating(opponents, score) for score in (0.5, 1.0, 2.0, 3.0, 3.5)]
    assert ratings == sorted(ratings) and len(set(ratings)) == len(ratings)
