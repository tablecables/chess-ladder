"""An A/B test: is a changed player stronger than the version before it?

    uv run python -m harness.ab matches/ab/<name>.toml

Two versions play each other until the games settle the question, by a
sequential probability ratio test (SPRT). The test file states two claims
before any game is played:

    H0   the new version is `elo0` Elo stronger (usually 0: no gain)
    H1   the new version is `elo1` Elo stronger

After every opening pair, the log-likelihood ratio (LLR) says how much better
H1 explains the results than H0 does. The test stops when it passes the upper
bound (H1 accepted) or the lower one (H0 accepted). `alpha` is the chance of
accepting H1 when H0 is true, and `beta` the chance of the reverse. A test that
reaches `max_games` first is inconclusive.

The test gives a decision and not a size. The gain that is reported, with its
interval, comes from a separate match of a fixed length, played with
`harness.run`: a test that stops early stops on a lucky or unlucky stretch, so
its own score overstates the gap.

fastchess plays the games and decides when to stop. At the game cap its closing
message has no word for "inconclusive", so the decision here is taken from the
LLR. The LLR is also worked out a second time here, and the two must agree.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import math
import os
import re
import signal
import sys
import time
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from harness import ledger, smoke
from harness.match import Match, play
from harness.players import ROOT, Player, load as load_player
from harness.run import RESULTS, RUNS, PlayersFailed, default_concurrency, forfeits_by_player, git_commit
from harness import fit

KEYS = {"name", "stage", "new", "old", "elo0", "elo1", "alpha", "beta", "max_games", "seed", "notes"}
NEEDED = ("name", "stage", "new", "old", "elo0", "elo1", "max_games")
PENTA = re.compile(r"^Ptnml\(0-2\): \[(\d+), (\d+), (\d+), (\d+), (\d+)\]", re.M)
LLR = re.compile(r"^LLR: (-?\d+\.\d+)", re.M)
ROUNDING = 0.01         # fastchess prints the LLR to two places

BETTER, NOT_BETTER, INCONCLUSIVE = "H1 accepted", "H0 accepted", "inconclusive"


@dataclass(frozen=True)
class Test:
    __test__ = False    # not a pytest class, whatever its name suggests

    name: str
    stage: str
    new: str
    old: str
    elo0: float
    elo1: float
    max_games: int
    alpha: float = 0.05
    beta: float = 0.05
    seed: int = 1

    @property
    def bounds(self) -> tuple[float, float]:
        """The LLR at which H0 is accepted, and the LLR at which H1 is."""
        return math.log(self.beta / (1 - self.alpha)), math.log((1 - self.beta) / self.alpha)

    @property
    def match(self) -> Match:
        """The games the test may play, under the same rules as a rated match."""
        return Match(name=self.name, stage=self.stage, players=(self.new, self.old), openings=self.max_games // 2,
                     seed=self.seed, time_margin_ms=10)


def parse(text: str, name: str) -> Test:
    """Build a test from the text of its file. `name` is the file's name without `.toml`."""
    data = tomllib.loads(text)
    if unknown := set(data) - KEYS:
        raise ValueError(f"test {name}: unknown keys {sorted(unknown)}")
    for key in NEEDED:
        if key not in data:
            raise ValueError(f"test {name}: missing {key!r}")
    if data["name"] != name:
        raise ValueError(f"test {name}: name is {data['name']!r}, which must match the file name")
    if data["new"] == data["old"]:
        raise ValueError(f"test {name}: new and old are the same player")
    if not data["elo0"] < data["elo1"]:
        raise ValueError(f"test {name}: elo0 must be less than elo1")
    if not isinstance(data["max_games"], int) or data["max_games"] < 2 or data["max_games"] % 2:
        raise ValueError(f"test {name}: max_games must be an even whole number, because openings are played in pairs")
    fields = {k: v for k, v in data.items() if k != "notes"}
    test = Test(**{**fields, "stage": str(data["stage"])})
    if not (0 < test.alpha < 0.5 and 0 < test.beta < 0.5):
        raise ValueError(f"test {name}: alpha and beta must lie between 0 and 0.5")
    return test


def expected_score(elo: float) -> float:
    return 1 / (1 + 10 ** (-elo / 400))


def llr(penta: list[int] | tuple[int, ...], elo0: float, elo1: float) -> float:
    """How much better a gap of `elo1` explains the results than a gap of `elo0`, as a log-likelihood ratio.

    `penta` counts the opening pairs that gave the new version 0, 0.5, 1, 1.5
    and 2 points. For each claim, take the likeliest shares of the five
    outcomes whose average is the score that the claim predicts. The LLR
    compares how likely the results are under those two sets of shares.
    """
    counts = [count or 1e-3 for count in penta]         # an outcome not seen yet is still possible
    total = sum(counts)
    scores = [0.0, 0.25, 0.5, 0.75, 1.0]
    seen = [count / total for count in counts]

    def shares(target: float) -> list[float]:
        # The shares are seen / (1 + t * (score - target)). The right t makes their average hit the target.
        low, high = -1 / (1 - target), 1 / target
        for _ in range(100):
            t = (low + high) / 2
            if sum(p * (s - target) / (1 + t * (s - target)) for p, s in zip(seen, scores)) > 0:
                low = t
            else:
                high = t
        return [p / (1 + t * (s - target)) for p, s in zip(seen, scores)]

    at0, at1 = shares(expected_score(elo0)), shares(expected_score(elo1))
    return total * sum(p * math.log(b / a) for p, a, b in zip(seen, at0, at1))


def decide(test: Test, ratio: float) -> str:
    low, high = test.bounds
    if ratio >= high - ROUNDING:
        return BETTER
    if ratio <= low + ROUNDING:
        return NOT_BETTER
    return INCONCLUSIVE


def read_outcome(output: str, test: Test) -> dict:
    """The final pair counts and LLR from what fastchess printed, checked against our own LLR."""
    pentas, ratios = PENTA.findall(output), LLR.findall(output)
    if not pentas or not ratios:
        raise RuntimeError("fastchess printed no result for the test")
    penta, theirs = [int(n) for n in pentas[-1]], float(ratios[-1])
    ours = llr(penta, test.elo0, test.elo1)
    if abs(ours - theirs) > 0.02 + 0.01 * abs(ours):
        raise RuntimeError(f"fastchess gives an LLR of {theirs} for {penta}, and our own is {ours:.2f}")
    return {"pentanomial": penta, "llr": round(ours, 3), "decision": decide(test, ours)}


def execute(test: Test, players: list[Player], run_id: str, run_dir: Path, results_dir: Path, concurrency: int,
            machine: str = "laptop", commit: str = "unknown", report: Callable[[str], None] = print) -> dict:
    """Smoke-test the two players, play the test, and return the result that was written to `ab.json`."""
    async def smoke_all():
        return [await smoke.check(p, probe_nodes=False) for p in players]
    if failed := [r for r in asyncio.run(smoke_all()) if not r.ok]:
        raise PlayersFailed("; ".join(f"{r.player}: {', '.join(r.problems)}" for r in failed))
    report(f"[{test.name}] both players passed the smoke test")
    started, began = ledger.now(), time.monotonic()
    extra = ("-ratinginterval", "10", "-sprt", f"elo0={test.elo0}", f"elo1={test.elo1}", f"alpha={test.alpha}",
             f"beta={test.beta}", "model=logistic")
    pgn = play(test.match, players, run_dir, concurrency, report=report, extra=extra)
    outcome = read_outcome((run_dir / "fastchess.out").read_text(), test)
    pairs = sum(outcome["pentanomial"])
    result = {
        "run_id": run_id, "test": test.name, "stage": test.stage, "new": test.new, "old": test.old,
        "elo0": test.elo0, "elo1": test.elo1, "alpha": test.alpha, "beta": test.beta, "model": "logistic",
        "bounds": [round(b, 3) for b in test.bounds], "max_games": test.max_games, **outcome, "games": pairs * 2,
        "score": round(sum(n * i for i, n in enumerate(outcome["pentanomial"])) / (4 * pairs), 4),
        "forfeits": forfeits_by_player(fit.read_games(pgn)), "machine": machine, "commit": commit,
        "started": started, "seconds": round(time.monotonic() - began, 1),
        "time_control": test.match.time_control, "book": test.match.book, "seed": test.seed,
    }
    results_dir.mkdir(parents=True, exist_ok=True)
    (results_dir / "ab.json").write_text(json.dumps(result, indent=1) + "\n")
    return result


def summary(result: dict) -> str:
    meaning = {
        BETTER: f"{result['new']} is stronger: a gain of {result['elo1']:g} Elo explains the games better than {result['elo0']:g}.",
        NOT_BETTER: f"No gain shown: {result['elo0']:g} Elo explains the games better than {result['elo1']:g}.",
        INCONCLUSIVE: f"The cap of {result['max_games']} games was reached before the test could decide.",
    }[result["decision"]]
    low, high = result["bounds"]
    lines = [f"{result['new']} v {result['old']}: {result['decision']} after {result['games']} games "
             f"in {result['seconds']:.0f}s.", meaning,
             f"LLR {result['llr']:.2f}, with bounds {low:.2f} and {high:.2f}. "
             f"Pairs scoring 0, 0.5, 1, 1.5, 2 points: {result['pentanomial']}."]
    if result["forfeits"]:
        lines.append(f"Forfeits: {result['forfeits']}.")
    lines.append("This is a decision and not a size. Measure the gain with a match of fixed length.")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("test", type=Path, help="a test file, e.g. matches/ab/<name>.toml")
    parser.add_argument("--guess", help="a one-line guess at the result, made before the run and kept privately")
    parser.add_argument("--machine", default=os.environ.get("LADDER_MACHINE", "laptop"), help="machine alias")
    parser.add_argument("--concurrency", type=int, default=None, help="games played at once")
    parser.add_argument("--scratch", action="store_true", help="a throwaway run: no ledger entry, nothing in results/")
    args = parser.parse_args(argv)
    logging.getLogger("chess.engine").setLevel(logging.ERROR)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))

    test = parse(args.test.read_text(), args.test.name.removesuffix(".toml"))
    players = [load_player(test.new), load_player(test.old)]
    run_id = time.strftime("%Y%m%d-%H%M%S") + "-" + test.name
    run_dir = RUNS / run_id
    results_dir = run_dir if args.scratch else RESULTS / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "test.toml").write_text(args.test.read_text())
    commit, concurrency = git_commit(), args.concurrency or default_concurrency()

    def record(event: str, **fields) -> None:
        if not args.scratch:
            ledger.append(ledger.make_event(run_id, event, ledger.now(), **fields))
            ledger.TABLE.write_text(ledger.render(ledger.merge(ledger.load())))

    try:
        config = str(args.test.resolve().relative_to(ROOT))
    except ValueError:
        config = args.test.name
    record("planned", stage=test.stage, kind="ab", config=config, machine=args.machine, commit=commit)
    if args.guess and not args.scratch:
        ledger.record_guess(run_id, args.guess)
    print(f"[{test.name}] run {run_id}: up to {test.max_games} games, {concurrency} at a time, on {args.machine}")
    try:
        result = execute(test, players, run_id, run_dir, results_dir, concurrency, args.machine, commit)
    except PlayersFailed as err:
        print(f"No games played. {err}", file=sys.stderr)
        record("finished", result={"failed": str(err)}, cpu_hours=0.0, gpu_hours=0.0)
        return 2
    kept = ("new", "old", "decision", "elo0", "elo1", "alpha", "beta", "model", "max_games", "games", "llr",
            "pentanomial", "forfeits")
    record("finished", result={k: result[k] for k in kept},
           cpu_hours=round(result["seconds"] * concurrency / 3600, 3), gpu_hours=0.0)
    print(summary(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
