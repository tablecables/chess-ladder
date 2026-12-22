import hashlib

import pytest

from data import fetch


def pinned(tmp_path, content=b"some data" * 1000, **changes):
    source = tmp_path / "source.bin"
    source.write_bytes(content)
    fields = {"url": source.as_uri(), "saved_as": "saved.bin", "size": len(content),
              "sha256": hashlib.sha256(content).hexdigest(), **changes}
    return source, fetch.File(**fields)


def test_a_file_that_matches_is_kept_and_not_fetched_again(tmp_path):
    source, file = pinned(tmp_path)
    path = fetch.fetch(file, raw=tmp_path / "raw")
    assert path.read_bytes() == source.read_bytes()
    source.unlink()
    assert fetch.fetch(file, raw=tmp_path / "raw") == path


@pytest.mark.parametrize("change", [{"sha256": "0" * 64}, {"size": 5}])
def test_a_file_that_does_not_match_is_thrown_away(tmp_path, change):
    _, file = pinned(tmp_path, **change)
    with pytest.raises(ValueError, match="does not match"):
        fetch.fetch(file, raw=tmp_path / "raw")
    assert list((tmp_path / "raw").iterdir()) == []
