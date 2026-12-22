"""Playing a match: a fixed set of players, openings and rules, run by fastchess.

A match file in `matches/` says what to play. Every pair of players meets,
unless the file sets `neighbours`: then the players are listed weakest first
and each meets only the players that many places either side of it. Every
opening is played twice by each pair that meets, once with each colour.

Each pairing is its own fastchess call, played one after another, and its games
are kept in their own file. A run that was cut short picks up at the first
pairing that was not finished.

A match file can name earlier runs in `with_runs`. Their games are then fitted
together with this match's own, which is how a pool grows without everyone
playing again. It can also name its `new` players: a pairing is then played
only if one of them is in it, because the others have already met. And it can
name players to leave out in `without`: the earlier runs' games with a player
that has been retired are then dropped from the fit.
"""

from __future__ import annotations

import json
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
        "anchor", "anchor_rating", "neighbours", "time_margin_ms", "with_runs", "new", "without", "notes"}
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
    neighbours: int | None = None   # each player meets only the players this many places either side of it
    time_margin_ms: int = 0         # how far a move may overrun the clock before it counts as a loss on time
    with_runs: tuple[str, ...] = () # earlier runs whose games are fitted together with this match's own
    new: tuple[str, ...] = ()       # the players new to the pool; a pairing with none of them is not played
    without: tuple[str, ...] = ()   # retired players, whose games in the earlier runs are left out of the fit

    @property
    def pairings(self) -> list[tuple[str, str]]:
        """The pairs of players that meet, in the order they are played."""
        reach = self.neighbours or len(self.players)
        pairs = [(a, b) for i, a in enumerate(self.players) for b in self.players[i + 1:i + 1 + reach]]
        return [pair for pair in pairs if not self.new or set(pair) & set(self.new)]

    @property
    def games(self) -> int:
        return len(self.pairings) * self.openings * 2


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
    with_runs = data.get("with_runs", [])
    if not isinstance(with_runs, list) or not all(isinstance(run, str) and run for run in with_runs):
        raise ValueError(f"match {name}: with_runs must be a list of run ids")
    new = data.get("new", [])
    if not isinstance(new, list) or not set(new) <= set(players):
        raise ValueError(f"match {name}: new must be a list of this match's players")
    without = data.get("without", [])
    if not isinstance(without, list) or not all(isinstance(player, str) and player for player in without):
        raise ValueError(f"match {name}: without must be a list of player names")
    if set(without) & set(players):
        raise ValueError(f"match {name}: a player cannot both play and be left out")
    anchor = data.get("anchor")
    if anchor is not None and anchor not in players and not with_runs:      # it may come from an earlier run
        raise ValueError(f"match {name}: the anchor {anchor!r} is not one of the players")
    neighbours = data.get("neighbours")
    if neighbours is not None and (not isinstance(neighbours, int) or neighbours < 1):
        raise ValueError(f"match {name}: neighbours must be a whole number of at least 1")
    margin = data.get("time_margin_ms", 0)
    if not isinstance(margin, int) or margin < 0:
        raise ValueError(f"match {name}: time_margin_ms must be a whole number of 0 or more")
    fields = {k: data[k] for k in ("time_control", "max_moves", "seed", "anchor_rating", "neighbours",
                                   "time_margin_ms") if k in data}
    return Match(name=name, stage=str(data["stage"]), players=players, openings=data["openings"],
                 book=book, anchor=anchor, with_runs=tuple(with_runs), new=tuple(new), without=tuple(without), **fields)


def load(path: Path) -> Match:
    path = Path(path)
    return parse(path.read_text(), path.name.removesuffix(".toml"))


def command(match: Match, pair: list[Player], pgn: Path, concurrency: int,
            fastchess: Path = FASTCHESS, books: Path = BOOKS, root: Path = ROOT,
            extra: tuple[str, ...] = ()) -> list[str]:
    """The fastchess command line for one pairing of this match, with its games written to `pgn`.

    `extra` is added at the end. An A/B test uses it to ask for a sequential test.
    """
    args = [str(fastchess)]
    for player in pair:
        program, *rest = player.argv(root)
        args += ["-engine", f"cmd={program}", f"name={player.name}", f"dir={root}"]
        if rest:
            args.append("args=" + " ".join(rest))
        if player.depth:
            args.append(f"plies={player.depth}")
        for option, value in player.options.items():
            args.append(f"option.{option}={str(value).lower() if isinstance(value, bool) else value}")
    margin = [f"timemargin={match.time_margin_ms}"] if match.time_margin_ms else []
    args += ["-each", f"tc={match.time_control}", *margin, "proto=uci",
             "-openings", f"file={books / match.book}", f"format={match.book.rsplit('.', 1)[1]}", "order=random",
             "-srand", str(match.seed),
             "-rounds", str(match.openings), "-games", "2",
             "-concurrency", str(concurrency),
             "-maxmoves", str(match.max_moves),
             "-recover", "-ratinginterval", "0",
             "-event", match.name,
             "-pgnout", f"file={pgn}",
             "nodes=true", "nps=true", "seldepth=true", "timeleft=true", "latency=true"]
    return args + list(extra)


@dataclass
class Progress:
    name: str
    total: int
    done: int = 0
    forfeits: int = 0
    seconds: float = 0.0
    kept: int = 0           # games counted in `done` that an earlier start of this run played
    pairing: str = ""       # which pairing is being played, e.g. "3/27"
    pairing_done: int = 0           # games finished in the pairing being played
    pairing_seconds: float = 0.0    # time spent on it so far
    llr: str = ""           # where a sequential test stands, when one is being run

    def line(self) -> str:
        """One line of progress.

        The rate and the time left come from the pairing being played, when
        there is one, because pairings differ a great deal in speed: two weak
        anchors finish a hundred games in seconds and two engines take minutes.
        """
        if self.pairing_done and self.pairing_seconds > 0:
            rate = self.pairing_done / self.pairing_seconds
        else:
            rate = (self.done - self.kept) / self.seconds if self.seconds > 0 else 0.0
        left = (self.total - self.done) / rate if rate else 0.0
        clock = f"{int(left) // 3600}:{int(left) % 3600 // 60:02d}:{int(left) % 60:02d}"
        where = f"pairing {self.pairing}  " if self.pairing else ""
        return (f"[{self.name}] {self.done}/{self.total} games  {where}{rate:.2f} games/s  "
                f"{clock} left  {self.forfeits} forfeits" + (f"  LLR {self.llr}" if self.llr else ""))

    def take(self, line: str) -> bool:
        """Update from one line of fastchess output. True if the line reported a finished game."""
        if line.startswith("LLR: "):
            self.llr = line.split()[1]
        found = FINISHED.match(line)
        if not found:
            return False
        self.done += 1
        self.pairing_done += 1
        if FORFEIT.search(found.group(5)):
            self.forfeits += 1
        return True


def seconds_played(out_dir: Path) -> float:
    """The time spent playing the pairings finished so far, over every start of the run."""
    record = out_dir / "pairings.json"
    return sum(json.loads(record.read_text()).values()) if record.exists() else 0.0


def play(match: Match, players: list[Player], out_dir: Path, concurrency: int,
         report: Callable[[str], None] = print, every: float = 2.0, **paths) -> Path:
    """Play the match and return the path of the game file.

    The pairings are played one after another. Each one's games go to
    `pairings/<a>-v-<b>.pgn` in `out_dir`, and `games.pgn` there is all of them
    joined. A pairing that was finished by an earlier start of the run is not
    played again, and one that was cut short is played again from its start.

    Prints a progress line at most once every `every` seconds, and writes the
    same lines to `progress.log`.
    """
    files = out_dir / "pairings"
    files.mkdir(parents=True, exist_ok=True)
    record = out_dir / "pairings.json"                      # seconds spent on each finished pairing
    spent: dict[str, float] = json.loads(record.read_text()) if record.exists() else {}
    by_name = {player.name: player for player in players}
    per_pairing = match.openings * 2
    progress = Progress(match.name, match.games)
    pairings = match.pairings
    start = last = time.monotonic()
    with open(out_dir / "fastchess.out", "a") as raw, open(out_dir / "progress.log", "a") as log, \
            open(out_dir / "command.txt", "a") as commands:
        for number, (a, b) in enumerate(pairings, start=1):
            key = f"{a}-v-{b}"
            pgn = files / f"{key}.pgn"
            if key in spent and pgn.exists():
                progress.done += per_pairing
                progress.kept += per_pairing
                continue
            pgn.unlink(missing_ok=True)
            progress.pairing = f"{number}/{len(pairings)}" if len(pairings) > 1 else ""
            progress.pairing_done, progress.pairing_seconds = 0, 0.0
            args = command(match, [by_name[a], by_name[b]], pgn, concurrency, **paths)
            commands.write(shlex.join(args) + "\n")
            commands.flush()
            raw.write(f"==== {key}\n")
            began = time.monotonic()
            process = subprocess.Popen(args, cwd=out_dir, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            try:
                for line in process.stdout:
                    raw.write(line)
                    if not progress.take(line):
                        continue
                    now = time.monotonic()
                    progress.seconds = now - start
                    progress.pairing_seconds = now - began
                    if now - last >= every or progress.done == progress.total:
                        last = now
                        log.write(progress.line() + "\n")
                        log.flush()
                        report(progress.line())
            finally:
                if process.poll() is None:              # we are being stopped: take fastchess down with us
                    process.terminate()
            code = process.wait()
            if code != 0:
                raise RuntimeError(f"fastchess stopped with exit code {code}. See {out_dir / 'fastchess.out'}")
            spent[key] = round(time.monotonic() - began, 1)
            record.write_text(json.dumps(spent, indent=1) + "\n")
    with open(out_dir / "games.pgn", "w") as joined:
        for a, b in pairings:
            joined.write((files / f"{a}-v-{b}.pgn").read_text())
    return out_dir / "games.pgn"
