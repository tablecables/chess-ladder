"""The greedy-capture player: take the most valuable piece on offer, otherwise move at random.

It looks only at this move. It does not see the opponent's reply, and it does
not know what check or checkmate is.
"""

from __future__ import annotations

import random

import chess

from anchors.uci import serve

VALUE = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9}


def captured_value(board: chess.Board, move: chess.Move) -> int:
    """The value of the piece this move takes, or 0 if it takes nothing."""
    if board.is_en_passant(move):
        return VALUE[chess.PAWN]
    return VALUE.get(board.piece_type_at(move.to_square), 0)


def choose(board: chess.Board, rng: random.Random) -> chess.Move:
    moves = list(board.legal_moves)
    best = max(captured_value(board, move) for move in moves)
    return rng.choice([move for move in moves if captured_value(board, move) == best])


if __name__ == "__main__":
    serve("greedy-capture", choose)
