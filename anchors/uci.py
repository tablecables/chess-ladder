"""A minimal UCI front end for players that pick a move without searching.

A weak anchor is a function from a position to a move. This wraps one so the
harness can talk to it like any other player.
"""

from __future__ import annotations

import random
import sys
from typing import Callable, TextIO

import chess

Chooser = Callable[[chess.Board, random.Random], chess.Move]


def read_position(words: list[str]) -> chess.Board:
    """The board described by the arguments of a UCI `position` command."""
    if "moves" in words:
        split = words.index("moves")
        setup, moves = words[:split], words[split + 1:]
    else:
        setup, moves = words, []
    if setup and setup[0] == "fen":
        board = chess.Board(" ".join(setup[1:]))
    else:
        board = chess.Board()
    for move in moves:
        board.push_uci(move)
    return board


def serve(name: str, choose: Chooser, stdin: TextIO = sys.stdin, stdout: TextIO = sys.stdout) -> None:
    """Answer UCI commands until `quit` or end of input."""
    board = chess.Board()
    rng = random.Random()

    def say(line: str) -> None:
        print(line, file=stdout, flush=True)

    for line in stdin:
        words = line.split()
        if not words:
            continue
        command, args = words[0], words[1:]
        if command == "uci":
            say(f"id name {name}")
            say("id author chess-ladder")
            # Seed 0 means a fresh random stream per process, which rated games need.
            say("option name Seed type spin default 0 min 0 max 2147483647")
            say("uciok")
        elif command == "isready":
            say("readyok")
        elif command == "setoption":
            if len(args) == 4 and args[0] == "name" and args[1].lower() == "seed" and args[2] == "value":
                seed = int(args[3])
                rng = random.Random(seed) if seed else random.Random()
        elif command == "ucinewgame":
            board = chess.Board()
        elif command == "position":
            board = read_position(args)
        elif command == "go":
            say("bestmove " + (choose(board, rng).uci() if any(board.legal_moves) else "0000"))
        elif command == "quit":
            break
