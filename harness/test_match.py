import sys

import pytest

from harness import fit, match
from harness.players import ROOT, Player

GOOD = '''
name = "m"
stage = "0"
players = ["a", "b", "c"]
openings = 5
'''


def test_parse_fills_in_the_defaults():
    m = match.parse(GOOD, "m")
    assert m.players == ("a", "b", "c") and m.openings == 5 and m.stage == "0"
    assert (m.book, m.time_control, m.max_moves, m.seed) == ("8moves_v3.pgn", "10+0.1", 300, 1)
    assert m.anchor is None and m.anchor_rating is None and m.neighbours is None and m.time_margin_ms == 0


def test_games_counts_every_pair_twice_per_opening():
    assert match.parse(GOOD, "m").games == 3 * 5 * 2
    assert match.parse(GOOD.replace('"a", "b", "c"', '"a", "b"'), "m").games == 10


def test_everyone_meets_unless_the_match_names_a_reach():
    everyone = match.parse(GOOD, "m")
    assert everyone.pairings == [("a", "b"), ("a", "c"), ("b", "c")]
    five = GOOD.replace('"a", "b", "c"', '"a", "b", "c", "d", "e"')
    nearest = match.parse(five + "neighbours = 1\n", "m")
    assert nearest.pairings == [("a", "b"), ("b", "c"), ("c", "d"), ("d", "e")]
    two = match.parse(five + "neighbours = 2\n", "m")
    assert two.pairings == [("a", "b"), ("a", "c"), ("b", "c"), ("b", "d"), ("c", "d"), ("c", "e"), ("d", "e")]
    assert two.games == 7 * 5 * 2
    assert match.parse(five + "neighbours = 9\n", "m").pairings == match.parse(five, "m").pairings


def test_only_pairings_with_a_new_player_are_played_when_the_match_names_them():
    five = GOOD.replace('"a", "b", "c"', '"a", "b", "c", "d", "e"')
    joining = match.parse(five + 'neighbours = 2\nnew = ["c"]\n', "m")
    assert joining.pairings == [("a", "c"), ("b", "c"), ("c", "d"), ("c", "e")]
    assert joining.games == 4 * 5 * 2
    two_new = match.parse(five + 'neighbours = 1\nnew = ["a", "d"]\n', "m")
    assert two_new.pairings == [("a", "b"), ("c", "d"), ("d", "e")]
    assert match.parse(five + "new = []\n", "m").pairings == match.parse(five, "m").pairings
    with pytest.raises(ValueError, match="new must be"):
        match.parse(five + 'new = ["z"]\n', "m")
    with pytest.raises(ValueError, match="new must be"):
        match.parse(five + 'new = "c"\n', "m")


def test_a_match_can_leave_retired_players_out_of_the_fit():
    m = match.parse(GOOD + 'with_runs = ["20990101-000000-pool"]\nwithout = ["retired"]\n', "m")
    assert m.without == ("retired",) and match.parse(GOOD, "m").without == ()
    with pytest.raises(ValueError, match="cannot both play and be left out"):
        match.parse(GOOD + 'without = ["a"]\n', "m")
    with pytest.raises(ValueError, match="without must be"):
        match.parse(GOOD + 'without = "retired"\n', "m")


@pytest.mark.parametrize("change, message", [
    (('name = "m"', 'name = "n"'), "must match the file name"),
    (("openings = 5", "openings = 0"), "openings must be"),
    (('"a", "b", "c"', '"a"'), "at least two players"),
    (('"a", "b", "c"', '"a", "a"'), "each listed once"),
    (("openings = 5", 'openings = 5\nbook = "x.bin"'), "book must be"),
    (("openings = 5", 'openings = 5\nanchor = "z"'), "not one of the players"),
    (("openings = 5", "openings = 5\nrounds = 3"), "unknown keys"),
    (("openings = 5", "openings = 5\nneighbours = 0"), "neighbours must be"),
    (("openings = 5", "openings = 5\ntime_margin_ms = -1"), "time_margin_ms must be"),
    (('stage = "0"\n', ""), "missing 'stage'"),
])
def test_bad_matches_are_rejected(change, message):
    with pytest.raises(ValueError, match=message):
        match.parse(GOOD.replace(*change, 1), "m")


def test_every_match_file_in_the_repo_loads_and_names_real_rungs():
    from harness import players
    known = {p.name for p in players.load_all()}
    for path in sorted(match.MATCHES.glob("*.toml")):
        assert set(match.load(path).players) <= known, path.name


def test_command_describes_the_players_and_the_rules(tmp_path):
    m = match.parse(GOOD.replace('"a", "b", "c"', '"a", "b"') + 'seed = 7\nmax_moves = 120\n', "m")
    players = [Player("a", "reference", ("bin/a",), {"Hash": 16, "UseBook": False}),
               Player("b", "weak-anchor", ("python3", "-m", "anchors.thing"))]
    args = match.command(m, players, tmp_path / "out.pgn", concurrency=3, fastchess=tmp_path / "fc",
                         books=tmp_path, root=tmp_path)
    text = " ".join(args)
    assert args[0] == str(tmp_path / "fc")
    assert f"-engine cmd=bin/a name=a dir={tmp_path} option.Hash=16 option.UseBook=false" in text
    assert f"-engine cmd=python3 name=b dir={tmp_path}" in text and "args=-m anchors.thing" in args
    assert "-each tc=10+0.1 proto=uci" in text
    assert f"file={tmp_path / '8moves_v3.pgn'} format=pgn order=random -srand 7" in text
    assert "-rounds 5 -games 2 -concurrency 3 -maxmoves 120 -recover" in text
    assert f"-pgnout file={tmp_path / 'out.pgn'} nodes=true" in text
    assert "-draw" not in args and "-resign" not in args      # no evaluation-based adjudication


def test_a_time_margin_is_passed_on_only_when_the_match_sets_one(tmp_path):
    players = [Player("a", "reference", ("bin/a",)), Player("b", "reference", ("bin/b",))]
    plain = match.parse(GOOD.replace('"a", "b", "c"', '"a", "b"'), "m")
    assert not any("timemargin" in arg for arg in match.command(plain, players, tmp_path / "o.pgn", 1))
    eased = match.parse(GOOD.replace('"a", "b", "c"', '"a", "b"') + "time_margin_ms = 10\n", "m")
    assert "-each tc=10+0.1 timemargin=10 proto=uci" in " ".join(match.command(eased, players, tmp_path / "o.pgn", 1))


# Matches played before the time margin became a rule. Their files stay as they were played.
BEFORE_THE_MARGIN = {"first-slice", "pipeline-check", "weak-anchors", "stage0-pool"}


def test_every_later_match_file_sets_the_time_margin():
    for path in sorted(match.MATCHES.glob("*.toml")):
        if path.name.removesuffix(".toml") not in BEFORE_THE_MARGIN:
            assert match.load(path).time_margin_ms == 10, path.name


def test_progress_counts_games_and_forfeits():
    p = match.Progress("m", total=4)
    assert not p.take("Started game 1 of 4 (a vs b)")
    assert p.take("Finished game 1 (a vs b): 1-0 {White mates}")
    assert p.take("Finished game 2 (b vs a): 1/2-1/2 {Draw by fifty moves rule}")
    assert p.take("Finished game 3 (a vs b): 0-1 {White loses on time}")
    assert p.take("Finished game 4 (b vs a): 1-0 {Black makes an illegal move}")
    assert (p.done, p.forfeits) == (4, 2)
    p.seconds = 8.0
    assert p.line() == "[m] 4/4 games  0.50 games/s  0:00:00 left  2 forfeits"


def test_progress_takes_its_rate_from_the_pairing_being_played():
    # 200 fast games are behind us. The pairing now being played has done 10 games in 40 seconds.
    p = match.Progress("m", total=300, done=210, seconds=60.0, pairing="3/3", pairing_done=10, pairing_seconds=40.0)
    assert p.line() == "[m] 210/300 games  pairing 3/3  0.25 games/s  0:06:00 left  0 forfeits"
    assert p.take("Finished game 11 (a vs b): 1-0 {White mates}") and (p.done, p.pairing_done) == (211, 11)


def test_progress_leaves_kept_games_out_of_the_rate_and_names_the_pairing():
    p = match.Progress("m", total=300, done=150, kept=100, seconds=100.0, pairing="2/3")
    assert p.line() == "[m] 150/300 games  pairing 2/3  0.50 games/s  0:05:00 left  0 forfeits"


def test_progress_estimates_the_time_left():
    p = match.Progress("m", total=100, done=25, seconds=50.0)
    assert "0:02:30 left" in p.line()


@pytest.mark.skipif(not match.FASTCHESS.exists(), reason="fastchess is not installed; run scripts/setup_tools.sh")
def test_a_real_match_between_two_random_players(tmp_path):
    m = match.Match(name="tiny", stage="0", players=("random-a", "random-b"), openings=2, max_moves=60)
    cmd = (sys.executable, "-m", "anchors.random_player")
    players = [Player("random-a", "weak-anchor", cmd), Player("random-b", "weak-anchor", cmd)]
    lines = []
    pgn = match.play(m, players, tmp_path / "run", concurrency=2, report=lines.append, every=0.0)
    games = fit.read_games(pgn)
    assert len(games) == 4 == m.games
    assert {g.white for g in games} == {"random-a", "random-b"}
    assert sorted(g.round for g in games) == ["1", "1", "2", "2"]
    assert all(g.termination in ("normal", "adjudication") for g in games)
    assert lines and lines[-1].startswith("[tiny] 4/4 games")
    assert (tmp_path / "run" / "progress.log").read_text().splitlines() == lines
    assert (tmp_path / "run" / "command.txt").exists() and (tmp_path / "run" / "fastchess.out").exists()


@pytest.mark.skipif(not match.FASTCHESS.exists(), reason="fastchess is not installed; run scripts/setup_tools.sh")
def test_a_run_that_was_cut_short_plays_only_what_is_missing(tmp_path):
    m = match.Match(name="tiny", stage="0", players=("r1", "r2", "r3"), openings=1, max_moves=40, neighbours=1)
    cmd = (sys.executable, "-m", "anchors.random_player")
    players = [Player(name, "weak-anchor", cmd) for name in m.players]
    out = tmp_path / "run"
    first = fit.read_games(match.play(m, players, out, concurrency=2, report=lambda line: None))
    assert sorted({tuple(sorted((g.white, g.black))) for g in first}) == [("r1", "r2"), ("r2", "r3")]
    assert len(first) == 4 == m.games and match.seconds_played(out) > 0

    # Cut the second pairing short: its file is half there and it was never recorded as finished.
    import json
    spent = json.loads((out / "pairings.json").read_text())
    kept_seconds = spent.pop("r2-v-r3")
    (out / "pairings.json").write_text(json.dumps(spent))
    (out / "pairings" / "r2-v-r3.pgn").write_text('[White "r2"]\n[Black "r3"]\n[Result "*"]\n\n*\n')
    untouched = (out / "pairings" / "r1-v-r2.pgn").read_text()

    lines = []
    again = fit.read_games(match.play(m, players, out, concurrency=2, report=lines.append, every=0.0))
    assert len(again) == 4
    assert (out / "pairings" / "r1-v-r2.pgn").read_text() == untouched        # the finished pairing was kept
    assert lines[0].startswith("[tiny] 3/4 games  pairing 2/2") and lines[-1].startswith("[tiny] 4/4 games")
    assert (out / "command.txt").read_text().count("\n") == 3                 # two calls, then one more
    assert set(json.loads((out / "pairings.json").read_text())) == {"r1-v-r2", "r2-v-r3"}


def test_a_match_can_name_earlier_runs_and_take_its_anchor_from_them():
    m = match.parse(GOOD + 'with_runs = ["20990101-000000-pool"]\nanchor = "someone-in-the-pool"\n', "m")
    assert m.with_runs == ("20990101-000000-pool",) and m.anchor == "someone-in-the-pool"
    with pytest.raises(ValueError, match="with_runs must be"):
        match.parse(GOOD + 'with_runs = "20990101-000000-pool"\n', "m")


def test_a_depth_limit_is_passed_to_the_match_runner_for_that_player_only(tmp_path):
    m = match.parse(GOOD.replace('"a", "b", "c"', '"a", "b"'), "m")
    players = [Player("a", "bridge", ("bin/a",), depth=3), Player("b", "reference", ("bin/b",))]
    text = " ".join(match.command(m, players, tmp_path / "o.pgn", 1, root=tmp_path))
    assert f"cmd=bin/a name=a dir={tmp_path} plies=3 -engine cmd=bin/b name=b dir={tmp_path} -each" in text
