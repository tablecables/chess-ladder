"""Work through a kernel lesson.

A lesson is run from the chat: the agent asks the hand-case questions there, runs
these commands and records the answers. A learner can also run them directly.

    uv run python -m lessons start stage0      # begin: creates the kernel file with its function headers
    uv run python -m lessons next stage0       # the next hand-case question, without waiting for an answer
    uv run python -m lessons answer stage0 20  # record an answer to that question
    uv run python -m lessons help stage0 fit_ratings --level 2 --note "..."   # record help given in chat
    uv run python -m lessons hand stage0       # the hand case, asked and answered in the terminal
    uv run python -m lessons watch stage0      # rerun the tests every time you save
    uv run python -m lessons hint stage0 fit_ratings   # the next hint for one function
    uv run python -m lessons learn stage0      # the learn note, after your own attempt
    uv run python -m lessons status stage0     # where you stand, and whether the gate is passed
    uv run python -m lessons rewrite stage0    # start the rewrite from the bare headers
    uv run python -m lessons waive stage0 --note "..."   # record that this kernel will not be rewritten

Everything you open is written to `learning/<stage>.jsonl`.
"""

from __future__ import annotations

import argparse
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable

from lessons import core


@dataclass
class Context:
    stage: str
    content: dict
    ask: Callable[[str], str]
    say: Callable[[str], None]
    clock: Callable[[], datetime]
    learning: Path
    lessons: Path
    root: Path
    options: dict = field(default_factory=dict)

    @property
    def progress(self) -> core.Progress:
        return core.progress(core.events(self.stage, self.learning))

    def record(self, event: str, **fields) -> None:
        core.record(self.stage, event, self.learning, self.clock(), **fields)


def _minutes(delta) -> int:
    return max(1, round(delta.total_seconds() / 60))


def start(c: Context) -> int:
    p = c.progress
    if p.started is None:
        c.record("started")
    kernel, starter = c.root / c.content["kernel"], c.lessons / c.stage / "starter.py"
    if not kernel.exists() and starter.exists():
        kernel.parent.mkdir(parents=True, exist_ok=True)
        kernel.write_text(starter.read_text())
        c.say(f"Created {c.content['kernel']} with the function headers. The bodies are yours to write.")
    if not c.content["hand"] and p.attempt_began is None:
        c.record("hand_done")
    c.say(f"The lesson page is lessons/{c.stage}/README.md. Read the contract there.")
    c.say(f"Then do the hand case:  uv run python -m lessons hand {c.stage}")
    return 0


def hand(c: Context) -> int:
    p = c.progress
    if p.started is None:
        c.record("started")
    questions = c.content["hand"]
    for number, question in enumerate(questions):
        if number in p.hand_solved:
            continue
        c.say(f"\nQuestion {number + 1} of {len(questions)}\n{question['prompt']}")
        wrong = 0
        while True:
            typed = c.ask("Your answer (q to stop): ").strip()
            if typed.lower() == "q":
                c.say("Stopped. Your solved questions are saved.")
                return 0
            right = core.answer_is_right(question, typed)
            c.record("hand", question=number, typed=typed, correct=right)
            if right:
                c.say("Right.")
                break
            wrong += 1
            if wrong >= 3 and question.get("nudge"):
                c.say(f"Not right. A nudge: {question['nudge']}")
            else:
                c.say("Not right. Work it through again.")
    if c.progress.attempt_began is None:
        c.record("hand_done")
    c.say(f"\nThe hand case is done. The kernel tests are open, and the tests pane now follows {c.content['kernel']}.")
    c.say("Write a plan in your own words as comments first, then one function at a time.")
    return 0


def next_question(c: Context) -> int:
    """Print the next unsolved hand-case question, for whoever is asking it in chat."""
    p, questions = c.progress, c.content["hand"]
    if p.started is None:
        c.record("started")
    for number, question in enumerate(questions):
        if number not in p.hand_solved:
            c.say(f"Question {number + 1} of {len(questions)}\n{question['prompt']}")
            return 0
    c.say("The hand case is done.")
    return 0


def answer(c: Context) -> int:
    """Record one answer to the next unsolved hand-case question. It never shows the right answer."""
    p, questions, typed = c.progress, c.content["hand"], (c.options.get("function") or "").strip()
    if not typed:
        c.say("Give the answer after the lesson name.")
        return 2
    if p.started is None:
        c.record("started")
    for number, question in enumerate(questions):
        if number in p.hand_solved:
            continue
        right = core.answer_is_right(question, typed)
        c.record("hand", question=number, typed=typed, correct=right)
        if right:
            c.say(f"Question {number + 1}: right.")
            if number == len(questions) - 1 or all(n in p.hand_solved for n in range(number + 1, len(questions))):
                if c.progress.attempt_began is None:
                    c.record("hand_done")
                c.say("The hand case is done. The kernel tests are open.")
        elif p.wrong_by_question.get(number, 0) + 1 >= 3 and question.get("nudge"):
            c.say(f"Question {number + 1}: not right. A nudge: {question['nudge']}")
        else:
            c.say(f"Question {number + 1}: not right.")
        return 0
    c.say("The hand case is already done.")
    return 0


def help_given(c: Context) -> int:
    """Record help that was given in chat, so the log tells the real story."""
    function, level, note = c.options.get("function"), c.options.get("level"), c.options.get("note") or ""
    if function not in c.content["hints"] or level not in (1, 2, 3, 4):
        c.say("Name the function and a level from 1 to 4: " + ", ".join(c.content["hints"]))
        return 2
    c.record("help", function=function, level=level, note=note, channel="chat")
    c.say(f"Recorded help at level {level} for {function}.")
    return 0


def hint(c: Context) -> int:
    p, hints, function = c.progress, c.content["hints"], c.options.get("function")
    if function not in hints:
        c.say("Name the function you want a hint for: " + ", ".join(hints))
        return 2
    if not core.hand_done(c.content, p):
        c.say(f"Hints are for the coding. Do the hand case first:  uv run python -m lessons hand {c.stage}")
        return 1
    level = p.hints.get(function, 0) + 1
    if level > len(hints[function]):
        c.say(f"You have opened every hint for {function}. The learn note is next:  "
              f"uv run python -m lessons learn {c.stage}")
        return 1
    at, opens = c.clock(), core.hint_opens_at(p)
    too_soon = opens is not None and at < opens
    if too_soon and not c.options.get("early"):
        c.say(f"The next hint opens in {_minutes(opens - at)} minutes. Until then, read the failing check, "
              "print what your code produces, and compare.")
        c.say("To open it now anyway, add --now. The log will show it was early.")
        return 1
    before = ""
    while not before:
        before = c.ask("First, one line: what do you think is wrong? ").strip()
    c.say(f"\nHint {level} of {len(hints[function])} for {function}\n{hints[function][level - 1]}\n")
    after = ""
    while not after:
        after = c.ask("One line: what does this change in your thinking? ").strip()
    c.record("hint", function=function, level=level, before=before, after=after, early=bool(too_soon))
    return 0


def learn(c: Context) -> int:
    p = c.progress
    if p.learn_opened is None:
        at, opens = c.clock(), core.learn_opens_at(p)
        if (opens is None or at < opens) and not core.all_pass(core.run_tests(c.content, c.root)):
            if opens is None:
                c.say("The learn note opens after your own attempt. Do the hand case first:  "
                      f"uv run python -m lessons hand {c.stage}")
            else:
                c.say("The learn note opens after your own attempt: "
                      f"in {_minutes(opens - at)} minutes, or once the tests pass.")
            return 1
        c.record("learn")
    c.say(c.content["learn"])
    return 0


def watch(c: Context) -> int:
    """Rerun the kernel's tests whenever the kernel, its tests or the lesson log are saved. Stop with Ctrl-C."""
    clear = "\033[H\033[J" if sys.stdout.isatty() else ""
    poll, rounds = c.options.get("poll", 0.5), c.options.get("rounds")
    seen, turn = None, 0
    try:
        while rounds is None or turn < rounds:
            current = core.stamp(c.content, c.root, c.learning / f"{c.stage}.jsonl")
            if current != seen:
                seen = current
                details = core.run_details(c.content, c.root)
                if core.all_pass(core.count(details)):
                    core.note_pass(c.stage, c.learning, c.clock())
                c.say(clear + core.view(c.stage, c.content, details, c.clock()))
            turn += 1
            time.sleep(poll)
    except KeyboardInterrupt:
        pass
    return 0


def status(c: Context) -> int:
    counts, at = core.run_tests(c.content, c.root), c.clock()
    p = core.note_pass(c.stage, c.learning, at) if core.all_pass(counts) else c.progress
    hints = ", ".join(f"{name} up to level {level}" for name, level in sorted(p.hints.items())) or "none"
    c.say(f"Lesson {c.stage}")
    c.say(f"  Started:      {p.started.strftime('%Y-%m-%d %H:%M UTC') if p.started else 'no'}")
    c.say(f"  Hand case:    {len(p.hand_solved)} of {len(c.content['hand'])} solved, {p.hand_wrong} wrong answers")
    c.say(f"  Tests:        {counts['passed']} passed, {counts['failed'] + counts['errors']} failed, "
          f"{counts['skipped']} not yet reached")
    c.say(f"  Help given:   {hints}")
    c.say(f"  Learn note:   {'opened' if p.learn_opened else 'closed'}")
    c.say(f"  Kernel gate:  {core.gate(p)}")
    if p.passed and not p.rewrite_started and not p.rewrite_waived:
        opens = core.rewrite_opens_at(p)
        when = "now" if at >= opens else opens.strftime("%Y-%m-%d %H:%M UTC")
        c.say(f"  Rewrite opens: {when}  (uv run python -m lessons rewrite {c.stage})")
    return 0


def rewrite(c: Context) -> int:
    p, at = c.progress, c.clock()
    if p.passed is None:
        c.say("The rewrite comes after the tests pass. Run the status command to record a pass.")
        return 1
    if p.rewrite_started:
        c.say("The rewrite has already started. Write the kernel again, then run the status command.")
        return 1
    if p.rewrite_waived:
        c.say("The rewrite was waived for this kernel.")
        return 1
    opens = core.rewrite_opens_at(p)
    if at < opens:
        c.say(f"The rewrite opens on {opens.strftime('%Y-%m-%d at %H:%M UTC')}. The gap is the point: "
              "it shows what you kept.")
        return 1
    kernel, starter = c.root / c.content["kernel"], c.lessons / c.stage / "starter.py"
    archive = c.learning / f"{c.stage}-first-attempt.py"
    archive.write_text(kernel.read_text())
    kernel.write_text(starter.read_text() if starter.exists() else "")
    c.record("rewrite_started")
    c.say(f"Your first attempt is saved as {archive.relative_to(c.root)}. Keep it closed.")
    c.say(f"{c.content['kernel']} is back to its bare headers. Write the bodies again from memory against the "
          "same tests, then run the status command.")
    return 0


def waive(c: Context) -> int:
    """Record the learner's decision that this kernel will not be rewritten. The log keeps the reason."""
    note = c.options.get("note") or ""
    if not note:
        c.say("Say why with --note. The decision is the learner's, and the log should carry the reason.")
        return 2
    if c.progress.rewrite_started:
        c.say("The rewrite has already started, so there is nothing to waive.")
        return 1
    c.record("rewrite_waived", note=note)
    c.say("Recorded: this kernel will not be rewritten.")
    return 0


COMMANDS = {"start": start, "next": next_question, "answer": answer, "help": help_given, "hand": hand, "hint": hint,
            "learn": learn, "watch": watch, "status": status, "rewrite": rewrite, "waive": waive}


def main(argv=None, ask=input, say=print, clock=core.now, learning: Path = core.LEARNING,
         lessons: Path = core.LESSONS, root: Path = core.ROOT, **options) -> int:
    parser = argparse.ArgumentParser(prog="lessons", description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=COMMANDS)
    parser.add_argument("stage", help="the lesson, e.g. stage0")
    parser.add_argument("function", nargs="?", help="for hint and help: the function; for answer: the answer")
    parser.add_argument("--now", action="store_true", help="for hint: open it before the wait is over")
    parser.add_argument("--level", type=int, help="for help: the hint level the help amounted to, 1 to 4")
    parser.add_argument("--note", help="for help: a line on what was discussed; for waive: the reason")
    args = parser.parse_args(argv)
    try:
        content = core.load(args.stage, lessons)
    except FileNotFoundError as err:
        say(str(err))
        return 2
    options = {"function": args.function, "early": args.now, "level": args.level, "note": args.note, **options}
    return COMMANDS[args.command](Context(args.stage, content, ask, say, clock, learning, lessons, root, options))


if __name__ == "__main__":
    sys.exit(main())
