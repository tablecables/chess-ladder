import json
import sys

import pytest

from harness import match, run
from harness.players import Player

RANDOM = (sys.executable, "-m", "anchors.random_player")


def result_with(ratings, rated=True, problems=(), off=False):
    return {"games": 100, "games_planned": 100, "seconds": 12.4, "forfeits": 0,
            "endings": {"adjudication": 30, "normal": 70}, "anchor": {"player": "b", "rating": 0.0},
            "pairs": [{"a": "a", "b": "b", "games": 100, "wins": 40, "draws": 50, "losses": 10, "score": 0.65,
                       "pentanomial": [0, 5, 20, 20, 5], **({"predicted": 0.6012, "standard_error": 0.03,
                                                              "off": off} if rated else {})}],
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
    rows = [line.split() for line in text.splitlines()]
    assert rows[2] == ["Player", "Rating", "95%", "interval", "Games", "Score"]
    assert rows[3] == ["a", "+108", "\u221247", "/", "no", "upper", "limit", "100", "65.0%"]
    assert rows[4] == ["b", "0", "anchor", "100", "35.0%"]
    assert rows[6] == ["Pairing", "Result", "Score", "Predicted", "Miss"]
    assert rows[7] == ["a", "v", "b", "+40", "=50", "-10", "65.0%", "60.1%", "+4.9"]
    assert len(rows) == 8                                   # nothing is said when no pairing is off


def test_summary_marks_pairings_the_ratings_miss():
    text = run.summary(result_with([
        {"player": "a", "rating": 107.5, "low": 60.2, "high": 150.0, "games": 100, "points": 65.0, "score": 0.65},
        {"player": "b", "rating": 0.0, "low": None, "high": None, "games": 100, "points": 35.0, "score": 0.35}],
        off=True))
    lines = text.splitlines()
    assert lines[-3].split()[-1] == "off"
    assert lines[-1] == ("Fit check: 1 of 1 pairings ended more than two standard errors from these ratings. "
                         "About 1 in 20 does that by chance.")


def test_summary_says_when_a_match_could_not_be_rated():
    text = run.summary(result_with([], rated=False, problems=["a never dropped a point."]))
    assert text.splitlines()[-1] == "NOT RATED: a never dropped a point."
    assert ["a", "v", "b", "+40", "=50", "-10", "65.0%"] in [line.split() for line in text.splitlines()]
    assert "Predicted" not in text


def test_ledger_result_is_brief():
    rated = result_with([
        {"player": "a", "rating": 107.5, "low": 60.2, "high": "inf", "games": 100, "points": 65.0, "score": 0.65},
        {"player": "b", "rating": 0.0, "low": None, "high": None, "games": 100, "points": 35.0, "score": 0.35}])
    assert run.ledger_result(rated) == {"games": 100, "forfeits": 0,
                                        "ratings": {"a": [108, 60, "inf"], "b": [0, None, None]}}
    unrated = result_with([], rated=False, problems=["x"])
    assert run.ledger_result(unrated) == {"games": 100, "forfeits": 0, "not_rated": ["x"]}


@pytest.mark.skipif(not match.FASTCHESS.exists(), reason="fastchess is not installed; run scripts/setup_tools.sh")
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
    assert (tmp_path / "runs" / "pairings" / "random-a-v-random-b.pgn").exists()
    if result["rated"]:
        assert {r["player"] for r in result["ratings"]} == {"random-a", "random-b"}
        assert {r["kind"] for r in result["ratings"]} == {"weak-anchor"}
        assert result["pairs"][0]["predicted"] == pytest.approx(result["pairs"][0]["score"], abs=1e-3)
        assert result["pairs"][0]["off"] is False
        assert (tmp_path / "results" / "ratings.png").stat().st_size > 10_000
    else:
        assert result["problems"] and not (tmp_path / "results" / "ratings.png").exists()


def test_a_player_that_fails_the_smoke_test_stops_the_run(tmp_path):
    m = match.Match(name="tiny", stage="0", players=("random-a", "ghost"), openings=1)
    players = [Player("random-a", "weak-anchor", RANDOM), Player("ghost", "ladder", (str(tmp_path / "missing"),))]
    with pytest.raises(run.PlayersFailed, match="ghost: did not start"):
        run.execute(m, players, "test-run", tmp_path / "runs", tmp_path / "results", concurrency=1)
    assert not (tmp_path / "runs").exists()


def test_pairings_are_listed_strongest_first_with_the_stronger_player_named_first():
    pairs = [{"a": "a", "b": "b", "games": 10, "wins": 2, "draws": 2, "losses": 6, "score": 0.3,
              "pentanomial": [2, 1, 1, 1, 0], "predicted": 0.25},
             {"a": "a", "b": "c", "games": 10, "wins": 7, "draws": 2, "losses": 1, "score": 0.8,
              "pentanomial": [0, 0, 1, 2, 2], "predicted": 0.75},
             {"a": "b", "b": "c", "games": 10, "wins": 9, "draws": 1, "losses": 0, "score": 0.95,
              "pentanomial": [0, 0, 0, 1, 4], "predicted": 0.9}]
    turned = run.strongest_first(pairs, {"a": 100.0, "b": 300.0, "c": 0.0})
    assert [(p["a"], p["b"]) for p in turned] == [("b", "a"), ("b", "c"), ("a", "c")]
    first = turned[0]
    assert (first["wins"], first["draws"], first["losses"]) == (6, 2, 2)
    assert first["score"] == pytest.approx(0.7) and first["predicted"] == pytest.approx(0.75)
    assert first["pentanomial"] == [0, 1, 1, 1, 2]
    assert turned[1] == pairs[2] and turned[2] == pairs[1]


def test_the_commit_is_marked_dirty_only_for_changes_outside_the_learners_files(tmp_path):
    import subprocess

    def git(*args):
        subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
                       check=True, capture_output=True)
    for name in ("harness/fit.py", "learning/stage0.jsonl", "kernels/stage0_elo.py"):
        (tmp_path / name).parent.mkdir(exist_ok=True)
        (tmp_path / name).write_text("one\n")
    git("init", "-q")
    git("add", ".")
    git("commit", "-q", "-m", "first")
    clean = run.git_commit(tmp_path)
    assert clean and not clean.endswith("-dirty")
    (tmp_path / "learning/stage0.jsonl").write_text("two\n")
    (tmp_path / "kernels/stage0_elo.py").write_text("two\n")
    (tmp_path / "ledger.jsonl").write_text("an event\n")               # what a run writes is not code either
    (tmp_path / "results").mkdir()
    (tmp_path / "results/ratings.json").write_text("{}\n")
    assert run.git_commit(tmp_path) == clean
    (tmp_path / "harness/fit.py").write_text("two\n")
    assert run.git_commit(tmp_path) == clean + "-dirty"


# ---- a pool that the anchor's scale does not fully reach ---------------------------

def split_pool():
    """Two engines that trade points, and two weak players that lost every game to them."""
    from harness.test_fit import series
    return (series("engine-a", "engine-b", 60, 20, 20) + series("engine-a", "weak-x", 10, 0, 0)
            + series("engine-b", "weak-x", 10, 0, 0) + series("engine-b", "weak-y", 10, 0, 0)
            + series("weak-x", "weak-y", 5, 4, 1))


def test_players_who_were_swept_are_listed_off_the_scale_and_the_rest_are_rated():
    part = run.rated_part(split_pool(), "engine-b", 2000.0, {"engine-a": "reference"}, {"engine-a": 2200.0},
                          resamples=20)
    assert part["rated"] and part["off_scale"] == {"below": ["weak-x", "weak-y"]}
    assert len(part["problems"]) == 1 and "never took a point" in part["problems"][0]
    assert [r["player"] for r in part["ratings"]] == ["engine-a", "engine-b"]
    top = part["ratings"][0]
    assert top["games"] == 100 and top["rating"] > 2000 and top["published"] == 2200.0 and top["kind"] == "reference"
    pairs = {(p["a"], p["b"]): p for p in part["pairs"]}
    assert list(pairs) == [("engine-a", "engine-b"), ("engine-a", "weak-x"), ("engine-b", "weak-x"),
                           ("engine-b", "weak-y"), ("weak-x", "weak-y")]
    assert pairs["engine-a", "engine-b"]["predicted"] == pytest.approx(0.7, abs=1e-3)
    for names in (("engine-a", "weak-x"), ("engine-b", "weak-y"), ("weak-x", "weak-y")):
        assert pairs[names]["predicted"] is None and pairs[names]["off"] is False
    assert pairs["engine-a", "weak-x"]["score"] == 1.0


def test_nothing_is_rated_when_the_anchor_trades_points_with_nobody():
    part = run.rated_part(split_pool(), "weak-x", 0.0, {}, {}, resamples=0)
    assert part["rated"]                                    # weak-x and weak-y trade points with each other
    assert part["off_scale"] == {"above": ["engine-a", "engine-b"]}
    from harness.test_fit import series
    alone = run.rated_part(series("a", "b", 10, 0, 0), "b", 0.0, {}, {}, resamples=0)
    assert not alone["rated"] and alone["ratings"] == [] and alone["problems"]


def test_the_summary_and_the_ledger_say_who_is_off_the_scale():
    part = run.rated_part(split_pool(), "engine-b", 2000.0, {}, {}, resamples=20)
    result = {"games": 134, "games_planned": 134, "seconds": 60.0, "forfeits": 3, "endings": {"normal": 131, "abandoned": 3},
              "forfeits_by_player": {"engine-a": {"abandoned": 2, "time forfeit": 1}},
              "anchor": {"player": "engine-b", "rating": 2000.0}, **part}
    text = run.summary(result)
    assert "  engine-a forfeited: 2 by crashing or leaving, 1 on time" in text
    assert "NOT RATED" not in text
    assert ("Below this scale by a gap that cannot be measured: weak-x and weak-y, who took no point off a rated "
            "player.") in text
    assert ["engine-a", "v", "weak-x", "+10", "=0", "-0", "100.0%"] in [line.split() for line in text.splitlines()]
    assert run.ledger_result(result)["off_scale"] == {"below": ["weak-x", "weak-y"]}
    assert set(run.ledger_result(result)["ratings"]) == {"engine-a", "engine-b"}


def test_forfeits_are_counted_against_the_player_who_lost_them():
    from harness.fit import Game
    games = [Game("a", "b", 1.0, "1", "abandoned"), Game("b", "a", 1.0, "1", "time forfeit"),
             Game("a", "b", 0.0, "2", "time forfeit"), Game("a", "b", 1.0, "3", "normal")]
    assert run.forfeits_by_player(games) == {"a": {"time forfeit": 2}, "b": {"abandoned": 1}}


def test_the_fit_note_counts_only_pairings_that_have_a_prediction():
    pairs = [{"predicted": 0.6, "off": True}, {"predicted": 0.5, "off": False}, {"predicted": None, "off": False}]
    assert run.fit_note(pairs).startswith("Fit check: 1 of 2 pairings")
    assert run.fit_note(pairs).endswith("About 1 in 20 does that by chance.")
    most = [{"predicted": 0.6, "off": True}] * 3 + [{"predicted": 0.5, "off": False}]
    assert run.fit_note(most).endswith("That is far more than chance gives, so read the ratings with care.")
    assert run.scale_note({}) == "" and "Above this scale" in run.scale_note({"above": ["z"]})


def test_the_command_can_print_its_own_help(capsys):
    with pytest.raises(SystemExit) as stopped:
        run.main(["--help"])
    assert stopped.value.code == 0
    assert "95% intervals" in capsys.readouterr().out


# ---- fitting a match together with an earlier run -----------------------------------

def earlier_run(tmp_path, **changes):
    stored = {"time_control": "10+0.1", "max_moves": 300, "book": "8moves_v3.pgn", "machine": "laptop", **changes}
    (tmp_path / "results" / "old").mkdir(parents=True)
    (tmp_path / "results" / "old" / "ratings.json").write_text(json.dumps(stored))
    (tmp_path / "runs" / "old").mkdir(parents=True)
    (tmp_path / "runs" / "old" / "games.pgn").write_text(
        '[Round "1"]\n[White "a"]\n[Black "b"]\n[Result "1-0"]\n\n1-0\n\n'
        '[Round "1"]\n[White "b"]\n[Black "a"]\n[Result "1/2-1/2"]\n\n1/2-1/2\n')
    return {"runs": tmp_path / "runs", "results": tmp_path / "results"}


def test_an_earlier_runs_games_come_with_their_rounds_tagged_by_run(tmp_path):
    m = match.Match("m", "0", ("a", "c"), 1, with_runs=("old",))
    games = run.earlier_games("old", m, "laptop", **earlier_run(tmp_path))
    assert [(g.white, g.black, g.score, g.round) for g in games] == [("a", "b", 1.0, "old:1"), ("b", "a", 0.5, "old:1")]


def test_games_with_a_player_the_match_leaves_out_are_dropped(tmp_path):
    m = match.Match("m", "0", ("a", "c"), 1, with_runs=("old",), without=("b",))
    assert run.earlier_games("old", m, "laptop", **earlier_run(tmp_path)) == []
    other = match.Match("m", "0", ("a", "c"), 1, with_runs=("old",), without=("z",))
    assert len(run.earlier_games("old", other, "laptop", runs=tmp_path / "runs", results=tmp_path / "results")) == 2


@pytest.mark.parametrize("changes, word", [({"time_control": "60+1"}, "time_control"), ({"machine": "cpu-48"}, "machine"),
                                           ({"book": "other.epd", "max_moves": 200}, "max_moves, book")])
def test_an_earlier_run_under_other_rules_or_from_another_machine_is_refused(tmp_path, changes, word):
    m = match.Match("m", "0", ("a", "c"), 1, with_runs=("old",))
    with pytest.raises(ValueError, match=f"it differs in {word}"):
        run.earlier_games("old", m, "laptop", **earlier_run(tmp_path, **changes))


def test_an_earlier_run_whose_games_are_not_here_is_refused(tmp_path):
    m = match.Match("m", "0", ("a", "c"), 1, with_runs=("gone",))
    with pytest.raises(ValueError, match="not on this machine"):
        run.earlier_games("gone", m, "laptop", runs=tmp_path, results=tmp_path)


def test_the_summary_and_the_ledger_name_the_runs_that_were_fitted_in():
    result = {**result_with([
        {"player": "a", "rating": 107.5, "low": 60.2, "high": 150.0, "games": 100, "points": 65.0, "score": 0.65},
        {"player": "b", "rating": 0.0, "low": None, "high": None, "games": 100, "points": 35.0, "score": 0.35}]),
        "included": [{"run_id": "old", "games": 2700}]}
    assert "Fitted together with the 2700 games of run old." in run.summary(result)
    assert run.ledger_result(result)["with_runs"] == ["old"]
