"""The position filter: from games to labelled training positions.

    uv run python -m data.positions data/raw/lichess_2024-01_first_25mb.pgn.zst
    uv run python -m data.positions data/raw/*.pgn.zst --name stage2        # many files into one list

Texel tuning fits the evaluator to the results of real games. Its data is a
list of positions, each labelled with how the game it came from ended. This
module decides which games and which positions get in, and writes the list.

The rules were settled on 2026-12-22, after a look at real examples. The
command prints how many games and positions each rule removes, so a rule's cost
can be seen.

Which games:
- both players rated at least `min_rating`, so the result says something about
  the positions and not about a blunder
- a clock of at least `min_base_seconds`, for the same reason
- ended by the play itself: no losses on time, no abandoned games
- no bots

Which positions:
- not from the first `skip_plies` plies, which are opening theory and repeat
  across thousands of games
- quiet: the side to move is not in check, and neither the move just played
  nor the move about to be played is a capture, a promotion or a check. The
  evaluator scores a position as it stands, so it should not be asked to score
  one in the middle of an exchange.
- at most `per_game` from one game, picked at random, because positions from
  one game share a result and are close to copies of each other
- settled: a pick is passed over, and another taken, when the engine finds a
  capture that gains something (`data/quiet.py`). The players' moves alone miss
  about one such position in seven.

The label is the game's result from White's side: 1 for a White win, 0 for a
Black win, and one half for a draw.
"""

from __future__ import annotations

import argparse
import csv
import os
import random
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Iterator

import chess
import chess.pgn

from data.lichess import ROOT, read_games
from data.quiet import is_settled

DERIVED = ROOT / "data" / "derived"
RESULTS = {"1-0": 1.0, "0-1": 0.0, "1/2-1/2": 0.5}


@dataclass(frozen=True)
class Rules:
    min_rating: int = 1800
    min_base_seconds: int = 180
    skip_plies: int = 16
    per_game: int = 6
    settled: bool = True        # pass over a pick where the engine finds a capture that gains something
    seed: int = 1


@dataclass(frozen=True)
class Position:
    fen: str            # the position, without its move counters
    result: float       # the game's result from White's side: 1, 0.5 or 0
    ply: int            # how many half-moves into the game it arose
    game: str           # the game's address on Lichess


def base_seconds(time_control: str) -> float | None:
    """The starting clock of a time control like "600+5", or None when it cannot be read."""
    if time_control == "-":
        return float("inf")         # correspondence: days per move
    try:
        return float(time_control.split("+")[0])
    except ValueError:
        return None


def why_not(headers: chess.pgn.Headers, rules: Rules) -> str | None:
    """Why a game is left out, or None when it is kept."""
    if headers.get("Result") not in RESULTS:
        return "no result"
    if headers.get("Termination", "Normal") != "Normal":
        return "not ended by the play (" + headers["Termination"].lower() + ")"
    if "BOT" in (headers.get("WhiteTitle"), headers.get("BlackTitle")):
        return "a bot played"
    try:
        lowest = min(int(headers.get("WhiteElo", "?")), int(headers.get("BlackElo", "?")))
    except ValueError:
        return "a player has no rating"
    if lowest < rules.min_rating:
        return f"a player rated under {rules.min_rating}"
    base = base_seconds(headers.get("TimeControl", ""))
    if base is None:
        return "no time control"
    if base < rules.min_base_seconds:
        return f"a clock under {rules.min_base_seconds} seconds"
    return None


def is_forcing(board: chess.Board, move: chess.Move) -> bool:
    """Does this move capture, promote or give check?"""
    return board.is_capture(move) or move.promotion is not None or board.gives_check(move)


QUIET = "quiet"
IN_CHECK = "in check"
FOLLOWS = "follows a capture, promotion or check"
PLAYED = "a capture, promotion or check is played"


def walk(game: chess.pgn.Game, rules: Rules) -> Iterator[tuple[int, chess.Board, chess.Move, str]]:
    """Every position of a game past the opening: its ply, the board, the move played from it, and its kind.

    The kind is `QUIET` or the reason the position is not quiet. The board is
    the game's own and moves on after each step, so copy it to keep it.
    """
    board = game.board()
    after_forcing = False
    for ply, move in enumerate(game.mainline_moves()):
        forcing = is_forcing(board, move)
        if ply >= rules.skip_plies:
            kind = IN_CHECK if board.is_check() else FOLLOWS if after_forcing else PLAYED if forcing else QUIET
            yield ply, board, move, kind
        after_forcing = forcing
        board.push(move)


def quiet_positions(game: chess.pgn.Game, rules: Rules, counts: Counter | None = None) -> list[tuple[int, str]]:
    """The quiet positions of a game past the opening, as (ply, FEN without move counters)."""
    counts = counts if counts is not None else Counter()
    found = []
    for ply, board, _, kind in walk(game, rules):
        counts["positions past the opening"] += 1
        if kind == QUIET:
            counts["quiet positions"] += 1
            found.append((ply, board.epd()))
        else:
            counts["left out: " + kind] += 1
    return found


def sample(game: chess.pgn.Game, rules: Rules, counts: Counter | None = None) -> list[Position]:
    """Up to `per_game` quiet positions of one game, labelled with its result."""
    address = game.headers.get("Site", "")
    quiet = quiet_positions(game, rules, counts)
    # Seeded by the game, so the same positions are picked whatever order the games come in.
    rng = random.Random(f"{rules.seed}:{address}")
    counts = counts if counts is not None else Counter()
    picked: list[tuple[int, str]] = []
    for ply, fen in rng.sample(quiet, len(quiet)):              # all of them, in random order
        if len(picked) == rules.per_game:
            break
        counts["picks tried"] += 1
        if rules.settled and not is_settled(fen):
            counts["left out: a capture gains something"] += 1
            continue
        picked.append((ply, fen))
    picked.sort()
    result = RESULTS[game.headers["Result"]]
    return [Position(fen=fen, result=result, ply=ply, game=address) for ply, fen in picked]


def positions(games: Iterable[chess.pgn.Game], rules: Rules, counts: Counter | None = None) -> Iterator[Position]:
    """The labelled positions of every game that passes the rules."""
    counts = counts if counts is not None else Counter()
    for game in games:
        counts["games read"] += 1
        reason = why_not(game.headers, rules)
        if reason:
            counts["games left out: " + reason] += 1
            continue
        counts["games kept"] += 1
        yield from sample(game, rules, counts)


def once_each(found: Iterable[Position], counts: Counter) -> Iterator[Position]:
    """Leave out a position that came up before, in any game. The first one stays."""
    seen: set[str] = set()
    for position in found:
        if position.fen in seen:
            counts["left out: the same position came from another game"] += 1
            continue
        seen.add(position.fen)
        counts["positions kept"] += 1
        yield position


def from_file(path: Path, rules: Rules) -> tuple[list[Position], Counter]:
    counts: Counter = Counter()
    return list(positions(read_games(path), rules, counts)), counts


def from_files(paths: list[Path], rules: Rules, counts: Counter, workers: int = 1) -> Iterator[Position]:
    """The positions of several files, each read by its own process, in the order the files are given."""
    if len(paths) == 1 or workers == 1:
        batches = (from_file(path, rules) for path in paths)
        for found, theirs in batches:
            counts.update(theirs)
            yield from found
        return
    with ProcessPoolExecutor(workers) as pool:
        for done, (found, theirs) in enumerate(pool.map(from_file, paths, [rules] * len(paths)), start=1):
            counts.update(theirs)
            print(f"[positions] {done}/{len(paths)} files  {counts['games read']:,} games read", flush=True)
            yield from found


def write(found: Iterable[Position], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="") as out:
        writer = csv.writer(out)
        writer.writerow(["fen", "result", "ply", "game"])
        for position in found:
            writer.writerow([position.fen, position.result, position.ply, position.game])


def report(counts: Counter) -> str:
    """The counts in the order things happen, with each rule's share of what it was applied to."""
    read, kept = counts["games read"], counts["games kept"]
    lines = [f"{read:>9,}  games read"]
    for label, count in sorted(counts.items(), key=lambda item: -item[1]):
        if label.startswith("games left out"):
            lines.append(f"{count:>9,}  {label}  ({count / read:.0%})")
    lines.append(f"{kept:>9,}  games kept  ({kept / read:.0%})" if read else "")
    past = counts["positions past the opening"]
    lines.append(f"{past:>9,}  positions past the opening, in the games kept")
    for label in ("left out: " + IN_CHECK, "left out: " + FOLLOWS, "left out: " + PLAYED):
        lines.append(f"{counts[label]:>9,}  {label}  ({counts[label] / past:.0%})" if past else "")
    quiet = counts["quiet positions"]
    lines.append(f"{quiet:>9,}  quiet positions  ({quiet / past:.0%})" if past else "")
    tried, unsettled = counts["picks tried"], counts["left out: a capture gains something"]
    lines.append(f"{tried:>9,}  picked at random and tried" if tried else "")
    lines.append(f"{unsettled:>9,}  left out: a capture gains something  ({unsettled / tried:.0%})" if tried else "")
    lines.append(f"{counts['left out: the same position came from another game']:>9,}  "
                 "left out: the same position came from another game")
    lines.append(f"{counts['positions kept']:>9,}  positions kept, at most a few from each game")
    return "\n".join(line for line in lines if line)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("games", type=Path, nargs="+", help="zstd-compressed PGN files, as data.lichess fetches them")
    parser.add_argument("--name", help="name of the list; needed when there is more than one file")
    parser.add_argument("--min-rating", type=int, default=Rules.min_rating)
    parser.add_argument("--per-game", type=int, default=Rules.per_game)
    parser.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) // 2), help="files read at once")
    args = parser.parse_args(argv)
    if len(args.games) > 1 and not args.name:
        parser.error("give the list a --name when it is made from more than one file")
    rules = Rules(min_rating=args.min_rating, per_game=args.per_game)
    counts: Counter = Counter()
    name = args.name or args.games[0].name.removesuffix(".pgn.zst")
    out = DERIVED / f"{name}.positions.csv"
    write(once_each(from_files(sorted(args.games), rules, counts, args.workers), counts), out)
    print(report(counts))
    print(f"\nWritten to {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
