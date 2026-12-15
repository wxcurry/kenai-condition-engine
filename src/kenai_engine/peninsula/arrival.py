"""Private manual arrival observations. No feed, availability estimate or public projection."""

import argparse
import json
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from statistics import mean
from typing import Annotated, Literal, Self

from pydantic import AwareDatetime, Field, ValidationError, field_validator, model_validator

from kenai_engine.db import connect
from kenai_engine.peninsula.archive import digest, encode
from kenai_engine.peninsula.evidence import Contract
from kenai_engine.peninsula_context import ALASKA
from kenai_engine.public_access import FACILITIES

DATABASE = Path("data/reports/arrival/field.sqlite3")
Count = Annotated[int, Field(ge=0)]
Missing = Literal["obstructed", "incomplete", "closed", "not_sampled"]
Condition = Literal["poor_weather", "peak_tide", "special_event"]


class Parking(Contract):
    kind: Literal["parking"]
    vehicle: Literal["standard", "oversized", "trailer"]
    marked_spaces: Count | None
    blocked_spaces: Count | None
    occupied: Count | None

    @model_validator(mode="after")
    def check_capacity(self) -> Self:
        if (self.marked_spaces is None) != (self.blocked_spaces is None):
            raise ValueError("Supply both space counts or leave capacity unknown")
        if (
            self.marked_spaces is not None
            and self.blocked_spaces is not None
            and self.blocked_spaces + (self.occupied or 0) > self.marked_spaces
        ):
            raise ValueError("Occupied and blocked spaces exceed marked spaces")
        return self


class Crowd(Contract):
    kind: Literal["crowd"]
    area: Literal["bank", "platform", "beach"]
    people: Count | None


class Launch(Contract):
    kind: Literal["launch"]
    direction: Literal["launch", "retrieve"]
    active_lanes: Count
    wait_seconds: Count | None

    @model_validator(mode="after")
    def check_lanes(self) -> Self:
        if not self.active_lanes and self.wait_seconds is not None:
            raise ValueError("A completed wait requires an operating lane")
        return self


class Observation(Contract):
    schema_version: Literal["1.0.0"] = "1.0.0"
    source: Literal["manual_field", "synthetic"]
    facility_id: str
    protocol: int = Field(gt=0)
    zone: int = Field(gt=0)
    observed_at: AwareDatetime
    observer_slot: Literal["A", "B"]
    conditions: tuple[Condition, ...] = ()
    measurement: Parking | Crowd | Launch = Field(discriminator="kind")
    missing_reason: Missing | None = None

    @field_validator("facility_id")
    @classmethod
    def known_facility(cls, value: str) -> str:
        if value not in FACILITIES:
            raise ValueError("Unknown facility")
        return value

    @field_validator("observed_at", mode="before")
    @classmethod
    def normalize(cls, value: object) -> datetime:
        # fromisoformat silently carries invalid offset minutes into the next hour.
        try:
            if isinstance(value, str) and re.fullmatch(
                r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}(:[0-9]{2}(\.[0-9]{1,6})?)?"
                r"(Z|[+-][0-9]{2}:[0-5][0-9])",
                value,
            ):
                value = datetime.fromisoformat(value)
            if isinstance(value, datetime) and value.utcoffset() is not None:
                return value.astimezone(UTC)
        except (ValueError, OverflowError):
            pass
        raise ValueError("Use an ISO date and time with an explicit UTC offset")

    @field_validator("conditions")
    @classmethod
    def unique_conditions(cls, values: tuple[Condition, ...]) -> tuple[Condition, ...]:
        if len(set(values)) != len(values):
            raise ValueError("Duplicate survey conditions")
        return tuple(sorted(values))

    @model_validator(mode="after")
    def check_measurement(self) -> Self:
        if (
            isinstance(self.measurement, Launch)
            and "boat" not in FACILITIES[self.facility_id].modes
        ):
            raise ValueError("No launch reference for this facility")
        if (self.value is None) != (self.missing_reason is not None):
            raise ValueError("A missed measurement needs a reason instead of a value")
        return self

    @property
    def value(self) -> int | None:
        m = self.measurement
        if isinstance(m, Parking):
            return m.occupied
        if isinstance(m, Crowd):
            return m.people
        return m.wait_seconds

    @property
    def series(self) -> dict:
        m = self.measurement
        return {
            "facility_id": self.facility_id,
            "protocol": self.protocol,
            "zone": self.zone,
            **m.model_dump(include={"kind", "vehicle", "area", "direction"}),
        }

    @property
    def slot(self) -> str:
        key = self.series | {
            "observed_at": self.observed_at.isoformat(),
            "observer_slot": self.observer_slot,
        }
        return digest(encode(key))


def initialize(db: sqlite3.Connection) -> None:
    db.execute("""
        CREATE TABLE IF NOT EXISTS arrival_observations (
            id TEXT PRIMARY KEY,
            slot TEXT UNIQUE,
            recorded_at TEXT NOT NULL,
            payload BLOB,
            withdrawn_at TEXT,
            CHECK ((withdrawn_at IS NULL AND slot IS NOT NULL AND payload IS NOT NULL)
                OR (withdrawn_at IS NOT NULL AND slot IS NULL AND payload IS NULL))
        )
    """)


def record(db: sqlite3.Connection, observation: Observation, now: datetime) -> str:
    if now.utcoffset() is None:
        raise ValueError("Recording time must include an offset")
    if observation.source != "manual_field" or observation.observed_at > now:
        raise ValueError("Only completed manual field observations can be recorded")
    payload = encode(observation.model_dump(mode="json"))
    identity = digest(payload)
    with db:
        try:
            db.execute(
                """INSERT INTO arrival_observations (id, slot, recorded_at, payload)
                   VALUES (?, ?, ?, ?) ON CONFLICT(id) DO NOTHING""",
                (identity, observation.slot, now.astimezone(UTC).isoformat(), payload),
            )
        except sqlite3.IntegrityError as exc:
            raise ValueError("Conflicting observation in this survey slot") from exc
        stored = db.execute(
            "SELECT * FROM arrival_observations WHERE id = ?", (identity,)
        ).fetchone()
        if stored["withdrawn_at"] is not None:
            raise ValueError("Cannot restore a withdrawn observation")
        _read(stored)
    return identity


def withdraw(db: sqlite3.Connection, identity: str, now: datetime) -> None:
    if now.utcoffset() is None:
        raise ValueError("Withdrawal time must include an offset")
    now = now.astimezone(UTC)
    # Retain a fingerprint to prevent reimport, freeing the slot for a correction.
    with db:
        cursor = db.execute(
            """UPDATE arrival_observations SET withdrawn_at = ?, slot = NULL, payload = NULL
               WHERE id = ? AND withdrawn_at IS NULL AND recorded_at <= ?""",
            (now.isoformat(), identity, now.isoformat()),
        )
        if not cursor.rowcount:
            raise ValueError("No active observation found")


def _read(row: sqlite3.Row) -> Observation:
    sample = Observation.model_validate_json(row["payload"])
    if (
        sample.source != "manual_field"
        or digest(row["payload"]) != row["id"]
        or sample.slot != row["slot"]
        or sample.observed_at > datetime.fromisoformat(row["recorded_at"])
    ):
        raise ValueError("Invalid field record")
    return sample


def inspect(db: sqlite3.Connection, identity: str) -> dict:
    row = db.execute(
        "SELECT * FROM arrival_observations WHERE id = ? AND withdrawn_at IS NULL", (identity,)
    ).fetchone()
    if not row:
        raise ValueError("No active observation found")
    return {
        "id": identity,
        "recorded_at": row["recorded_at"],
        "observation": _read(row).model_dump(mode="json"),
    }


def _summary(entries: list[tuple[str, Observation]]) -> dict:
    slots = defaultdict(list)
    missed = Counter()
    conditions = Counter()
    for _, sample in entries:
        slots[sample.observed_at].append(sample)
        if sample.missing_reason:
            missed[sample.missing_reason] += 1
        conditions.update(sample.conditions)
    errors = []
    conflicts = 0
    for pair in slots.values():
        if len(pair) != 2:
            continue
        a, b = pair
        # Disagreement about the denominator or operating lanes needs separate review.
        context = {"marked_spaces", "blocked_spaces", "active_lanes"}
        if a.measurement.model_dump(include=context) != b.measurement.model_dump(include=context):
            conflicts += 1
        elif a.value is not None and b.value is not None:
            errors.append(abs(a.value - b.value))
    sample = entries[0][1]
    return {
        **sample.series,
        "unit": {"parking": "occupied_spaces", "crowd": "people", "launch": "seconds"}[
            sample.measurement.kind
        ],
        "record_ids": [identity for identity, _ in entries],
        "measured": len(entries) - missed.total(),
        "missed": dict(missed),
        "condition_records": dict(conditions),
        "survey_times": len(slots),
        "weekend_times": sum(t.astimezone(ALASKA).weekday() >= 5 for t in slots),
        "latest_attempt_at": max(slots).isoformat(),
        "pair_context_conflicts": conflicts,
        "paired_measurements": len(errors),
        "mean_absolute_difference": mean(errors) if errors else None,
    }


def audit(db: sqlite3.Connection, facility_id: str) -> list[dict]:
    if facility_id not in FACILITIES:
        raise ValueError("Unknown facility")
    groups = defaultdict(list)
    for row in db.execute(
        "SELECT * FROM arrival_observations WHERE withdrawn_at IS NULL ORDER BY recorded_at, id"
    ):
        sample = _read(row)
        if sample.facility_id == facility_id:
            groups[encode(sample.series)].append((row["id"], sample))
    return [_summary(groups[key]) for key in sorted(groups)]


def _unique_fields(pairs: list[tuple[str, object]]) -> dict:
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("Duplicate observation field")
    return fields


def _parse(raw: bytes) -> Observation:
    if len(raw) > 65536:
        raise ValueError("Observation exceeds 64 KiB")
    # Reject ambiguous submissions before Pydantic can apply last-key-wins semantics.
    try:
        json.loads(raw, object_pairs_hook=_unique_fields)
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise ValueError("Invalid observation JSON") from exc
    return Observation.model_validate_json(raw)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check", help="Validate one JSON observation on stdin without saving")
    commands.add_parser("record", help="Save one manual field observation from stdin")
    commands.add_parser("audit", help="Review sampling and paired counts").add_argument(
        "facility", choices=FACILITIES
    )
    for command in ("inspect", "withdraw"):
        commands.add_parser(command).add_argument("id")
    args = parser.parse_args()
    result: dict = {"publication": "withheld", "live_estimates": False}
    try:
        if args.command in ("check", "record"):
            sample = _parse(sys.stdin.buffer.read(65537))
            if sample.observed_at > datetime.now(UTC):
                parser.error("Observation is in the future")
            if args.command == "check":
                print(json.dumps({**result, "valid": True, "source": sample.source}))
                return
            if sample.source != "manual_field":
                parser.error("Only manual field observations can be recorded")
        DATABASE.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with closing(connect(DATABASE)) as db:
            initialize(db)
            if args.command == "record":
                result["id"] = record(db, sample, datetime.now(UTC))
            elif args.command == "withdraw":
                withdraw(db, args.id, datetime.now(UTC))
                result["withdrawn"] = True
            elif args.command == "inspect":
                result.update(inspect(db, args.id))
            else:
                result["series"] = audit(db, args.facility)
    except ValidationError as exc:
        # Never echo submitted values, free-text keys or rejected identifiers.
        error = exc.errors(include_input=False)[0]
        if error["type"] == "value_error":
            parser.error(str(error["ctx"]["error"]))
        fields = set(Observation.model_fields) | set(Parking.model_fields)
        fields.update(Crowd.model_fields, Launch.model_fields)
        location = ".".join(key for key in error["loc"] if key in fields)
        parser.error(f"Invalid {location or 'observation'} ({error['type']})")
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
