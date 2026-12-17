"""Open a Rex tab laid out for writing a kernel.

    uv run python scripts/rex_lesson.py stage2 --tutor

It starts the lesson, which creates the kernel file with its function headers
if it is not there yet. Then one tab holds the panes: the editor on the kernel
file on the left, and the tests, rerun on every save, on the right. With
--tutor a third pane under the tests runs the tutor, an agent to chat to
(`scripts/tutor.sh`). Add --page for a second tab that shows the lesson page,
read-only.

Needs Rex, a terminal multiplexer (https://www.superlogical.com/). Run this
from a terminal inside Rex, or pass --session when running it from elsewhere.
Set REX to the path of the `rex` command if it is not found, and KERNEL_EDITOR
to use an editor other than micro.
"""

from __future__ import annotations

import argparse
import json
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from lessons import core  # noqa: E402

MAC_INSTALLS = Path.home() / "Library/Application Support/com.superlogical.rex/RexServer/Versions"


def find_rex() -> str:
    """The `rex` command: from REX, from PATH, or from the newest copy the Mac app installed."""
    if os.environ.get("REX"):
        return os.environ["REX"]
    if shutil.which("rex"):
        return "rex"
    copies = sorted(MAC_INSTALLS.glob("*/Rex Server.app/Contents/MacOS/rex"),
                    key=lambda p: int(p.parts[-5]) if p.parts[-5].isdigit() else 0)
    if copies:
        return str(copies[-1])
    sys.exit("The rex command was not found. Set REX to its path.")


class Rex:
    def __init__(self, command: str, session: str | None, dry_run: bool):
        self.command, self.session, self.dry_run, self.made = command, session, dry_run, 0

    def call(self, *args: str, wants_json: bool = False):
        scope = ["-s", self.session] if self.session else []
        head = 2 if args[0] == "window" else 1        # the session flag follows the subcommand
        full = [self.command, *args[:head], *scope, *args[head:]] + (["--json"] if wants_json else [])
        if self.dry_run:
            print(shlex.join(["rex", *full[1:]]).replace("\n", "\\n"))
            self.made += 1
            return {"block_ids": [f"<block {self.made}>"]} if wants_json else ""
        done = subprocess.run(full, capture_output=True, text=True)
        if done.returncode != 0:
            sys.exit(f"rex {' '.join(args[:2])} failed: {(done.stderr or done.stdout).strip()}")
        return json.loads(done.stdout) if wants_json else done.stdout

    def new_tab(self, label: str, focus: bool = True) -> str:
        made = self.call("window", "new", label, "-c", str(ROOT), f"--focus={'true' if focus else 'false'}",
                         wants_json=True)
        return made["block_ids"][0]

    def split(self, anchor: str, direction: str, percent: int, label: str) -> str:
        """Split off a new pane that takes `percent` of the space, and return its id."""
        made = self.call("split", "-b", anchor, f"--split={direction}", "--ratio", str(percent), "-c", str(ROOT),
                         "--label", label, wants_json=True)
        return next(block for block in made["block_ids"] if block != anchor)

    def type_line(self, block: str, line: str) -> None:
        """Type a command at the pane's shell prompt and press Return."""
        self.call("send", "-b", block, line + "\n")


def only_session(command: str) -> str:
    sessions = json.loads(subprocess.run([command, "ls", "--json"], capture_output=True, text=True).stdout)["sessions"]
    if len(sessions) != 1:
        names = ", ".join(s["label"] for s in sessions) or "none"
        sys.exit(f"Pass --session to choose one. Sessions: {names}")
    return sessions[0]["session_id"]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("stage", help="the lesson, e.g. stage0")
    parser.add_argument("--session", help="the Rex session to add the tabs to; not needed inside Rex")
    parser.add_argument("--page", action="store_true", help="also open the lesson page in a second tab")
    parser.add_argument("--tutor", action="store_true", help="add a pane under the tests with the tutor to chat to")
    parser.add_argument("--dry-run", action="store_true", help="print the rex commands without running them")
    args = parser.parse_args(argv)

    content = core.load(args.stage)
    editor = os.environ.get("KERNEL_EDITOR", "micro")
    command = find_rex()
    session = args.session
    if session is None and not os.environ.get("REX_BLOCK") and not args.dry_run:
        session = only_session(command)
    rex = Rex(command, session, args.dry_run)

    if not args.dry_run:      # creates the kernel file from the lesson's starter, if it is missing
        subprocess.run([sys.executable, "-m", "lessons", "start", args.stage], cwd=ROOT, check=True,
                       capture_output=True)

    if args.page:
        page = rex.new_tab(f"{args.stage} lesson", focus=False)
        reader = f"{editor} -readonly true" if editor == "micro" else editor
        rex.type_line(page, f"{reader} lessons/{args.stage}/README.md")

    code = rex.new_tab(f"{args.stage} kernel")
    tests = rex.split(code, "right", 45, "tests")
    rex.type_line(tests, f"uv run python -m lessons watch {args.stage}")
    if args.tutor:
        tutor = rex.split(tests, "below", 65, "tutor")
        rex.type_line(tutor, f"scripts/tutor.sh {args.stage}")
    wrap = " -softwrap true -wordwrap true" if editor == "micro" else ""       # long lines fold; nothing scrolls sideways
    rex.type_line(code, f"{editor}{wrap} {content['kernel']}")
    rex.call("focus", code)
    if not args.dry_run:
        print(f"Opened the tab '{args.stage} kernel': the editor on the left, the tests on the right"
              + (", and the tutor under the tests." if args.tutor else "."))
    return 0


if __name__ == "__main__":
    sys.exit(main())
