"""Lichess games: fetch the start of a monthly file, and read the games in it.

    uv run python -m data.lichess 2024-01 --megabytes 25

Lichess publishes every rated game, one file a month, compressed with zstd. A
recent month is tens of gigabytes. The games in a file are in the order they
were played, so its first megabytes are simply the first hours of that month,
which is sample enough to work with. The download stops at the size asked for.

The file goes to `data/raw/`, which is not in git, with a small record beside
it of where it came from and its checksum. Sources, licences and sizes are in
`data/SOURCES.md`.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import time
import urllib.request
from pathlib import Path
from typing import Iterator

import chess.pgn
import zstandard

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
URL = "https://database.lichess.org/standard/lichess_db_standard_rated_{month}.pgn.zst"
CHUNK = 1024 * 1024


def fetch_head(month: str, megabytes: int, raw: Path = RAW, url: str = URL) -> Path:
    """Download the first `megabytes` of a month's games. A file already there is kept."""
    raw.mkdir(parents=True, exist_ok=True)
    path = raw / f"lichess_{month}_first_{megabytes}mb.pgn.zst"
    if path.exists():
        return path
    source = url.format(month=month)
    wanted = megabytes * CHUNK
    request = urllib.request.Request(source, headers={"Range": f"bytes=0-{wanted - 1}",
                                                      "User-Agent": "chess-ladder data fetch"})
    digest = hashlib.sha256()
    part = path.with_suffix(".part")
    with urllib.request.urlopen(request, timeout=60) as response, open(part, "wb") as out:
        got = 0
        while got < wanted:                 # stop at the size asked for even if the server sends the whole file
            block = response.read(min(CHUNK, wanted - got))
            if not block:
                break
            out.write(block)
            digest.update(block)
            got += len(block)
    part.rename(path)
    record = {"source": source, "bytes": got, "from_byte": 0, "sha256": digest.hexdigest(),
              "fetched": time.strftime("%Y-%m-%d")}
    path.with_suffix(".json").write_text(json.dumps(record, indent=1) + "\n")
    return path


class _Builder(chess.pgn.GameBuilder):
    """Builds a game and notes whether its move text reached the result marker that ends it."""

    def begin_game(self) -> None:
        super().begin_game()
        self.reached_the_end = False

    def visit_result(self, result: str) -> None:
        super().visit_result(result)
        self.reached_the_end = True

    def result(self) -> chess.pgn.Game:
        game = super().result()
        game.reached_the_end = self.reached_the_end
        return game


def read_games(path: Path) -> Iterator[chess.pgn.Game]:
    """Each whole game in a zstd-compressed PGN file.

    A file that is only the start of a larger one ends in the middle of a game.
    That game is left out: its move text never reaches the result that ends it.
    The last few kilobytes before the cut may be lost with it, which is a few
    games out of tens of thousands.
    """
    with open(path, "rb") as raw:
        # A file may be several compressed frames one after another, and all of them are read.
        stream = zstandard.ZstdDecompressor().stream_reader(raw, read_across_frames=True)
        text = io.TextIOWrapper(stream, encoding="utf-8", errors="replace")
        while True:
            try:
                game = chess.pgn.read_game(text, Visitor=_Builder)
            except zstandard.ZstdError:     # the compressed stream was cut short
                return
            if game is None:
                return
            if game.reached_the_end:
                yield game


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("month", help="the month to take games from, as YYYY-MM")
    parser.add_argument("--megabytes", type=int, default=25, help="how much of the file to download")
    args = parser.parse_args(argv)
    path = fetch_head(args.month, args.megabytes)
    record = json.loads(path.with_suffix(".json").read_text())
    print(f"{path.relative_to(ROOT)}: {record['bytes']:,} bytes from {record['source']}")
    print(f"sha256 {record['sha256']}")


if __name__ == "__main__":
    main()
