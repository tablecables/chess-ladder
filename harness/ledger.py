"""The run ledger: an append-only event log, and the readable table made from it.

`ledger.jsonl` is the source of truth. Each line is one event about one run:

    planned   written before the run: stage, kind, config, machine, commit
    finished  written after the run: result, cpu_hours, gpu_hours
    note      written any time: lesson

Events are never edited or removed. A later event for the same run and field
replaces the earlier value, so a correction is a new line. `LEDGER.md` is
generated from the log and must not be edited by hand.

A guess made before a run is the learner's own and is not part of the public
record. It goes to `learning/guesses.jsonl`, which is not in git.
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOG = ROOT / "ledger.jsonl"
TABLE = ROOT / "LEDGER.md"
GUESSES = ROOT / "learning" / "guesses.jsonl"      # private: the folder is not in git

EVENTS = {
    "planned": {"stage", "kind", "config", "machine", "commit"},
    "finished": {"result", "cpu_hours", "gpu_hours"},
    "note": {"lesson"},
}
COLUMNS = ["run_id", "planned_at", "stage", "kind", "config", "machine",
           "commit", "cpu_hours", "gpu_hours", "result", "lesson"]
HEADINGS = ["Run", "Planned (UTC)", "Stage", "Kind", "Config", "Machine",
            "Commit", "CPU h", "GPU h", "Result", "Lesson"]


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def make_event(run_id: str, event: str, at: str, **fields) -> dict:
    if event not in EVENTS:
        raise ValueError(f"unknown event {event!r}; expected one of {sorted(EVENTS)}")
    unknown = set(fields) - EVENTS[event]
    if unknown:
        raise ValueError(f"{event} event does not take {sorted(unknown)}")
    if not run_id:
        raise ValueError("run_id is required")
    return {"run_id": run_id, "event": event, "at": at,
            **{k: v for k, v in fields.items() if v is not None}}


def record_guess(run_id: str, guess: str, at: str | None = None, log: Path | None = None) -> None:
    """Keep a guess made before a run, in the learner's private folder."""
    log = log or GUESSES
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("a") as f:
        f.write(json.dumps({"run_id": run_id, "at": at or now(), "guess": guess}, sort_keys=True) + "\n")


def append(record: dict, log: Path = LOG) -> None:
    with log.open("a") as f:
        f.write(json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n")


def load(log: Path = LOG) -> list[dict]:
    if not log.exists():
        return []
    return [json.loads(line) for line in log.read_text().splitlines() if line.strip()]


def merge(events: list[dict]) -> list[dict]:
    """Fold events into one record per run, in order of first appearance."""
    runs: dict[str, dict] = {}
    for e in events:
        run = runs.setdefault(e["run_id"], {"run_id": e["run_id"]})
        if e["event"] == "planned":
            run.setdefault("planned_at", e["at"])
        for key, value in e.items():
            if key not in ("run_id", "event", "at"):
                run[key] = value
    return list(runs.values())


def _cell(value) -> str:
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        value = json.dumps(value, sort_keys=True, separators=(", ", ": "))
    return str(value).replace("|", "\\|").replace("\n", " ")


def render(runs: list[dict]) -> str:
    lines = [
        "# Ledger",
        "",
        "Generated from `ledger.jsonl` by `uv run python -m harness.ledger render`. Do not edit by hand.",
        "",
        "| " + " | ".join(HEADINGS) + " |",
        "|" + "---|" * len(HEADINGS),
    ]
    for run in runs:
        lines.append("| " + " | ".join(_cell(run.get(c)) for c in COLUMNS) + " |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("render", help="rewrite LEDGER.md from ledger.jsonl")
    plan = sub.add_parser("plan", help="record a run before it starts")
    plan.add_argument("run_id")
    for name in ("stage", "kind", "config", "machine", "commit"):
        plan.add_argument(f"--{name}", required=True)
    plan.add_argument("--guess", help="a guess at the result: kept privately, not in the ledger")
    fin = sub.add_parser("finish", help="record a run's result")
    fin.add_argument("run_id")
    fin.add_argument("--result", required=True, help="JSON object")
    fin.add_argument("--cpu-hours", type=float, default=0.0)
    fin.add_argument("--gpu-hours", type=float, default=0.0)
    note = sub.add_parser("note", help="record the lesson from a run")
    note.add_argument("run_id")
    note.add_argument("lesson")
    a = p.parse_args(argv)

    if a.cmd == "plan":
        append(make_event(a.run_id, "planned", now(), stage=a.stage, kind=a.kind,
                          config=a.config, machine=a.machine, commit=a.commit))
        if a.guess:
            record_guess(a.run_id, a.guess)
    elif a.cmd == "finish":
        append(make_event(a.run_id, "finished", now(), result=json.loads(a.result),
                          cpu_hours=a.cpu_hours, gpu_hours=a.gpu_hours))
    elif a.cmd == "note":
        append(make_event(a.run_id, "note", now(), lesson=a.lesson))
    TABLE.write_text(render(merge(load())))


if __name__ == "__main__":
    main()
