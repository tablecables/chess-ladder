"""A plain, slow search, for checking the Rust search's reference mode.

It is written a second time, in another language and on another chess library,
so that the two can only agree by both being right. It shares two things with
the Rust code: the weights file, and the rules below, which are also set out at
the top of `search/src/reference.rs`.

1. A position where the side to move has no legal move is checkmate or
   stalemate. Checkmate scores `-(MATE - ply)`, stalemate scores 0.
2. Otherwise, a position that has occurred before, in the game or in the line,
   is a draw and scores 0. So is one where fifty moves have passed with no
   capture or pawn move. The root is never scored as a draw.
3. Otherwise, with no depth left, the position is a leaf. With quiescence off,
   a leaf scores what the evaluator says.
4. With quiescence on, a leaf is searched further, by rules 1 and 2 and this
   one: in check, every legal move is tried. Out of check, the side to move may
   stop and take the evaluator's score, or try any capture or promotion.

Scores are in centipawns from the side to move.
"""

from __future__ import annotations

from pathlib import Path

import chess

MATE = 32_000
INFINITY = 32_001
FULL_PHASE = 24
PHASE_WEIGHT = {chess.PAWN: 0, chess.KNIGHT: 1, chess.BISHOP: 1, chess.ROOK: 2, chess.QUEEN: 4, chess.KING: 0}
PIECES = {"pawn": chess.PAWN, "knight": chess.KNIGHT, "bishop": chess.BISHOP,
          "rook": chess.ROOK, "queen": chess.QUEEN, "king": chess.KING}
PHASES = {"middlegame": ("middlegame",), "endgame": ("endgame",), "both": ("middlegame", "endgame")}
HAND_MADE = Path(__file__).resolve().parent / "weights" / "hand-made.txt"

Weights = dict[tuple[str, int], list[int]]


def read_weights(path: Path = HAND_MADE) -> Weights:
    """The weight of each piece on each square, for each phase of the game.

    `weights[phase, piece][square]` is seen from White's side, with a1 as
    square 0. The file's format is described at the top of the hand-made file.
    """
    words = [word for line in Path(path).read_text().splitlines() for word in line.split("#")[0].split()]
    weights: Weights = {}
    at = 0
    while at < len(words):
        piece, phases, value = PIECES[words[at]], PHASES[words[at + 1]], int(words[at + 2])
        rows = [int(word) for word in words[at + 3:at + 67]]
        if len(rows) != 64:
            raise ValueError(f"{path}: the table for the {words[at]} is cut short")
        table = [0] * 64
        for row in range(8):            # the file lists rank 8 first
            for file in range(8):
                table[chess.square(file, 7 - row)] = value + rows[row * 8 + file]
        for phase in phases:
            if (phase, piece) in weights:
                raise ValueError(f"{path}: the {words[at]} is given twice for the {phase}")
            weights[phase, piece] = table
        at += 67
    missing = [(phase, name) for phase in ("middlegame", "endgame") for name, piece in PIECES.items()
               if (phase, piece) not in weights]
    if missing:
        raise ValueError(f"{path}: no weights for {missing}")
    return weights


def evaluate(board: chess.Board, weights: Weights) -> int:
    """Material and piece-square tables, blended by how much material is left."""
    middlegame = endgame = phase = 0
    for square, piece in board.piece_map().items():
        sign = 1 if piece.color == chess.WHITE else -1
        own_side = square if piece.color == chess.WHITE else chess.square_mirror(square)
        middlegame += sign * weights["middlegame", piece.piece_type][own_side]
        endgame += sign * weights["endgame", piece.piece_type][own_side]
        phase += PHASE_WEIGHT[piece.piece_type]
    phase = min(phase, FULL_PHASE)
    blended = middlegame * phase + endgame * (FULL_PHASE - phase)
    for_white = abs(blended) // FULL_PHASE * (1 if blended >= 0 else -1)     # rounds towards zero
    return for_white if board.turn == chess.WHITE else -for_white


class TooBig(Exception):
    """The search grew past its budget of positions."""


class Plain:
    """One search. `board` carries the game's earlier moves, which is how a repeated position is seen."""

    def __init__(self, weights: Weights, quiescence: bool, budget: int | None = None):
        self.weights = weights
        self.quiescence = quiescence
        self.budget = budget
        self.nodes = 0

    def search(self, board: chess.Board, depth: int) -> int:
        """The score of the position searched `depth` plies deep, from the side to move."""
        self.nodes = 0
        return self._value(board, depth, 0)

    def _value(self, board: chess.Board, depth: int, ply: int) -> int:
        self.nodes += 1
        if self.budget is not None and self.nodes > self.budget:
            raise TooBig
        moves = list(board.legal_moves)
        if not moves:
            return -(MATE - ply) if board.is_check() else 0
        if ply > 0 and (board.is_repetition(2) or board.halfmove_clock >= 100):
            return 0

        at_leaf = depth == 0
        best = -INFINITY
        if at_leaf:
            if not self.quiescence:
                return evaluate(board, self.weights)
            if not board.is_check():
                best = evaluate(board, self.weights)
        follow_all = not at_leaf or board.is_check()

        for move in moves:
            if follow_all or board.is_capture(move) or move.promotion:
                board.push(move)
                try:
                    best = max(best, -self._value(board, max(depth - 1, 0), ply + 1))
                finally:
                    board.pop()
        return best


def as_uci(score: int) -> tuple[str, int]:
    """A score the way UCI reports it: centipawns, or moves to mate."""
    if score > MATE - 1000:
        return "mate", (MATE - score + 1) // 2
    if score < -(MATE - 1000):
        return "mate", -((MATE + score) // 2)
    return "cp", score
