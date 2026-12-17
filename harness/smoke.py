"""Smoke test for a player: does it start, speak UCI, and return legal moves in time.

Every player must pass this before a rated run. It checks the faults that would
otherwise show up as forfeits in the middle of a long match: a crash, an illegal
move, a hang, or a move that takes longer than the clock allows. It also reports,
without judging, how the player treats a fixed node count.

    uv run python -m harness.smoke              # every rung
    uv run python -m harness.smoke stash-17.0   # named rungs
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import logging
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

import chess
import chess.engine

from harness.players import ROOT, Player, load, load_all

# Positions that exercise the rules players most often get wrong.
POSITIONS = {
    "start": chess.STARTING_FEN,
    "castling available": "r3k2r/pppq1ppp/2npbn2/2b1p3/2B1P3/2NPBN2/PPPQ1PPP/R3K2R w KQkq - 6 8",
    "en passant available": "rnbqkbnr/ppp1p1pp/8/3pPp2/8/8/PPPP1PPP/RNBQKBNR w KQkq f6 0 3",
    "promotion available": "8/P6k/8/8/8/8/6K1/8 w - - 0 1",
    "in check": "rnbqkbnr/ppp2ppp/8/1B1pp3/4P3/8/PPPP1PPP/RNBQK1NR b KQkq - 1 3",
    "one legal move": "k7/8/1K6/8/8/8/8/7R b - - 0 1",
}
# A game sent as a move list, with castling and an en passant capture in it,
# to check the player's own handling of those moves.
MOVE_LIST = "e2e4 e7e5 g1f3 b8c6 f1c4 f8c5 e1g1 g8f6 d2d4 e5d4 e4e5 d7d5 e5d6".split()

RATED = chess.engine.Limit(white_clock=10, black_clock=10, white_inc=0.1, black_inc=0.1)
LOW_CLOCK_SECONDS = 0.25
LOW_CLOCK = chess.engine.Limit(white_clock=LOW_CLOCK_SECONDS, black_clock=LOW_CLOCK_SECONDS,
                               white_inc=0.1, black_inc=0.1)
NODES = 20_000
NODE_GUARD_SECONDS = 4.0


@dataclass
class Report:
    player: str
    engine_id: str = ""
    problems: list[str] = field(default_factory=list)
    slowest_move: float | None = None      # seconds, at the rated time control
    low_clock_move: float | None = None    # slowest of the low-clock moves, in seconds
    node_limit: str = "not tested"         # repeatable | varies | ignored | unknown

    @property
    def ok(self) -> bool:
        return not self.problems


def boards() -> list[tuple[str, chess.Board]]:
    out = [(label, chess.Board(fen)) for label, fen in POSITIONS.items()]
    game = chess.Board()
    for move in MOVE_LIST:
        game.push_uci(move)
    out.append(("after a move list", game))
    return out


async def _start(player: Player, root: Path, timeout: float):
    transport, engine = await asyncio.wait_for(
        chess.engine.popen_uci(player.argv(root), cwd=root), timeout)
    return transport, engine


async def _start_announcing(player: Player, root: Path, timeout: float, tries: int = 3):
    """Start the player, and start it again if it did not announce an option its rung sets.

    Some engines list their options only in a banner they print as they start,
    and not in their reply to `uci`. BBC is one. The chess library reads that
    banner when it arrives after the first command was sent and drops it when
    it arrives before, which happens when the machine is busy. So a missing
    option is only believed after `tries` starts in a row.
    """
    for attempt in range(tries):
        transport, engine = await _start(player, root, timeout)
        if attempt == tries - 1 or all(name in engine.options for name in player.options):
            return transport, engine
        await _kill(transport, engine)


async def _configure(engine, player: Player, timeout: float) -> None:
    wanted = {k: v for k, v in player.options.items() if k in engine.options}
    await asyncio.wait_for(engine.configure(wanted), timeout)


async def _kill(transport, engine) -> None:
    transport.kill()
    with contextlib.suppress(Exception):
        await asyncio.wait_for(engine.returncode, 5)


async def _move(engine, board: chess.Board, limit, timeout: float):
    start = time.perf_counter()
    result = await asyncio.wait_for(engine.play(board, limit, game=object()), timeout)
    return result.move, time.perf_counter() - start


def _fault(board: chess.Board, move: chess.Move | None) -> str | None:
    """What is wrong with a returned move, if anything.

    The chess library raises an error for most illegal moves by itself, but it
    accepts a null move, so that case is checked here.
    """
    if move is None:
        return "returned no move"
    if move not in board.legal_moves:
        return f"returned the illegal move {move.uci()}"
    return None


async def node_limit(player: Player, root: Path = ROOT, timeout: float = 30.0,
                     guard: float = NODE_GUARD_SECONDS) -> str:
    """How the player treats a fixed node count. Runs in a process of its own.

    repeatable  searched roughly what was asked, and did exactly the same twice
    varies      searched roughly what was asked, but not the same way twice
    ignored     kept searching, or its node counts did not follow what was asked
    unknown     answered, but reports no node counts to judge by

    "Roughly" because many engines report the count at their last finished
    search depth. The test is that ten times the nodes gives several times the
    count, and that the count stays under twice what was asked.
    """
    try:
        transport, engine = await _start_announcing(player, root, timeout)
    except (OSError, asyncio.TimeoutError, chess.engine.EngineError):
        return "not tested"
    board = chess.Board(POSITIONS["castling available"])
    seen = []
    try:
        await _configure(engine, player, timeout)
        for asked in (NODES, NODES, 10 * NODES):
            result = await asyncio.wait_for(
                engine.play(board, chess.engine.Limit(nodes=asked), game=object(),
                            info=chess.engine.INFO_BASIC), guard)
            seen.append((result.move, result.info.get("nodes")))
    except asyncio.TimeoutError:
        return "ignored"
    except chess.engine.EngineError:
        return "not tested"
    finally:
        await _kill(transport, engine)
    (_, small), (_, again), (_, large) = seen
    if small is None or again is None or large is None:
        return "unknown"
    if large < 3 * small or small > 2 * NODES or large > 20 * NODES:
        return "ignored"
    return "repeatable" if seen[0] == seen[1] else "varies"


async def check(player: Player, root: Path = ROOT, move_timeout: float = 30.0,
                node_guard: float = NODE_GUARD_SECONDS, probe_nodes: bool = True) -> Report:
    """Run every check on one player. `probe_nodes=False` skips the node-limit report, which is slow."""
    report = Report(player.name)

    def note(problem: str) -> None:
        if problem not in report.problems:
            report.problems.append(problem)

    try:
        transport, engine = await _start_announcing(player, root, move_timeout)
    except (OSError, asyncio.TimeoutError, chess.engine.EngineError) as err:
        note(f"did not start: {type(err).__name__} {err}".strip())
        return report

    stage = "setup"
    try:
        report.engine_id = engine.id.get("name", "")
        missing = [name for name in player.options if name not in engine.options]
        if missing:
            note(f"has no option named {', '.join(missing)}")
        await _configure(engine, player, move_timeout)

        all_boards = boards()
        for label, board in all_boards:
            stage = f"position '{label}'"
            try:
                move, seconds = await _move(engine, board, RATED, move_timeout)
            except chess.engine.EngineTerminatedError:
                raise
            except chess.engine.EngineError as err:
                note(f"{stage}: {err}")
                continue
            report.slowest_move = max(report.slowest_move or 0.0, seconds)
            if fault := _fault(board, move):
                note(f"{stage}: {fault}")

        stage = "low clock"
        for label, board in all_boards:
            if label not in ("castling available", "in check", "after a move list"):
                continue
            move, seconds = await _move(engine, board, LOW_CLOCK, move_timeout)
            report.low_clock_move = max(report.low_clock_move or 0.0, seconds)
            if fault := _fault(board, move):
                note(f"{stage}: {fault}")
        if report.low_clock_move > LOW_CLOCK_SECONDS:
            note(f"took {report.low_clock_move:.2f}s with {LOW_CLOCK_SECONDS}s on the clock, which loses on time")
    except asyncio.TimeoutError:
        note(f"stopped answering during {stage}")
    except chess.engine.EngineTerminatedError:
        note(f"crashed during {stage}")
    except chess.engine.EngineError as err:
        note(f"{stage}: {err}")
    finally:
        try:
            await asyncio.wait_for(engine.quit(), 5)
        except Exception:
            await _kill(transport, engine)
            if report.ok:
                note("did not quit when asked")

    if report.ok and probe_nodes:
        report.node_limit = await node_limit(player, root, move_timeout, node_guard)
    return report


def table(reports: list[Report]) -> str:
    def seconds(value):
        return "" if value is None else f"{value:.2f}s"
    rows = [("Player", "Reports as", "Slowest move", "Low clock", "Node limit", "Result")]
    for r in reports:
        rows.append((r.player, r.engine_id, seconds(r.slowest_move), seconds(r.low_clock_move),
                     r.node_limit, "ok" if r.ok else "; ".join(r.problems)))
    widths = [max(len(row[i]) for row in rows) for i in range(len(rows[0]))]
    return "\n".join("  ".join(cell.ljust(w) for cell, w in zip(row, widths)).rstrip() for row in rows)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("rungs", nargs="*", help="rung names; default is every rung")
    args = parser.parse_args(argv)
    # Some engines print chatter that is not UCI. The library warns about each line.
    logging.getLogger("chess.engine").setLevel(logging.ERROR)
    players = [load(name) for name in args.rungs] if args.rungs else load_all()
    reports = []
    for player in players:
        print(f"checking {player.name} ...", file=sys.stderr, flush=True)
        reports.append(asyncio.run(check(player)))
    print(table(reports))
    print(f"\nSlowest move is at 10s+0.1s. Low clock is the slowest move with {LOW_CLOCK_SECONDS}s left.")
    print("Node limit is how the player treats a fixed node count. It does not affect the result.")
    return 0 if all(r.ok for r in reports) else 1


if __name__ == "__main__":
    sys.exit(main())
