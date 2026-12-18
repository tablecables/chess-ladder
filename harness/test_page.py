import json

import pytest

from harness import page

RESULT = {
    "run_id": "20990101-000000-demo", "match": "demo", "stage": "0", "commit": "abc1234", "machine": "laptop",
    "concurrency": 8, "started": "2099-01-01T00:00:00Z", "seconds": 5520.0, "time_control": "10+0.1",
    "max_moves": 300, "book": "8moves_v3.pgn", "seed": 1, "openings": 50, "games": 300, "games_planned": 300,
    "endings": {"adjudication": 12, "normal": 288}, "forfeits": 0, "resamples": 1000,
    "anchor": {"player": "engine-b", "rating": 2000.0}, "rated": True, "problems": [],
    "pairs": [
        {"a": "engine-a", "b": "engine-b", "games": 100, "wins": 60, "draws": 20, "losses": 20, "score": 0.7,
         "pentanomial": [2, 6, 12, 18, 12], "predicted": 0.6853, "standard_error": 0.0412, "off": False},
        {"a": "engine-a", "b": "one<ply", "games": 100, "wins": 99, "draws": 1, "losses": 0, "score": 0.995,
         "pentanomial": [0, 0, 0, 1, 49], "predicted": 0.91, "standard_error": 0.0286, "off": True},
        {"a": "engine-b", "b": "one<ply", "games": 100, "wins": 70, "draws": 20, "losses": 10, "score": 0.8,
         "pentanomial": [0, 2, 8, 18, 22], "predicted": 0.8281, "standard_error": 0.0323, "off": False}],
    "ratings": [
        {"player": "engine-a", "kind": "reference", "rating": 2135.2, "low": 2101.0, "high": "inf",
         "published": 2200.0, "games": 200, "points": 169.5, "score": 0.8475},
        {"player": "engine-b", "kind": "reference", "rating": 2000.0, "low": None, "high": None,
         "published": 2000.0, "games": 200, "points": 110.0, "score": 0.55},
        {"player": "one<ply", "kind": "weak-anchor", "rating": 1726.8, "low": 1690.4, "high": 1760.1,
         "published": None, "games": 200, "points": 20.5, "score": 0.1025}],
}


def stored(tmp_path, result):
    folder = tmp_path / "results" / result["run_id"]
    folder.mkdir(parents=True)
    (folder / "ratings.json").write_text(json.dumps(result))
    (folder / "ratings.png").write_bytes(b"not really a picture")
    return folder


def test_the_page_shows_every_player_and_every_pairing():
    html = page.render(RESULT)
    for text in ("engine-a", "engine-b", "one&lt;ply", "weak anchor", "reference engine",
                 "2135", "\u221234 / no upper limit", "anchor", "\u221265",       # 2135 against a published 2200
                 "engine-a v one&lt;ply", "+99 =1 \u22120", "99.5%", "91.0%", "+8.5",
                 "1 of 3 pairings is marked. About 1 in 20 would be by chance.", "300 of 300 planned, in 3 pairings",
                 "10 seconds plus 0.1 seconds a move", "1 h 32 min", "20990101-000000-demo", "abc1234"):
        assert text in html, text
    assert "one<ply" not in html                                    # names are escaped
    assert html.count("further than chance allows</td>") == 1
    assert html.count("<tr>") == 1 + 3 + 1 + 3                      # two tables: a heading row and three rows each
    assert "\u2014" not in html


def test_the_page_says_so_when_no_pairing_is_marked():
    result = json.loads(json.dumps(RESULT))
    result["pairs"][1]["off"] = False
    html = page.render(result)
    assert "None of the 3 pairings is marked." in html and "further than chance allows</td>" not in html


def test_published_ratings_are_only_shown_when_there_are_some():
    result = json.loads(json.dumps(RESULT))
    for r in result["ratings"]:
        r["published"] = None
    assert "CCRL" in page.render(RESULT) and "CCRL" not in page.render(result)
    assert "Harness minus published" in page.render(RESULT) and "published" not in page.render(result)


def test_short_runs_are_timed_in_seconds_and_long_ones_in_hours():
    assert "13 seconds of play" in page.render({**RESULT, "seconds": 13.4})
    assert "12 min of play" in page.render({**RESULT, "seconds": 720.0})
    assert "2 h 05 min of play" in page.render({**RESULT, "seconds": 7500.0})


def test_the_page_shows_the_frontier_chart_when_the_run_has_one(tmp_path):
    folder = stored(tmp_path, RESULT)
    assert "Strength against search effort" not in page.build(folder, site=tmp_path / "plain").read_text()
    (folder / "frontier.png").write_bytes(b"a frontier picture")
    html = page.build(folder, site=tmp_path / "site").read_text()
    assert "Strength against search effort" in html and 'src="frontier.png"' in html
    assert (tmp_path / "site" / "frontier.png").read_bytes() == b"a frontier picture"


def test_build_writes_the_page_and_copies_the_chart(tmp_path):
    out = page.build(stored(tmp_path, RESULT), site=tmp_path / "site")
    assert out == tmp_path / "site" / "index.html" and out.read_text() == page.render(RESULT)
    assert (tmp_path / "site" / "ratings.png").read_bytes() == b"not really a picture"


def test_build_refuses_a_run_that_was_not_rated_or_has_no_fit_check(tmp_path):
    unrated = {**RESULT, "run_id": "u", "rated": False, "ratings": []}
    with pytest.raises(ValueError, match="could not be rated"):
        page.build(stored(tmp_path, unrated), site=tmp_path / "site")
    old = {**RESULT, "run_id": "o", "pairs": [{k: v for k, v in RESULT["pairs"][0].items() if k != "predicted"}]}
    with pytest.raises(ValueError, match="before the fit check existed"):
        page.build(stored(tmp_path, old), site=tmp_path / "site")
    assert not (tmp_path / "site").exists()


def test_the_page_says_who_is_off_the_scale_and_who_forfeited():
    result = json.loads(json.dumps(RESULT))
    result["off_scale"] = {"below": ["one<ply"]}
    result["ratings"] = result["ratings"][:2]
    for pair in result["pairs"][1:]:
        pair.update(predicted=None, standard_error=None, off=False)
    result.update(forfeits=3, forfeits_by_player={"engine-a": {"abandoned": 2, "time forfeit": 1}},
                  fit_commit="def5678")
    html = page.render(result)
    assert "<strong>Not on the scale.</strong> <code>one&lt;ply</code> took no point off a rated player" in html
    assert html.count("not on the scale</td>") == 2
    assert "None of the 1 pairings is marked." in html
    assert "3, each counted as a loss: <code>engine-a</code> 2 by crashing or leaving, 1 on time" in html
    assert "The Games column above counts only games between rated players." in html
    assert "at commit <code>abc1234</code>, fitted at commit <code>def5678</code>" in html
    assert "Not on the scale" not in page.render(RESULT) and "fitted at commit" not in page.render(RESULT)


def test_the_page_names_the_earlier_runs_that_were_fitted_in():
    result = {**json.loads(json.dumps(RESULT)), "included": [{"run_id": "20980101-000000-pool", "games": 2700}]}
    html = page.render(result)
    assert "Fitted together with" in html
    assert "the 2,700 games of run <code>20980101-000000-pool</code>" in html
    assert "300 played in this run, of 300 planned" in html
    assert "Fitted together with" not in page.render(RESULT)
    assert "bridge player" in page.render({**result, "ratings": [{**result["ratings"][2], "kind": "bridge"}]
                                           + result["ratings"][:2]})


def test_the_page_names_the_players_left_out_of_the_fit():
    result = {**json.loads(json.dumps(RESULT)), "left_out": ["retired-1.0"]}
    html = page.render(result)
    assert "<dt>Left out</dt>" in html and "<code>retired-1.0</code>. Retired from the pool" in html
    assert "Left out" not in page.render(RESULT)
