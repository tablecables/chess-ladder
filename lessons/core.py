"""The machinery behind a kernel lesson: sealed content, the learning log, and the gates.

A lesson is everything the learner works through for one kernel. Its hand case,
hints and learn note are kept sealed in `lessons/<stage>/sealed.json`, which
means encoded so they cannot be read by accident in an editor. That is friction,
not security: the `lessons` command opens one item at a time and writes what
was opened to `learning/<stage>.jsonl`, an append-only log.
"""

from __future__ import annotations

import base64
import json
import re
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LESSONS = ROOT / "lessons"
LEARNING = ROOT / "learning"

HINT_WAIT = timedelta(minutes=25)     # between starting, or the last hint, and the next hint
REWRITE_WAIT = timedelta(days=2)      # between first passing the tests and rewriting from a blank file
PREFIX = "sealed:"
TIME = "%Y-%m-%dT%H:%M:%SZ"


# ---- sealed content ---------------------------------------------------------

def seal(content):
    """Encode every piece of text in a nested structure."""
    if isinstance(content, str):
        return PREFIX + base64.b64encode(content.encode()).decode()
    if isinstance(content, list):
        return [seal(item) for item in content]
    if isinstance(content, dict):
        return {key: seal(value) for key, value in content.items()}
    return content


def unseal(content):
    if isinstance(content, str) and content.startswith(PREFIX):
        return base64.b64decode(content[len(PREFIX):]).decode()
    if isinstance(content, list):
        return [unseal(item) for item in content]
    if isinstance(content, dict):
        return {key: unseal(value) for key, value in content.items()}
    return content


def load(stage: str, lessons: Path = LESSONS) -> dict:
    path = lessons / stage / "sealed.json"
    if not path.exists():
        known = ", ".join(sorted(p.parent.name for p in lessons.glob("*/sealed.json")))
        raise FileNotFoundError(f"there is no lesson called {stage!r}. Lessons: {known}")
    return unseal(json.loads(path.read_text()))


# ---- the learning log -------------------------------------------------------

def now() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


def events(stage: str, learning: Path = LEARNING) -> list[dict]:
    path = learning / f"{stage}.jsonl"
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def record(stage: str, event: str, learning: Path = LEARNING, at: datetime | None = None, **fields) -> dict:
    learning.mkdir(parents=True, exist_ok=True)
    entry = {"at": (at or now()).strftime(TIME), "event": event, **fields}
    with open(learning / f"{stage}.jsonl", "a") as f:
        f.write(json.dumps(entry, sort_keys=True) + "\n")
    return entry


@dataclass
class Progress:
    started: datetime | None = None
    hand_solved: set[int] = field(default_factory=set)
    hand_wrong: int = 0
    hints: dict[str, int] = field(default_factory=dict)      # function -> highest level opened
    last_hint: datetime | None = None
    learn_opened: datetime | None = None
    passed: datetime | None = None
    rewrite_started: datetime | None = None
    rewritten: datetime | None = None

    @property
    def highest_hint(self) -> int:
        return max(self.hints.values(), default=0)


def progress(log: list[dict]) -> Progress:
    """Fold the log into where the learner stands."""
    p = Progress()
    for entry in log:
        at = datetime.strptime(entry["at"], TIME).replace(tzinfo=timezone.utc)
        kind = entry["event"]
        if kind == "started" and p.started is None:
            p.started = at
        elif kind == "hand" and entry["correct"]:
            p.hand_solved.add(entry["question"])
        elif kind == "hand":
            p.hand_wrong += 1
        elif kind == "hint":
            p.hints[entry["function"]] = max(p.hints.get(entry["function"], 0), entry["level"])
            p.last_hint = at
        elif kind == "learn" and p.learn_opened is None:
            p.learn_opened = at
        elif kind == "passed" and p.passed is None:
            p.passed = at
        elif kind == "rewrite_started" and p.rewrite_started is None:
            p.rewrite_started = at
        elif kind == "rewritten" and p.rewritten is None:
            p.rewritten = at
    return p


# ---- rules ------------------------------------------------------------------

def answer_is_right(question: dict, typed: str) -> bool:
    """Check a typed hand-case answer. Numbers are compared within the question's tolerance."""
    typed = typed.strip().lower().rstrip("%")
    if "accept" in question:
        return typed in [option.lower() for option in question["accept"]]
    try:
        return abs(float(typed) - float(question["answer"])) <= question.get("tolerance", 0.0) + 1e-12
    except ValueError:
        return False


def hand_done(content: dict, p: Progress) -> bool:
    return len(p.hand_solved) == len(content["hand"])


def hint_opens_at(p: Progress) -> datetime | None:
    """When the next hint may be opened: a wait after starting, and again after each hint."""
    if p.started is None:
        return None
    return max(p.started, p.last_hint or p.started) + HINT_WAIT


def rewrite_opens_at(p: Progress) -> datetime | None:
    return None if p.passed is None else p.passed + REWRITE_WAIT


def gate(p: Progress) -> str:
    """Where the kernel gate stands, in words."""
    if p.rewritten:
        return "passed"
    if p.rewrite_started:
        return "rewrite in progress"
    if p.passed:
        return "tests pass; rewrite from a blank file still to do"
    return "not yet"


SUMMARY = re.compile(r"(\d+) (passed|failed|skipped|error|errors)")


def run_tests(content: dict, root: Path = ROOT) -> dict[str, int]:
    """Run the kernel's tests and count the outcomes."""
    done = subprocess.run([sys.executable, "-m", "pytest", content["tests"], "-q", "--no-header", "-p", "no:cacheprovider"],
                          cwd=root, capture_output=True, text=True)
    counts = {"passed": 0, "failed": 0, "skipped": 0, "errors": 0}
    lines = done.stdout.strip().splitlines()
    for number, word in SUMMARY.findall(lines[-1] if lines else ""):
        counts["errors" if word.startswith("error") else word] += int(number)
    return counts


def all_pass(counts: dict[str, int]) -> bool:
    return counts["passed"] > 0 and counts["failed"] == counts["skipped"] == counts["errors"] == 0
