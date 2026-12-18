import json

import pytest

from harness import frontier

GAMES = '''[Event "x"]
[Round "1"]
[White "deep"]
[Black "shallow"]
[Result "1-0"]

1. e4 {book} e5 {book} 2. Nf3 {+0.20/12 0.300s, tl=9.8s, latency=0.001s, n=1000, sd=14, nps=3000}
Nc6 {+0.00/1 0.000s, tl=10.1s, latency=0.000s, n=10, sd=1, nps=0}
3. Bb5 {+0.25/13 0.500s, tl=9.4s, latency=0.001s, n=3000, sd=15, nps=6000} a6 {+0.00/1 0.002s, n=30, sd=1, nps=0} 1-0

[Event "x"]
[Round "1"]
[White "silent"]
[Black "deep"]
[FEN "rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 2"]
[Result "0-1"]

2... Nc6 {+0.10/11 0.200s, n=2000, sd=12, nps=9000} 3. Nf3 {+0.00/1 0.000s, n=0, sd=0, nps=0} 0-1
'''


def test_effort_counts_each_players_own_moves_and_skips_the_opening_book(tmp_path):
    pgn = tmp_path / "games.pgn"
    pgn.write_text(GAMES)
    found = frontier.effort(pgn)
    # deep moved twice as White in game one and once as Black in game two, where Black moves first.
    assert found["deep"] == {"moves": 3, "nodes_per_move": 2000, "seconds_per_move": pytest.approx(1.0 / 3)}
    assert found["shallow"]["nodes_per_move"] == 20 and found["shallow"]["moves"] == 2
    assert found["silent"]["nodes_per_move"] is None and found["silent"]["moves"] == 1


def test_the_frontier_is_the_players_nobody_beats_with_less_search():
    points = [{"player": "a", "rating": 400, "nodes_per_move": 10}, {"player": "b", "rating": 900, "nodes_per_move": 200},
              {"player": "c", "rating": 700, "nodes_per_move": 5000},       # b is stronger with less search
              {"player": "d", "rating": 3800, "nodes_per_move": 300000},
              {"player": "e", "rating": 3400, "nodes_per_move": 800000}]    # d is stronger with less search
    assert frontier.on_frontier(points) == ["a", "b", "d"]
    assert frontier.on_frontier(points[::-1]) == ["a", "b", "d"]


def test_players_without_node_counts_are_left_out_and_named():
    result = {"ratings": [{"player": "deep", "kind": "reference", "rating": 2000.0},
                          {"player": "shallow", "kind": "bridge", "rating": 500.0},
                          {"player": "silent", "kind": "weak-anchor", "rating": 0.0}]}
    efforts = {"deep": {"moves": 3, "nodes_per_move": 2000, "seconds_per_move": 0.3},
               "shallow": {"moves": 2, "nodes_per_move": 20, "seconds_per_move": 0.001},
               "silent": {"moves": 1, "nodes_per_move": None, "seconds_per_move": 0.0}}
    points, left_out = frontier.points_of(result, efforts)
    assert [p["player"] for p in points] == ["shallow", "deep"] and left_out == ["silent"]
    assert all(p["on_frontier"] for p in points)


def test_build_writes_the_numbers_and_a_chart(tmp_path):
    results, runs = tmp_path / "results" / "r1", tmp_path / "runs"
    results.mkdir(parents=True)
    (runs / "r1").mkdir(parents=True)
    (runs / "r1" / "games.pgn").write_text(GAMES)
    (results / "ratings.json").write_text(json.dumps({
        "run_id": "r1", "games": 2, "time_control": "10+0.1",
        "ratings": [{"player": "deep", "kind": "reference", "rating": 2000.0},
                    {"player": "shallow", "kind": "bridge", "rating": 500.0},
                    {"player": "silent", "kind": "weak-anchor", "rating": 0.0}]}))
    chart = frontier.build(results, runs=runs)
    assert chart == results / "frontier.png" and chart.stat().st_size > 20_000
    stored = json.loads((results / "frontier.json").read_text())
    assert [p["player"] for p in stored["points"]] == ["shallow", "deep"] and stored["no_node_counts"] == ["silent"]


def test_build_says_when_the_game_files_are_missing(tmp_path):
    (tmp_path / "r").mkdir()
    (tmp_path / "r" / "ratings.json").write_text(json.dumps({"run_id": "gone", "ratings": []}))
    with pytest.raises(ValueError, match="not on this machine"):
        frontier.build(tmp_path / "r", runs=tmp_path / "runs")
