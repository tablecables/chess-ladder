"""Playing a match: a fixed set of players, openings and rules, run by fastchess.

A match file in `matches/` says what to play. Every pair of players meets, and
every opening is played twice by each pair, once with each colour.
"""

from __future__ import annotations

import re
import shlex
import subprocess
import time
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from harness.players import ROOT, Player

FASTCHESS = ROOT / "tools" / "bin" / "fastchess"
BOOKS = ROOT / "tools" / "books"
MATCHES = ROOT / "matches"

KEYS = {"name", "stage", "players", "openings", "book", "time_control", "max_moves", "seed",
        "anchor", "anchor_rating", "notes"}
FINISHED = re.compile(r"^Finished game (\d+) \((.+) vs (.+)\): (\S+) \{(.*)\}")
FORFEIT = re.compile(r"loses on time|illegal move|disconnects|stalls")


@dataclass(frozen=True)
class Match:
    name: str
    stage: str
    players: tuple[str, ...]
    openings: int
    book: str = "8moves_v3.pgn"
    time_control: str = "10+0.1"
    max_moves: int = 300        # a game this long is called a draw
    seed: int = 1               # picks the openings
    anchor: str | None = None   # the player whose rating is fixed; the first player if not given
    anchor_rating: float | None = None

    @property
    def games(self) -> int:
        pairs = len(self.players) * (len(self.players) - 1) // 2
        return pairs * self.openings * 2


def parse(text: str, name: str) -> Match:
    """Build a match from the text of a match file. `name` is the file's name without `.toml`."""
    data = tomllib.loads(text)
    unknown = set(data) - KEYS
    if unknown:
        raise ValueError(f"match {name}: unknown keys {sorted(unknown)}")
    for key in ("name", "stage", "players", "openings"):
        if key not in data:
            raise ValueError(f"match {name}: missing {key!r}")
    if data["name"] != name:
        raise ValueError(f"match {name}: name is {data['name']!r}, which must match the file name")
    players = tuple(data["players"])
    if len(players) < 2 or len(set(players)) != len(players):
        raise ValueError(f"match {name}: needs at least two players, each listed once")
    if not isinstance(data["openings"], int) or data["openings"] < 1:
        raise ValueError(f"match {name}: openings must be a whole number of at least 1")
    book = data.get("book", Match.book)
    if not book.endswith((".pgn", ".epd")):
        raise ValueError(f"match {name}: book must be a .pgn or .epd file")
    anchor = data.get("anchor")
    if anchor is not None and anchor not in players:
        raise ValueError(f"match {name}: the anchor {anchor!r} is not one of the players")
    fields = {k: data[k] for k in ("time_control", "max_moves", "seed", "anchor_rating") if k in data}
    return Match(name=name, stage=str(data["stage"]), players=players, openings=data["openings"],
                 book=book, anchor=anchor, **fields)


def load(path: Path) -> Match:
    path = Path(path)
    return parse(path.read_text(), path.name.removesuffix(".toml"))


def command(match: Match, players: list[Player], out_dir: Path, concurrency: int,
            fastchess: Path = FASTCHESS, books: Path = BOOKS, root: Path = ROOT) -> list[str]:
    """The fastchess command line for this match."""
    args = [str(fastchess)]
    for player in players:
        program, *rest = player.argv(root)
        args += ["-engine", f"cmd={program}", f"name={player.name}", f"dir={root}"]
        if rest:
            args.append("args=" + " ".join(rest))
        for option, value in player.options.items():
            args.append(f"option.{option}={str(value).lower() if isinstance(value, bool) else value}")
    args += ["-each", f"tc={match.time_control}", "proto=uci",
             "-openings", f"file={books / match.book}", f"format={match.book.rsplit('.', 1)[1]}", "order=random",
             "-srand", str(match.seed),
             "-rounds", str(match.openings), "-games", "2",
             "-concurrency", str(concurrency),
             "-maxmoves", str(match.max_moves),
             "-recover", "-ratinginterval", "0",
             "-event", match.name,
             "-pgnout", f"file={out_dir / 'games.pgn'}",
             "nodes=true", "nps=true", "seldepth=true", "timeleft=true", "latency=true"]
    return args


@dataclass
class Progress:
    name: str
    total: int
    done: int = 0
    forfeits: int = 0
    seconds: float = 0.0

    def line(self) -> str:
        rate = self.done / self.seconds if self.seconds > 0 else 0.0
        left = (self.total - self.done) / rate if rate else 0.0
        clock = f"{int(left) // 3600}:{int(left) % 3600 // 60:02d}:{int(left) % 60:02d}"
        return (f"[{self.name}] {self.done}/{self.total} games  {rate:.2f} games/s  "
                f"{clock} left  {self.forfeits} forfeits")

    def take(self, line: str) -> bool:
        """Update from one line of fastchess output. True if the line reported a finished game."""
        found = FINISHED.match(line)
        if not found:
            return False
        self.done += 1
        if FORFEIT.search(found.group(5)):
            self.forfeits += 1
        return True


def play(match: Match, players: list[Player], out_dir: Path, concurrency: int,
         report: Callable[[str], None] = print, every: float = 2.0, **paths) -> Path:
    """Play the match and return the path of the game file.

    Prints a progress line at most once every `every` seconds, and writes the
    same lines to `progress.log` in `out_dir`.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    args = command(match, players, out_dir, concurrency, **paths)
    (out_dir / "command.txt").write_text(shlex.join(args) + "\n")
    progress = Progress(match.name, match.games)
    start = last = time.monotonic()
    with open(out_dir / "fastchess.out", "w") as raw, open(out_dir / "progress.log", "w") as log:
        process = subprocess.Popen(args, cwd=out_dir, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        for line in process.stdout:
            raw.write(line)
            if not progress.take(line):
                continue
            now = time.monotonic()
            progress.seconds = now - start
            if now - last >= every or progress.done == progress.total:
                last = now
                log.write(progress.line() + "\n")
                log.flush()
                report(progress.line())
        code = process.wait()
    if code != 0:
        raise RuntimeError(f"fastchess stopped with exit code {code}. See {out_dir / 'fastchess.out'}")
    return out_dir / "games.pgn"
