"""The one-ply player: look one move ahead and take the best position on material.

It plays checkmate when it sees one. Otherwise it picks the move that leaves it
furthest ahead in material, counting a move that draws the game at once
(stalemate, or too little material to mate) as worth exactly nothing. It still
does not see the opponent's reply.
"""

from __future__ import annotations

import math
import random

import chess

from anchors.uci import serve

VALUE = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9}


def material(board: chess.Board, colour: chess.Color) -> int:
    """Material balance from one side's point of view: its pieces minus the opponent's."""
    return sum(value * (len(board.pieces(piece, colour)) - len(board.pieces(piece, not colour)))
               for piece, value in VALUE.items())


def worth(board: chess.Board, move: chess.Move) -> float:
    """What the position after this move is worth to the player making it."""
    after = board.copy(stack=False)
    after.push(move)
    if after.is_checkmate():
        return math.inf
    if after.is_stalemate() or after.is_insufficient_material():
        return 0.0
    return float(material(after, board.turn))


def choose(board: chess.Board, rng: random.Random) -> chess.Move:
    moves = list(board.legal_moves)
    values = [worth(board, move) for move in moves]
    best = max(values)
    return rng.choice([move for move, value in zip(moves, values) if value == best])


if __name__ == "__main__":
    serve("one-ply", choose)
