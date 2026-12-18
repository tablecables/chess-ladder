import pytest

from harness import players

GOOD = '''
name = "x-1.0"
kind = "reference"
cmd = "tools/bin/x --uci"
published = { list = "CCRL Blitz, 1 CPU", rating = 2000 }

[options]
Hash = 16
'''


def test_parse_reads_a_rung():
    p = players.parse(GOOD, "x-1.0")
    assert p.name == "x-1.0" and p.kind == "reference"
    assert p.cmd == ("tools/bin/x", "--uci")
    assert p.options == {"Hash": 16}
    assert p.published["rating"] == 2000


def test_every_rung_file_in_the_repo_loads():
    loaded = players.load_all()
    assert loaded, "expected at least one rung"
    assert len({p.name for p in loaded}) == len(loaded)


@pytest.mark.parametrize("change, message", [
    (("x-1.0", "y-1.0"), "must match the file name"),
    (('kind = "reference"', 'kind = "opponent"'), "expected one of"),
    (("[options]", "colour = 1\n[options]"), "unknown keys"),
    (('cmd = "tools/bin/x --uci"', 'cmd = ""'), "cmd is empty"),
    (("Hash = 16", "Hash = 1.5"), "option values"),
    (("rating = 2000", "score = 2000"), "published needs"),
])
def test_bad_rungs_are_rejected(change, message):
    with pytest.raises(ValueError, match=message):
        players.parse(GOOD.replace(*change, 1), "x-1.0")


def test_argv_makes_a_repo_program_absolute(tmp_path):
    (tmp_path / "bin").mkdir()
    (tmp_path / "bin" / "x").write_text("")
    inside = players.Player("a", "ladder", ("bin/x", "--flag"))
    outside = players.Player("b", "ladder", ("python3", "-m", "thing"))
    assert inside.argv(tmp_path) == [str(tmp_path / "bin" / "x"), "--flag"]
    assert outside.argv(tmp_path) == ["python3", "-m", "thing"]


def test_load_names_the_known_rungs_when_one_is_missing(tmp_path):
    (tmp_path / "a.toml").write_text('name = "a"\nkind = "ladder"\ncmd = "x"\n')
    with pytest.raises(FileNotFoundError, match="Known rungs: a"):
        players.load("b", tmp_path)


def test_a_rung_can_hold_a_player_to_a_fixed_depth():
    from harness import players
    text = 'name = "x"\nkind = "bridge"\ncmd = "bin/x"\ndepth = 2\n'
    assert players.parse(text, "x").depth == 2 and players.parse(text, "x").kind == "bridge"
    assert players.parse(text.replace("depth = 2\n", ""), "x").depth is None
    import pytest
    with pytest.raises(ValueError, match="depth must be"):
        players.parse(text.replace("depth = 2", "depth = 0"), "x")
