import math

import pytest

from harness import fit
from harness.fit import Game

needs_ordo = pytest.mark.skipif(not fit.ORDO.exists(), reason="Ordo is not installed; run scripts/setup_tools.sh")


def series(a, b, wins, draws, losses):
    """Games between a and b from a's point of view, colours alternating."""
    games = []
    for i, score in enumerate([1.0] * wins + [0.5] * draws + [0.0] * losses):
        games.append(Game(a, b, score, str(i // 2)) if i % 2 == 0 else Game(b, a, 1 - score, str(i // 2)))
    return games


def by_name(ratings):
    return {r.player: r for r in ratings}


def test_read_games_takes_headers_and_skips_unfinished_games(tmp_path):
    pgn = tmp_path / "g.pgn"
    pgn.write_text(
        '[Event "x"]\n[Round "1"]\n[White "a"]\n[Black "b"]\n[Result "1-0"]\n[Termination "normal"]\n\n1. e4 {+0.1/5 0.1s} 1-0\n\n'
        '[Event "x"]\n[Round "1"]\n[White "b"]\n[Black "a"]\n[Result "1/2-1/2"]\n\n1. d4 1/2-1/2\n\n'
        '[Event "x"]\n[Round "2"]\n[White "a"]\n[Black "b"]\n[Result "*"]\n\n*\n')
    assert fit.read_games(pgn) == [Game("a", "b", 1.0, "1", "normal"), Game("b", "a", 0.5, "1", "")]


def test_read_games_handles_bare_headers_and_several_files(tmp_path):
    one, two = tmp_path / "1.pgn", tmp_path / "2.pgn"
    one.write_text('[White "a"]\n[Black "b"]\n[Result "0-1"]\n\n0-1\n\n[White "b"]\n[Black "a"]\n[Result "0-1"]\n\n0-1\n')
    two.write_text('[White "a"]\n[Black "c"]\n[Result "1/2-1/2"]\n\n1/2-1/2\n')
    assert fit.read_games(one, two) == [Game("a", "b", 0.0), Game("b", "a", 0.0), Game("a", "c", 0.5)]


def test_a_mixed_result_can_be_rated():
    assert fit.problems(series("a", "b", 6, 2, 2)) == []


def test_a_single_draw_is_enough_to_break_a_sweep():
    assert fit.problems(series("a", "b", 9, 1, 0)) == []


def test_a_clean_sweep_cannot_be_rated():
    found = fit.problems(series("a", "b", 10, 0, 0))
    assert len(found) == 1 and "never took a point" in found[0] and found[0].endswith("a | b")


def test_unlinked_pools_cannot_be_rated():
    found = fit.problems(series("a", "b", 3, 2, 3) + series("c", "d", 3, 2, 3))
    assert found == ["no games link these groups: a, b | c, d"]


def test_a_sweep_inside_a_bigger_pool_is_found():
    # a and b trade points, c trades with nobody: it lost every game.
    games = series("a", "b", 4, 2, 4) + series("a", "c", 6, 0, 0) + series("b", "c", 6, 0, 0)
    found = fit.problems(games)
    assert len(found) == 1 and found[0].endswith("a, b | c")


def test_a_chain_of_upsets_links_everyone():
    # a beats b, b beats c, and c takes one draw off a: every gap is measurable.
    games = series("a", "b", 5, 0, 1) + series("b", "c", 5, 0, 1) + series("a", "c", 5, 1, 0)
    assert fit.problems(games) == []


def test_one_player_is_not_a_pool():
    assert fit.problems([]) == ["there are fewer than two players"]


def test_rate_refuses_what_it_cannot_measure():
    with pytest.raises(fit.Unrateable) as err:
        fit.rate(series("a", "b", 10, 0, 0), anchor="b")
    assert err.value.problems == fit.problems(series("a", "b", 10, 0, 0))


@pytest.mark.parametrize("wins, draws, losses", [(60, 30, 10), (50, 0, 50), (10, 80, 10), (1, 0, 99)])
def test_two_players_match_the_elo_formula(wins, draws, losses):
    total = wins + draws + losses
    score = (wins + draws / 2) / total
    expected_gap = 400 * math.log10(score / (1 - score))
    ratings = by_name(fit.rate(series("a", "b", wins, draws, losses), anchor="b", resamples=0))
    assert ratings["a"].rating == pytest.approx(expected_gap, abs=0.02)
    assert ratings["b"].rating == 0.0
    assert ratings["a"].games == total and ratings["a"].points == pytest.approx(score * total)


def test_draws_count_as_half_a_win_and_half_a_loss():
    with_draws = by_name(fit.rate(series("a", "b", 20, 40, 0), anchor="b", resamples=0))
    without = by_name(fit.rate(series("a", "b", 40, 0, 20), anchor="b", resamples=0))
    assert with_draws["a"].rating == pytest.approx(without["a"].rating, abs=0.02)


def test_three_players_satisfy_expected_equals_actual():
    games = series("a", "b", 60, 20, 20) + series("b", "c", 50, 30, 20) + series("a", "c", 25, 3, 2)
    ratings = by_name(fit.rate(games, anchor="c", resamples=0))
    for name in "abc":
        expected = 0.0
        for g in games:
            if name in (g.white, g.black):
                other = g.black if g.white == name else g.white
                expected += 1 / (1 + 10 ** ((ratings[other].rating - ratings[name].rating) / 400))
        assert expected == pytest.approx(ratings[name].points, abs=0.05)


def test_the_anchor_sets_the_scale_and_gets_no_error_bar():
    games = series("a", "b", 60, 30, 10)
    at_zero = by_name(fit.rate(games, anchor="b", resamples=100))
    at_2000 = by_name(fit.rate(games, anchor="b", anchor_rating=2000, resamples=0))
    assert at_2000["b"].rating == 2000
    assert at_2000["a"].rating - 2000 == pytest.approx(at_zero["a"].rating, abs=0.02)
    assert at_zero["b"].low is None and at_zero["b"].high is None
    assert at_zero["a"].low < at_zero["a"].rating < at_zero["a"].high


def test_more_games_give_a_tighter_interval():
    few = by_name(fit.rate(series("a", "b", 24, 12, 4), anchor="b", resamples=300))["a"]
    many = by_name(fit.rate(series("a", "b", 240, 120, 40), anchor="b", resamples=300))["a"]
    assert (many.high - many.low) < (few.high - few.low) / 2


def test_the_same_seed_gives_the_same_interval():
    games = series("a", "b", 24, 12, 4)
    first, second = (by_name(fit.rate(games, anchor="b", resamples=100, seed=3))["a"] for _ in range(2))
    assert (first.low, first.high) == (second.low, second.high)


def test_a_gap_that_rests_on_one_draw_has_no_upper_limit():
    # a wins 49 games and draws one. Many resamples miss that one draw, and then a's rating has no ceiling.
    rating = by_name(fit.rate(series("a", "b", 49, 1, 0), anchor="b", resamples=200))["a"]
    assert rating.high == math.inf and math.isfinite(rating.low) and rating.low > 0


def test_pairing_is_respected_when_resampling():
    # Every opening is won once by each side, so every opening pair is worth exactly 1 point each.
    # Resampling whole pairs can never move the score off 50%, so the interval has no width.
    games = [g for i in range(40) for g in (Game("a", "b", 1.0, str(i)), Game("b", "a", 1.0, str(i)))]
    rating = by_name(fit.rate(games, anchor="b", resamples=100))["a"]
    assert rating.rating == pytest.approx(0, abs=0.02)
    assert rating.low == pytest.approx(0, abs=0.02) and rating.high == pytest.approx(0, abs=0.02)


def test_head_to_head_counts_games_and_opening_pairs():
    games = [Game("a", "b", 1.0, "1"), Game("b", "a", 0.0, "1"),      # a wins both: 2 points
             Game("a", "b", 0.5, "2"), Game("b", "a", 1.0, "2"),      # draw and loss: 0.5 points
             Game("a", "b", 1.0, "3")]                                # no partner
    (row,) = fit.head_to_head(games)
    assert (row["a"], row["b"], row["games"]) == ("a", "b", 5)
    assert (row["wins"], row["draws"], row["losses"]) == (3, 1, 1)
    assert row["score"] == pytest.approx(0.7)
    assert row["pentanomial"] == [0, 1, 0, 0, 1]


# ---- our fit against two independent ones ------------------------------------

def random_pool(seed):
    """Results between three to six players, with every pair of neighbours linked by a draw."""
    import random
    rng = random.Random(seed)
    players = list("abcdef")[:rng.randint(3, 6)]
    games = []
    for i, a in enumerate(players):
        for b in players[i + 1:]:
            if b == players[i + 1] or rng.random() < 0.5:
                games += series(a, b, rng.randint(0, 12), rng.randint(1, 6), rng.randint(0, 12))
    return players, games


@pytest.mark.parametrize("seed", range(8))
def test_fit_makes_every_expected_total_equal_the_actual_total(seed):
    players, games = random_pool(seed)
    ratings = fit.fit(games, anchor=players[0], anchor_rating=1500)
    assert ratings[players[0]] == 1500
    for name in players:
        actual = sum(g.score if g.white == name else 1 - g.score for g in games if name in (g.white, g.black))
        expected = sum(1 / (1 + 10 ** ((ratings[g.black if g.white == name else g.white] - ratings[name]) / 400))
                       for g in games if name in (g.white, g.black))
        assert expected == pytest.approx(actual, abs=1e-6)


@needs_ordo
@pytest.mark.parametrize("seed", range(4))
def test_fit_agrees_with_ordo(seed):
    players, games = random_pool(seed)
    ours, theirs = fit.fit(games, players[0]), fit.ordo_fit(games, players[0])
    for name in players:
        assert ours[name] == pytest.approx(theirs[name], abs=0.01)


@pytest.mark.parametrize("seed", range(4))
def test_fit_agrees_with_the_hand_written_kernel(seed):
    import importlib
    import importlib.util
    from lessons import core as lesson
    if importlib.util.find_spec("kernels.stage0_elo") is None:
        pytest.skip("the Stage 0 kernel does not exist")
    kernel = importlib.import_module("kernels.stage0_elo")
    if lesson.is_stub(kernel.fit_ratings) or lesson.is_stub(kernel.expected_score):
        pytest.skip("the Stage 0 kernel is being rewritten")
    players, games = random_pool(seed)
    ours = fit.fit(games, players[0], anchor_rating=1000)
    theirs = kernel.fit_ratings([(g.white, g.black, g.score) for g in games], players[0], 1000)
    for name in players:
        assert ours[name] == pytest.approx(theirs[name], abs=0.1)


def test_a_fit_that_cannot_settle_says_so():
    with pytest.raises(RuntimeError, match="did not settle"):
        fit.fit(series("a", "b", 60, 30, 10), anchor="b", max_rounds=1)


# ---- how well a fit matches each pairing --------------------------------------

def checked(games, anchor):
    return {(row["a"], row["b"]): row for row in fit.fit_check(games, fit.fit(games, anchor))}


def test_a_pool_that_one_number_each_describes_passes_the_fit_check():
    # a is 100 points above b and b is 100 above c, and all three results say so: 64%, 64% and 76%.
    games = series("a", "b", 54, 20, 26) + series("b", "c", 54, 20, 26) + series("a", "c", 66, 20, 14)
    rows = checked(games, "c")
    assert not any(row["off"] for row in rows.values())
    assert rows[("a", "c")]["predicted"] == pytest.approx(0.76, abs=0.01)


def test_a_pool_that_goes_round_in_a_circle_fails_the_fit_check():
    # Each player beats the next one 70 to 30, so the fit can only call them equal.
    games = series("a", "b", 70, 0, 30) + series("b", "c", 70, 0, 30) + series("c", "a", 70, 0, 30)
    rows = checked(games, "a")
    assert all(row["off"] for row in rows.values())
    assert all(row["predicted"] == pytest.approx(0.5, abs=1e-6) for row in rows.values())
    assert rows[("a", "b")]["standard_error"] == pytest.approx(0.05)          # sqrt(0.5 * 0.5 / 100)


def test_two_players_and_chains_always_pass_because_the_fit_matches_them_exactly():
    pair = series("a", "b", 70, 0, 30)
    assert [row["off"] for row in fit.fit_check(pair, fit.fit(pair, "a"))] == [False]
    chain = pair + series("b", "c", 20, 60, 20) + series("c", "d", 5, 0, 95)
    for row in checked(chain, "a").values():
        assert not row["off"]


def test_draws_make_the_fit_check_stricter():
    # The same scores as the circle above, but nearly all from draws. A draw-heavy pairing
    # moves less by chance, so the same miss counts for more.
    wins = checked(series("a", "b", 60, 0, 40) + series("b", "c", 60, 0, 40) + series("c", "a", 60, 0, 40), "a")
    draws = checked(series("a", "b", 20, 80, 0) + series("b", "c", 20, 80, 0) + series("c", "a", 20, 80, 0), "a")
    assert draws[("a", "b")]["standard_error"] < wins[("a", "b")]["standard_error"] / 2


def test_a_clean_sweep_that_the_ratings_nearly_predict_is_not_marked():
    # a beats c in all 20 games. The ratings predict about 97%, and 20 straight wins are
    # no surprise at 97%, although the sweep itself has no spread at all.
    games = series("a", "b", 80, 10, 10) + series("b", "c", 80, 10, 10) + series("a", "c", 20, 0, 0)
    row = checked(games, "c")[("a", "c")]
    assert row["predicted"] > 0.95 and row["standard_error"] > 0 and not row["off"]


def test_the_weak_anchor_match_fails_the_fit_check():
    # The recorded result of the three weak anchors: the ratings miss all three pairings.
    games = (series("one-ply", "greedy-capture", 18, 80, 2) + series("one-ply", "random", 99, 1, 0)
             + series("greedy-capture", "random", 20, 80, 0))
    rows = checked(games, "random")
    assert all(row["off"] for row in rows.values())
    assert rows[("greedy-capture", "one-ply")]["predicted"] == pytest.approx(0.29, abs=0.01)


# ---- which players the anchor's scale reaches -----------------------------------

def test_a_pool_that_trades_points_is_all_on_the_scale():
    games = series("a", "b", 5, 0, 1) + series("b", "c", 5, 0, 1) + series("a", "c", 5, 1, 0)
    assert fit.on_the_scale(games, "b") == {"rated": ["a", "b", "c"], "below": [], "above": [], "apart": []}


def test_players_who_were_swept_are_below_the_scale_and_their_sweepers_above_it():
    # a and b trade points. c lost every game to them, and d beat b every time.
    games = series("a", "b", 4, 2, 4) + series("a", "c", 6, 0, 0) + series("b", "c", 6, 0, 0) + series("d", "b", 6, 0, 0)
    assert fit.on_the_scale(games, "a") == {"rated": ["a", "b"], "below": ["c"], "above": ["d"], "apart": []}
    # Seen from c, nobody trades points with it: it is alone on its own scale and everyone else is above.
    assert fit.on_the_scale(games, "c") == {"rated": ["c"], "below": [], "above": ["a", "b", "d"], "apart": []}


def test_a_group_below_the_scale_keeps_its_own_order_out_of_it():
    # x and y trade points with each other but lost every game to a and b.
    games = series("a", "b", 4, 2, 4) + series("b", "x", 6, 0, 0) + series("a", "y", 6, 0, 0) + series("x", "y", 3, 1, 2)
    found = fit.on_the_scale(games, "b")
    assert found["rated"] == ["a", "b"] and found["below"] == ["x", "y"]
    inside = [g for g in games if g.white in found["rated"] and g.black in found["rated"]]
    assert fit.problems(inside) == []


def test_players_with_no_results_against_the_rest_are_apart():
    games = series("a", "b", 3, 2, 3) + series("c", "d", 3, 2, 3)
    assert fit.on_the_scale(games, "a") == {"rated": ["a", "b"], "below": [], "above": [], "apart": ["c", "d"]}
