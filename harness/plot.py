"""The ratings chart: one row per player, a dot for its rating and a line for the 95% interval.

A reference engine also gets a grey diamond at its published rating, so the two
scales can be compared by eye without being mixed.
"""

from __future__ import annotations

import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

SURFACE = "#ffffff"
TEXT = "#191919"
MUTED = "#666666"
GRID = "#e6e6e6"
SERIES = "#257de0"      # harness ratings
CONTEXT = "#8c8c8c"     # published ratings, shown for comparison only
LADDER = "#00b894"      # the ladder's own players, which also get their own marker
LADDER_MARKER = "*"

CAVEAT = "Harness Elo is this pool's own scale. It is not a human rating or a rating from any website."


def _number(value: float, signed: bool) -> str:
    if round(value) == 0:
        return "0"
    text = f"{value:+.0f}" if signed else f"{value:.0f}"
    return text.replace("-", "\u2212")


def interval_text(rating: float, low: float | None, high: float | None) -> str:
    """The interval as distances below and above the rating, e.g. '−40 / +38'."""
    if low is None or high is None:
        return "anchor"
    below = "no lower limit" if math.isinf(low) else _number(low - rating, signed=True)
    above = "no upper limit" if math.isinf(high) else _number(high - rating, signed=True)
    return f"{below} / {above}"


def ratings_chart(ratings: list[dict], path: Path, title: str, subtitle: str = "",
                  published: dict[str, float] | None = None, note: str = "") -> Path:
    """Draw the chart and save it as a PNG.

    `ratings` holds one dict per player with `player`, `rating`, `low` and
    `high`. `low` and `high` are None for the anchor, and infinite where that
    side of the interval could not be measured. `note` is a warning the reader
    needs with the chart, printed under it.
    """
    published = {p: v for p, v in (published or {}).items() if any(r["player"] == p for r in ratings)}
    rows = sorted(ratings, key=lambda r: r["rating"])            # weakest at the bottom
    signed = any(r["low"] is None and r["rating"] == 0 for r in rows)

    finite = [v for r in rows for v in (r["rating"], r["low"], r["high"])
              if v is not None and math.isfinite(v)] + list(published.values())
    span = max(finite) - min(finite)
    pad = max(40.0, 0.08 * span)
    x_min, x_max = min(finite) - pad, max(finite) + pad

    extra = 0.22 * len(note.splitlines())                        # room for the note's lines, in inches
    fig, ax = plt.subplots(figsize=(8.6, 1.9 + extra + 0.46 * len(rows)), dpi=200)
    fig.patch.set_facecolor(SURFACE)
    ax.set_facecolor(SURFACE)

    # The left margin grows with the longest name. The two number columns sit at fixed distances right of the plot.
    longest = max(len(r["player"]) for r in rows)
    margin_left, margin_right = max(0.2, (0.085 * longest + 0.35) / fig.get_figwidth()), 0.74
    plot_inches = fig.get_figwidth() * (margin_right - margin_left)
    rating_x, interval_x = 1 + 0.093 / plot_inches, 1 + 0.534 / plot_inches

    for y, row in enumerate(rows):
        rating, low, high = row["rating"], row["low"], row["high"]
        ours = row.get("kind") == "ladder"
        colour = LADDER if ours else SERIES
        if low is not None and high is not None:
            left = x_min if math.isinf(low) else low
            right = x_max if math.isinf(high) else high
            ax.plot([left, right], [y, y], color=colour, linewidth=2, solid_capstyle="round", zorder=2)
            if math.isinf(low):
                ax.plot([x_min], [y], marker="<", color=colour, markersize=7, zorder=3)
            if math.isinf(high):
                ax.plot([x_max], [y], marker=">", color=colour, markersize=7, zorder=3)
        if row["player"] in published and abs(published[row["player"]] - rating) >= 1:
            ax.plot([published[row["player"]]], [y], marker="D", markersize=7, markerfacecolor=SURFACE,
                    markeredgecolor=CONTEXT, markeredgewidth=1.6, linestyle="none", zorder=3)
        ax.plot([rating], [y], marker=LADDER_MARKER if ours else "o", markersize=15 if ours else 9,
                markerfacecolor=colour, markeredgecolor=SURFACE, markeredgewidth=1.5 if ours else 2,
                linestyle="none", zorder=4)
        ax.text(rating_x, y, _number(rating, signed), transform=ax.get_yaxis_transform(), ha="left", va="center",
                color=TEXT, fontsize=10, fontweight="bold")
        ax.text(interval_x, y, interval_text(rating, low, high), transform=ax.get_yaxis_transform(), ha="left",
                va="center", color=MUTED, fontsize=9)

    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([r["player"] for r in rows], color=TEXT, fontsize=10)
    ax.set_ylim(-0.7, len(rows) - 0.3)
    ax.set_xlim(x_min, x_max)
    ax.set_xlabel("Harness Elo", color=MUTED, fontsize=9)
    ax.tick_params(axis="x", colors=MUTED, labelsize=9, length=0)
    ax.tick_params(axis="y", length=0, pad=12)
    ax.grid(axis="x", color=GRID, linewidth=1)
    ax.set_axisbelow(True)
    for side in ("top", "right", "left", "bottom"):
        ax.spines[side].set_visible(False)

    ax.text(rating_x, len(rows) - 0.35, "rating", transform=ax.get_yaxis_transform(), ha="left", va="bottom",
            color=MUTED, fontsize=8)
    ax.text(interval_x, len(rows) - 0.35, "95% interval", transform=ax.get_yaxis_transform(), ha="left", va="bottom",
            color=MUTED, fontsize=8)

    fig.subplots_adjust(left=margin_left, right=margin_right, top=1 - 0.95 / fig.get_figheight(),
                        bottom=(1.0 + extra) / fig.get_figheight())
    fig.text(0.02, 1 - 0.28 / fig.get_figheight(), title, color=TEXT, fontsize=13, fontweight="bold", va="top")
    if subtitle:
        fig.text(0.02, 1 - 0.58 / fig.get_figheight(), subtitle, color=MUTED, fontsize=9, va="top")
    fig.text(0.02, 0.12 / fig.get_figheight(), CAVEAT, color=MUTED, fontsize=8, va="bottom")
    if note:
        fig.text(0.02, 0.33 / fig.get_figheight(), note, color=TEXT, fontsize=8, va="bottom", linespacing=1.5)

    keys = [Line2D([0], [0], color=SERIES, linewidth=2, marker="o", markersize=8, markerfacecolor=SERIES,
                   markeredgecolor=SURFACE, markeredgewidth=1.5, label="Harness rating, with 95% interval")]
    if any(row.get("kind") == "ladder" for row in rows):
        keys.append(Line2D([0], [0], color=LADDER, linewidth=2, marker=LADDER_MARKER, markersize=13,
                           markerfacecolor=LADDER, markeredgecolor=SURFACE, markeredgewidth=1.2,
                           label="Ladder player"))
    if published:
        keys.append(Line2D([0], [0], linestyle="none", marker="D", markersize=7, markerfacecolor=SURFACE,
                           markeredgecolor=CONTEXT, markeredgewidth=1.6, label="Published rating, for comparison"))
    if len(keys) > 1:
        fig.legend(handles=keys, loc="lower right", bbox_to_anchor=(0.985, (0.36 + extra) / fig.get_figheight()),
                   ncol=len(keys), frameon=False, fontsize=8.5, labelcolor=TEXT, handletextpad=0.5,
                   columnspacing=1.6)

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, facecolor=SURFACE)
    plt.close(fig)
    return path
