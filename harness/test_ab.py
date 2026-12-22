import random
import sys

import pytest

from harness import ab, match
from harness.players import Player

GOOD = '''
name = "t"
stage = "2"
new = "b"
old = "a"
elo0 = 0
elo1 = 20
max_games = 2000
'''


def test_a_test_file_states_both_claims_and_the_cap():
    t = ab.parse(GOOD, "t")
    assert (t.new, t.old, t.elo0, t.elo1, t.alpha, t.beta) == ("b", "a", 0, 20, 0.05, 0.05)
    assert t.match.openings == 1000 and t.match.players == ("b", "a") and t.match.time_margin_ms == 10
    low, high = t.bounds
    assert low == pytest.approx(-2.944, abs=0.001) and high == pytest.approx(2.944, abs=0.001)


@pytest.mark.parametrize("change, message", [
    (('name = "t"', 'name = "u"'), "must match the file name"),
    (('new = "b"', 'new = "a"'), "same player"),
    (("elo1 = 20", "elo1 = 0"), "elo0 must be less"),
    (("max_games = 2000", "max_games = 2001"), "even whole number"),
    (("max_games = 2000", ""), "missing 'max_games'"),
    (("elo0 = 0", "elo0 = 0\nalpha = 0.7"), "alpha and beta"),
    (("elo0 = 0", "elo0 = 0\ngames = 7"), "unknown keys"),
])
def test_bad_tests_are_refused(change, message):
    with pytest.raises(ValueError, match=message):
        ab.parse(GOOD.replace(*change), "t")


def test_every_test_file_in_the_repo_loads_and_names_real_rungs():
    from harness import players
    known = {p.name for p in players.load_all()}
    for path in (match.MATCHES / "ab").glob("*.toml"):
        t = ab.parse(path.read_text(), path.name.removesuffix(".toml"))
        assert {t.new, t.old} <= known, path.name


def test_the_llr_leans_the_way_the_results_do():
    assert ab.llr([10, 40, 100, 80, 30], 0, 20) > 0
    assert ab.llr([30, 80, 100, 40, 10], 0, 20) < 0
    # Halfway between the two claims, neither explains the results better.
    halfway = ab.expected_score(10)
    lean = 1000 * (halfway - 0.5) * 4 / 2
    assert ab.llr([100, 200 - lean, 400, 200 + lean, 100], 0, 20) == pytest.approx(0, abs=0.02)
    # Twice the games with the same shares is twice the evidence.
    once, twice = ab.llr([10, 40, 100, 80, 30], 0, 20), ab.llr([20, 80, 200, 160, 60], 0, 20)
    assert twice == pytest.approx(2 * once)


def test_a_test_at_the_cap_is_inconclusive_unless_a_bound_was_passed():
    t = ab.parse(GOOD, "t")
    assert ab.decide(t, 2.95) == ab.BETTER and ab.decide(t, -2.95) == ab.NOT_BETTER
    assert ab.decide(t, 2.5) == ab.decide(t, -2.5) == ab.decide(t, 0) == ab.INCONCLUSIVE


def test_the_outcome_is_read_from_the_last_report_and_checked():
    t = ab.parse(GOOD, "t")
    penta = [10, 40, 100, 80, 30]
    ratio = ab.llr(penta, 0, 20)
    def output(value):
        return ("LLR: 0.10 (3.4%) (-2.94, 2.94) [0.00, 20.00]\nPtnml(0-2): [1, 1, 1, 1, 1], WL/DD Ratio: 1.00\n"
                f"Ptnml(0-2): {penta}, WL/DD Ratio: 1.00\nLLR: {value:.2f} (1%) (-2.94, 2.94) [0.00, 20.00]\n"
                "SPRT ([0.00, 20.00]) completed - H1 was accepted\n")
    assert ab.read_outcome(output(ratio), t)["pentanomial"] == penta
    with pytest.raises(RuntimeError, match="our own is"):
        ab.read_outcome(output(ratio + 1), t)
    with pytest.raises(RuntimeError, match="no result"):
        ab.read_outcome("nothing here", t)


@pytest.mark.parametrize("true_elo, wrong", [(0, ab.BETTER), (40, ab.NOT_BETTER)])
def test_the_test_is_wrong_about_as_rarely_as_it_promises(true_elo, wrong):
    """Play out 200 made-up tests where one of the two claims is true. At most 5% should go wrong, give or take."""
    t = ab.Test("t", "2", "b", "a", 0, 40, 20_000)
    rng = random.Random(3)
    draws = 0.3
    win = ab.expected_score(true_elo) - draws / 2
    mistakes = 0
    for _ in range(200):
        penta = [0] * 5
        decision = ab.INCONCLUSIVE
        while decision == ab.INCONCLUSIVE:
            for _ in range(5):
                points = sum(2 if (r := rng.random()) < win else 1 if r < win + draws else 0 for _ in range(2))
                penta[points] += 1
            if sum(penta) >= 20:
                decision = ab.decide(t, ab.llr(penta, 0, 40))
        mistakes += decision == wrong
    assert mistakes <= 20


@pytest.mark.skipif(not match.FASTCHESS.exists(), reason="fastchess is not installed; run scripts/setup_tools.sh")
def test_a_real_test_that_reaches_its_cap_is_called_inconclusive(tmp_path):
    cmd = (sys.executable, "-m", "anchors.random_player")
    players = [Player(name, "weak-anchor", cmd) for name in ("r1", "r2")]
    t = ab.Test("tiny", "0", "r1", "r2", 0, 5, 12)
    lines = []
    result = ab.execute(t, players, "x", tmp_path / "run", tmp_path / "out", 4, report=lines.append)
    assert result["decision"] == ab.INCONCLUSIVE and result["games"] == 12 and sum(result["pentanomial"]) == 6
    assert (tmp_path / "out" / "ab.json").exists()
    assert "cap of 12 games" in ab.summary(result)
