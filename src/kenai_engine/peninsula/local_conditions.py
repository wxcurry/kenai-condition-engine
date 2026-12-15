"""Navigation and physical references for the Peninsula pilot, independent of scoring."""

from datetime import datetime, timedelta
from math import isfinite
from typing import Literal

from pydantic import AwareDatetime

from kenai_engine.models import AccessPin, PierTides, Report
from kenai_engine.peninsula.context import Check, Context
from kenai_engine.peninsula.evidence import Contract
from kenai_engine.public_access import FACILITIES
from kenai_engine.scoring import FRESHNESS_LIMIT_HOURS
from kenai_engine.sources.kasilof import KasilofGaugeAdapter


class Stage(Contract):
    station_id: Literal["40", "41"]
    gauge_id: Literal["15266300", "15242000"]
    source: str
    state: Literal["observed", "stale", "unverified", "missing"]
    feet: float | None = None
    observed_at: AwareDatetime | None = None
    expires_at: AwareDatetime | None = None


class LocalConditions(Contract):
    navigation: dict[str, AccessPin]
    access_limit: str = (
        "Facility locations only. Verify paths, entrances, accessibility and closures."
    )
    stages: list[Stage]
    stage_limit: str = "Reference gauges only. Water levels at individual access sites may differ."
    lower_kenai_pier: PierTides | None
    tide_limit: str = "Kenai City Pier predictions only. No Kasilof or upriver timing is implied."


def _usable(check: Check | None, now: datetime, source: str) -> bool:
    return bool(
        check
        and check.status == "ok"
        and check.report_status in {None, "ok"}
        and check.freshness in {None, "current"}
        and timedelta() <= now - check.fetched_at < timedelta(hours=FRESHNESS_LIMIT_HOURS[source])
    )


def _stage(context: Context, station: str, height: object, stamp: object) -> Stage:
    source, gauge = (
        ("usgs", "15266300") if station == "40" else (KasilofGaugeAdapter.source_name, "15242000")
    )
    check = next((s for s in context.sources if s.source == source), None)
    base = Stage(station_id=station, gauge_id=gauge, source=source, state="unverified")
    if not check or not _usable(check, context.issued_at, "usgs"):
        return base
    if height is None and stamp is None:
        return base.model_copy(update={"state": "missing"})
    if isinstance(stamp, str):
        try:
            stamp = datetime.fromisoformat(stamp)
        except ValueError:
            return base
    if (
        type(height) not in (int, float)
        or not isfinite(height)
        or height <= -999
        or not isinstance(stamp, datetime)
        or not stamp.tzinfo
        or stamp > check.fetched_at
    ):
        return base
    deadline = stamp + timedelta(hours=FRESHNESS_LIMIT_HOURS["usgs"])
    if deadline <= context.issued_at:
        return base.model_copy(update={"state": "stale"})
    return Stage(
        station_id=station,
        gauge_id=gauge,
        source=source,
        state="observed",
        feet=height,
        observed_at=stamp,
        expires_at=min(deadline, context.expires_at),
    )


def local_conditions(report: Report, context: Context) -> LocalConditions:
    pins = {}
    water = {}
    for location in report.locations:
        if location.id == "soldotna" and location.water.get("nwis_site_id") == "15266300":
            water = location.water
        pin = location.access_pin
        if pin is not None:
            facility = FACILITIES.get(location.id)
            if not facility or (facility.lat, facility.lon) != (pin.lat, pin.lon):
                raise ValueError("Unrecognized facility pin")
            pins[location.id] = pin
    other = report.kasilof_context
    stages = [
        _stage(context, "40", water.get("gage_height_ft"), water.get("stage_observed_at")),
        _stage(
            context,
            "41",
            other.gage_height_ft if other else None,
            other.stage_observed_at if other else None,
        ),
    ]
    pier = report.lower_kenai_tides
    check = next((s for s in context.sources if s.source == "noaa_tides"), None)
    if pier and _usable(check, context.issued_at, "noaa_tides"):
        for kind, row in (("H", pier.next_high), ("L", pier.next_low)):
            if row and (
                row.tide_type != kind
                or row.station_id != pier.station_id
                or not row.predicted_at.tzinfo
                or not isfinite(row.height_ft)
                or not timedelta() <= row.predicted_at - context.issued_at <= timedelta(hours=30)
            ):
                pier = None
                break
    else:
        pier = None
    return LocalConditions(navigation=pins, stages=stages, lower_kenai_pier=pier)
