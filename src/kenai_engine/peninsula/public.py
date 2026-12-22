"""Build and independently replay the restricted-source, public planner export."""

import argparse
import json
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from kenai_engine.config import Settings
from kenai_engine.models import PierTides, PriorityNotice, TidePrediction
from kenai_engine.peninsula.archive import digest, planning_inputs
from kenai_engine.peninsula.calendar import historical_series
from kenai_engine.peninsula.evidence import SOURCES
from kenai_engine.peninsula.history import station_series
from kenai_engine.peninsula.local_conditions import LocalConditions, Stage
from kenai_engine.peninsula.official import fetch_official, trusted_url
from kenai_engine.peninsula.regulatory import classify_notices
from kenai_engine.peninsula.trips import presets
from kenai_engine.utils.time import utc_now

CHECKS = {"adfg_emergency_orders", "adfg_regional_order_check", "nws", "usgs_statistics"}
ALLOWED = frozenset({*CHECKS, "usgs", "kasilof_usgs", "noaa_tides", *SOURCES.values()})
VERSION = "2.0.0"
COVERAGE_MINUTES = 75


def encode(value: dict) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def select(model, fields: str) -> dict:
    return model.model_dump(mode="json", include=set(fields.split()))


def publication_conditions(
    conditions: LocalConditions, issued: datetime, expires: datetime
) -> tuple[LocalConditions, datetime]:
    """Keep optional references only if they cover the next refresh plus 15 minutes."""
    cutoff = min(issued + timedelta(minutes=COVERAGE_MINUTES), expires)
    ends = [expires]
    stages = []
    for stage in conditions.stages:
        if stage.expires_at and stage.expires_at <= cutoff and stage.expires_at < expires:
            stage = Stage(
                station_id=stage.station_id,
                gauge_id=stage.gauge_id,
                source=stage.source,
                state="unverified",
            )
        if stage.expires_at:
            ends.append(stage.expires_at)
        stages.append(stage)

    def event(row):
        if not row or (row.predicted_at <= cutoff and row.predicted_at < expires):
            return None
        ends.append(row.predicted_at)
        return TidePrediction(
            predicted_at=row.predicted_at, height_ft=row.height_ft, tide_type=row.tide_type
        )

    pier = conditions.lower_kenai_pier
    if pier:
        high, low = event(pier.next_high), event(pier.next_low)
        pier = PierTides(next_high=high, next_low=low) if high or low else None
    return conditions.model_copy(update={"stages": stages, "lower_kenai_pier": pier}), min(ends)


def order_url(url: str | None) -> str:
    if url and trusted_url(url, "www.adfg.alaska.gov", "/sf/eonr/"):
        return url
    return "https://www.adfg.alaska.gov/sf/EONR/"


def order_links(rows: list) -> list[dict]:
    return [
        {"title": f"ADF&G notice {i}", "source_url": order_url(row["source_url"])}
        for i, row in enumerate(rows, 1)
    ]


def export(path: Path) -> bytes:
    data, context, plan, frozen = planning_inputs(path)
    if frozen.synthetic or any(item.mode != "local_research" for item in (data, context, plan)):
        raise ValueError("Only real source checks can be published")
    if not {r.source for r in frozen.receipts} <= ALLOWED or not frozen.receipts:
        raise ValueError("Use a dedicated collection with only approved sources")
    if any(context.point_checks.values()):
        raise ValueError("Unreviewed notice material cannot be published")
    if data.notice_count != len(context.priority_notices):
        raise ValueError("Notice mismatch")

    # Export agency links and check results only, never bulletin or regulation bodies.
    notices = []
    for notice in context.priority_notices:
        weather = notice.label == "Weather hazard"
        source = notice.label == "Source needs review"
        if weather or (source and notice.official_url == "https://alerts.weather.gov/"):
            url = (
                notice.official_url
                if trusted_url(notice.official_url, "api.weather.gov", "/alerts/")
                else "https://alerts.weather.gov/"
            )
        else:
            url = order_url(notice.official_url)
        notices.append(
            PriorityNotice(
                label=notice.label
                if weather or source
                else (
                    "Active closure or restriction"
                    if notice.label
                    in {"Closure identified in order", "Restriction identified in order"}
                    else "Order needs review"
                ),
                title=notice.title
                if source
                else ("Check NWS alert" if weather else "Check ADF&G order"),
                details="",
                official_url=url,
                starts=notice.starts,
                ends=notice.ends,
            )
        )
    receipts = {s.source: s for s in context.sources}
    regional = receipts.get("adfg_regional_order_check")
    primary = receipts.get("adfg_emergency_orders")
    current = (
        data.rule_check == "review_required"
        and regional
        and regional.status == "ok"
        and primary
        and primary.status == "ok"
        and primary.report_status == "ok"
        and primary.freshness == "current"
        and context.waters
        and all(
            w.orders_check_status == "current" and w.checked_at == regional.fetched_at
            for w in context.waters
        )
    )
    classified = None
    unresolved = context.unresolved_orders
    if frozen.official and frozen.official.proposal:
        classified, unresolved = classify_notices(
            context, frozen.official, data.alaska_date, bool(current)
        )
    facts = data.model_copy(
        update={
            "rule_check": data.rule_check if current else "unavailable",
            "unresolved_orders": len(unresolved or []) if current else None,
        }
    )
    checks = context.model_copy(
        update={
            "priority_notices": notices,
            "alerts": [],
            "emergency_orders": [],
            "access_references": [],
            "waters": [
                w.model_copy(update={"unmatched": len(unresolved or [])}) for w in context.waters
            ]
            if current
            else [],
            "unresolved_orders": unresolved if current else None,
            "reviewed_notices": None,
            "orders_url": None,
        }
    )
    historical = historical_series(
        data, station_series(data, frozen.receipts, frozen.history or [])
    )
    series = {
        key: {d.isoformat(): count for d, count in rows.items()} for key, rows in historical.items()
    }
    conditions, deadline = publication_conditions(plan.conditions, data.issued_at, data.expires_at)
    pier = conditions.lower_kenai_pier
    # A separate public identifier binds both the response and the server-only series.
    release = digest(
        encode(
            {
                "policy": VERSION,
                "coverage_minutes": COVERAGE_MINUTES,
                "input": path.name,
                "history": series,
            }
        )
    )
    common = {"schema_version": "1.0.0", "mode": "public", **select(facts, "issued_at expires_at")}
    linked = {**common, "release_id": release}
    readings = {
        "schema_version": VERSION,
        "release": release,
        "delta": None,
        **(
            {"official": frozen.official.model_dump(mode="json", exclude={"proposal"})}
            if frozen.official is not None
            else {}
        ),
        "data": {
            **common,
            **select(
                facts,
                "alaska_date stations places notice_count "
                "unresolved_orders rule_check decision ranking catch_prediction",
            ),
        },
        "context": {
            **linked,
            **select(
                checks,
                "priority_notices alerts warnings emergency_orders "
                "unresolved_orders reviewed_notices orders_url waters point_checks sources "
                "access_references decision",
            ),
        },
        "planning": {
            **linked,
            **select(plan, "alaska_date history_checks methods decision"),
            "conditions": {
                **select(conditions, "navigation access_limit stages stage_limit tide_limit"),
                "lower_kenai_pier": pier.model_dump(mode="json") if pier else None,
            },
            "calendar": {
                **select(
                    plan.calendar,
                    "schema_version alaska_date prior_years minimum_years "
                    "limitation stations latest_observations latest_shared_day "
                    "comparison ranking methods",
                ),
                "mode": "public",
            },
            "presets": [
                {**linked, **select(p, "request options fallback ranking")}
                for p in presets(facts, checks)
            ],
            "vacation_example": None,
        },
    }
    public = readings["context"]
    public["reviewed_notices"] = classified
    if current:
        public["unresolved_orders"] = order_links(public["unresolved_orders"])
        for water in public["waters"]:
            water["orders"] = order_links(water["orders"])
    for warning in public["warnings"]:
        if warning["source"] in CHECKS:
            warning["user_message"] = "Check the agency source for current information."
    return encode(
        {
            "release": release,
            "issued": data.issued_at.timestamp(),
            "deadline": deadline.timestamp(),
            "series": series,
            "readings": readings,
        }
    )


def validate(path: Path, raw: bytes, now: datetime) -> None:
    if len(raw) > 2_000_000 or raw != export(path):
        raise ValueError("Export differs from replay")
    pair = json.loads(raw)
    if not pair["issued"] <= now.timestamp() < pair["deadline"]:
        raise ValueError("Export is outside its validity interval")
    body = pair["readings"]
    if (
        b"local_research" in raw
        or b"synthetic" in raw
        or body["release"] != pair["release"]
        or set(pair["series"]) != set(SOURCES)
        or any(p["request"]["estimates"] for p in body["planning"]["presets"])
        or any(s["source"] not in ALLOWED for s in body["context"]["sources"])
    ):
        raise ValueError("Unexpected data in public release")


def main():
    from kenai_engine.peninsula.__main__ import collect

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        path = collect(Path(tmp), only=ALLOWED, official=fetch_official(Settings.from_env()))
        raw = export(path)
        validate(path, raw, utc_now())
        with args.output.open("xb") as output:
            output.write(raw)


if __name__ == "__main__":
    main()
