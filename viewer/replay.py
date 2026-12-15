"""A plain terminal viewer for stored games.

    uv run python -m viewer.replay runs/<run id>/games.pgn               # list the games
    uv run python -m viewer.replay runs/<run id>/games.pgn 3             # step through game 3 with Enter
    uv run python -m viewer.replay runs/<run id>/games.pgn 3 --delay 0.4 # play game 3 back by itself

It reads the game record the harness stores: the moves, plus what each player
reported for each move (evaluation, depth, time used, time left).
"""

from __future__ import annotations

import argparse
import re
import sys
import time
from pathlib import Path
from typing import Iterator

import chess
import chess.pgn

NOTE = re.compile(r"^(?P<eval>[+-]?M?\d+(?:\.\d+)?)?/(?P<depth>\d+) (?P<used>[\d.]+)s(?:, tl=(?P<left>[\d.]+)s)?")
PIECES = {"K": "♔", "Q": "♕", "R": "♖", "B": "♗", "N": "♘", "P": "♙",
          "k": "♚", "q": "♛", "r": "♜", "b": "♝", "n": "♞", "p": "♟"}


def read(path: Path) -> list[chess.pgn.Game]:
    games = []
    with open(path, encoding="utf-8", errors="replace") as f:
        while (game := chess.pgn.read_game(f)) is not None:
            games.append(game)
    return games


def listing(games: list[chess.pgn.Game]) -> str:
    """One line per game: number, players, result, length and how it ended."""
    rows = []
    for number, game in enumerate(games, start=1):
        h = game.headers
        rows.append((str(number), f"{h.get('White', '?')} v {h.get('Black', '?')}", h.get("Result", "*"),
                     f"{h.get('PlyCount', '?')} plies", h.get("Termination", ""), h.get("Opening", "")))
    widths = [max(len(row[i]) for row in rows) for i in range(len(rows[0]))] if rows else []
    return "\n".join("  ".join(cell.ljust(w) for cell, w in zip(row, widths)).rstrip() for row in rows)


def note(comment: str) -> str:
    """What the player reported for a move, in words."""
    comment = comment.strip()
    if not comment or comment == "book":
        return comment
    found = NOTE.match(comment)
    if not found:
        return comment
    parts = []
    if found["eval"]:
        parts.append(f"eval {found['eval']}")
    if found["depth"] != "0":
        parts.append(f"depth {found['depth']}")
    parts.append(f"{float(found['used']):.2f}s used")
    if found["left"] and float(found["left"]) > 0:
        parts.append(f"{float(found['left']):.1f}s left")
    ending = comment.rsplit(", ", 1)[-1]
    if "=" not in ending and ending != comment:        # the last move also carries how the game ended
        parts.append(ending)
    return "  ".join(parts)


def board_text(board: chess.Board, ascii_only: bool = False) -> str:
    lines = []
    for rank in range(7, -1, -1):
        cells = []
        for file in range(8):
            piece = board.piece_at(chess.square(file, rank))
            cells.append("·" if piece is None else piece.symbol() if ascii_only else PIECES[piece.symbol()])
        lines.append(f"  {rank + 1}  " + " ".join(cells))
    lines.append("     a b c d e f g h")
    return "\n".join(lines)


def frames(game: chess.pgn.Game, number: int = 1, ascii_only: bool = False) -> Iterator[str]:
    """The game as a series of screens: the start position, then one per move."""
    h = game.headers
    title = f"Game {number}  {h.get('White', '?')} (White) v {h.get('Black', '?')} (Black)  {h.get('Result', '*')}"
    board = game.board()
    yield f"{title}\nStart position\n\n{board_text(board, ascii_only)}"
    for node in game.mainline():
        mover = "White" if board.turn == chess.WHITE else "Black"
        label = f"{board.fullmove_number}{'.' if board.turn == chess.WHITE else '...'} {board.san(node.move)}"
        board.push(node.move)
        said = note(" ".join(node.comments))
        yield f"{title}\n{label}  {mover}" + (f"  {said}" if said else "") + f"\n\n{board_text(board, ascii_only)}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("pgn", type=Path, help="a game file, e.g. runs/<run id>/games.pgn")
    parser.add_argument("game", type=int, nargs="?", help="which game to show; leave out to list the games")
    parser.add_argument("--delay", type=float, default=None, help="seconds per move; leave out to step with Enter")
    parser.add_argument("--ascii", action="store_true", help="letters for pieces, for terminals without chess symbols")
    args = parser.parse_args(argv)

    games = read(args.pgn)
    if args.game is None:
        print(listing(games))
        return 0
    if not 1 <= args.game <= len(games):
        print(f"There are {len(games)} games in this file, numbered from 1.", file=sys.stderr)
        return 2
    clear = "\033[H\033[J" if sys.stdout.isatty() else ""
    for frame in frames(games[args.game - 1], args.game, args.ascii):
        print(clear + frame + "\n", flush=True)
        if args.delay is not None:
            time.sleep(args.delay)
        elif sys.stdin.isatty() and input("Enter for the next move, q to stop: ").strip().lower() == "q":
            break
    return 0


if __name__ == "__main__":
    sys.exit(main())
