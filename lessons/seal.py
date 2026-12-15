"""Open or close a lesson's sealed content, for whoever maintains the lesson.

    uv run python -m lessons.seal open stage0 > stage0.json    # readable copy
    uv run python -m lessons.seal close stage0 stage0.json     # seal an edited copy back

A learner should use `python -m lessons` instead, which opens one item at a time.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from lessons import core


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) == 2 and args[0] == "open":
        print(json.dumps(core.load(args[1]), indent=1, ensure_ascii=False))
        return 0
    if len(args) == 3 and args[0] == "close":
        content = json.loads(Path(args[2]).read_text())
        (core.LESSONS / args[1] / "sealed.json").write_text(json.dumps(core.seal(content), indent=1) + "\n")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
