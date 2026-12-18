"""Players and rungs.

A player is anything that can be given a position and return a move. A rung is
one named, fixed configuration of a player that gets a rating, described by one
file in `rungs/`.
"""

from __future__ import annotations

import shlex
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUNGS = ROOT / "rungs"

KINDS = ("weak-anchor", "bridge", "reference", "ladder")
KEYS = {"name", "kind", "cmd", "options", "published", "depth", "notes"}
PUBLISHED_KEYS = {"list", "rating", "error", "dated"}


@dataclass(frozen=True)
class Player:
    name: str
    kind: str
    cmd: tuple[str, ...]
    options: dict = field(default_factory=dict)
    published: dict | None = None
    depth: int | None = None        # search no deeper than this many plies, whatever the clock allows

    def argv(self, root: Path = ROOT) -> list[str]:
        """The command that starts the player. A program inside the repo is made absolute."""
        program = root / self.cmd[0]
        return [str(program) if program.exists() else self.cmd[0], *self.cmd[1:]]


def parse(text: str, name: str) -> Player:
    """Build a player from the text of a rung file. `name` is the file's name without `.toml`."""
    data = tomllib.loads(text)
    unknown = set(data) - KEYS
    if unknown:
        raise ValueError(f"rung {name}: unknown keys {sorted(unknown)}")
    for key in ("name", "kind", "cmd"):
        if key not in data:
            raise ValueError(f"rung {name}: missing {key!r}")
    if data["name"] != name:
        raise ValueError(f"rung {name}: name is {data['name']!r}, which must match the file name")
    if data["kind"] not in KINDS:
        raise ValueError(f"rung {name}: kind is {data['kind']!r}, expected one of {KINDS}")
    cmd = data["cmd"]
    cmd = tuple(shlex.split(cmd)) if isinstance(cmd, str) else tuple(cmd)
    if not cmd:
        raise ValueError(f"rung {name}: cmd is empty")
    options = data.get("options", {})
    if not all(isinstance(v, (str, int, bool)) for v in options.values()):
        raise ValueError(f"rung {name}: option values must be text, whole numbers or true/false")
    published = data.get("published")
    if published is not None:
        if set(published) - PUBLISHED_KEYS or not {"list", "rating"} <= set(published):
            raise ValueError(f"rung {name}: published needs list and rating, and allows {sorted(PUBLISHED_KEYS)}")
    depth = data.get("depth")
    if depth is not None and (not isinstance(depth, int) or depth < 1):
        raise ValueError(f"rung {name}: depth must be a whole number of at least 1")
    return Player(name=name, kind=data["kind"], cmd=cmd, options=dict(options), published=published, depth=depth)


def load(name: str, rungs: Path = RUNGS) -> Player:
    path = rungs / f"{name}.toml"
    if not path.exists():
        known = ", ".join(sorted(p.name.removesuffix(".toml") for p in rungs.glob("*.toml")))
        raise FileNotFoundError(f"no rung named {name!r}. Known rungs: {known}")
    return parse(path.read_text(), name)


def load_all(rungs: Path = RUNGS) -> list[Player]:
    return [parse(p.read_text(), p.name.removesuffix(".toml")) for p in sorted(rungs.glob("*.toml"))]
