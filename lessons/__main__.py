"""Work through a kernel lesson.

    uv run python -m lessons start stage0      # begin, and see what to do first
    uv run python -m lessons hand stage0       # the hand case: answer before you code
    uv run python -m lessons hint stage0 fit_ratings   # the next hint for one function
    uv run python -m lessons learn stage0      # the learn note, after your own attempt
    uv run python -m lessons watch stage0      # rerun the tests every time you save
    uv run python -m lessons status stage0     # where you stand, and whether the gate is passed
    uv run python -m lessons rewrite stage0    # start the rewrite from a blank file

Everything you open is written to `learning/<stage>.jsonl`.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from lessons import core


def _minutes(delta) -> int:
    return max(1, round(delta.total_seconds() / 60))


def start(stage, content, p, ask, say, at, learning, root) -> int:
    if p.started is None:
        core.record(stage, "started", learning, at)
    say(f"The lesson page is lessons/{stage}/README.md. Read the contract there, and nothing else yet.")
    say(f"Then do the hand case:  uv run python -m lessons hand {stage}")
    return 0


def hand(stage, content, p, ask, say, at, learning, root) -> int:
    if p.started is None:
        core.record(stage, "started", learning, at)
    questions = content["hand"]
    for number, question in enumerate(questions):
        if number in p.hand_solved:
            continue
        say(f"\nQuestion {number + 1} of {len(questions)}\n{question['prompt']}")
        wrong = 0
        while True:
            typed = ask("Your answer (q to stop): ").strip()
            if typed.lower() == "q":
                say("Stopped. Your solved questions are saved.")
                return 0
            right = core.answer_is_right(question, typed)
            core.record(stage, "hand", learning, question=number, typed=typed, correct=right)
            if right:
                say("Right.")
                break
            wrong += 1
            if wrong >= 3 and question.get("nudge"):
                say(f"Not right. A nudge: {question['nudge']}")
            else:
                say("Not right. Work it through again.")
    say(f"\nThe hand case is done. The kernel tests are open:  uv run pytest {content['tests']} -q")
    say("Write a plan in your own words as comments first, then one function at a time.")
    return 0


def hint(stage, content, p, ask, say, at, learning, root, function=None, early=False) -> int:
    hints = content["hints"]
    if function not in hints:
        say("Name the function you want a hint for: " + ", ".join(hints))
        return 2
    if not core.hand_done(content, p):
        say(f"Hints are for the coding. Do the hand case first:  uv run python -m lessons hand {stage}")
        return 1
    level = p.hints.get(function, 0) + 1
    if level > len(hints[function]):
        say(f"You have opened every hint for {function}. The learn note is next:  uv run python -m lessons learn {stage}")
        return 1
    opens = core.hint_opens_at(p)
    too_soon = at < opens
    if too_soon and not early:
        say(f"The next hint opens in {_minutes(opens - at)} minutes. Until then, read the failing assertion, "
            "print what your code produces, and compare.")
        say("To open it now anyway, add --now. The log will show it was early.")
        return 1
    before = ""
    while not before:
        before = ask("First, one line: what do you think is wrong? ").strip()
    say(f"\nHint {level} of {len(hints[function])} for {function}\n{hints[function][level - 1]}\n")
    after = ""
    while not after:
        after = ask("One line: what does this change in your thinking? ").strip()
    core.record(stage, "hint", learning, at, function=function, level=level, before=before, after=after,
                early=bool(too_soon))
    return 0


def learn(stage, content, p, ask, say, at, learning, root) -> int:
    if p.started is None:
        say(f"Start the lesson first:  uv run python -m lessons start {stage}")
        return 1
    opens = p.started + core.HINT_WAIT
    if p.learn_opened is None and at < opens and not core.all_pass(core.run_tests(content, root)):
        say(f"The learn note opens after your own attempt: in {_minutes(opens - at)} minutes, or once the tests pass.")
        return 1
    if p.learn_opened is None:
        core.record(stage, "learn", learning, at)
    say(content["learn"])
    return 0


def status(stage, content, p, ask, say, at, learning, root) -> int:
    counts = core.run_tests(content, root)
    if core.all_pass(counts):
        p = core.note_pass(stage, learning, at)
    hints = ", ".join(f"{name} level {level}" for name, level in sorted(p.hints.items())) or "none"
    say(f"Lesson {stage}")
    say(f"  Started:      {p.started.strftime('%Y-%m-%d %H:%M UTC') if p.started else 'no'}")
    say(f"  Hand case:    {len(p.hand_solved)} of {len(content['hand'])} solved, {p.hand_wrong} wrong answers")
    say(f"  Tests:        {counts['passed']} passed, {counts['failed'] + counts['errors']} failed, "
        f"{counts['skipped']} not yet reached")
    say(f"  Hints opened: {hints}")
    say(f"  Learn note:   {'opened' if p.learn_opened else 'closed'}")
    say(f"  Kernel gate:  {core.gate(p)}")
    if p.passed and not p.rewrite_started:
        opens = core.rewrite_opens_at(p)
        when = "now" if at >= opens else opens.strftime("%Y-%m-%d %H:%M UTC")
        say(f"  Rewrite opens: {when}  (uv run python -m lessons rewrite {stage})")
    return 0


def rewrite(stage, content, p, ask, say, at, learning, root) -> int:
    if p.passed is None:
        say("The rewrite comes after the tests pass. Run the status command to record a pass.")
        return 1
    if p.rewrite_started:
        say("The rewrite has already started. Write the kernel again, then run the status command.")
        return 1
    opens = core.rewrite_opens_at(p)
    if at < opens:
        say(f"The rewrite opens on {opens.strftime('%Y-%m-%d at %H:%M UTC')}. The gap is the point: "
            "it shows what you kept.")
        return 1
    kernel = root / content["kernel"]
    archive = learning / f"{stage}-first-attempt.py"
    archive.write_text(kernel.read_text())
    kernel.write_text("")
    core.record(stage, "rewrite_started", learning, at)
    say(f"Your first attempt is saved as {archive.relative_to(root)}. Keep it closed.")
    say(f"{content['kernel']} is now empty. Write it again from memory against the same tests, "
        "then run the status command.")
    return 0


def watch(stage, content, p, ask, say, at, learning, root, clock=core.now, poll=0.5, rounds=None) -> int:
    """Rerun the kernel's tests whenever the kernel or its tests are saved. Stop with Ctrl-C."""
    clear = "\033[H\033[J" if sys.stdout.isatty() else ""
    seen, turn = None, 0
    try:
        while rounds is None or turn < rounds:
            current = core.stamp(content, root)
            if current != seen:
                seen = current
                details = core.run_details(content, root)
                if core.all_pass(core.count(details)):
                    core.note_pass(stage, learning, clock())
                say(clear + core.view(stage, content, details, clock()))
            turn += 1
            time.sleep(poll)
    except KeyboardInterrupt:
        pass
    return 0


COMMANDS = {"start": start, "hand": hand, "hint": hint, "learn": learn, "watch": watch, "status": status,
            "rewrite": rewrite}


def main(argv=None, ask=input, say=print, clock=core.now, learning: Path = core.LEARNING,
         lessons: Path = core.LESSONS, root: Path = core.ROOT, **watching) -> int:
    parser = argparse.ArgumentParser(prog="lessons", description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=COMMANDS)
    parser.add_argument("stage", help="the lesson, e.g. stage0")
    parser.add_argument("function", nargs="?", help="for hint: the function you are stuck on")
    parser.add_argument("--now", action="store_true", help="for hint: open it before the wait is over")
    args = parser.parse_args(argv)
    try:
        content = core.load(args.stage, lessons)
    except FileNotFoundError as err:
        say(str(err))
        return 2
    p = core.progress(core.events(args.stage, learning))
    extra = {"function": args.function, "early": args.now} if args.command == "hint" else {}
    if args.command == "watch":
        extra = {"clock": clock, **watching}
    return COMMANDS[args.command](args.stage, content, p, ask, say, clock(), learning, root, **extra)


if __name__ == "__main__":
    sys.exit(main())
