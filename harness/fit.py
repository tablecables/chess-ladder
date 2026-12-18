"""Ratings from game results: one joint fit over a pool of players.

The model is the plain Elo curve. A player rated `gap` points above another is
expected to score 1 / (1 + 10 ** (-gap / 400)). A draw counts as half a win and
half a loss, and White gets no advantage, because every opening is played once
with each colour. The ratings are the ones that make every player's expected
score equal its actual score, which is the maximum-likelihood fit.

The fit is our own (`fit`). It is checked in the tests against the hand-written
Stage 0 kernel and against Ordo, an outside rating tool. This module decides
first whether the results can be rated at all, and refuses when they cannot.
The intervals come from refitting many resampled copies of the results, where
the unit that gets resampled is an opening pair: the two games two players
played from the same opening.
"""

from __future__ import annotations

import csv
import math
import random
import re
import subprocess
import tempfile
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

from harness.players import ROOT

ORDO = ROOT / "tools" / "bin" / "ordo"    # used only to cross-check our own fit in the tests
# Ordo's own default scale is slightly off the standard Elo curve (it puts a 76%
# score at 202 points). This value puts it at 400 * log10(0.76 / 0.24), which
# makes Ordo reproduce the standard curve exactly.
ORDO_SCALE = 400 * math.log10(0.76 / 0.24)
SCORES = {"1-0": 1.0, "0-1": 0.0, "1/2-1/2": 0.5}


@dataclass(frozen=True)
class Game:
    white: str
    black: str
    score: float            # White's score: 1, 0.5 or 0
    round: str = ""         # games that share a round and a pair of players used the same opening
    termination: str = ""


@dataclass(frozen=True)
class Rating:
    player: str
    rating: float
    low: float | None       # 95% interval against the anchor. None for the anchor itself.
    high: float | None      # -inf or inf means that side of the interval cannot be measured.
    games: int
    points: float


class Unrateable(Exception):
    """The results do not pin down a rating for every player."""

    def __init__(self, problems: list[str]):
        super().__init__("; ".join(problems))
        self.problems = problems


def read_games(*paths: Path) -> list[Game]:
    """Games from PGN files, read from the headers alone. Unfinished games are left out."""
    header = re.compile(r'^\[(\w+) "(.*)"\]\s*$')
    games: list[Game] = []

    def keep(tags: dict[str, str]) -> None:
        if tags.get("Result") in SCORES and "White" in tags and "Black" in tags:
            games.append(Game(tags["White"], tags["Black"], SCORES[tags["Result"]],
                              tags.get("Round", ""), tags.get("Termination", "")))

    for path in paths:
        tags: dict[str, str] = {}
        in_moves = False
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                match = header.match(line)
                if match:
                    key, value = match.groups()
                    if in_moves or key in tags:         # a header after moves, or a repeated one, starts a new game
                        keep(tags)
                        tags, in_moves = {}, False
                    tags[key] = value
                elif line.strip():
                    in_moves = True
        keep(tags)
    return games


def _groups(players: list[str], edges: dict[str, set[str]]) -> list[list[str]]:
    """Strongly connected groups of a directed graph, each sorted, in a stable order."""
    order, seen = [], set()

    def visit(node, graph, out):
        stack = [(node, iter(sorted(graph[node])))]
        seen.add(node)
        while stack:
            current, neighbours = stack[-1]
            for nxt in neighbours:
                if nxt not in seen:
                    seen.add(nxt)
                    stack.append((nxt, iter(sorted(graph[nxt]))))
                    break
            else:
                out.append(current)
                stack.pop()

    for p in players:
        if p not in seen:
            visit(p, edges, order)
    reverse: dict[str, set[str]] = {p: set() for p in players}
    for a, targets in edges.items():
        for b in targets:
            reverse[b].add(a)
    seen, groups = set(), []
    for p in reversed(order):
        if p not in seen:
            group: list[str] = []
            visit(p, reverse, group)
            groups.append(sorted(group))
    return groups


def problems(games: list[Game]) -> list[str]:
    """Reasons these results cannot be rated. An empty list means they can.

    Two things are needed. Every player must be linked to every other through
    games. And no group of players may have a clean sweep over the rest: a
    player who never drops a point has no upper limit on its rating, and one
    who never scores has no lower limit.
    """
    players = sorted({name for g in games for name in (g.white, g.black)})
    if len(players) < 2:
        return ["there are fewer than two players"]
    met: dict[str, set[str]] = {p: set() for p in players}
    took_points_from: dict[str, set[str]] = {p: set() for p in players}
    for g in games:
        met[g.white].add(g.black)
        met[g.black].add(g.white)
        if g.score > 0:
            took_points_from[g.white].add(g.black)
        if g.score < 1:
            took_points_from[g.black].add(g.white)

    linked = _groups(players, met)
    if len(linked) > 1:
        return ["no games link these groups: " + " | ".join(", ".join(group) for group in sorted(linked))]
    separated = _groups(players, took_points_from)
    if len(separated) > 1:
        return ["some players never took a point off others, so the gaps between these groups "
                "have no measurable size: " + " | ".join(", ".join(group) for group in separated)]
    return []


def _took_points_from(games: list[Game]) -> dict[str, set[str]]:
    edges: dict[str, set[str]] = defaultdict(set)
    for g in games:
        edges[g.white], edges[g.black]          # make sure both players have an entry
        if g.score > 0:
            edges[g.white].add(g.black)
        if g.score < 1:
            edges[g.black].add(g.white)
    return edges


def _reachable(start: str, edges: dict[str, set[str]]) -> set[str]:
    seen, todo = {start}, [start]
    while todo:
        for nxt in edges[todo.pop()]:
            if nxt not in seen:
                seen.add(nxt)
                todo.append(nxt)
    return seen


def on_the_scale(games: list[Game], anchor: str) -> dict[str, list[str]]:
    """Which players can be rated against the anchor, and where the rest stand.

    `rated` holds the anchor and every player it trades points with, directly
    or through others: their gaps to the anchor can be measured. `below` holds
    players the rated ones took points from without ever giving one back, and
    `above` the reverse: the direction of the gap is known and its size is
    not. `apart` holds players with no chain of results to the anchor at all.
    """
    edges = _took_points_from(games)
    reverse: dict[str, set[str]] = defaultdict(set)
    for a, targets in edges.items():
        for b in targets:
            reverse[b].add(a)
    below, above = _reachable(anchor, edges), _reachable(anchor, reverse)
    players = set(edges)
    return {"rated": sorted(below & above), "below": sorted(below - above), "above": sorted(above - below),
            "apart": sorted(players - below - above)}


def fit(games: list[Game], anchor: str, anchor_rating: float = 0.0,
        tolerance: float = 1e-9, max_rounds: int = 10_000) -> dict[str, float]:
    """Maximum-likelihood ratings for results that can be rated, with the anchor fixed at `anchor_rating`.

    The games are first added up per pair of players, since only the totals
    matter. Then, round after round and one player at a time, the player's
    rating is moved to where its expected total would match its actual total if
    the curve were a straight line at that point (a Newton step). The stretch
    of curve is short, so a few rounds settle it. It stops when every player's
    expected total is within `tolerance` points of its actual total.
    """
    played: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))     # games against each opponent
    points: dict[str, float] = defaultdict(float)                                 # actual total
    for g in games:
        played[g.white][g.black] += 1
        played[g.black][g.white] += 1
        points[g.white] += g.score
        points[g.black] += 1 - g.score
    ratings = {player: 0.0 for player in played}
    slope = math.log(10) / 400              # an expected score e changes by slope * e * (1 - e) per rating point
    for _ in range(max_rounds):
        worst = 0.0
        for player, opponents in played.items():
            expected = curvature = 0.0
            for opponent, count in opponents.items():
                e = 1 / (1 + 10 ** ((ratings[opponent] - ratings[player]) / 400))
                expected += count * e
                curvature += count * e * (1 - e) * slope
            miss = points[player] - expected
            worst = max(worst, abs(miss))
            ratings[player] += max(-400.0, min(400.0, miss / curvature))
        if worst < tolerance:
            shift = anchor_rating - ratings[anchor]
            return {player: rating + shift for player, rating in ratings.items()}
    raise RuntimeError(f"the rating fit did not settle in {max_rounds} rounds")


def ordo_fit(games: list[Game], anchor: str, anchor_rating: float = 0.0, ordo: Path = ORDO) -> dict[str, float]:
    """The same fit done by Ordo, an outside rating tool. Used to cross-check `fit` in the tests."""
    results = {1.0: "1-0", 0.0: "0-1", 0.5: "1/2-1/2"}
    with tempfile.TemporaryDirectory() as tmp:
        pgn, out = Path(tmp) / "games.pgn", Path(tmp) / "ratings.csv"
        with open(pgn, "w") as f:
            for g in games:
                r = results[g.score]
                f.write(f'[White "{g.white}"]\n[Black "{g.black}"]\n[Result "{r}"]\n\n{r}\n\n')
        command = [str(ordo), "-q", "-p", str(pgn), "-c", str(out), "-A", anchor, "-a", str(anchor_rating),
                   "-z", repr(ORDO_SCALE), "-N", "4"]
        done = subprocess.run(command, capture_output=True, text=True, timeout=120)
        if done.returncode != 0 or not out.exists():
            raise RuntimeError(f"ordo failed: {done.stdout[-400:]} {done.stderr[-400:]}")
        with open(out, newline="") as f:
            return {row["PLAYER"]: float(row["RATING"]) for row in csv.DictReader(f)}


def _resample_fit(games: list[Game], anchor: str, anchor_rating: float) -> dict[str, float]:
    """Ratings for one resampled copy of the results.

    A resample can lose the few results that linked two groups. The gap to such
    a player is then unbounded: inf if nothing took a point off it, -inf if it
    took a point off nobody, and nan if neither can be said.
    """
    edges = _took_points_from(games)
    below = _reachable(anchor, edges)                                   # the anchor's side took points from these
    reverse: dict[str, set[str]] = defaultdict(set)
    for a, targets in edges.items():
        for b in targets:
            reverse[b].add(a)
    above = _reachable(anchor, reverse)                                 # these took points from the anchor's side
    level = below & above
    ratings = {}
    for player in edges:
        if player in level:
            continue
        ratings[player] = -math.inf if player in below else math.inf if player in above else math.nan
    ratings[anchor] = anchor_rating
    if len(level) > 1:
        inside = [g for g in games if g.white in level and g.black in level]
        ratings.update(fit(inside, anchor, anchor_rating))
    return ratings


def _percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, max(0, math.ceil(fraction * len(ordered)) - 1))]


def rate(games: list[Game], anchor: str, anchor_rating: float = 0.0, resamples: int = 1000,
         seed: int = 0) -> list[Rating]:
    """Fit ratings for every player, with the anchor fixed at `anchor_rating`.

    Returns the players strongest first, each with a 95% interval from
    `resamples` refits of resampled opening pairs. Raises Unrateable when the
    results do not pin the ratings down.
    """
    found = problems(games)
    if found:
        raise Unrateable(found)
    names = sorted({name for g in games for name in (g.white, g.black)})
    if anchor not in names:
        raise ValueError(f"the anchor {anchor!r} played no games")

    # The unit of resampling: the games two players played from one opening.
    units: dict[tuple[str, str], dict[str, list[Game]]] = defaultdict(lambda: defaultdict(list))
    for i, g in enumerate(games):
        units[tuple(sorted((g.white, g.black)))][g.round or f"single-{i}"].append(g)
    rng = random.Random(seed)
    refits = []
    for _ in range(resamples):
        copy: list[Game] = []
        for pair in sorted(units):
            pool = list(units[pair].values())
            for _ in pool:
                copy.extend(rng.choice(pool))
        refits.append(_resample_fit(copy, anchor, anchor_rating))

    fitted = fit(games, anchor, anchor_rating)
    played, points = Counter(), Counter()
    for g in games:
        played[g.white] += 1
        played[g.black] += 1
        points[g.white] += g.score
        points[g.black] += 1 - g.score
    ratings = []
    for player in names:
        low = high = None
        if player != anchor and refits:
            values = [refit[player] for refit in refits]
            low = _percentile([-math.inf if math.isnan(v) else v for v in values], 0.025)
            high = _percentile([math.inf if math.isnan(v) else v for v in values], 0.975)
        ratings.append(Rating(player=player, rating=fitted[player], low=low, high=high,
                              games=played[player], points=points[player]))
    return sorted(ratings, key=lambda r: -r.rating)


def head_to_head(games: list[Game]) -> list[dict]:
    """For each pair of players: wins, draws and losses, and the five-way count over opening pairs.

    The five-way (pentanomial) count is how many opening pairs gave the first
    player 0, 0.5, 1, 1.5 or 2 points out of 2. Games without a partner are
    counted in the wins, draws and losses only.
    """
    by_pair: dict[tuple[str, str], list[Game]] = defaultdict(list)
    for g in games:
        by_pair[tuple(sorted((g.white, g.black)))].append(g)
    table = []
    for (a, b), played in sorted(by_pair.items()):
        scores = [g.score if g.white == a else 1 - g.score for g in played]
        tally = Counter(scores)
        rounds: dict[str, list[float]] = defaultdict(list)
        for g, s in zip(played, scores):
            rounds[g.round].append(s)
        penta = [0, 0, 0, 0, 0]
        for pair_scores in rounds.values():
            if len(pair_scores) == 2:
                penta[int(round(sum(pair_scores) * 2))] += 1
        table.append({"a": a, "b": b, "games": len(played), "wins": tally[1.0], "draws": tally[0.5],
                      "losses": tally[0.0], "score": sum(scores) / len(scores), "pentanomial": penta})
    return table


def fit_check(games: list[Game], ratings: dict[str, float], limit: float = 2.0) -> list[dict]:
    """How well the ratings match the result of each pairing on its own.

    A fit makes every player's expected total equal its actual total. It does
    not promise to match any single pairing, and when the players are not
    well described by one number each, it cannot. For each pair of players
    this gives the score that happened, the score the ratings predict, and the
    standard error the score would have if the prediction were right.

    That standard error comes from one fact: a game's score, with average p
    and a share d of draws, has variance p * (1 - p) - d / 4. The share of
    draws is the one seen, capped at 2 * min(p, 1 - p), the most the prediction
    allows. A pairing is marked `off` when its score is more than `limit`
    standard errors from the prediction.

    The check is lenient, because the ratings were fitted to these same games
    and so already lean towards them. Where the pairings form no loop, as with
    two players or a chain, the fit matches every pairing exactly and nothing
    can be marked.
    """
    table = []
    for row in head_to_head(games):
        predicted = 1 / (1 + 10 ** ((ratings[row["b"]] - ratings[row["a"]]) / 400))
        draws = min(row["draws"] / row["games"], 2 * min(predicted, 1 - predicted))
        variance = predicted * (1 - predicted) - draws / 4
        error = math.sqrt(max(variance, 0.0) / row["games"])
        miss = row["score"] - predicted
        table.append({"a": row["a"], "b": row["b"], "predicted": predicted, "standard_error": error,
                      "off": abs(miss) > limit * error + 1e-9})
    return table
