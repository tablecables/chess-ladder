"""Stage 2 kernel: the Texel loss and one gradient step.

This file is written by hand. `evaluate` is given. The five functions below it
are yours: replace each `pass`. The full contract is in lessons/stage2/README.md.

The setting. A position is described by a few numbers, its features: White's
count minus Black's for pawns, knights and rooks. The weights say what each is
worth, in pawns. `positions` is a list of (features, result) pairs, where the
result is 1 if White won the game, 0.5 for a draw and 0 if White lost.

Order of work: from the top. The tests pane reruns every time you save.
`gradient` is part two, after the first four pass.
"""

import math

SCALE = 4.0     # an advantage of this many pawns multiplies White's odds by 10


def evaluate(weights: list[float], features: list[float]) -> float:
    """Given, not yours to write. The evaluation in pawns: each feature times its weight, added up."""
    return sum(weight * feature for weight, feature in zip(weights, features))


def win_chance(score: float) -> float:
    """The game score White is expected to get, between 0 and 1, when the evaluation is `score` pawns.

    An evaluation is treated like a rating gap: an advantage of SCALE pawns
    multiplies White's odds by 10, just as 400 rating points do.

    Example: win_chance(1.0) is about 0.640.
    """
    # Your plan, in your own words:
    #
    pass


def loss(weights: list[float], positions: list[tuple[list[float], float]]) -> float:
    """How wrong these weights are about these positions. Lower is better, and 0 is perfect.

    For each position: the result, minus the win chance of its evaluation,
    squared. The loss is the average of those squares over the positions.

    Example: loss([1.0, 3.0], [([2, -1], 0.5), ([1, 0], 1.0)]) is about 0.0746.
    """
    # Your plan, in your own words:
    #
    pass


def numeric_gradient(weights: list[float], positions: list[tuple[list[float], float]]) -> list[float]:
    """One slope for each weight, found by trying: how fast the loss rises as that weight rises.

    The slope along a weight is the loss with that weight a little higher,
    minus the loss with it a little lower, divided by the distance between the
    two. The other weights stay where they are. You pick how much "a little"
    is. Each slope must come within 0.0002 of the true one, and `weights` must
    be left unchanged.

    Example: numeric_gradient([0.0], [([1], 1.0)]) is about [-0.1439].
    """
    # Your plan, in your own words:
    #
    pass


def gradient_step(weights: list[float], gradient: list[float], rate: float) -> list[float]:
    """New weights, each moved against its slope, so that the loss goes down.

    `gradient` holds one slope for each weight. A weight moves by `rate` times
    its slope, in the direction that lowers the loss. Return a new list.

    Example: gradient_step([1.0, 3.0], [0.5, -0.2], 2.0) is [0.0, 3.4].
    """
    # Your plan, in your own words:
    #
    pass


def gradient(weights: list[float], positions: list[tuple[list[float], float]]) -> list[float]:
    """Part two. Write this after the first four functions pass.

    The same slopes as numeric_gradient, but exact: worked out with the chain
    rule and not by trying. It may not call loss or numeric_gradient.

    The one fact you are given: at a point where the win chance is p, the slope
    of the win-chance curve is p * (1 - p) * math.log(10) / SCALE.

    Example: gradient([0.0], [([1], 1.0)]) is about [-0.14391].
    """
    # Your plan, in your own words:
    #
    pass
