"""The machinery behind a kernel lesson: sealed content, the learning log, and the gates.

A lesson is everything the learner works through for one kernel. Its hand case,
hints and learn note are kept sealed in `lessons/<stage>/sealed.json`, which
means encoded so they cannot be read by accident in an editor. That is friction,
not security: the `lessons` command opens one item at a time and writes what
was opened to `learning/<stage>.jsonl`, an append-only log.
"""

from __future__ import annotations

import ast
import base64
import inspect
import json
import subprocess
import sys
import tempfile
import textwrap
import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LESSONS = ROOT / "lessons"
LEARNING = ROOT / "learning"

HINT_WAIT = timedelta(minutes=25)     # between finishing the hand case, or the last hint, and the next hint
REWRITE_WAIT = timedelta(days=2)      # between first passing the tests and rewriting from the bare headers
TEST_SECONDS = 30                     # a test run that takes longer than this is stopped: a loop is not ending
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
    attempt_began: datetime | None = None                    # when the hand case was finished and coding could start
    hints: dict[str, int] = field(default_factory=dict)      # function -> highest level opened
    wrong_by_question: dict[int, int] = field(default_factory=dict)
    last_hint: datetime | None = None
    learn_opened: datetime | None = None
    passed: datetime | None = None
    rewrite_started: datetime | None = None
    rewritten: datetime | None = None
    rewrite_waived: datetime | None = None                   # the learner decided this kernel is not rewritten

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
            p.wrong_by_question[entry["question"]] = p.wrong_by_question.get(entry["question"], 0) + 1
        elif kind == "hand_done" and p.attempt_began is None:
            p.attempt_began = at
        elif kind in ("hint", "help"):                       # a hint from the command, or help given in chat
            p.hints[entry["function"]] = max(p.hints.get(entry["function"], 0), entry["level"])
            if kind == "hint":
                p.last_hint = at
        elif kind == "learn" and p.learn_opened is None:
            p.learn_opened = at
        elif kind == "passed" and p.passed is None:
            p.passed = at
        elif kind == "rewrite_started" and p.rewrite_started is None:
            p.rewrite_started = at
        elif kind == "rewritten" and p.rewritten is None:
            p.rewritten = at
        elif kind == "rewrite_waived" and p.rewrite_waived is None:
            p.rewrite_waived = at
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
    """When the next hint may be opened: a wait after the hand case is finished, and again after each hint."""
    if p.attempt_began is None:
        return None
    return max(p.attempt_began, p.last_hint or p.attempt_began) + HINT_WAIT


def learn_opens_at(p: Progress) -> datetime | None:
    """When the learn note may be opened without passing tests: a wait after the hand case is finished."""
    return None if p.attempt_began is None else p.attempt_began + HINT_WAIT


def is_stub(function) -> bool:
    """True while a function's body is still only a docstring, comments and `pass`."""
    try:
        body = ast.parse(textwrap.dedent(inspect.getsource(function))).body[0].body
    except (OSError, TypeError, SyntaxError, IndexError, AttributeError):
        return False
    return all(isinstance(node, ast.Pass) or (isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant))
               for node in body)


def rewrite_opens_at(p: Progress) -> datetime | None:
    return None if p.passed is None else p.passed + REWRITE_WAIT


def gate(p: Progress) -> str:
    """Where the kernel gate stands, in words."""
    if p.rewritten:
        return "passed"
    if p.passed and p.rewrite_waived:
        return "passed, with the rewrite waived"
    if p.rewrite_started:
        return "rewrite in progress"
    if p.passed:
        return "tests pass; rewrite from the bare headers still to do"
    return "not yet"


def note_pass(stage: str, learning: Path = LEARNING, at: datetime | None = None) -> Progress:
    """Record that every test passes: the first pass, or the end of a rewrite. Returns the new standing."""
    p = progress(events(stage, learning))
    if p.passed is None:
        record(stage, "passed", learning, at)
    elif p.rewrite_started and p.rewritten is None:
        record(stage, "rewritten", learning, at)
    return progress(events(stage, learning))


# ---- running the kernel's tests --------------------------------------------

def test_groups(content: dict, root: Path = ROOT) -> dict[str, str]:
    """Which kernel function each test belongs to: the last one, in lesson order, that the test asks for."""
    order = list(content["hints"])
    tree = ast.parse((root / content["tests"]).read_text())
    groups = {}
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
            asked = [call.args[0].value for call in ast.walk(node)
                     if isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id == "kernel"
                     and call.args and isinstance(call.args[0], ast.Constant)]
            known = [name for name in asked if name in order]
            groups[node.name] = max(known, key=order.index) if known else "other"
    return groups


def run_details(content: dict, root: Path = ROOT, seconds: float = TEST_SECONDS) -> list[dict]:
    """Run the kernel's tests. One entry per test, in order: name, group, outcome and message.

    A run that does not finish within `seconds` is stopped and reported as a single entry
    with the outcome "timeout". That is what a loop that never ends looks like.
    """
    groups = test_groups(content, root)
    with tempfile.TemporaryDirectory() as tmp:
        report = Path(tmp) / "report.xml"
        try:
            subprocess.run([sys.executable, "-m", "pytest", content["tests"], "-q", "--no-header", "--tb=short",
                            "-p", "no:cacheprovider", f"--junitxml={report}"],
                           cwd=root, capture_output=True, text=True, timeout=seconds)
        except subprocess.TimeoutExpired:
            return [{"name": "tests", "group": "other", "outcome": "timeout",
                     "message": f"The tests did not finish, so they were stopped after {seconds:g} seconds."}]
        if not report.exists():
            return []
        cases = list(ET.parse(report).getroot().iter("testcase"))
    details = []
    for case in cases:
        name = case.get("name", "")
        outcome, message = "passed", ""
        for child in case:
            if child.tag in ("failure", "error"):
                outcome, message = "failed", (child.text or child.get("message") or "").strip()
            elif child.tag == "skipped":
                outcome, message = "skipped", child.get("message", "")
        details.append({"name": name, "group": groups.get(name.split("[")[0], "other"),
                        "outcome": outcome, "message": message})
    return details


def count(details: list[dict]) -> dict[str, int]:
    tally = Counter(d["outcome"] for d in details)
    return {"passed": tally["passed"], "failed": tally["failed"] + tally["timeout"], "skipped": tally["skipped"],
            "errors": 0}


def run_tests(content: dict, root: Path = ROOT) -> dict[str, int]:
    """Run the kernel's tests and count the outcomes."""
    return count(run_details(content, root))


def all_pass(counts: dict[str, int]) -> bool:
    return counts["passed"] > 0 and counts["failed"] == counts["skipped"] == counts["errors"] == 0


def view(stage: str, content: dict, details: list[dict], at: datetime) -> str:
    """What the watch command shows after a save: one line per function, and the first failing check."""
    lines = [f"{stage}   checked at {at.astimezone().strftime('%H:%M:%S')}", ""]
    stopped = next((d for d in details if d["outcome"] == "timeout"), None)
    if stopped:
        return "\n".join(lines + [
            stopped["message"],
            "A loop in your code is probably not ending. Two things to check:",
            "  1. Does something change on every trip round the loop?",
            "  2. Can the test that stops the loop ever come true?",
            "Save the file again and this view will rerun."])
    reasons = " ".join(d["message"] for d in details if d["outcome"] == "skipped")
    if details and all(d["outcome"] == "skipped" for d in details):
        if "hand case" in reasons:
            return "\n".join(lines + ["The tests are closed until the hand case is done. "
                                      "The tutor asks its questions in the chat."])
        if "does not exist yet" in reasons:
            return "\n".join(lines + [f"Create {content['kernel']} to begin. Save it and this view updates."])
    width = max(len(name) for name in content["hints"])
    for function in content["hints"]:
        mine = [d for d in details if d["group"] == function]
        passed = sum(d["outcome"] == "passed" for d in mine)
        if mine and all(d["outcome"] == "skipped" for d in mine):
            state = "not started"
        else:
            state = f"{passed} of {len(mine)}" + ("   done" if mine and passed == len(mine) else "")
        lines.append(f"  {function.ljust(width)}   {state}")
    failed = next((d for d in details if d["outcome"] == "failed"), None)
    lines.append("")
    if failed:
        lines.append("First failing check: " + failed["name"].removeprefix("test_").replace("_", " "))
        lines += ["  " + line for line in failed["message"].splitlines()[-12:]]
    elif all_pass(count(details)):
        lines.append(f"All {len(details)} checks pass. Next:  uv run python -m lessons status {stage}")
    else:
        lines.append("Nothing fails so far. Write the next function.")
    return "\n".join(lines)


def stamp(content: dict, root: Path = ROOT, *others: Path) -> tuple:
    """Changes whenever the kernel, its tests or any of the other files are saved."""
    paths = [root / content["kernel"], root / content["tests"], *others]
    return tuple(p.stat().st_mtime_ns if p.exists() else 0 for p in paths)
