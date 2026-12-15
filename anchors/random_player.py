"""The random player: any legal move, each with equal chance."""

from __future__ import annotations

import random

import chess

from anchors.uci import serve


def choose(board: chess.Board, rng: random.Random) -> chess.Move:
    return rng.choice(list(board.legal_moves))


if __name__ == "__main__":
    serve("random", choose)
