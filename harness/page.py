"""The results page: one HTML file made from the stored result of a rated run.

    uv run python -m harness.page results/<run id>

Writes `docs/index.html` and puts a copy of the run's chart next to it. The
page needs nothing but those two files, so it can be opened from disk or
served as it is. It is made from `ratings.json` alone and is never edited by
hand.
"""

from __future__ import annotations

import argparse
import json
import shutil
from html import escape
from pathlib import Path

from harness import plot
from harness.players import ROOT

SITE = ROOT / "docs"
KINDS = {"weak-anchor": "weak anchor", "bridge": "bridge player", "reference": "reference engine",
         "ladder": "ladder player"}
MINUS = "−"

STYLE = """
:root { --surface: #ffffff; --text: #191919; --muted: #666666; --line: #e6e6e6; --mark: #b3261e; }
@media (prefers-color-scheme: dark) {
  :root { --surface: #161616; --text: #ededed; --muted: #a3a3a3; --line: #333333; --mark: #ff8a80; }
}
* { box-sizing: border-box; }
body { margin: 0; background: var(--surface); color: var(--text);
       font: 16px/1.55 -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; }
main { max-width: 900px; margin: 0 auto; padding: 40px 20px 72px; }
h1 { font-size: 28px; line-height: 1.2; margin: 0 0 8px; }
h2 { font-size: 19px; margin: 44px 0 8px; }
p { margin: 8px 0; max-width: 68ch; }
.muted { color: var(--muted); }
code { font: 0.9em ui-monospace, SFMono-Regular, Menlo, monospace; }
figure { margin: 20px 0; padding: 8px; background: #ffffff; border: 1px solid var(--line); border-radius: 8px; }
figure img { display: block; width: 100%; height: auto; }
.scroll { overflow-x: auto; }
table { border-collapse: collapse; width: 100%; margin: 14px 0; font-size: 14.5px; font-variant-numeric: tabular-nums; }
th, td { padding: 7px 12px 7px 0; text-align: left; border-bottom: 1px solid var(--line); white-space: nowrap; }
th { color: var(--muted); font-weight: 500; font-size: 13px; }
th.n, td.n { text-align: right; padding-left: 12px; }
td.off { color: var(--mark); font-weight: 600; }
dl { display: grid; grid-template-columns: max-content 1fr; gap: 4px 20px; margin: 14px 0; font-size: 14.5px; }
dt { color: var(--muted); }
dd { margin: 0; }
"""


def _percent(value: float) -> str:
    return f"{value * 100:.1f}%"


def _number(value) -> float | None:
    return None if value is None else float(value)


def _duration(seconds: float) -> str:
    if seconds < 90:
        return f"{seconds:.0f} seconds"
    hours, minutes = divmod(round(seconds / 60), 60)
    return f"{hours} h {minutes:02d} min" if hours else f"{minutes} min"


def _table(head: list[tuple[str, bool]], rows: list[list[str]], marked: list[bool] | None = None) -> str:
    """An HTML table. `head` is (title, is the column numeric). Cells are already escaped."""
    out = ['<div class="scroll"><table>', "<thead><tr>"]
    out += [f'<th class="n">{escape(title)}</th>' if numeric else f"<th>{escape(title)}</th>"
            for title, numeric in head]
    out.append("</tr></thead><tbody>")
    for i, row in enumerate(rows):
        cells = []
        for j, (cell, (_, numeric)) in enumerate(zip(row, head)):
            kind = "off" if marked and marked[i] and j == len(row) - 1 else "n" if numeric else ""
            cells.append(f'<td class="{kind}">{cell}</td>' if kind else f"<td>{cell}</td>")
        out.append("<tr>" + "".join(cells) + "</tr>")
    out.append("</tbody></table></div>")
    return "\n".join(out)


def ratings_table(result: dict) -> str:
    signed = result["anchor"]["rating"] == 0
    with_published = any(r.get("published") is not None for r in result["ratings"])
    head = [("Player", False), ("Kind", False), ("Harness Elo", True), ("95% interval", True)]
    head += [("Published", True), ("Harness minus published", True)] if with_published else []
    head += [("Games", True), ("Score", True)]
    rows = []
    for r in result["ratings"]:
        published = r.get("published")
        row = [escape(r["player"]), escape(KINDS.get(r.get("kind", ""), r.get("kind", ""))),
               plot._number(r["rating"], signed),
               escape(plot.interval_text(r["rating"], _number(r["low"]), _number(r["high"])))]
        if with_published:
            row += ["" if published is None else f"{published:.0f}",
                    "" if published is None else plot._number(r["rating"] - published, signed=True)]
        rows.append(row + [f"{r['games']:,}", _percent(r["score"])])
    return _table(head, rows)


def pairings_table(result: dict) -> str:
    head = [("Pairing", False), ("Wins, draws, losses", False), ("Score", True), ("Predicted", True),
            ("Miss, in points", True), ("", False)]
    rows, marked = [], []
    for pair in result["pairs"]:
        row = [f"{escape(pair['a'])} v {escape(pair['b'])}",
               f"+{pair['wins']} ={pair['draws']} {MINUS}{pair['losses']}", _percent(pair["score"])]
        if pair["predicted"] is None:                       # one of the two is off the scale
            row += ["", "", "not on the scale"]
        else:
            miss = f"{(pair['score'] - pair['predicted']) * 100:+.1f}".replace("-", MINUS)
            row += [_percent(pair["predicted"]), miss, "further than chance allows" if pair["off"] else ""]
        rows.append(row)
        marked.append(pair["off"])
    return _table(head, rows, marked)


def details(result: dict) -> str:
    endings = ", ".join(f"{n:,} {'at the move cap' if reason == 'adjudication' else escape(reason)}"
                        for reason, n in result["endings"].items())
    items = [
        ("Games", (f"{result['games']:,} played in this run, of {result['games_planned']:,} planned"
                   if result.get("included") else
                   f"{result['games']:,} of {result['games_planned']:,} planned, in {len(result['pairs'])} pairings")
                  + (". The Games column above counts only games between rated players."
                     if result.get("off_scale") else "")),
        *([("Fitted together with", "; ".join(f"the {other['games']:,} games of run <code>{escape(other['run_id'])}</code>"
                                                for other in result["included"]))] if result.get("included") else []),
        *([("Left out", ", ".join(f"<code>{escape(player)}</code>" for player in result["left_out"])
                        + ". Retired from the pool, so the earlier games with them are not in the fit.")]
          if result.get("left_out") else []),
        ("Time control", f"{escape(result['time_control'].replace('+', ' seconds plus '))} seconds a move, "
                         f"one thread each"),
        ("Openings", f"{result['openings']} for each pairing from <code>{escape(result['book'])}</code>, "
                     f"each played twice with the colours swapped"),
        ("Move cap", f"a game is called a draw after {result['max_moves']} moves. "
                     f"No game is stopped on an evaluation."),
        ("Endings", endings),
        ("Forfeits", forfeits(result)),
        ("Scale", f"fixed by <code>{escape(result['anchor']['player'])}</code> at "
                  f"{result['anchor']['rating']:.0f}"),
        ("Machine", f"<code>{escape(result['machine'])}</code>, {result['concurrency']} games at a time, "
                    f"{_duration(result['seconds'])} of play"),
        ("Run", f"<code>{escape(result['run_id'])}</code> at commit <code>{escape(result['commit'])}</code>"
                + (f", fitted at commit <code>{escape(result['fit_commit'])}</code>"
                   if result.get("fit_commit") not in (None, result["commit"]) else "")),
    ]
    return "<dl>" + "".join(f"<dt>{escape(k)}</dt><dd>{v}</dd>" for k, v in items) + "</dl>"


def forfeits(result: dict) -> str:
    """How many games ended in a forfeit, and who lost them."""
    if not result["forfeits"]:
        return "0 (losses on time, illegal moves and crashes)"
    words = {"time forfeit": "on time", "illegal move": "by an illegal move", "abandoned": "by crashing or leaving"}
    who = "; ".join(f"<code>{escape(player)}</code> " + ", ".join(f"{n} {words.get(r, escape(r))}"
                                                                    for r, n in reasons.items())
                    for player, reasons in result.get("forfeits_by_player", {}).items())
    return f"{result['forfeits']:,}, each counted as a loss" + (f": {who}" if who else "")


def off_scale(result: dict) -> str:
    """A paragraph on the players that could not be put on the scale, or nothing."""
    found = result.get("off_scale") or {}
    if not found:
        return ""
    def names(players):
        coded = [f"<code>{escape(p)}</code>" for p in players]
        return coded[0] if len(coded) == 1 else ", ".join(coded[:-1]) + " and " + coded[-1]
    parts = []
    if found.get("below"):
        parts.append(f"{names(found['below'])} took no point off a rated player, so they sit below the scale by a "
                     f"gap whose size cannot be measured.")
    if found.get("above"):
        parts.append(f"{names(found['above'])} dropped no point to a rated player, so they sit above the scale by a "
                     f"gap whose size cannot be measured.")
    if found.get("apart"):
        parts.append(f"{names(found['apart'])} have no chain of results that links them to the rated players.")
    return ("<p><strong>Not on the scale.</strong> " + " ".join(parts) + " A rating needs points traded in both "
            "directions. Putting these players on the scale takes a bridge: players of a strength in between.</p>")


def frontier_section(image: str | None) -> str:
    """The section with the frontier chart, when the run has one."""
    if not image:
        return ""
    return f"""
<h2>Strength against search effort</h2>
<p>A first frontier. Each player's Harness Elo is set against the positions it looks at per move, as it reports
them itself. The grey staircase joins the players that no other player beats with less search. Later stages add
the other costs: training compute and model size.</p>
<figure><img src="{escape(image)}" alt="Chart of Harness Elo against nodes searched per move, with the frontier"></figure>
"""


def render(result: dict, chart: str = "ratings.png", frontier: str | None = None) -> str:
    """The page as HTML text. `chart` and `frontier` are paths of chart images, relative to the page."""
    checked = [pair for pair in result["pairs"] if pair["predicted"] is not None]
    off = sum(1 for pair in checked if pair["off"])
    total = len(checked)
    verdict = (f"None of the {total} pairings is marked." if not off else
               f"{off} of {total} pairings {'is' if off == 1 else 'are'} marked. About 1 in 20 would be by chance.")
    has_published = any(r.get("published") is not None for r in result["ratings"])
    published = ("" if not has_published else
                 "<p>The published ratings are from the CCRL Blitz list for one CPU, which uses a slower time "
                 "control than this harness. They are shown for comparison and are never mixed into the fit, "
                 "except that one reference engine fixes where the scale sits.</p>")
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Chess ladder: results</title>
<style>{STYLE}</style>
</head>
<body>
<main>
<h1>Chess ladder: results</h1>
<p>One chess player per method, all rated on one harness. This page is generated from the stored result of
run <code>{escape(result['run_id'])}</code>, which started {escape(result['started'][:10])}.</p>

<h2>Ratings</h2>
<figure><img src="{escape(chart)}" alt="Chart of each player's Harness Elo with its 95% interval"></figure>
{ratings_table(result)}
{off_scale(result)}
<p>Harness Elo is this pool's own scale. It is not a human rating or a rating from any website. A 95% interval is the range a rating would plausibly fall in if the match were played again. It comes from
refitting {result.get('resamples', 1000):,} resampled copies of the results, where the unit resampled is an
opening pair: the two games two players played from one opening.</p>
{published}

<h2>Fit check</h2>
<p>The fit gives each player one number, chosen so that every player's expected total score equals its actual
total. It does not promise to match any single pairing. This table sets what the ratings predict for each
pairing next to what happened. A pairing is marked when its score is more than two standard errors from the
prediction. {verdict}</p>
{pairings_table(result)}
{frontier_section(frontier)}
<h2>How the games were played</h2>
{details(result)}
</main>
</body>
</html>
"""


def build(results_dir: Path, site: Path = SITE) -> Path:
    """Write the page for the run stored in `results_dir`, and return the page's path."""
    result = json.loads((Path(results_dir) / "ratings.json").read_text())
    if not result["rated"]:
        raise ValueError(f"{results_dir} holds a run that could not be rated, so there is nothing to show")
    if "predicted" not in result["pairs"][0]:
        raise ValueError(f"{results_dir} was stored before the fit check existed")
    site.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(Path(results_dir) / "ratings.png", site / "ratings.png")
    has_frontier = (Path(results_dir) / "frontier.png").exists()
    if has_frontier:
        shutil.copyfile(Path(results_dir) / "frontier.png", site / "frontier.png")
    out = site / "index.html"
    out.write_text(render(result, frontier="frontier.png" if has_frontier else None))
    return out


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("results", type=Path, help="a folder in results/ that holds ratings.json and ratings.png")
    args = parser.parse_args(argv)
    print(f"Results page: {build(args.results)}")


if __name__ == "__main__":
    main()
