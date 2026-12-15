import asyncio
import io
import random

import chess
import pytest

from anchors import greedy_capture, random_player
from anchors.uci import read_position, serve
from harness import smoke
from harness.players import load


def talk(choose, commands: str) -> list[str]:
    out = io.StringIO()
    serve("test", choose, stdin=io.StringIO(commands), stdout=out)
    return out.getvalue().splitlines()


def test_random_always_returns_a_legal_move():
    rng = random.Random(7)
    board = chess.Board()
    for _ in range(200):
        if board.is_game_over():
            board = chess.Board()
        move = random_player.choose(board, rng)
        assert move in board.legal_moves
        board.push(move)


def test_random_reaches_every_legal_move():
    rng, board = random.Random(1), chess.Board()
    seen = {random_player.choose(board, rng) for _ in range(2000)}
    assert seen == set(board.legal_moves)


def test_greedy_takes_the_most_valuable_piece():
    # White can take a pawn on e5 with the knight or a queen on d5 with the pawn.
    board = chess.Board("4k3/8/8/3qp3/4P3/5N2/8/4K3 w - - 0 1")
    assert greedy_capture.choose(board, random.Random(0)).uci() == "e4d5"


def test_greedy_picks_at_random_among_equal_captures():
    # Two different pawns can be taken, and nothing better.
    board = chess.Board("4k3/8/8/3p1p2/4P3/8/8/4K3 w - - 0 1")
    rng = random.Random(3)
    assert {greedy_capture.choose(board, rng).uci() for _ in range(200)} == {"e4d5", "e4f5"}


def test_greedy_counts_en_passant_as_a_pawn():
    board = chess.Board("4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 2")
    assert greedy_capture.choose(board, random.Random(0)).uci() == "e5d6"


def test_greedy_moves_at_random_when_nothing_can_be_taken():
    rng, board = random.Random(2), chess.Board()
    seen = {greedy_capture.choose(board, rng) for _ in range(2000)}
    assert seen == set(board.legal_moves)


def test_greedy_ignores_checkmate_when_a_capture_is_on_offer():
    # Re8 is checkmate, but the other rook can take a pawn. Greedy takes the pawn.
    board = chess.Board("6k1/5ppp/8/8/8/8/p7/R3R1K1 w - - 0 1")
    mate = chess.Move.from_uci("e1e8")
    after = board.copy()
    after.push(mate)
    assert after.is_checkmate() and not board.is_capture(mate)
    assert {greedy_capture.choose(board, random.Random(seed)).uci() for seed in range(20)} == {"a1a2"}


def test_read_position_handles_start_fen_and_moves():
    assert read_position(["startpos"]) == chess.Board()
    after = read_position("startpos moves e2e4 e7e5".split())
    assert after.fen().startswith("rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w")
    fen = "4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 2"
    assert read_position(["fen", *fen.split()]).fen() == fen
    assert read_position(["fen", *fen.split(), "moves", "e5d6"]).piece_at(chess.D6) == chess.Piece(chess.PAWN, chess.WHITE)


def test_serve_speaks_enough_uci_to_play():
    lines = talk(random_player.choose, "uci\nisready\nucinewgame\nposition startpos moves e2e4\ngo wtime 1000 btime 1000\nquit\n")
    assert lines[0] == "id name test" and "uciok" in lines and "readyok" in lines
    reply = lines[-1].split()
    assert reply[0] == "bestmove"
    assert chess.Move.from_uci(reply[1]) in read_position("startpos moves e2e4".split()).legal_moves


def test_a_seed_makes_play_repeatable_and_zero_does_not():
    script = "setoption name Seed value {}\n" + "position startpos\ngo\n" * 12
    seeded = [talk(random_player.choose, script.format(42)) for _ in range(2)]
    assert seeded[0] == seeded[1]
    unseeded = {tuple(talk(random_player.choose, script.format(0))) for _ in range(5)}
    assert len(unseeded) > 1


def test_serve_answers_a_finished_game_with_a_null_move():
    mated = "rnb1kbnr/pppp1ppp/8/4p3/6Pq/5P2/PPPPP2P/RNBQKBNR w KQkq - 1 3"
    assert talk(random_player.choose, f"position fen {mated}\ngo\n") == ["bestmove 0000"]


@pytest.mark.parametrize("rung", ["random", "greedy-capture"])
def test_the_rung_passes_the_smoke_test(rung):
    report = asyncio.run(smoke.check(load(rung)))
    assert report.ok, report.problems
    assert report.engine_id == rung
