import pytest

from harness import ledger


def events():
    return [
        ledger.make_event("r1", "planned", "2026-01-01T00:00:00Z", stage="0", kind="match",
                          config="rungs/a.toml", machine="laptop", commit="abc123", guess="no prior"),
        ledger.make_event("r2", "planned", "2026-01-02T00:00:00Z", stage="0", kind="match",
                          config="rungs/b.toml", machine="cpu-48", commit="def456", guess="+300 to +500"),
        ledger.make_event("r1", "finished", "2026-01-01T01:00:00Z", result={"elo": 412, "err": 35},
                          cpu_hours=0.5, gpu_hours=0.0),
        ledger.make_event("r1", "note", "2026-01-01T02:00:00Z", lesson="first | lesson"),
        ledger.make_event("r1", "note", "2026-01-03T00:00:00Z", lesson="corrected lesson"),
    ]


def test_merge_gives_one_record_per_run_in_first_seen_order():
    runs = ledger.merge(events())
    assert [r["run_id"] for r in runs] == ["r1", "r2"]
    assert runs[0]["planned_at"] == "2026-01-01T00:00:00Z"
    assert runs[0]["result"] == {"elo": 412, "err": 35}
    assert "result" not in runs[1]


def test_later_event_replaces_earlier_value():
    assert ledger.merge(events())[0]["lesson"] == "corrected lesson"


def test_render_is_deterministic_and_escapes_pipes():
    runs = ledger.merge(events()[:4])
    first, second = ledger.render(runs), ledger.render(runs)
    assert first == second
    assert "first \\| lesson" in first
    assert first.count("\n| r") == 2


def test_log_round_trips(tmp_path):
    log = tmp_path / "ledger.jsonl"
    for e in events():
        ledger.append(e, log)
    assert ledger.load(log) == events()


def test_bad_events_are_rejected():
    with pytest.raises(ValueError):
        ledger.make_event("r1", "started", "2026-01-01T00:00:00Z")
    with pytest.raises(ValueError):
        ledger.make_event("r1", "note", "2026-01-01T00:00:00Z", result={})
    with pytest.raises(ValueError):
        ledger.make_event("", "note", "2026-01-01T00:00:00Z", lesson="x")
