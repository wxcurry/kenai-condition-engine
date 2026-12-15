"""Private one-day passage evaluation. Never exported in the website handoff."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

from kenai_engine.peninsula.archive import _read, reconcile_verified
from kenai_engine.peninsula.calendar import build_calendar
from kenai_engine.peninsula.history import station_series


def _metrics(cases: list[dict], prediction: str) -> dict:
    errors = [row[prediction] - row["labels"][0]["count"] for row in cases]
    return {
        "mae": mean(map(abs, errors)) if errors else None,
        "bias": mean(errors) if errors else None,
    }


def scorecard(paths: list[Path]) -> dict:
    """Use the final issue of each Alaska day, retaining every later label revision."""
    issues = {}
    for path in paths:
        evidence, frozen = _read(path)
        issues[path.name] = (evidence, frozen, path.name)
    ordered = sorted(issues.values(), key=lambda item: item[0].issued_at)
    modes = {item[0].mode for item in ordered}
    if len(modes) != 1 or len({e.alaska_date for e, _, _ in ordered}) < 2:
        raise ValueError("Supply at least two days of the same mode")
    if len({e.issued_at for e, _, _ in ordered}) != len(ordered):
        raise ValueError("Ambiguous simultaneous issues")

    groups = defaultdict(list)
    for index, (forecast, frozen, origin) in enumerate(ordered[:-1]):
        if ordered[index + 1][0].alaska_date == forecast.alaska_date:
            continue
        comparison = reconcile_verified(origin, forecast, ordered[index + 1 :])
        if not comparison["results"]:
            continue
        # Historical samples must come from the issue, never the later label archive.
        calendar = build_calendar(
            forecast, station_series(forecast, frozen.receipts, frozen.history or [])
        )
        samples = {
            (station.station_id, station.run_id, day.day.isoformat()): day.history
            for station in calendar.stations
            for day in station.days
        }
        for row in comparison["results"]:
            sample = samples.get((row["station"], row["run"], row["target_day"]))
            row["seasonal_median"] = sample.median if sample else None
            row["seasonal_years"] = sample.years if sample else []
            row["issued_at"] = forecast.issued_at.isoformat()
            row["origin"] = origin
            key = (row["station"], row["run"], row["target_day"][:4])
            groups[key].append(row)

    series = []
    for (station, run, year), rows in sorted(groups.items()):
        matched = [row for row in rows if row["state"] == "matched"]
        paired = [row for row in matched if row["seasonal_median"] is not None]

        series.append(
            {
                "station": station,
                "run": run,
                "year": year,
                "targets": len(rows),
                "states": dict(Counter(row["state"] for row in rows)),
                "scored": len(matched),
                "cases": rows,
                **_metrics(matched, "fish_per_day"),
                "paired": {
                    "scored": len(paired),
                    "insufficient_history": len(matched) - len(paired),
                    "persistence": _metrics(paired, "fish_per_day"),
                    "seasonal_median": _metrics(paired, "seasonal_median"),
                },
            }
        )
    return {
        "mode": modes.pop(),
        "model": "last-observation-v1",
        "lead_days": 1,
        "issues": [name for _, _, name in ordered],
        "series": series,
        "publication": "withheld",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("issues", nargs="+", type=Path)
    print(json.dumps(scorecard(parser.parse_args().issues), indent=2))
