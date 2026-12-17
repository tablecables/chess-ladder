"""Stage 0 kernel: the Elo expected score and a rating fit.

This file is written by hand. The headers below are given. The bodies are yours.
The full contract is in lessons/stage0/README.md.

Order of work:
  1. The hand case, in the shell pane:  uv run python -m lessons hand stage0
  2. The functions below, from the top. Replace each `pass`.
     The tests pane reruns every time you save.
  3. When all three pass:  uv run python -m lessons status stage0
"""
import math

def expected_score(rating_a: float, rating_b: float) -> float:
    """The score A is expected to get per game against B, between 0 and 1.

    A rating gap is a statement about odds. 400 points is odds of 10 to 1, and
    the scale is smooth: 200 points is the square root of 10 to 1. A draw is
    half a point to each side.

    Example: expected_score(1800, 1500) is about 0.849.
    """
    # Your plan, in your own words:
    # a few equations to start with
    # ELO = log (n) * 400 where n is odds, such that 10 to 1 is 400 ELO gap
    # n = 10 ^ (ELO / 400)
    # expected_score = n / n+1
    # expected_score = 10 ^ (ELO / 400) / (10 ^ (ELO / 400) + 1)
    # expected_score = 1 - 1 / (10 ^ (ELO / 400) + 1)

    elo_diff = rating_a - rating_b

    score = 1 - 1 / (10**(elo_diff / 400)+1)
    
    return score


def fit_ratings(results: list[tuple[str, str, float]], anchor: str, anchor_rating: float = 0.0) -> dict[str, float]:
    """A rating for every player, chosen so that each player's expected total equals its actual total.

    results: (player_a, player_b, score_of_a) for each game. The score is 1 if A
             won, 0.5 for a draw and 0 if A lost.
    anchor:  the player whose rating is fixed at anchor_rating.

    You may assume the results can be rated.

    Example: fit_ratings([("ann", "bob", 1), ("ann", "bob", 0.5), ("bob", "ann", 1), ("ann", "bob", 1)], "bob")
    gives ann about 88.7 and bob 0.
    """
    # Your plan, in your own words:
    # set initial ratings all to anchor rating, basically 0
    # iterate through results nudging each players elo
    # check at each level and iterate until within tolerance

    # get scores for all players
    scores = {}
    games_played = {}
    for player_a, player_b, score in results:
        scores[player_a] = scores.get(player_a, 0) + score
        scores[player_b] = scores.get(player_b, 0) + (1 - score)
        # add to games_played
        games_played[player_a] = games_played.get(player_a, 0) + 1
        games_played[player_b] = games_played.get(player_b, 0) + 1

    # repeat until within tolerance

    ratings = {}
    for player in scores:
        ratings[player] = 0.0

    while True:
        
        expected_totals = {}
        # game -> rating -> expected result -> games_played
        # call expected_score here
        # need to wrap in some iteration test until converge
        for player_a, player_b, score in results:
            # get elos from rating and expected_score
            ratings[player_a] = ratings.get(player_a)
            rating_a = ratings.get(player_a)
            ratings[player_b] = ratings.get(player_b)
            rating_b = ratings.get(player_b)
            # expected_sscore and store
            expected_a = expected_score(rating_a, rating_b)
            expected_b = expected_score(rating_b, rating_a)
            expected_totals[player_a] = expected_totals.get(player_a, 0) + expected_a
            expected_totals[player_b] = expected_totals.get(player_b, 0) + expected_b

        biggest_diff = 0.0
        for player in ratings:
            # ELO = log (n) * 400 where n is odds, such that 10 to 1 is 400 ELO gap
            # n = s / (1 - s)
            score = scores[player] / games_played[player]
            expected = expected_totals[player] / games_played[player]
            n_score = score / (1 - score)
            n_expected = expected / (1 - expected)
            elo_score = math.log10(n_score) * 400
            elo_expected = math.log10(n_expected) * 400
            diff = elo_score - elo_expected
            nudge = diff / 2
            elo_old = ratings[player]
            elo_new = elo_old + nudge
            ratings[player] = elo_new
            # nudge rating to half diff?
            biggest_diff = max(biggest_diff, abs(diff))
        if biggest_diff < 0.01:
            break
        
    # anchor
    if anchor:
        correction = ratings[anchor] - anchor_rating
        for player in ratings:
            ratings[player] = ratings[player] - correction
    # return ratings
    
    return ratings


def performance_rating(opponent_ratings: list[float], score: float) -> float:
    """Part two. Write this after the first two functions pass.

    The rating at which a player's expected total against these opponents
    equals `score`, its actual total. Assume the score is above 0 and below the
    number of games.

    Example: performance_rating([1500], 0.75) is about 1691.
    """
    # Your plan, in your own words:
    # take the middle of the score range
    # calculate expected score
    # compare to actual score
    # nudge to within tolerance

    low = min(opponent_ratings)
    high = max(opponent_ratings)
    middle = (low + high) / 2
    count = len(opponent_ratings)

    target_rating = middle
    score = score / count
    while True:
        biggest_diff = 0.0
        expected = 0
        for rating in opponent_ratings:
            expected += expected_score(target_rating, rating)
        expected = expected / count
        n_score = score / (1 - score)
        n_expected = expected / (1 - expected)
        elo_score = math.log10(n_score) * 400
        elo_expected = math.log10(n_expected) * 400
        diff = elo_score - elo_expected
        nudge = diff / 2 
        target_rating += nudge
        biggest_diff = max(biggest_diff, abs(diff))
        
        if biggest_diff < 0.01:
            break
        
    return target_rating
