"""Rebuild a local P30 read model from versioned editorial records."""

import json
import sqlite3
from contextlib import closing
from pathlib import Path

from kenai_engine.db import connect
from kenai_engine.peninsula.archive import digest, encode

# All writes are confined to a dedicated file. Never replace an engine database.
APPLICATION_ID = 0x50333041
SCHEMA = 1
Link = tuple[str, str, str, str]


def _check_database(db: sqlite3.Connection) -> None:
    app = db.execute("PRAGMA application_id").fetchone()[0]
    version = db.execute("PRAGMA user_version").fetchone()[0]
    if app != APPLICATION_ID or version != SCHEMA:
        raise ValueError("Expected a P30 catalog database at the supported schema version")


def _begin(db: sqlite3.Connection) -> None:
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("BEGIN IMMEDIATE")
    if db.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchone():
        _check_database(db)
        return
    db.execute(f"PRAGMA application_id={APPLICATION_ID}")
    db.execute(f"PRAGMA user_version={SCHEMA}")
    db.execute("CREATE TABLE snapshot (digest TEXT PRIMARY KEY, metadata TEXT NOT NULL)")
    db.execute("""CREATE TABLE record (
        kind TEXT NOT NULL, id TEXT NOT NULL, body TEXT NOT NULL,
        PRIMARY KEY(kind,id), CHECK(json_valid(body))
    )""")
    db.execute("""CREATE TABLE relation (
        kind TEXT NOT NULL, id TEXT NOT NULL, target_kind TEXT NOT NULL, target TEXT NOT NULL,
        PRIMARY KEY(kind,id,target_kind,target),
        FOREIGN KEY(kind,id) REFERENCES record(kind,id),
        FOREIGN KEY(target_kind,target) REFERENCES record(kind,id)
    )""")
    db.execute("CREATE INDEX inbound ON relation(target_kind,target)")


def _read(db: sqlite3.Connection, expected_links: set[Link] | None = None) -> dict:
    _check_database(db)
    snapshots = db.execute("SELECT digest,metadata FROM snapshot LIMIT 2").fetchall()
    if len(snapshots) != 1:
        raise ValueError("Catalog replay requires exactly one snapshot")
    fingerprint, metadata = snapshots[0]
    data = json.loads(metadata)
    if not isinstance(data, dict):
        raise ValueError("Catalog replay metadata mismatch")
    for kind, key, body in db.execute("SELECT kind,id,body FROM record ORDER BY kind,id"):
        row = json.loads(body)
        if not isinstance(data.get(kind), list) or not isinstance(row, dict):
            raise ValueError("Catalog replay record mismatch")
        if row.get("id") != key:
            raise ValueError("Catalog replay ID mismatch")
        data[kind].append(row)
    links = sorted(
        tuple(row) for row in db.execute("SELECT kind,id,target_kind,target FROM relation")
    )
    if expected_links is not None and set(links) != expected_links:
        raise ValueError("Database relationships differ from the reviewed catalog")
    if digest(encode([data, links])) != fingerprint:
        raise ValueError("Catalog replay mismatch")
    return data


def read_snapshot(path: Path, *, expected_links: set[Link] | None = None) -> dict:
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("BEGIN")
        return _read(db, expected_links)


def replace_snapshot(path: Path, data: dict, links: set[Link]) -> dict:
    """Compare and atomically promote a validated catalog. Replay before committing."""
    tables = {
        k: sorted(v, key=lambda row: row["id"]) for k, v in data.items() if isinstance(v, list)
    }
    metadata = {**data, **dict.fromkeys(tables, [])}
    canonical = {**metadata, **tables}
    fingerprint = digest(encode([canonical, sorted(links)]))
    records = {(k, row["id"]): encode(row).decode() for k, rows in tables.items() for row in rows}
    with closing(connect(path)) as db, db:
        _begin(db)
        before = {(k, i): body for k, i, body in db.execute("SELECT kind,id,body FROM record")}
        db.execute("DELETE FROM relation")
        db.execute("DELETE FROM record")
        db.execute("DELETE FROM snapshot")
        db.execute("INSERT INTO snapshot VALUES(?,?)", (fingerprint, encode(metadata).decode()))
        db.executemany(
            "INSERT INTO record VALUES(?,?,?)", [(k, i, v) for (k, i), v in records.items()]
        )
        db.executemany("INSERT INTO relation VALUES(?,?,?,?)", sorted(links))
        if _read(db, links) != canonical:
            raise ValueError("Catalog read model differs from editorial records")
    return {
        "digest": fingerprint,
        "added": sorted(records.keys() - before.keys()),
        "removed": sorted(before.keys() - records.keys()),
        "changed": sorted(k for k in before.keys() & records.keys() if records[k] != before[k]),
    }
