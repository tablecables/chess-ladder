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
    assert m.anchor is None and m.anchor_rating is None


def test_games_counts_every_pair_twice_per_opening():
    assert match.parse(GOOD, "m").games == 3 * 5 * 2
    assert match.parse(GOOD.replace('"a", "b", "c"', '"a", "b"'), "m").games == 10


@pytest.mark.parametrize("change, message", [
    (('name = "m"', 'name = "n"'), "must match the file name"),
    (("openings = 5", "openings = 0"), "openings must be"),
    (('"a", "b", "c"', '"a"'), "at least two players"),
    (('"a", "b", "c"', '"a", "a"'), "each listed once"),
    (("openings = 5", 'openings = 5\nbook = "x.bin"'), "book must be"),
    (("openings = 5", 'openings = 5\nanchor = "z"'), "not one of the players"),
    (("openings = 5", "openings = 5\nrounds = 3"), "unknown keys"),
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
    args = match.command(m, players, tmp_path, concurrency=3, fastchess=tmp_path / "fc", books=tmp_path, root=tmp_path)
    text = " ".join(args)
    assert args[0] == str(tmp_path / "fc")
    assert f"-engine cmd=bin/a name=a dir={tmp_path} option.Hash=16 option.UseBook=false" in text
    assert f"-engine cmd=python3 name=b dir={tmp_path}" in text and "args=-m anchors.thing" in args
    assert "-each tc=10+0.1 proto=uci" in text
    assert f"file={tmp_path / '8moves_v3.pgn'} format=pgn order=random -srand 7" in text
    assert "-rounds 5 -games 2 -concurrency 3 -maxmoves 120 -recover" in text
    assert f"-pgnout file={tmp_path / 'games.pgn'} nodes=true" in text
    assert "-draw" not in args and "-resign" not in args      # no evaluation-based adjudication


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
