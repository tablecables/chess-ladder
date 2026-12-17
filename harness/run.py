"""Rate a match: one command from a match file to ratings, a chart and a ledger entry.

    uv run python -m harness.run matches/first-slice.toml --guess "+100 to +300"

It smoke-tests every player, records the plan in the ledger, plays the games,
fits ratings with 95% intervals, checks the fit against each pairing, draws the
chart and records the result. With `--page` it also rebuilds the results page.

Game files and logs go to `runs/<run id>/`, which is not in git. The ratings
and the chart go to `results/<run id>/`, which is. With `--scratch` nothing is
recorded in the ledger and everything stays in `runs/`.

A run that was cut short is picked up with `--resume <run id>`: the pairings it
finished are kept and the rest are played.

In `ratings.json`, an interval side that could not be measured is written as
the text "inf" or "-inf".
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import math
import os
import signal
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Callable

from harness import fit, ledger, page, plot, smoke
from harness.match import Match, load as load_match, play, seconds_played
from harness.players import ROOT, Player, load as load_player

RUNS = ROOT / "runs"
RESULTS = ROOT / "results"
FORFEITS = ("time forfeit", "illegal move", "abandoned", "disconnect", "timeout", "stall", "unterminated")


class PlayersFailed(Exception):
    """One or more players did not pass the smoke test, so no games were played."""


def git_commit(root: Path = ROOT) -> str:
    """The current commit, marked `-dirty` when there are uncommitted changes.

    Changes in `learning/` and `kernels/` do not count. Those are the learner's
    own files, they are often mid-edit, and no rated run uses them.
    """
    def git(*args):
        return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True).stdout.strip()
    commit = git("rev-parse", "--short", "HEAD") or "unknown"
    changed = git("status", "--porcelain", "--", ".", ":(exclude)learning", ":(exclude)kernels")
    return commit + ("-dirty" if changed else "")


def default_concurrency() -> int:
    """How many games to play at once: the fast cores, minus two for the system."""
    try:
        fast = int(subprocess.run(["sysctl", "-n", "hw.perflevel0.physicalcpu"],
                                  capture_output=True, text=True).stdout)
    except (ValueError, OSError):
        fast = os.cpu_count() or 2
    return max(1, fast - 2)


def anchor_of(match: Match, players: list[Player]) -> tuple[str, float]:
    """The player whose rating is fixed, and the rating it is fixed at."""
    name = match.anchor or match.players[0]
    if match.anchor_rating is not None:
        return name, float(match.anchor_rating)
    published = next(p.published for p in players if p.name == name)
    return name, float(published["rating"]) if published else 0.0


def _json_number(value: float | None):
    if value is None or math.isfinite(value):
        return value
    return "inf" if value > 0 else "-inf"


def execute(match: Match, players: list[Player], run_id: str, run_dir: Path, results_dir: Path,
            concurrency: int, machine: str = "laptop", commit: str = "unknown", resamples: int = 1000,
            report: Callable[[str], None] = print, **paths) -> dict:
    """Smoke-test, play, fit and chart one match. Returns the result that was written to `ratings.json`."""
    async def smoke_all():          # one at a time: a player that starts slowly on a busy machine can look broken
        return [await smoke.check(p, probe_nodes=False) for p in players]
    failed = [r for r in asyncio.run(smoke_all()) if not r.ok]
    if failed:
        raise PlayersFailed("; ".join(f"{r.player}: {', '.join(r.problems)}" for r in failed))
    report(f"[{match.name}] all {len(players)} players passed the smoke test")

    started = time.time()
    pgn = play(match, players, run_dir, concurrency, report=report, **paths)
    seconds = seconds_played(run_dir)           # counts every start of the run, if it was picked up again

    games = fit.read_games(pgn)
    endings = Counter(g.termination or "unknown" for g in games)
    anchor, anchor_rating = anchor_of(match, players)
    result = {
        "run_id": run_id, "match": match.name, "stage": match.stage, "commit": commit, "machine": machine,
        "concurrency": concurrency, "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(started)),
        "seconds": round(seconds, 1), "time_control": match.time_control, "max_moves": match.max_moves,
        "book": match.book, "seed": match.seed, "openings": match.openings,
        "games": len(games), "games_planned": match.games, "endings": dict(sorted(endings.items())),
        "forfeits": sum(n for reason, n in endings.items() if reason in FORFEITS),
        "anchor": {"player": anchor, "rating": anchor_rating},
        "pairs": fit.head_to_head(games), "resamples": resamples, "rated": False, "problems": [], "ratings": [],
    }
    try:
        ratings = fit.rate(games, anchor, anchor_rating, resamples=resamples, seed=match.seed)
    except fit.Unrateable as err:
        result["problems"] = err.problems
    else:
        result["rated"] = True
        kinds = {p.name: p.kind for p in players}
        published = {p.name: float(p.published["rating"]) for p in players if p.published}
        result["ratings"] = [{"player": r.player, "kind": kinds[r.player], "rating": r.rating,
                              "low": _json_number(r.low), "high": _json_number(r.high),
                              "published": published.get(r.player), "games": r.games, "points": r.points,
                              "score": round(r.points / r.games, 4)} for r in ratings]
        fitted = {r.player: r.rating for r in ratings}
        checks = {(c["a"], c["b"]): c for c in fit.fit_check(games, fitted)}
        for pair in result["pairs"]:
            check = checks[pair["a"], pair["b"]]
            pair.update(predicted=check["predicted"], standard_error=round(check["standard_error"], 4),
                        off=check["off"])
        result["pairs"] = [{**pair, "predicted": round(pair["predicted"], 4)}
                           for pair in strongest_first(result["pairs"], fitted)]
        subtitle = (f"95% intervals from resampled opening pairs. Anchored on {anchor} at {anchor_rating:.0f}. "
                    f"{len(games):,} games at {match.time_control.replace('+', 's+')}s.")
        plot.ratings_chart([{"player": r.player, "rating": r.rating, "low": r.low, "high": r.high} for r in ratings],
                           results_dir / "ratings.png", f"Harness ratings: {match.name}", subtitle, published,
                           note=fit_note(result["pairs"]))
    results_dir.mkdir(parents=True, exist_ok=True)
    (results_dir / "ratings.json").write_text(json.dumps(result, indent=1) + "\n")
    return result


def fit_note(pairs: list[dict]) -> str:
    """One line on the fit check, or nothing when every pairing is within what chance allows."""
    off = sum(1 for pair in pairs if pair.get("off"))
    if not off:
        return ""
    return (f"Fit check: {off} of {len(pairs)} pairings ended further from these ratings than chance allows, "
            f"so read them with care.")


def strongest_first(pairs: list[dict], ratings: dict[str, float]) -> list[dict]:
    """The pairings with the higher-rated player named first, in order from the top of the pool down."""
    turned = []
    for pair in pairs:
        if ratings[pair["a"]] < ratings[pair["b"]]:
            pair = {**pair, "a": pair["b"], "b": pair["a"], "wins": pair["losses"], "losses": pair["wins"],
                    "score": (pair["losses"] + pair["draws"] / 2) / pair["games"],
                    "pentanomial": pair["pentanomial"][::-1], "predicted": 1 - pair["predicted"]}
        turned.append(pair)
    return sorted(turned, key=lambda pair: (-ratings[pair["a"]], -ratings[pair["b"]]))


def _table(rows: list[tuple]) -> list[str]:
    widths = [max(len(row[i]) for row in rows) for i in range(len(rows[0]))]
    return ["  ".join(cell.ljust(w) for cell, w in zip(row, widths)).rstrip() for row in rows]


def summary(result: dict) -> str:
    """The result as text for the terminal."""
    lines = []
    endings = ", ".join(f"{n} {'move cap' if reason == 'adjudication' else reason}"
                        for reason, n in result["endings"].items())
    lines.append(f"{result['games']} of {result['games_planned']} games in {result['seconds']:.0f}s. "
                 f"Endings: {endings}. Forfeits: {result['forfeits']}.")
    if result["rated"]:
        signed = result["anchor"]["rating"] == 0
        rows = [("Player", "Rating", "95% interval", "Games", "Score")]
        for r in result["ratings"]:
            low, high = (None if v is None else float(v) for v in (r["low"], r["high"]))
            rows.append((r["player"], plot._number(r["rating"], signed), plot.interval_text(r["rating"], low, high),
                         str(r["games"]), f"{r['score'] * 100:.1f}%"))
        lines += ["", *_table(rows)]

    # One row per pairing: what happened, and what the ratings predict for it.
    rows = [("Pairing", "Result", "Score") + (("Predicted", "Miss", "") if result["rated"] else ())]
    for pair in result["pairs"]:
        row = (f"{pair['a']} v {pair['b']}", f"+{pair['wins']} ={pair['draws']} -{pair['losses']}",
               f"{pair['score'] * 100:.1f}%")
        if result["rated"]:
            miss = f"{(pair['score'] - pair['predicted']) * 100:+.1f}".replace("-", "\u2212")
            row += (f"{pair['predicted'] * 100:.1f}%", miss, "off" if pair["off"] else "")
        rows.append(row)
    lines += ["", *_table(rows)]
    if not result["rated"]:
        lines += ["", "NOT RATED: " + " ".join(result["problems"])]
    elif fit_note(result["pairs"]):
        lines += ["", fit_note(result["pairs"])]
    return "\n".join(lines)


def ledger_result(result: dict) -> dict:
    """The few numbers worth keeping in the ledger."""
    brief = {"games": result["games"], "forfeits": result["forfeits"]}
    if result["rated"]:
        brief["ratings"] = {r["player"]: [round(r["rating"]), r["low"] if isinstance(r["low"], str) or r["low"] is None
                                           else round(r["low"]), r["high"] if isinstance(r["high"], str)
                                           or r["high"] is None else round(r["high"])] for r in result["ratings"]}
    else:
        brief["not_rated"] = result["problems"]
    return brief


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("match", type=Path, help="a match file, e.g. matches/first-slice.toml")
    parser.add_argument("--guess", default="no prior", help="a one-line guess at the result, written before the run")
    parser.add_argument("--machine", default=os.environ.get("LADDER_MACHINE", "laptop"), help="machine alias")
    parser.add_argument("--concurrency", type=int, default=None, help="games played at once")
    parser.add_argument("--resamples", type=int, default=1000, help="refits used for the 95% intervals")
    parser.add_argument("--scratch", action="store_true", help="a throwaway run: no ledger entry, nothing in results/")
    parser.add_argument("--resume", metavar="RUN_ID", help="pick up a run that was cut short, keeping its finished pairings")
    parser.add_argument("--page", action="store_true", help="rebuild the results page from this run")
    args = parser.parse_args(argv)
    logging.getLogger("chess.engine").setLevel(logging.ERROR)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))     # a plain kill still stops fastchess on the way out

    match = load_match(args.match)
    players = [load_player(name) for name in match.players]
    run_id = args.resume or time.strftime("%Y%m%d-%H%M%S") + "-" + match.name
    run_dir = RUNS / run_id
    results_dir = run_dir if args.scratch else RESULTS / run_id
    kept = run_dir / "match.toml"                   # the match as it was when the run started
    if args.resume and (not kept.exists() or kept.read_text() != args.match.read_text()):
        print(f"Cannot pick up {run_id}: it was not started from this match file as it is now.", file=sys.stderr)
        return 2
    run_dir.mkdir(parents=True, exist_ok=True)
    kept.write_text(args.match.read_text())
    commit = git_commit()
    concurrency = args.concurrency or default_concurrency()
    try:
        config = str(args.match.resolve().relative_to(ROOT))
    except ValueError:
        config = str(args.match)

    if not args.scratch and not args.resume:
        ledger.append(ledger.make_event(run_id, "planned", ledger.now(), stage=match.stage, kind="match",
                                        config=config, machine=args.machine, commit=commit, guess=args.guess))
    print(f"[{match.name}] run {run_id}: {match.games} games in {len(match.pairings)} pairings, "
          f"{concurrency} at a time, on {args.machine}")
    try:
        result = execute(match, players, run_id, run_dir, results_dir, concurrency,
                         machine=args.machine, commit=commit, resamples=args.resamples)
    except PlayersFailed as err:
        print(f"No games played. {err}", file=sys.stderr)
        if not args.scratch:
            ledger.append(ledger.make_event(run_id, "finished", ledger.now(), result={"failed": str(err)},
                                            cpu_hours=0.0, gpu_hours=0.0))
            ledger.TABLE.write_text(ledger.render(ledger.merge(ledger.load())))
        return 2
    if not args.scratch:
        cpu_hours = round(result["seconds"] * concurrency / 3600, 3)
        ledger.append(ledger.make_event(run_id, "finished", ledger.now(), result=ledger_result(result),
                                        cpu_hours=cpu_hours, gpu_hours=0.0))
        ledger.TABLE.write_text(ledger.render(ledger.merge(ledger.load())))
    print(summary(result))
    print(f"\nGames: {run_dir.relative_to(ROOT)}/games.pgn")
    print(f"Ratings: {results_dir.relative_to(ROOT)}/ratings.json" +
          (f" and {results_dir.relative_to(ROOT)}/ratings.png" if result["rated"] else ""))
    if args.page and result["rated"] and not args.scratch:
        print(f"Results page: {page.build(results_dir).relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
