import asyncio
import random

import chess

from anchors import one_ply
from harness import smoke
from harness.players import load


def pick(fen, seeds=range(20)):
    board = chess.Board(fen)
    return {one_ply.choose(board, random.Random(seed)).uci() for seed in seeds}


def test_material_counts_both_sides():
    board = chess.Board("4k3/8/8/3qp3/4P3/5N2/8/4K3 w - - 0 1")     # white: knight and pawn; black: queen and pawn
    assert one_ply.material(board, chess.WHITE) == (3 + 1) - (9 + 1)
    assert one_ply.material(board, chess.BLACK) == 6


def test_it_plays_checkmate_even_when_a_capture_is_on_offer():
    # Re8 is checkmate. The other rook could take a pawn. Greedy-capture takes the pawn; one-ply mates.
    assert pick("6k1/5ppp/8/8/8/8/p7/R3R1K1 w - - 0 1") == {"e1e8"}


def test_it_takes_the_most_valuable_piece():
    assert pick("4k3/8/8/3qp3/4P3/5N2/8/4K3 w - - 0 1") == {"e4d5"}


def test_it_promotes_to_a_queen_when_nothing_better_is_on_offer():
    assert pick("8/P6k/8/8/8/8/6K1/8 w - - 0 1") == {"a7a8q"}


def test_it_does_not_stalemate_an_opponent_it_is_beating():
    # White is a queen up. Qf7 and Qg6 would stalemate the bare king on h8.
    choices = pick("7k/8/5Q2/6K1/8/8/8/8 w - - 0 1", seeds=range(60))
    assert "f6f7" not in choices and "f6g6" not in choices
    board = chess.Board("7k/8/5Q2/6K1/8/8/8/8 w - - 0 1")
    assert one_ply.worth(board, chess.Move.from_uci("f6f7")) == 0.0
    assert one_ply.worth(board, chess.Move.from_uci("f6e6")) == 9.0


def test_it_takes_an_immediate_draw_when_it_is_behind():
    # Black has only a king against king and rook. Taking the loose rook leaves two bare kings: a draw.
    board = chess.Board("K7/8/8/8/8/8/1R6/2k5 b - - 0 1")
    assert {move.uci() for move in board.legal_moves} == {"c1b2", "c1d1"}
    assert one_ply.worth(board, chess.Move.from_uci("c1d1")) == -5.0
    assert pick("K7/8/8/8/8/8/1R6/2k5 b - - 0 1") == {"c1b2"}


def test_equal_moves_are_chosen_at_random():
    rng, board = random.Random(5), chess.Board()
    seen = {one_ply.choose(board, rng) for _ in range(2000)}
    assert seen == set(board.legal_moves)


def test_the_rung_passes_the_smoke_test():
    report = asyncio.run(smoke.check(load("one-ply")))
    assert report.ok, report.problems
    assert report.engine_id == "one-ply"
