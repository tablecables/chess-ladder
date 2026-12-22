"""The engine's own test of a quiet position: does following the captures change the score?

The evaluator scores a position as it stands. Quiescence follows every capture
and promotion until none is left, by the rules at the top of `search/plain.py`,
and scores what remains. Where the two scores are equal there is nothing to win
by capturing, so the evaluator's score can be taken at its word.

It uses the Stage 1 evaluator and its hand-made weights, so a position is quiet
in the eyes of the engine that is about to be tuned.
"""

from __future__ import annotations

import chess

from search.plain import INFINITY, MATE, Weights, evaluate, read_weights

VALUE = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 0}


def settle(board: chess.Board, weights: Weights, alpha: int = -INFINITY, beta: int = INFINITY, ply: int = 0) -> int:
    """The quiescence score from the side to move. The same as `plain.Plain` gives at depth 0, and far quicker.

    It skips captures that cannot change the answer (alpha-beta), and tries
    big victims first so that it can skip more.
    """
    moves = list(board.legal_moves)
    checked = board.is_check()
    if not moves:
        return -(MATE - ply) if checked else 0
    if ply > 0 and (board.is_repetition(2) or board.halfmove_clock >= 100):
        return 0
    best = -INFINITY
    if not checked:
        best = evaluate(board, weights)
        if best >= beta:
            return best
        alpha = max(alpha, best)
        moves = [move for move in moves if board.is_capture(move) or move.promotion]
        moves.sort(key=lambda move: VALUE[board.piece_type_at(move.from_square)]
                   - 10 * VALUE[board.piece_type_at(move.to_square) or chess.PAWN])
    for move in moves:
        board.push(move)
        score = -settle(board, weights, -beta, -alpha, ply + 1)
        board.pop()
        best = max(best, score)
        alpha = max(alpha, score)
        if alpha >= beta:
            break
    return best


_WEIGHTS: Weights | None = None


def is_settled(fen: str) -> bool:
    """Is there nothing to win by capturing in this position? `fen` may leave off the move counters."""
    global _WEIGHTS
    if _WEIGHTS is None:
        _WEIGHTS = read_weights()
    fields = fen.split()
    board = chess.Board(" ".join(fields[:4]) + " 0 1")
    still = evaluate(board, _WEIGHTS)
    # Only a score above `still` matters, so the window starts there.
    return not board.is_check() and settle(board, _WEIGHTS, still, still + 1) <= still
