import io
import json
import sys
from contextlib import closing
from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

from kenai_engine.db import connect
from kenai_engine.peninsula import arrival
from kenai_engine.peninsula.__main__ import handoff
from kenai_engine.peninsula.arrival import Observation, audit, inspect, record, withdraw

NOW = datetime(2026, 7, 20, 18, tzinfo=UTC)
SITE = "centennial_park"
PARKING = dict(kind="parking", vehicle="standard", marked_spaces=12, blocked_spaces=2, occupied=0)
CROWD = dict(kind="crowd", area="bank", people=0)
QUEUE = dict(kind="launch", direction="retrieve", active_lanes=1, wait_seconds=0)


def sample(measurement=PARKING, **changes):
    return Observation(
        **(
            {
                "source": "manual_field",
                "facility_id": SITE,
                "protocol": 1,
                "zone": 1,
                "observed_at": NOW,
                "observer_slot": "A",
                "measurement": measurement,
            }
            | changes
        )
    )


@pytest.fixture
def db(tmp_path):
    with closing(connect(tmp_path / "test.sqlite3")) as connection:
        arrival.initialize(connection)
        yield connection


@pytest.mark.parametrize(
    "changes",
    [
        dict(source="camera"),
        dict(source="manager"),
        dict(plate="rejected"),
        dict(permissions=True, field_validated=True, live_estimates=True),
        dict(schema_version="2.0.0"),
        dict(facility_id="russian_river_confluence"),
        dict(observed_at=NOW.replace(tzinfo=None)),
        dict(observed_at="1234567890"),
        dict(observed_at="2026-07-17T10:00:00-07:99"),
        dict(observed_at="2026-07-11T06:12:23+00:60"),
        dict(observed_at="0001-01-01T01:00:00+08:00"),
        dict(observed_at="2026-07-20T09:00:00"),
        dict(zone=0),
        dict(conditions=("peak_tide", "peak_tide")),
        dict(missing_reason="closed"),
        dict(measurement=PARKING | dict(occupied=11)),
        dict(measurement=PARKING | dict(occupied=None)),
        dict(measurement=PARKING | dict(blocked_spaces=None)),
        dict(measurement=PARKING | dict(vehicle="all")),
        dict(measurement=CROWD | dict(people=-1)),
        dict(measurement=CROWD | dict(people=True)),
        dict(measurement=CROWD | dict(people="2")),
        dict(measurement=CROWD | dict(notes="rejected")),
        dict(measurement=QUEUE | dict(active_lanes=0)),
        dict(measurement=QUEUE | dict(direction="both")),
        dict(measurement=QUEUE, facility_id="soldotna_creek_park"),
    ],
)
def test_invalid_observations(changes):
    with pytest.raises(ValidationError):
        sample(**changes)


def test_record_is_idempotent_and_withdrawal_prevents_reimport(db):
    entry = sample(conditions=("poor_weather", "peak_tide"))
    identity = record(db, entry, NOW)
    local = datetime.fromisoformat("2026-07-20T10:00:00-08:00")
    retry = sample(observed_at=local, conditions=("peak_tide", "poor_weather"))
    assert record(db, retry, NOW + timedelta(hours=1)) == identity
    saved = inspect(db, identity)
    assert saved["recorded_at"] == NOW.isoformat()
    assert saved["observation"]["measurement"] == PARKING
    corrected = sample(PARKING | dict(occupied=1))
    with pytest.raises(ValueError, match="Conflicting"):
        record(db, corrected, NOW)
    with pytest.raises(ValueError):
        withdraw(db, identity, NOW - timedelta(seconds=1))
    withdraw(db, identity, local)
    assert audit(db, SITE) == []
    assert db.execute("SELECT payload FROM arrival_observations").fetchone()[0] is None
    with pytest.raises(ValueError, match="withdrawn"):
        record(db, entry, NOW)
    with pytest.raises(ValueError):
        inspect(db, identity)
    assert record(db, corrected, NOW) != identity


def test_grouping_and_pairing_keep_counts_scoped(db):
    # Monday UTC, Sunday in Alaska.
    sunday = datetime(2026, 7, 20, 3, tzinfo=UTC)
    rows = [
        sample(CROWD, observed_at=sunday, conditions=("special_event",)),
        sample(CROWD | dict(people=3), observed_at=sunday, observer_slot="B"),
        sample(CROWD | dict(people=None), missing_reason="obstructed"),
        sample(CROWD, observer_slot="B"),
        sample(CROWD, zone=2),
        sample(CROWD, protocol=2),
        sample(CROWD | dict(area="platform")),
        sample(CROWD, facility_id="big_eddy"),
        sample(PARKING | dict(marked_spaces=None, blocked_spaces=None)),
        sample(PARKING | dict(vehicle="trailer")),
        sample(PARKING | dict(vehicle="oversized")),
        sample(QUEUE),
        sample(
            QUEUE | dict(direction="launch", active_lanes=0, wait_seconds=None),
            missing_reason="closed",
        ),
    ]
    for row in rows:
        record(db, row, NOW)
    groups = audit(db, SITE)
    assert len(groups) == 9
    bank = next(g for g in groups if len(g["record_ids"]) > 1)
    assert bank["measured"] == 3
    assert bank["missed"] == {"obstructed": 1}
    assert bank["paired_measurements"] == 1
    assert bank["mean_absolute_difference"] == 3
    assert bank["unit"] == "people"
    assert bank["condition_records"] == {"special_event": 1}
    assert bank["survey_times"] == 2 and bank["weekend_times"] == 1
    assert all(g["mean_absolute_difference"] is None for g in groups if g != bank)
    assert next(g for g in groups if g.get("direction") == "launch")["measured"] == 0
    assert next(g for g in groups if g.get("direction") == "retrieve")["measured"] == 1
    assert len(audit(db, "big_eddy")) == 1


def test_only_completed_manual_records_and_valid_receipts(db):
    for row in [sample(source="synthetic"), sample(observed_at=NOW + timedelta(seconds=1))]:
        with pytest.raises(ValueError):
            record(db, row, NOW)
    assert not audit(db, SITE)
    record(db, sample(), NOW)
    db.execute(
        "UPDATE arrival_observations SET payload=?", (sample(CROWD).model_dump_json().encode(),)
    )
    with pytest.raises(ValueError, match="Invalid field record"):
        audit(db, SITE)


def test_private_cli_and_handoff_isolation(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)

    def run(*args, raw=""):
        monkeypatch.setattr(sys, "argv", ["arrival", *args])
        monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(raw.encode())))
        arrival.main()
        result = json.loads(capsys.readouterr().out)
        assert result["live_estimates"] is False and result["publication"] == "withheld"
        return result

    example = sample(source="synthetic", observed_at=datetime(2020, 1, 1, tzinfo=UTC))
    assert run("check", raw=example.model_dump_json())["valid"]
    with pytest.raises(SystemExit):
        run("record", raw=example.model_dump_json())
    with pytest.raises(SystemExit):
        run("record", raw='{"notes":"PRIVATE_CONTENT"}')
    assert "PRIVATE_CONTENT" not in capsys.readouterr().err
    assert not arrival.DATABASE.exists()
    before = handoff(tmp_path / "before")
    field = sample(observed_at=example.observed_at)
    identity = run("record", raw=field.model_dump_json())["id"]
    assert arrival.DATABASE.is_file()
    assert run("inspect", identity)["observation"]["measurement"]["occupied"] == 0
    assert run("audit", SITE)["series"][0]["record_ids"] == [identity]
    assert handoff(tmp_path / "after").name == before.name
    assert run("withdraw", identity)["withdrawn"]
    assert run("audit", SITE)["series"] == []


@pytest.mark.parametrize(
    ("first", "second"),
    [
        (PARKING, PARKING | dict(blocked_spaces=3)),
        (QUEUE, QUEUE | dict(active_lanes=2)),
    ],
)
def test_mismatched_surveys_flagged_instead_of_perfect_agreement(db, first, second):
    record(db, sample(first), NOW)
    record(db, sample(second, observer_slot="B"), NOW)
    (series,) = audit(db, SITE)
    assert series["pair_context_conflicts"] == 1
    assert series["mean_absolute_difference"] is None
    assert series["paired_measurements"] == 0


def test_no_ambiguous_fields_in_manual_json():
    raw = sample().model_dump_json().replace('"occupied":0', '"occupied":12,"occupied":0')
    with pytest.raises(ValueError, match="Duplicate"):
        arrival._parse(raw.encode())
