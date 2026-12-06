"""Small, bounded public snapshots for the dashboard's per-location comparisons."""

import json
from datetime import UTC, datetime
from pathlib import Path

RUN_LIMIT = 6


def summarize_run(report: dict, generated_at: datetime) -> dict:
    spots = {}
    for location in report["locations"]:
        water = location.get("water") or {}
        station = water.get("nwis_site_id") or water.get("monitoring_location_id")
        spots[location["id"]] = {
            "nws_check": location.get("nws_check"),
            "score": location["score"],
            "status": location["status"],
            "station": station,
            "stage_ft": water.get("gage_height_ft")
            if station and water.get("data_status") == "current"
            else None,
            "observed_at": water.get("observed_at"),
            "stage_observed_at": water.get("stage_observed_at"),
        }
    return {
        "at": generated_at.astimezone(UTC).isoformat(),
        "expires_at": report["expires_at"],
        "spots": spots,
    }


def record_run(path: Path, run: dict) -> None:
    previous = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    runs = {row["at"]: row for row in previous}
    runs[run["at"]] = run
    recent = sorted(runs.values(), key=lambda row: datetime.fromisoformat(row["at"]))[-RUN_LIMIT:]
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(recent, indent=2) + "\n", encoding="utf-8")
    temp.replace(path)
