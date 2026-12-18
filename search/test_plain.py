"""The Rust search checked against the plain search in `search/plain.py`.

These tests build the search and talk to it over UCI, so they cover the whole
path a match uses: reading a position and its moves, the evaluator, the rules
for mate and draws, and how a score is reported.
"""

from __future__ import annotations

import random
import shutil
import subprocess
from pathlib import Path

import chess
import pytest

from search import plain

HERE = Path(__file__).resolve().parent
BINARY = HERE / "target" / "release" / "ladder-search"
# The Python search gives up past this many positions, which keeps the tests quick.
BUDGET = 4_000


class Engine:
    """The built search, driven through its standard input and output."""

    def __init__(self, path: Path):
        self.process = subprocess.Popen([str(path)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        text=True, bufsize=1)

    def send(self, line: str) -> None:
        self.process.stdin.write(line + "\n")
        self.process.stdin.flush()

    def until(self, start: str) -> list[str]:
        """Read lines up to and including the first that starts with `start`."""
        lines = []
        while True:
            line = self.process.stdout.readline()
            if not line:
                raise RuntimeError(f"the search stopped before printing {start!r}; it had printed {lines}")
            lines.append(line.rstrip("\n"))
            if lines[-1].startswith(start):
                return lines

    def set(self, name: str, value: bool | int) -> None:
        self.send(f"setoption name {name} value {str(value).lower()}")

    def position(self, fen: str, moves: list[str] | None = None) -> None:
        self.send(f"position fen {fen}" + (" moves " + " ".join(moves) if moves else ""))

    def evaluate(self) -> int:
        self.send("eval")
        return int(self.until("eval")[-1].split()[1])

    def moves(self) -> set[str]:
        self.send("moves")
        return set(self.until("moves")[-1].split()[1:])

    def score(self, depth: int) -> tuple[str, int]:
        """Search to `depth` and return the score of the last finished pass, as UCI reports it."""
        self.send(f"go depth {depth}")
        lines = self.until("bestmove")
        words = [line for line in lines if line.startswith(f"info depth {depth} ")][-1].split()
        at = words.index("score")
        return words[at + 1], int(words[at + 2])

    def close(self) -> None:
        self.send("quit")
        self.process.wait(timeout=5)


@pytest.fixture(scope="module")
def binary() -> Path:
    """The search, built from the code as it is now."""
    if shutil.which("cargo") is None:
        pytest.skip("cargo is not installed, so the search cannot be built")
    subprocess.run(["cargo", "build", "--release", "--quiet", "--manifest-path", str(HERE / "Cargo.toml")], check=True)
    return BINARY


@pytest.fixture
def engine(binary):
    engine = Engine(binary)
    engine.send("uci")
    engine.until("uciok")
    yield engine
    engine.close()


@pytest.fixture(scope="module")
def weights():
    return plain.read_weights()


def suite() -> list[tuple[str, str, list[str]]]:
    """The positions in `tests/positions.txt`, which the Rust tests share: label, FEN, moves."""
    cases = []
    for line in (HERE / "tests" / "positions.txt").read_text().splitlines():
        line = line.split("#")[0].strip()
        if line:
            parts = [part.strip() for part in line.split("|")]
            cases.append((parts[0], parts[1], parts[2].split() if len(parts) > 2 else []))
    return cases


def scattered(count: int, seed: int = 1) -> list[chess.Board]:
    """Positions reached by random moves from the start, the same ones every time."""
    rng = random.Random(seed)
    boards = []
    while len(boards) < count:
        board = chess.Board()
        for _ in range(rng.randrange(2, 90)):
            moves = list(board.legal_moves)
            if not moves:
                break
            board.push(rng.choice(moves))
        boards.append(board)
    return boards


def with_en_passant(count: int, seed: int = 3) -> list[chess.Board]:
    """Positions from random games where a pawn can be taken en passant, which random stopping rarely finds."""
    rng = random.Random(seed)
    boards = []
    while len(boards) < count:
        board = chess.Board()
        for _ in range(60):
            moves = list(board.legal_moves)
            if not moves:
                break
            board.push(rng.choice(moves))
            if board.has_legal_en_passant():
                boards.append(board.copy())
                break
    return boards[:count]


def board_of(fen: str, moves: list[str]) -> chess.Board:
    board = chess.Board(fen)
    for move in moves:
        board.push_uci(move)
    return board


# --- the plain search itself --------------------------------------------------

def test_the_weights_file_reads_as_the_tables_it_shows(weights):
    assert weights["middlegame", chess.PAWN][chess.E4] == 120
    assert weights["endgame", chess.PAWN][chess.E2] == 80
    assert weights["middlegame", chess.KNIGHT][chess.A1] == 270
    assert weights["middlegame", chess.KING][chess.G1] == 30
    assert weights["endgame", chess.KING][chess.G1] == -30
    assert weights["endgame", chess.KING][chess.E4] == 40


def test_the_evaluator_on_positions_worked_by_hand(weights):
    assert plain.evaluate(chess.Board(), weights) == 0
    after_e4 = chess.Board("rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1")
    assert plain.evaluate(after_e4, weights) == -40
    # Bare kings are all endgame: White's on e4 has +40 and Black's on e8 has -30.
    assert plain.evaluate(chess.Board("4k3/8/8/8/4K3/8/8/8 w - - 0 1"), weights) == 70
    # A queen each: the phase is 8 of 24, so (-40 * 8 + 70 * 16) / 24, rounded towards zero.
    assert plain.evaluate(chess.Board("3qk3/8/8/8/4K3/8/8/3Q4 w - - 0 1"), weights) == 33
    assert plain.evaluate(chess.Board("3qk3/8/8/8/4K3/8/8/3Q4 b - - 0 1"), weights) == -33


def test_a_position_and_its_mirror_image_score_the_same(weights):
    for board in scattered(50, seed=2):
        assert plain.evaluate(board, weights) == plain.evaluate(board.mirror(), weights)


def test_the_plain_search_on_cases_worked_by_hand(weights):
    search = plain.Plain(weights, quiescence=False)
    mate_in_two = chess.Board("k7/8/2K5/8/8/8/8/7R w - - 0 1")
    assert search.search(mate_in_two, 3) == plain.MATE - 3
    assert search.search(mate_in_two, 2) < 1000
    assert search.search(chess.Board("k7/8/1K6/8/8/8/8/7R b - - 0 1"), 2) == -(plain.MATE - 2)
    assert search.search(chess.Board(), 1) == 50        # a knight to the centre
    assert search.nodes == 21
    assert plain.as_uci(plain.MATE - 3) == ("mate", 2)
    assert plain.as_uci(-(plain.MATE - 2)) == ("mate", -1)
    assert plain.as_uci(-17) == ("cp", -17)
    # The queen takes a defended pawn: quiescence sees the recapture.
    exchange = chess.Board("4k3/8/3p4/4p3/8/8/8/4Q1K1 w - - 0 1")
    assert search.search(exchange, 1) > plain.Plain(weights, quiescence=True).search(exchange, 1)


def test_the_plain_search_gives_up_past_its_budget(weights):
    with pytest.raises(plain.TooBig):
        plain.Plain(weights, quiescence=False, budget=100).search(chess.Board(), 3)


# --- the Rust search against it -----------------------------------------------

def test_the_evaluator_and_the_legal_moves_agree_on_scattered_positions(engine, weights):
    boards = scattered(300) + with_en_passant(20) + [board_of(fen, moves) for _, fen, moves in suite()]
    special = {"castling": 0, "en passant": 0, "promotion": 0}
    for board in boards:
        engine.position(board.fen())
        assert engine.evaluate() == plain.evaluate(board, weights), board.fen()
        legal = {move.uci() for move in board.legal_moves}
        assert engine.moves() == legal, board.fen()
        special["castling"] += any(board.is_castling(move) for move in board.legal_moves)
        special["en passant"] += any(board.is_en_passant(move) for move in board.legal_moves)
        special["promotion"] += any(move.promotion for move in board.legal_moves)
    # The comparison means little unless the awkward kinds of move come up.
    assert all(count >= 3 for count in special.values()), special


@pytest.mark.parametrize("reference", [True, False], ids=["reference mode", "the search that plays"])
def test_the_rust_search_scores_as_the_plain_search_does(engine, weights, reference):
    """Both ways of running the Rust search, at every depth the plain search can finish."""
    compared = 0
    for quiescence in (False, True):
        engine.set("Reference", reference)
        engine.set("Quiescence", quiescence)
        for label, fen, moves in suite():
            board = board_of(fen, moves)
            for depth in (1, 2, 3):
                try:
                    expected = plain.Plain(weights, quiescence, BUDGET).search(board, depth)
                except plain.TooBig:
                    break
                engine.send("ucinewgame")
                engine.position(fen, moves)
                assert engine.score(depth) == plain.as_uci(expected), f"{label}, depth {depth}, quiescence {quiescence}"
                compared += 1
    assert compared >= 70, f"only {compared} comparisons were made"


def test_a_repeated_position_is_seen_through_the_move_list(engine, weights):
    """The same position scores differently when the moves that led to it make a line a draw."""
    engine.set("Reference", True)
    engine.set("Quiescence", False)
    # After these moves Black has one legal move, and it brings back the first position.
    fen = "1k6/8/1K6/8/8/8/8/7R w - - 0 1"
    moves = ["h1h2", "b8a8", "h2h1"]
    played = board_of(fen, moves)
    fresh = chess.Board(played.fen())
    search = plain.Plain(weights, quiescence=False)
    with_history, without = search.search(played, 1), search.search(fresh, 1)
    assert with_history != without, "the case must be one where the earlier moves matter"
    engine.position(fen, moves)
    assert engine.score(1) == plain.as_uci(with_history)
    engine.position(played.fen())
    assert engine.score(1) == plain.as_uci(without)
