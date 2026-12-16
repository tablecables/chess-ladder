"""Stage 0 kernel: the Elo expected score and a rating fit.

This file is written by hand. The headers below are given. The bodies are yours.
The full contract is in lessons/stage0/README.md.

Order of work:
  1. The hand case, in the shell pane:  uv run python -m lessons hand stage0
  2. The functions below, from the top. Replace each `pass`.
     The tests pane reruns every time you save.
  3. When all three pass:  uv run python -m lessons status stage0
"""


def expected_score(rating_a: float, rating_b: float) -> float:
    """The score A is expected to get per game against B, between 0 and 1.

    A rating gap is a statement about odds. 400 points is odds of 10 to 1, and
    the scale is smooth: 200 points is the square root of 10 to 1. A draw is
    half a point to each side.

    Example: expected_score(1800, 1500) is about 0.849.
    """
    # Your plan, in your own words:
    #
    pass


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
    #
    pass


def performance_rating(opponent_ratings: list[float], score: float) -> float:
    """Part two. Write this after the first two functions pass.

    The rating at which a player's expected total against these opponents
    equals `score`, its actual total. Assume the score is above 0 and below the
    number of games.

    Example: performance_rating([1500], 0.75) is about 1691.
    """
    # Your plan, in your own words:
    #
    pass
