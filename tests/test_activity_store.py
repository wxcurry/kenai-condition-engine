import sqlite3
from contextlib import closing

import pytest

from kenai_engine.peninsula.activity_store import read_snapshot, replace_snapshot


def test_atomic_rebuild_and_replay(tmp_path):
    path = tmp_path / "catalog.sqlite3"
    first = {"schema": "1", "places": [{"id": "park"}], "activities": [{"id": "walk"}]}
    links = {("activities", "walk", "places", "park")}
    result = replace_snapshot(path, first, links)
    repeat = replace_snapshot(path, first, links)
    assert repeat == dict(result, added=[])
    with pytest.raises(sqlite3.IntegrityError):
        replace_snapshot(path, dict(first, places=[]), links)
    assert read_snapshot(path) == first
    changed = replace_snapshot(
        path, dict(first, places=[{"id": "park", "name": "New name"}]), links
    )
    assert changed["changed"] == [("places", "park")]
    assert replace_snapshot(path, first, links)["digest"] == result["digest"]
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("DELETE FROM relation")
    with pytest.raises(ValueError, match="replay"):
        read_snapshot(path)
    replace_snapshot(path, first, links)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("UPDATE record SET body='{}'")
    with pytest.raises(ValueError, match="replay"):
        read_snapshot(path)


def test_unknown_schema_is_not_replaced(tmp_path):
    path = tmp_path / "other.sqlite3"
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("CREATE TABLE keep_me(id)")
        db.execute("INSERT INTO keep_me VALUES (1)")
    with pytest.raises(ValueError, match="schema"):
        replace_snapshot(path, {}, set())
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("SELECT id FROM keep_me").fetchall() == [(1,)]


@pytest.mark.parametrize(
    "damage",
    [
        "DELETE FROM snapshot",
        "INSERT INTO snapshot VALUES ('extra', '{}')",
        "UPDATE snapshot SET metadata='[]'",
        "UPDATE record SET body='null'",
    ],
)
def test_malformed_snapshot_fails_closed(tmp_path, damage):
    path = tmp_path / "damaged.sqlite3"
    replace_snapshot(path, {"places": [{"id": "park"}]}, set())
    with closing(sqlite3.connect(path)) as db, db:
        db.execute(damage)
    with pytest.raises(ValueError, match="replay"):
        read_snapshot(path)
