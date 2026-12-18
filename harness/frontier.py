"""The frontier chart: playing strength against search effort.

    uv run python -m harness.frontier results/<run id>

A frontier sets what a player achieves against what it costs. For the players
rated so far the only cost that differs is how much they search, so the chart
plots Harness Elo against the positions a player looks at per move, as the
player reports them itself. The frontier is the staircase of players that no
other player beats with less search. Later stages add the other costs: training
compute and model size.

Reads `ratings.json` from the results folder and the game files of that run,
and of the earlier runs fitted with it, from `runs/`. Writes `frontier.json`
and `frontier.png` next to `ratings.json`.
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import patheffects  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

from harness.players import ROOT
from harness.plot import CAVEAT, GRID, LADDER, LADDER_MARKER, MUTED, SERIES, SURFACE, TEXT

RUNS = ROOT / "runs"
SECOND = "#f47230"      # the second series: one engine held to fixed depths
HEADER = re.compile(r'^\[(\w+) "(.*)"\]\s*$')
COMMENT = re.compile(r"\{([^}]*)\}")
NODES = re.compile(r"\bn=(\d+)")
SECONDS = re.compile(r"(\d+\.\d+)s")


def _games(path: Path):
    """Each game in a PGN file as (tags, move text)."""
    tags: dict[str, str] = {}
    moves: list[str] = []
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            found = HEADER.match(line)
            if found:
                if moves:                       # a header after moves starts the next game
                    yield tags, " ".join(moves)
                    tags, moves = {}, []
                tags[found.group(1)] = found.group(2)
            elif line.strip():
                moves.append(line.strip())
    if tags or moves:
        yield tags, " ".join(moves)


def effort(*paths: Path) -> dict[str, dict]:
    """How much each player searched per move, over every game in these files.

    Every move in a game file carries a note from the match runner. A move
    from the opening book is skipped. For the rest, the note holds the nodes
    the player reported and the time the move took. The answer gives, per
    player, the number of moves counted, the median nodes per move (None for a
    player that reports no node counts) and the mean seconds per move.
    """
    nodes: dict[str, list[int]] = defaultdict(list)
    seconds: dict[str, list[float]] = defaultdict(list)
    for path in paths:
        for tags, text in _games(path):
            if "White" not in tags or "Black" not in tags:
                continue
            black_first = tags.get("FEN", "").split(" ")[1:2] == ["b"]
            for ply, note in enumerate(COMMENT.findall(text)):
                if note.strip() == "book":
                    continue
                white_moved = (ply % 2 == 0) != black_first
                player = tags["White"] if white_moved else tags["Black"]
                counted, took = NODES.search(note), SECONDS.search(note)
                if counted:
                    nodes[player].append(int(counted.group(1)))
                if took:
                    seconds[player].append(float(took.group(1)))
    players = set(nodes) | set(seconds)
    return {player: {"moves": max(len(nodes[player]), len(seconds[player])),
                     "nodes_per_move": (statistics.median(nodes[player]) if any(nodes[player]) else None),
                     "seconds_per_move": (statistics.fmean(seconds[player]) if seconds[player] else None)}
            for player in sorted(players)}


def on_frontier(points: list[dict]) -> list[str]:
    """The players that no other player beats with the same search or less, weakest first."""
    best, found = float("-inf"), []
    for point in sorted(points, key=lambda p: (p["nodes_per_move"], -p["rating"])):
        if point["rating"] > best:
            best = point["rating"]
            found.append(point["player"])
    return found


def points_of(result: dict, efforts: dict[str, dict]) -> tuple[list[dict], list[str]]:
    """The rated players that report node counts, each with its rating and effort. Also the players left out."""
    points, left_out = [], []
    for r in result["ratings"]:
        found = efforts.get(r["player"], {})
        if not found.get("nodes_per_move"):
            left_out.append(r["player"])
            continue
        points.append({"player": r["player"], "kind": r.get("kind", ""), "rating": r["rating"],
                       "nodes_per_move": found["nodes_per_move"], "seconds_per_move": found["seconds_per_move"],
                       "moves": found["moves"]})
    frontier = set(on_frontier(points))
    for point in points:
        point["on_frontier"] = point["player"] in frontier
    return sorted(points, key=lambda p: p["nodes_per_move"]), left_out


def _short(player: str) -> str:
    found = re.fullmatch(r".*-depth-(\d+)", player)
    return f"depth {found.group(1)}" if found else player


def _overlap(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def _label(ax, fig, points: list[dict]) -> None:
    """Name every point, each label in the first free place: right of its mark, left of it, or lower right.

    A place is free when the label would cover no other point's mark and no
    label already placed. The ladder's own players are placed first. Boxes are
    in screen points, as (left, bottom, right, top).
    """
    def at(p):
        x, y = ax.transData.transform((p["nodes_per_move"], p["rating"])) * 72 / fig.dpi
        return float(x), float(y)

    def half(p):                                            # half the width of a point's mark
        return 9.0 if p["kind"] == "ladder" else 5.5

    marks = {p["player"]: (at(p)[0] - half(p), at(p)[1] - half(p), at(p)[0] + half(p), at(p)[1] + half(p))
             for p in points}
    taken: list[tuple[float, float, float, float]] = []
    halo = [patheffects.withStroke(linewidth=3, foreground=SURFACE)]
    for p in sorted(points, key=lambda p: (p["kind"] != "ladder", -p["rating"])):
        text = _short(p["player"])
        x, y = at(p)
        width, gap = 5.0 * len(text), half(p) + 3
        tries = [(gap, 0.0, "left"), (-gap, 0.0, "right")] + [(gap, -10.0 * step, "left") for step in range(1, 12)]
        for dx, dy, align in tries:
            left = x + dx if align == "left" else x + dx - width
            box = (left, y + dy - 5, left + width, y + dy + 5)
            others = [mark for name, mark in marks.items() if name != p["player"]]
            if not any(_overlap(box, other) for other in others + taken):
                break
        taken.append(box)
        ax.annotate(text, (p["nodes_per_move"], p["rating"]), xytext=(dx, dy - 3), textcoords="offset points",
                    ha=align, color=TEXT, fontsize=8.5, zorder=6, path_effects=halo,
                    fontweight="bold" if p["kind"] == "ladder" else "normal")


def chart(points: list[dict], path: Path, subtitle: str = "", note: str = "") -> Path:
    """Draw Harness Elo against nodes per move, with the frontier as a staircase, and save it as a PNG."""
    fig, ax = plt.subplots(figsize=(8.6, 6.0), dpi=200)
    fig.patch.set_facecolor(SURFACE)
    ax.set_facecolor(SURFACE)
    ax.set_xscale("log")

    # The frontier: the best rating reached at or below each amount of search.
    steps = [p for p in points if p["on_frontier"]]
    if steps:
        right_edge = max(p["nodes_per_move"] for p in points) * 3
        xs = [p["nodes_per_move"] for p in steps] + [right_edge]
        ys = [p["rating"] for p in steps] + [steps[-1]["rating"]]
        ax.step(xs, ys, where="post", color="#b3b3b3", linewidth=1.5, zorder=1)

    held = sorted((p for p in points if p["kind"] == "bridge"), key=lambda p: p["nodes_per_move"])
    ours = [p for p in points if p["kind"] == "ladder"]
    free = [p for p in points if p["kind"] not in ("bridge", "ladder")]
    if len(held) > 1:
        ax.plot([p["nodes_per_move"] for p in held], [p["rating"] for p in held], color=SECOND, linewidth=2, zorder=2)
    ax.plot([p["nodes_per_move"] for p in held], [p["rating"] for p in held], linestyle="none", marker="s",
            markersize=8, markerfacecolor=SECOND, markeredgecolor=SURFACE, markeredgewidth=2, zorder=3)
    ax.plot([p["nodes_per_move"] for p in free], [p["rating"] for p in free], linestyle="none", marker="o",
            markersize=9, markerfacecolor=SERIES, markeredgecolor=SURFACE, markeredgewidth=2, zorder=4)
    ax.plot([p["nodes_per_move"] for p in ours], [p["rating"] for p in ours], linestyle="none",
            marker=LADDER_MARKER, markersize=17, markerfacecolor=LADDER, markeredgecolor=SURFACE,
            markeredgewidth=1.5, zorder=5)
    low, high = min(p["nodes_per_move"] for p in points), max(p["nodes_per_move"] for p in points)
    ax.set_xlim(low / 2.5, high * 12)                       # room on the right for the labels
    ax.set_ylim(min(p["rating"] for p in points) - 250, max(p["rating"] for p in points) + 200)
    fig.canvas.draw()
    _label(ax, fig, points)
    ax.set_xlabel("Nodes searched per move, as each player reports them (log scale)", color=MUTED, fontsize=9)
    ax.set_ylabel("Harness Elo", color=MUTED, fontsize=9)
    ax.tick_params(axis="both", which="both", colors=MUTED, labelsize=9, length=0)
    ax.grid(axis="both", which="major", color=GRID, linewidth=1)
    ax.set_axisbelow(True)
    for side in ("top", "right", "left", "bottom"):
        ax.spines[side].set_visible(False)

    height = fig.get_figheight()
    fig.subplots_adjust(left=0.09, right=0.97, top=1 - 0.95 / height, bottom=1.45 / height)
    fig.text(0.02, 1 - 0.28 / height, "Strength against search effort", color=TEXT, fontsize=13,
             fontweight="bold", va="top")
    if subtitle:
        fig.text(0.02, 1 - 0.58 / height, subtitle, color=MUTED, fontsize=9, va="top")
    keys = [Line2D([0], [0], linestyle="none", marker="o", markersize=8, markerfacecolor=SERIES,
                   markeredgecolor=SURFACE, markeredgewidth=1.5, label="Reference engine"),
            Line2D([0], [0], color=SECOND, linewidth=2, marker="s", markersize=7, markerfacecolor=SECOND,
                   markeredgecolor=SURFACE, markeredgewidth=1.5, label="Rustic Alpha 1 at a fixed depth"),
            Line2D([0], [0], color="#b3b3b3", linewidth=1.5, label="Frontier: most Elo for that search")]
    if ours:
        keys.insert(0, Line2D([0], [0], linestyle="none", marker=LADDER_MARKER, markersize=13,
                              markerfacecolor=LADDER, markeredgecolor=SURFACE, markeredgewidth=1.2,
                              label="Ladder player"))
    fig.legend(handles=keys, loc="lower left", bbox_to_anchor=(0.015, 0.62 / height), ncol=len(keys), frameon=False,
               fontsize=8.5, labelcolor=TEXT, handletextpad=0.5, columnspacing=1.2)
    if note:
        fig.text(0.02, 0.36 / height, note, color=TEXT, fontsize=8, va="bottom")
    fig.text(0.02, 0.12 / height, CAVEAT, color=MUTED, fontsize=8, va="bottom")

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, facecolor=SURFACE)
    plt.close(fig)
    return path


def build(results_dir: Path, runs: Path = RUNS) -> Path:
    """Write frontier.json and frontier.png for the run stored in `results_dir`, and return the chart's path."""
    results_dir = Path(results_dir)
    result = json.loads((results_dir / "ratings.json").read_text())
    ids = [result["run_id"]] + [other["run_id"] for other in result.get("included", [])]
    files = [runs / run_id / "games.pgn" for run_id in ids]
    missing = [str(f) for f in files if not f.exists()]
    if missing:
        raise ValueError(f"the game files are not on this machine: {', '.join(missing)}")
    points, left_out = points_of(result, effort(*files))
    if not points:
        raise ValueError("no rated player in this run reports node counts")
    (results_dir / "frontier.json").write_text(json.dumps(
        {"run_id": result["run_id"], "points": points, "no_node_counts": left_out}, indent=1) + "\n")
    games = result["games"] + sum(other["games"] for other in result.get("included", []))
    subtitle = (f"Each player's Harness Elo against its median nodes per move, over {games:,} games at "
                f"{result['time_control'].replace('+', 's+')}s.")
    note = "Node counts are each engine's own, and engines count them differently, so read across engines loosely."
    if left_out:
        note += f"\nNot shown, because they report no node counts: {', '.join(left_out)}."
    return chart(points, results_dir / "frontier.png", subtitle, note)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("results", type=Path, help="a folder in results/ that holds ratings.json")
    args = parser.parse_args(argv)
    print(f"Frontier chart: {build(args.results)}")


if __name__ == "__main__":
    main()
