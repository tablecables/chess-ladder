import json
import sys

import pytest

from harness import match, run
from harness.players import Player

RANDOM = (sys.executable, "-m", "anchors.random_player")


def result_with(ratings, rated=True, problems=()):
    return {"games": 100, "games_planned": 100, "seconds": 12.4, "forfeits": 0,
            "endings": {"adjudication": 30, "normal": 70}, "anchor": {"player": "b", "rating": 0.0},
            "pairs": [{"a": "a", "b": "b", "games": 100, "wins": 40, "draws": 50, "losses": 10, "score": 0.65,
                       "pentanomial": [0, 5, 20, 20, 5]}],
            "rated": rated, "problems": list(problems), "ratings": ratings}


def test_anchor_defaults_to_the_first_player_at_zero():
    m = match.Match("m", "0", ("a", "b"), 1)
    players = [Player("a", "ladder", ("x",)), Player("b", "ladder", ("x",))]
    assert run.anchor_of(m, players) == ("a", 0.0)


def test_anchor_uses_a_published_rating_unless_the_match_sets_one():
    players = [Player("a", "ladder", ("x",)), Player("b", "reference", ("x",), published={"list": "L", "rating": 2296})]
    assert run.anchor_of(match.Match("m", "0", ("a", "b"), 1, anchor="b"), players) == ("b", 2296.0)
    assert run.anchor_of(match.Match("m", "0", ("a", "b"), 1, anchor="b", anchor_rating=0), players) == ("b", 0.0)


def test_summary_shows_the_table_and_how_games_ended():
    text = run.summary(result_with([
        {"player": "a", "rating": 107.5, "low": 60.2, "high": "inf", "games": 100, "points": 65.0, "score": 0.65},
        {"player": "b", "rating": 0.0, "low": None, "high": None, "games": 100, "points": 35.0, "score": 0.35}]))
    assert "100 of 100 games in 12s. Endings: 30 move cap, 70 normal. Forfeits: 0." in text
    assert "a v b: +40 =50 -10 (65.0%), opening pairs by points 0 to 2: [0, 5, 20, 20, 5]" in text
    rows = [line.split() for line in text.splitlines()[-3:]]
    assert rows[0] == ["Player", "Rating", "95%", "interval", "Games", "Score"]
    assert rows[1] == ["a", "+108", "\u221247", "/", "no", "upper", "limit", "100", "65.0%"]
    assert rows[2] == ["b", "0", "anchor", "100", "35.0%"]


def test_summary_says_when_a_match_could_not_be_rated():
    text = run.summary(result_with([], rated=False, problems=["a never dropped a point."]))
    assert text.splitlines()[-1] == "NOT RATED: a never dropped a point."


def test_ledger_result_is_brief():
    rated = result_with([
        {"player": "a", "rating": 107.5, "low": 60.2, "high": "inf", "games": 100, "points": 65.0, "score": 0.65},
        {"player": "b", "rating": 0.0, "low": None, "high": None, "games": 100, "points": 35.0, "score": 0.35}])
    assert run.ledger_result(rated) == {"games": 100, "forfeits": 0,
                                        "ratings": {"a": [108, 60, "inf"], "b": [0, None, None]}}
    unrated = result_with([], rated=False, problems=["x"])
    assert run.ledger_result(unrated) == {"games": 100, "forfeits": 0, "not_rated": ["x"]}


@pytest.mark.skipif(not (match.FASTCHESS.exists() and run.fit.ORDO.exists()),
                    reason="fastchess and Ordo are not installed; run scripts/setup_tools.sh")
def test_a_whole_run_between_two_random_players(tmp_path):
    m = match.Match(name="tiny", stage="0", players=("random-a", "random-b"), openings=3, max_moves=60)
    players = [Player("random-a", "weak-anchor", RANDOM), Player("random-b", "weak-anchor", RANDOM)]
    lines = []
    result = run.execute(m, players, "test-run", tmp_path / "runs", tmp_path / "results", concurrency=2,
                         commit="abc1234", resamples=50, report=lines.append)
    assert lines[0] == "[tiny] all 2 players passed the smoke test"
    assert result["games"] == 6 == result["games_planned"] and result["forfeits"] == 0
    assert result["anchor"] == {"player": "random-a", "rating": 0.0}
    assert sum(result["endings"].values()) == 6
    assert result["pairs"][0]["games"] == 6 and sum(result["pairs"][0]["pentanomial"]) == 3
    saved = json.loads((tmp_path / "results" / "ratings.json").read_text())
    assert saved == result
    assert (tmp_path / "runs" / "games.pgn").exists()
    if result["rated"]:
        assert {r["player"] for r in result["ratings"]} == {"random-a", "random-b"}
        assert (tmp_path / "results" / "ratings.png").stat().st_size > 10_000
    else:
        assert result["problems"] and not (tmp_path / "results" / "ratings.png").exists()


def test_a_player_that_fails_the_smoke_test_stops_the_run(tmp_path):
    m = match.Match(name="tiny", stage="0", players=("random-a", "ghost"), openings=1)
    players = [Player("random-a", "weak-anchor", RANDOM), Player("ghost", "ladder", (str(tmp_path / "missing"),))]
    with pytest.raises(run.PlayersFailed, match="ghost: did not start"):
        run.execute(m, players, "test-run", tmp_path / "runs", tmp_path / "results", concurrency=1)
    assert not (tmp_path / "runs").exists()
