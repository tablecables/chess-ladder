import asyncio
import sys

import chess
import pytest

from harness import smoke
from harness.players import Player

# A tiny UCI player. BEHAVIOUR decides what it does when asked to move.
STUB = '''
import sys, chess
board = chess.Board()
for line in sys.stdin:
    t = line.split()
    if not t:
        continue
    if t[0] == "uci":
        print("id name stub\\noption name Hash type spin default 1 min 1 max 64\\nuciok", flush=True)
    elif t[0] == "isready":
        print("readyok", flush=True)
    elif t[0] == "position":
        if t[1] == "startpos":
            board, rest = chess.Board(), t[2:]
        else:
            board, rest = chess.Board(" ".join(t[2:8])), t[8:]
        for move in rest[1:]:
            board.push_uci(move)
    elif t[0] == "go":
        BEHAVIOUR
    elif t[0] == "quit":
        break
'''
BEHAVIOURS = {
    "good": 'print("bestmove " + next(iter(board.legal_moves)).uci(), flush=True)',
    "illegal": 'print("bestmove e1e8", flush=True)',
    "null": 'print("bestmove 0000", flush=True)',
    "silent": "pass",
    "crash": "sys.exit(3)",
    "slow": 'import time; time.sleep(0.6); print("bestmove " + next(iter(board.legal_moves)).uci(), flush=True)',
    # The next three differ only in how they treat "go nodes N".
    "counts": 'print("info depth 1 nodes " + (t[t.index("nodes") + 1] if "nodes" in t else "1")); '
              'print("bestmove " + next(iter(board.legal_moves)).uci(), flush=True)',
    "fixed": 'print("info depth 6 nodes 319623"); print("bestmove " + next(iter(board.legal_moves)).uci(), flush=True)',
    "deaf": 'print("bestmove " + next(iter(board.legal_moves)).uci(), flush=True) if "nodes" not in t else None',
}


def stub(tmp_path, behaviour, options=None):
    script = tmp_path / f"{behaviour}.py"
    script.write_text(STUB.replace("BEHAVIOUR", BEHAVIOURS[behaviour]))
    return Player(behaviour, "ladder", (sys.executable, str(script)), options or {})


def run(player, tmp_path, **kwargs):
    return asyncio.run(smoke.check(player, root=tmp_path, **kwargs))


def test_test_positions_are_valid_and_cover_the_special_moves():
    labelled = dict(smoke.boards())
    assert all(board.is_valid() and not board.is_game_over() for board in labelled.values())
    assert any(labelled["castling available"].is_castling(m) for m in labelled["castling available"].legal_moves)
    assert any(labelled["en passant available"].is_en_passant(m) for m in labelled["en passant available"].legal_moves)
    assert any(m.promotion for m in labelled["promotion available"].legal_moves)
    assert labelled["in check"].is_check()
    assert labelled["one legal move"].legal_moves.count() == 1


def test_the_move_list_is_legal_and_contains_castling_and_en_passant():
    replay, kinds = chess.Board(), set()
    for uci in smoke.MOVE_LIST:
        move = chess.Move.from_uci(uci)
        assert move in replay.legal_moves
        if replay.is_castling(move):
            kinds.add("castle")
        if replay.is_en_passant(move):
            kinds.add("en passant")
        replay.push(move)
    assert kinds == {"castle", "en passant"}


def test_a_sound_player_passes(tmp_path):
    report = run(stub(tmp_path, "good", {"Hash": 16}), tmp_path)
    assert report.ok, report.problems
    assert report.engine_id == "stub"
    assert report.node_limit == "unknown"      # it reports no node counts
    assert report.slowest_move is not None and report.low_clock_move is not None


@pytest.mark.parametrize("behaviour, verdict", [("counts", "repeatable"), ("fixed", "ignored"), ("deaf", "ignored")])
def test_node_limit_is_judged_by_reported_counts(tmp_path, behaviour, verdict):
    report = run(stub(tmp_path, behaviour), tmp_path, node_guard=1.0)
    assert report.ok, report.problems
    assert report.node_limit == verdict


def test_node_limit_is_not_tested_when_the_player_already_failed(tmp_path):
    assert run(stub(tmp_path, "crash"), tmp_path).node_limit == "not tested"


@pytest.mark.parametrize("behaviour, wording", [("illegal", "illegal uci: 'e1e8'"), ("null", "illegal move 0000")])
def test_an_illegal_move_is_reported_for_each_position(tmp_path, behaviour, wording):
    report = run(stub(tmp_path, behaviour), tmp_path)
    flagged = [p for p in report.problems if p.startswith("position") and wording in p]
    assert len(flagged) == len(smoke.boards()), report.problems


def test_a_player_that_stops_answering_is_reported(tmp_path):
    report = run(stub(tmp_path, "silent"), tmp_path, move_timeout=1.0)
    assert report.problems == ["stopped answering during position 'start'"]


def test_a_crash_is_reported(tmp_path):
    report = run(stub(tmp_path, "crash"), tmp_path)
    assert report.problems == ["crashed during position 'start'"]


def test_a_move_slower_than_the_clock_is_reported(tmp_path):
    report = run(stub(tmp_path, "slow"), tmp_path)
    assert any("loses on time" in p for p in report.problems)


def test_an_unknown_option_is_reported(tmp_path):
    report = run(stub(tmp_path, "good", {"Threads": 1}), tmp_path)
    assert report.problems == ["has no option named Threads"]


def test_an_option_that_is_announced_only_some_of_the_time_is_found_by_starting_again(tmp_path):
    # Like BBC: the option list can be missed on a start. Here the first start announces nothing.
    script = tmp_path / "shy.py"
    script.write_text(STUB.replace("BEHAVIOUR", BEHAVIOURS["good"]).replace(
        'print("id name stub\\noption name Hash type spin default 1 min 1 max 64\\nuciok", flush=True)',
        'import pathlib; seen = pathlib.Path(__file__).with_suffix(".started"); '
        'print("id name stub\\n" + ("option name Hash type spin default 1 min 1 max 64\\n" if seen.exists() else "")'
        ' + "uciok", flush=True); seen.touch()'))
    assert ".started" in script.read_text()
    report = run(Player("shy", "ladder", (sys.executable, str(script)), {"Hash": 16}), tmp_path, probe_nodes=False)
    assert report.problems == []


def test_a_missing_program_is_reported(tmp_path):
    report = run(Player("ghost", "ladder", (str(tmp_path / "nothing-here"),)), tmp_path)
    assert len(report.problems) == 1 and report.problems[0].startswith("did not start")


def test_table_lists_every_player():
    reports = [smoke.Report("a", "A 1.0", slowest_move=0.31, low_clock_move=0.1, node_limit="repeatable"),
               smoke.Report("b", "B", problems=["crashed during setup"])]
    text = smoke.table(reports)
    header, first, second = text.splitlines()
    assert header.split()[0] == "Player"
    assert first.split() == ["a", "A", "1.0", "0.31s", "0.10s", "repeatable", "ok"]
    assert second.startswith("b") and second.endswith("crashed during setup")
