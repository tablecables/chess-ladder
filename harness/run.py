"""Rate a match: one command from a match file to ratings, a chart and a ledger entry.

    uv run python -m harness.run matches/first-slice.toml --guess "+100 to +300"

It smoke-tests every player, records the plan in the ledger, plays the games,
fits ratings with 95% intervals, checks the fit against each pairing, draws the
chart and records the result. With `--page` it also rebuilds the results page.
A guess passed with `--guess` is kept privately in `learning/`, outside git.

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
from dataclasses import replace
from pathlib import Path
from typing import Callable

from harness import fit, frontier, ledger, page, plot, smoke
from harness.match import Match, load as load_match, play, seconds_played
from harness.players import ROOT, Player, load as load_player

RUNS = ROOT / "runs"
RESULTS = ROOT / "results"
FORFEITS = ("time forfeit", "illegal move", "abandoned", "disconnect", "timeout", "stall", "unterminated")
FORFEIT_WORDS = {"time forfeit": "on time", "illegal move": "by an illegal move", "abandoned": "by crashing or leaving",
                 "disconnect": "by crashing or leaving", "stall": "by not answering", "timeout": "by not answering"}


NOT_CODE = ("learning", "kernels", "ledger.jsonl", "LEDGER.md", "results", "docs/index.html", "docs/ratings.png",
            "docs/frontier.png")


class PlayersFailed(Exception):
    """One or more players did not pass the smoke test, so no games were played."""


def git_commit(root: Path = ROOT) -> str:
    """The current commit, marked `-dirty` when there are uncommitted changes.

    Two kinds of change do not count. `learning/` and `kernels/` are the
    learner's own files: they are often mid-edit, and no rated run uses them.
    The ledger, `results/` and the results page are what runs write, so a run
    would otherwise mark the next one dirty.
    """
    def git(*args):
        return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True).stdout.strip()
    commit = git("rev-parse", "--short", "HEAD") or "unknown"
    changed = git("status", "--porcelain", "--", ".", *(f":(exclude){path}" for path in NOT_CODE))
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


def forfeits_by_player(games: list[fit.Game]) -> dict[str, dict[str, int]]:
    """Who lost games by forfeit, and how: by crashing or leaving, on time, or with an illegal move."""
    found: dict[str, Counter] = {}
    for g in games:
        if g.termination in FORFEITS and g.score != 0.5:
            loser = g.black if g.score == 1.0 else g.white
            found.setdefault(loser, Counter())[g.termination] += 1
    return {player: dict(sorted(reasons.items())) for player, reasons in sorted(found.items())}


def earlier_games(run_id: str, match: Match, machine: str, runs: Path | None = None,
                  results: Path | None = None) -> list[fit.Game]:
    """The games of an earlier run, to be fitted together with a new match.

    Ratings in one pool must come from the same rules and the same machine, so
    this refuses a run that differs in time control, move cap, opening book or
    machine, and one whose games are not on this machine. Games with a player
    the match leaves out are dropped.
    """
    stored = (results or RESULTS) / run_id / "ratings.json"
    pgn = (runs or RUNS) / run_id / "games.pgn"
    if not stored.exists() or not pgn.exists():
        raise ValueError(f"cannot fit together with {run_id}: its result or its games are not on this machine")
    theirs = json.loads(stored.read_text())
    ours = {"time_control": match.time_control, "max_moves": match.max_moves, "book": match.book, "machine": machine}
    different = [key for key, value in ours.items() if theirs.get(key) != value]
    if different:
        raise ValueError(f"cannot fit together with {run_id}: it differs in {', '.join(different)}")
    # An opening pair belongs to one run. Tagging the round keeps pairs from two runs apart when resampling.
    return [replace(game, round=f"{run_id}:{game.round}") for game in fit.read_games(pgn)
            if game.white not in match.without and game.black not in match.without]


def execute(match: Match, players: list[Player], run_id: str, run_dir: Path, results_dir: Path,
            concurrency: int, machine: str = "laptop", commit: str = "unknown", resamples: int = 1000,
            report: Callable[[str], None] = print, fit_commit: str | None = None,
            started_at: str | None = None, earlier: dict[str, list[fit.Game]] | None = None, **paths) -> dict:
    """Smoke-test, play, fit and chart one match. Returns the result that was written to `ratings.json`.

    Players the anchor trades points with, directly or through others, are
    rated. A player that took no point off them, or dropped none to them, is
    listed as off the scale, because the size of that gap cannot be measured.
    `commit` is the code the games were played with, and `fit_commit` the code
    that fitted them, when a run was picked up again later. `started_at` is
    when the run first started, for a run that is being picked up. `earlier`
    holds the games of earlier runs, by run id, to fit together with this
    match's own. Endings and forfeits are counted for this match's games only.
    """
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
    pool = games + [game for theirs in (earlier or {}).values() for game in theirs]
    known = {p.name for p in players}
    everyone = players + [load_player(name) for name in sorted({g.white for g in pool} | {g.black for g in pool})
                          if name not in known]
    anchor, anchor_rating = anchor_of(match, everyone)
    result = {
        "run_id": run_id, "match": match.name, "stage": match.stage, "commit": commit,
        "fit_commit": fit_commit or commit, "machine": machine,
        "concurrency": concurrency,
        "started": started_at or time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(started)),
        "seconds": round(seconds, 1), "time_control": match.time_control, "max_moves": match.max_moves,
        "book": match.book, "seed": match.seed, "openings": match.openings,
        "games": len(games), "games_planned": match.games, "endings": dict(sorted(endings.items())),
        "forfeits": sum(n for reason, n in endings.items() if reason in FORFEITS),
        "forfeits_by_player": forfeits_by_player(games),
        "included": [{"run_id": name, "games": len(theirs)} for name, theirs in (earlier or {}).items()],
        "left_out": list(match.without),
        "anchor": {"player": anchor, "rating": anchor_rating}, "resamples": resamples,
        **rated_part(pool, anchor, anchor_rating, {p.name: p.kind for p in everyone},
                     {p.name: float(p.published["rating"]) for p in everyone if p.published}, resamples, match.seed),
    }
    if result["rated"]:
        draw_ratings(result, results_dir / "ratings.png")
    results_dir.mkdir(parents=True, exist_ok=True)
    (results_dir / "ratings.json").write_text(json.dumps(result, indent=1) + "\n")
    return result


def _number(value) -> float | None:
    """A rating bound as it was stored in JSON, back as a number."""
    return None if value is None else float(value)


def draw_ratings(result: dict, path: Path) -> Path:
    """Draw the ratings chart of a rated result, as stored in `ratings.json`."""
    between = sum(pair["games"] for pair in result["pairs"] if pair["predicted"] is not None)
    anchor = result["anchor"]
    subtitle = (f"95% intervals from resampled opening pairs. Anchored on {anchor['player']} at "
                f"{anchor['rating']:.0f}. {between:,} games at {result['time_control'].replace('+', 's+')}s.")
    notes = [note for note in (scale_note(result["off_scale"]), fit_note(result["pairs"])) if note]
    rows = [{"player": r["player"], "kind": r.get("kind", ""), "rating": r["rating"], "low": _number(r["low"]),
             "high": _number(r["high"])} for r in result["ratings"]]
    published = {r["player"]: r["published"] for r in result["ratings"] if r["published"] is not None}
    return plot.ratings_chart(rows, path, f"Harness ratings: {result['match']}", subtitle, published,
                              note="\n".join(notes))


def rated_part(games: list[fit.Game], anchor: str, anchor_rating: float, kinds: dict[str, str],
               published: dict[str, float], resamples: int = 1000, seed: int = 0) -> dict:
    """What the games say about strength: the ratings, who is off the scale, and every pairing with its fit check.

    Players the anchor trades points with, directly or through others, are
    rated from the games among them. The rest go in `off_scale`, and a pairing
    that involves one of them gets no prediction.
    """
    part = {"pairs": fit.head_to_head(games), "rated": False, "problems": fit.problems(games), "off_scale": {},
            "ratings": []}
    names = {g.white for g in games} | {g.black for g in games}
    scale = fit.on_the_scale(games, anchor) if anchor in names else {"rated": []}
    if len(scale["rated"]) < 2:
        return part
    rated = set(scale["rated"])
    inside = [g for g in games if g.white in rated and g.black in rated]
    ratings = fit.rate(inside, anchor, anchor_rating, resamples=resamples, seed=seed)
    part["rated"] = True
    part["off_scale"] = {side: scale[side] for side in ("above", "below", "apart") if scale[side]}
    part["ratings"] = [{"player": r.player, "kind": kinds.get(r.player, ""), "rating": r.rating,
                        "low": _json_number(r.low), "high": _json_number(r.high),
                        "published": published.get(r.player), "games": r.games, "points": r.points,
                        "score": round(r.points / r.games, 4)} for r in ratings]
    fitted = {r.player: r.rating for r in ratings}
    checks = {(c["a"], c["b"]): c for c in fit.fit_check(inside, fitted)}
    for pair in part["pairs"]:
        check = checks.get((pair["a"], pair["b"]))
        pair.update(predicted=check["predicted"] if check else None,
                    standard_error=round(check["standard_error"], 4) if check else None,
                    off=check["off"] if check else False)
    order = {**fitted, **{p: math.inf for p in scale["above"]}, **{p: -math.inf for p in scale["below"] + scale["apart"]}}
    part["pairs"] = [{**pair, "predicted": None if pair["predicted"] is None else round(pair["predicted"], 4)}
                     for pair in strongest_first(part["pairs"], order)]
    return part


def fit_note(pairs: list[dict]) -> str:
    """One line on the fit check, or nothing when every pairing is within what chance allows."""
    checked = [pair for pair in pairs if pair.get("predicted") is not None]
    off = sum(1 for pair in checked if pair.get("off"))
    if not off:
        return ""
    counted = f"Fit check: {off} of {len(checked)} pairings ended more than two standard errors from these ratings."
    if off <= max(1, len(checked) // 10):
        return counted + " About 1 in 20 does that by chance."
    return counted + " That is far more than chance gives, so read the ratings with care."


def _names(players: list[str]) -> str:
    return players[0] if len(players) == 1 else ", ".join(players[:-1]) + " and " + players[-1]


def scale_note(off_scale: dict) -> str:
    """One line on the players that could not be put on the scale, or nothing when all of them are on it."""
    parts = []
    if off_scale.get("below"):
        parts.append(f"Below this scale by a gap that cannot be measured: {_names(off_scale['below'])}, "
                     f"who took no point off a rated player.")
    if off_scale.get("above"):
        parts.append(f"Above this scale by a gap that cannot be measured: {_names(off_scale['above'])}, "
                     f"who dropped no point to a rated player.")
    if off_scale.get("apart"):
        parts.append(f"Not linked to this scale by any results: {_names(off_scale['apart'])}.")
    return " ".join(parts)


def strongest_first(pairs: list[dict], ratings: dict[str, float]) -> list[dict]:
    """The pairings with the higher-rated player named first, in order from the top of the pool down."""
    turned = []
    for pair in pairs:
        if ratings[pair["a"]] < ratings[pair["b"]]:
            pair = {**pair, "a": pair["b"], "b": pair["a"], "wins": pair["losses"], "losses": pair["wins"],
                    "score": (pair["losses"] + pair["draws"] / 2) / pair["games"],
                    "pentanomial": pair["pentanomial"][::-1],
                    "predicted": None if pair["predicted"] is None else 1 - pair["predicted"]}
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
    for player, reasons in result.get("forfeits_by_player", {}).items():
        lines.append(f"  {player} forfeited: " + ", ".join(f"{n} {FORFEIT_WORDS.get(r, r)}" for r, n in reasons.items()))
    for other in result.get("included", []):
        lines.append(f"Fitted together with the {other['games']} games of run {other['run_id']}.")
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
        if result["rated"] and pair["predicted"] is None:
            row += ("", "", "")                             # one of the two is off the scale
        elif result["rated"]:
            miss = f"{(pair['score'] - pair['predicted']) * 100:+.1f}".replace("-", "\u2212")
            row += (f"{pair['predicted'] * 100:.1f}%", miss, "off" if pair["off"] else "")
        rows.append(row)
    lines += ["", *_table(rows)]
    if not result["rated"]:
        lines += ["", "NOT RATED: " + " ".join(result["problems"])]
    for note in (scale_note(result.get("off_scale", {})), fit_note(result["pairs"]) if result["rated"] else ""):
        if note:
            lines += ["", note]
    return "\n".join(lines)


def ledger_result(result: dict) -> dict:
    """The few numbers worth keeping in the ledger."""
    brief = {"games": result["games"], "forfeits": result["forfeits"]}
    if result["rated"]:
        brief["ratings"] = {r["player"]: [round(r["rating"]), r["low"] if isinstance(r["low"], str) or r["low"] is None
                                           else round(r["low"]), r["high"] if isinstance(r["high"], str)
                                           or r["high"] is None else round(r["high"])] for r in result["ratings"]}
        if result.get("off_scale"):
            brief["off_scale"] = result["off_scale"]
        if result.get("included"):
            brief["with_runs"] = [other["run_id"] for other in result["included"]]
    else:
        brief["not_rated"] = result["problems"]
    return brief


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("match", type=Path, help="a match file, e.g. matches/first-slice.toml")
    parser.add_argument("--guess", help="a one-line guess at the result, made before the run and kept privately")
    parser.add_argument("--machine", default=os.environ.get("LADDER_MACHINE", "laptop"), help="machine alias")
    parser.add_argument("--concurrency", type=int, default=None, help="games played at once")
    parser.add_argument("--resamples", type=int, default=1000, help="refits used for the 95%% intervals")
    parser.add_argument("--scratch", action="store_true", help="a throwaway run: no ledger entry, nothing in results/")
    parser.add_argument("--resume", metavar="RUN_ID", help="pick up a run that was cut short, keeping its finished pairings")
    parser.add_argument("--page", action="store_true", help="rebuild the results page from this run")
    args = parser.parse_args(argv)
    logging.getLogger("chess.engine").setLevel(logging.ERROR)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))     # a plain kill still stops fastchess on the way out

    match = load_match(args.match)
    players = [load_player(name) for name in match.players]
    try:
        earlier = {name: earlier_games(name, match, args.machine) for name in match.with_runs}
    except ValueError as err:
        print(f"No games played: {err}.", file=sys.stderr)
        return 2
    run_id = args.resume or time.strftime("%Y%m%d-%H%M%S") + "-" + match.name
    run_dir = RUNS / run_id
    results_dir = run_dir if args.scratch else RESULTS / run_id
    kept = run_dir / "match.toml"                   # the match as it was when the run started
    if args.resume and (not kept.exists() or kept.read_text() != args.match.read_text()):
        print(f"Cannot pick up {run_id}: it was not started from this match file as it is now.", file=sys.stderr)
        return 2
    run_dir.mkdir(parents=True, exist_ok=True)
    kept.write_text(args.match.read_text())
    commit, stamp, clock = git_commit(), run_dir / "commit.txt", run_dir / "started.txt"
    if args.resume:                 # keep the commit the games were played with, and when the run first started
        stored = results_dir / "ratings.json"
        played_with = (stamp.read_text().strip() if stamp.exists()
                       else json.loads(stored.read_text())["commit"] if stored.exists() else commit)
        planned = next((r.get("planned_at") for r in ledger.merge(ledger.load()) if r["run_id"] == run_id), None)
        started_at = clock.read_text().strip() if clock.exists() else planned or ledger.now()
    else:
        played_with, started_at = commit, ledger.now()
    stamp.write_text(played_with + "\n")
    clock.write_text(started_at + "\n")
    concurrency = args.concurrency or default_concurrency()
    try:
        config = str(args.match.resolve().relative_to(ROOT))
    except ValueError:
        config = str(args.match)

    if not args.scratch and not args.resume:
        ledger.append(ledger.make_event(run_id, "planned", ledger.now(), stage=match.stage, kind="match",
                                        config=config, machine=args.machine, commit=commit))
        if args.guess:
            ledger.record_guess(run_id, args.guess)
    print(f"[{match.name}] run {run_id}: {match.games} games in {len(match.pairings)} pairings, "
          f"{concurrency} at a time, on {args.machine}")
    try:
        result = execute(match, players, run_id, run_dir, results_dir, concurrency, machine=args.machine,
                         commit=played_with, fit_commit=commit, started_at=started_at, earlier=earlier,
                         resamples=args.resamples)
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
        try:
            print(f"Frontier chart: {frontier.build(results_dir).relative_to(ROOT)}")
        except ValueError as err:                       # nothing to draw, for example no player reports node counts
            print(f"No frontier chart: {err}.")
        print(f"Results page: {page.build(results_dir).relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
