"""Fetch a pinned data file, and check that it arrived whole.

    uv run python -m data.fetch                 # list the files
    uv run python -m data.fetch puzzles evals-0000

Each file is pinned to an address, a size and a SHA-256 checksum. A download
that does not match is thrown away. Files go to `data/raw/`, which is not in
git. Where they come from and under what licence is in `data/SOURCES.md`.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
import time
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from data.lichess import CHUNK, RAW

EVALS = ("https://huggingface.co/datasets/Lichess/chess-position-evaluations/resolve/"
         "8c5285259fdbf3218bf2582de9775dd1378f520b/data/")


@dataclass(frozen=True)
class File:
    url: str
    saved_as: str
    size: int
    sha256: str


FILES = {
    "puzzles": File("https://storage.googleapis.com/searchless_chess/data/puzzles.csv", "deepmind_puzzles.csv",
                    4_705_735, "099d54e681a07b9e82b4462aaf5436a6e833edc6f56b92ea7c2d2413f7efbe48"),
    "evals-0000": File(EVALS + "data_0000.parquet", "lichess_evals_0000.parquet",
                       2_223_684_171, "b076e82c6d108a4c2cb7036f694b9e20e8cc94684ccd6439f1ded731c20b34fe"),
}


def fetch(file: File, raw: Path = RAW, report=print) -> Path:
    """Download the file unless it is already here, and return its path."""
    path = raw / file.saved_as
    if path.exists() and path.stat().st_size == file.size:
        return path
    raw.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".part")
    digest, got, began, last = hashlib.sha256(), 0, time.monotonic(), time.monotonic()
    request = urllib.request.Request(file.url, headers={"User-Agent": "chess-ladder data fetch"})
    with urllib.request.urlopen(request, timeout=60) as response, open(part, "wb") as out:
        while block := response.read(CHUNK):
            out.write(block)
            digest.update(block)
            got += len(block)
            if time.monotonic() - last > 10:
                last = time.monotonic()
                rate = got / (last - began)
                report(f"[{file.saved_as}] {got / file.size:.0%}  {rate / 1e6:.1f} MB/s  "
                       f"{(file.size - got) / rate:.0f}s left")
    if got != file.size or digest.hexdigest() != file.sha256:
        part.unlink()
        raise ValueError(f"{file.saved_as} does not match its pinned size and checksum: got {got:,} bytes, "
                         f"sha256 {digest.hexdigest()}")
    part.rename(path)
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("names", nargs="*", choices=[*FILES, []], help="which files; none lists them")
    args = parser.parse_args(argv)
    for name in args.names or FILES:
        file = FILES[name]
        if args.names:
            print(f"{name}: {fetch(file)}, {file.size:,} bytes, checksum matches", flush=True)
        else:
            here = "here" if (RAW / file.saved_as).exists() else "not downloaded"
            print(f"{name:<12} {file.size:>14,} bytes  {here}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
