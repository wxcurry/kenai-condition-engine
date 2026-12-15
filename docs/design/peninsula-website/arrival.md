# P20 · Private arrival field log

Use this log to test an agreed observation protocol and measure disagreement.
It accepts manual aggregate observations at facilities in the engine directory.
It has no camera, partner feed, public export, ranking or live availability path.
A successful check verifies record structure only. It grants no collection or
publication rights.

## Rehearse without saving

Run from the repository root with the engine environment active.

```sh
python -m kenai_engine.peninsula.arrival check <<'JSON'
{
  "schema_version": "1.0.0",
  "source": "synthetic",
  "facility_id": "centennial_park",
  "protocol": 1,
  "zone": 1,
  "observed_at": "2026-07-18T11:00:00-08:00",
  "observer_slot": "A",
  "measurement": {
    "kind": "parking", "vehicle": "trailer",
    "marked_spaces": 12, "blocked_spaces": 2, "occupied": 0
  }
}
JSON
```

All numbers above are illustrative. Synthetic examples cannot be saved.
The CLI accepts one JSON object of up to 64 KiB. Keep field files outside
the repository. Never submit images, plates, coordinates, names or notes.

## Field procedure

1. Confirm collection rights and agree on public zone boundaries, counting
   rules and timing with the manager. Assign positive integer codes to the
   protocol version and zone. Keep their definitions in the field protocol.
   Change the protocol number whenever boundaries or methods change.
2. Use `source` = `manual_field` only for actual direct observations. Enter the
   survey instant with its UTC offset in `observed_at`. Use the end of a
   completed wait for launch timing. The engine normalizes to UTC and records
   ingestion time separately. Future observations are rejected.
3. Schedule quiet and busy periods, weekdays and weekends. Optional
   `conditions` can include `poor_weather`, `peak_tide` and `special_event`.
   An absent tag makes no claim about conditions. Use slot A for a single
   count. For independent paired counts, agree on the same instant, facility,
   protocol, zone and measurement category and use slots A and B.
4. Submit one measurement per row. Count only what was observed. All counts
   are nonnegative integers. Record a measured zero as `0`. For a missed
   target, set its measured field to `null` and supply a top-level
   `missing_reason` of `obstructed`, `incomplete`, `closed` or `not_sampled`.
   A missed count does not establish a facility closure.

| Kind | Scope | Measured field | Other required fields |
|---|---|---|---|
| `parking` | `vehicle` = `standard`, `oversized` or `trailer` | `occupied` marked stalls in this class | `marked_spaces` and `blocked_spaces` for this class. Use two nulls if unknown. Blocked stalls are temporarily unusable and excluded from occupied. |
| `crowd` | `area` = `bank`, `platform` or `beach` | `people` in the defined zone at the survey instant | None |
| `launch` | `direction` = `launch` or `retrieve` at a boat facility | `wait_seconds` from joining the queue to ramp access | `active_lanes` serving that direction. Zero lanes preclude a completed wait. |

## Record and review

```sh
python -m kenai_engine.peninsula.arrival record < "$FIELD_FILE"
python -m kenai_engine.peninsula.arrival audit centennial_park
python -m kenai_engine.peninsula.arrival inspect "$RECORD_ID"
python -m kenai_engine.peninsula.arrival withdraw "$RECORD_ID"
```

Use the returned ID to inspect or withdraw a record. The ignored local database
is `data/reports/arrival/field.sqlite3`. Retrying an identical record preserves
the original receipt. A different count for the same slot is rejected.
To correct an error, withdraw the original and record the corrected observation.
Withdrawal removes the stored payload and slot and retains a fingerprint and
timestamps to prevent identical reimport. Manage original files and backups
separately.

The audit groups active records by facility, protocol, zone and category.
It distinguishes attempts, measured records, missed reasons, Alaska weekend
survey times and condition tags. Mean absolute difference uses complete A/B
pairs in the same units. Mismatched space or lane counts are flagged separately.
A null difference means no comparable pairs. Agreement alone cannot establish
accuracy, source permission, current availability or a validated model.

Before any live use, complete [R11](13-research.md), document permissions and
withdrawal terms, field-check coverage and independent observations, and agree
on consequential error limits for [M06](05-forecasts.md). There is no command
or input flag to enable live estimates.
