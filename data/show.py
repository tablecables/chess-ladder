"""Show the position filter at work on one real game.

    uv run python -m data.show data/raw/lichess_2024-01_first_25mb.pgn.zst            # the first game kept
    uv run python -m data.show data/raw/lichess_2024-01_first_25mb.pgn.zst --game 5   # the fifth game kept
    uv run python -m data.show data/raw/lichess_2024-01_first_25mb.pgn.zst --left-out # games left out, and why

For a kept game it lists every position past the opening, says whether the
filter calls it quiet and why not, marks the ones picked for training, and
draws the first of those.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import chess
import chess.pgn

from data.lichess import read_games
from data.positions import QUIET, RESULTS, Rules, sample, walk, why_not
from data.quiet import is_settled


def headline(game: chess.pgn.Game) -> str:
    h = game.headers
    return (f"{h.get('Site', '?')}  {h.get('Event', '?')}  {h.get('WhiteElo', '?')} v {h.get('BlackElo', '?')}  "
            f"clock {h.get('TimeControl', '?')}  ended: {h.get('Termination', '?')}  result {h.get('Result', '?')}")


def kept_game(game: chess.pgn.Game, rules: Rules) -> str:
    picked = {position.ply for position in sample(game, rules)}
    label = RESULTS[game.headers["Result"]]
    lines = [headline(game), f"Label for every position of this game: {label} (the result from White's side)", "",
             f"{'ply':>4}  {'move played':<12} {'picked':<7} what the filter says"]
    first = None
    for ply, board, move, kind in walk(game, rules):
        if kind == QUIET and rules.settled and not is_settled(board.epd()):
            kind = "a capture gains something"
        side = "" if board.turn == chess.WHITE else "..."
        lines.append(f"{ply:>4}  {side + board.san(move):<12} {'yes' if ply in picked else '':<7} "
                     f"{kind if kind == QUIET else 'left out: ' + kind}")
        if first is None and ply in picked:
            first = (ply, board.copy())
    if first:
        ply, board = first
        lines += ["", f"The first position picked, before ply {ply}, {'White' if board.turn else 'Black'} to move:", "",
                  board.unicode(empty_square="·"), "", board.epd()]
    else:
        lines += ["", "No position of this game was picked."]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("games", type=Path, help="a zstd-compressed PGN file, as data.lichess fetches it")
    parser.add_argument("--game", type=int, default=1, help="which kept game to show, counting from 1")
    parser.add_argument("--left-out", action="store_true", help="list the first games left out, each with its reason")
    parser.add_argument("--count", type=int, default=12, help="how many left-out games to list")
    args = parser.parse_args(argv)
    rules = Rules()
    kept = shown = 0
    for game in read_games(args.games):
        reason = why_not(game.headers, rules)
        if args.left_out:
            if reason:
                print(f"{reason}\n    {headline(game)}")
                shown += 1
                if shown == args.count:
                    return
        elif not reason:
            kept += 1
            if kept == args.game:
                print(kept_game(game, rules))
                return
    if not args.left_out:
        print(f"The file has only {kept} games that pass the rules.")


if __name__ == "__main__":
    main()
