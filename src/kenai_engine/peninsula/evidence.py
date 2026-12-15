"""Freeze the v1 producer's evidence before any web interpretation or serialization."""

import hashlib
import sqlite3
from datetime import date, datetime, timedelta
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from kenai_engine.models import Report
from kenai_engine.peninsula.counts import CountAudit, audit_counts
from kenai_engine.peninsula_context import ALASKA, coverage
from kenai_engine.public_access import FACILITIES
from kenai_engine.scoring import FRESHNESS_LIMIT_HOURS
from kenai_engine.seasonal_sources import active_fish_count_runs
from kenai_engine.sources.adfg_fish_counts import AdfgFishCountsAdapter
from kenai_engine.sources.kasilof import KasilofCountsAdapter, KasilofGaugeAdapter
from kenai_engine.spot_rules import WATERS

KENAI = AdfgFishCountsAdapter.source_name
KASILOF = KasilofCountsAdapter.source_name
SOURCES = {"40": KENAI, "41": KASILOF}


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True, allow_inf_nan=False)


class Receipt(Contract):
    source: str
    fetched_at: AwareDatetime
    sha256: str = Field(pattern="^[a-f0-9]{64}$")
    status: Literal["ok", "degraded", "error", "unverified"]
    counts: CountAudit | None = None


def receipts(connection: sqlite3.Connection) -> list[Receipt]:
    rows = connection.execute(
        """
        SELECT s.source, s.fetched_at, s.payload,
               (SELECT h.status FROM source_health h
                WHERE h.source=s.source AND h.checked_at=s.fetched_at
                ORDER BY h.id DESC LIMIT 1)
        FROM raw_snapshots s
        WHERE s.id=(SELECT MAX(id) FROM raw_snapshots WHERE source=s.source)
        ORDER BY s.source
        """
    )
    result = []
    by_source = {source: station for station, source in SOURCES.items()}
    for name, at, body, status in rows:
        fetched = datetime.fromisoformat(at)
        day = fetched.astimezone(ALASKA).date()
        station = by_source.get(name)
        counts = None
        if station and status == "ok" and in_window(station, day):
            counts = audit_counts(body, station, day)
        result.append(
            Receipt(
                source=name,
                fetched_at=fetched,
                sha256=hashlib.sha256(body.encode()).hexdigest(),
                status=status or "unverified",
                counts=counts,
            )
        )
    return result


class Observation(Contract):
    day: date
    daily_count: int = Field(ge=0)


class Station(Contract):
    station_id: Literal["40", "41"]
    run_id: Literal["420"] = "420"
    river: str
    reach: str
    source_url: str
    state: Literal[
        "observed",
        "off_season",
        "unsupported",
        "missing",
        "failed",
        "stale",
        "conflicting",
        "unverified",
    ]
    observation: Observation | None
    trend: Literal["rising", "steady", "fading", "unavailable"] = "unavailable"


class Place(Contract):
    id: str
    name: str
    kind: Literal["navigation_only", "reach"]
    waters: dict[str, str]
    weather: Literal["unverified", "checked", "notices"]
    current_access: Literal["unknown"] = "unknown"
    fishing_permission: Literal["not_verified"] = "not_verified"


class Evidence(Contract):
    schema_version: Literal["1.0.0"] = "1.0.0"
    mode: Literal["synthetic", "local_research"]
    issued_at: AwareDatetime
    expires_at: AwareDatetime
    alaska_date: date
    stations: list[Station]
    places: list[Place]
    notice_count: int = Field(ge=0)
    unresolved_orders: int | None = Field(ge=0)
    rule_check: Literal["review_required", "unavailable"]
    decision: Literal["information_only"] = "information_only"
    ranking: None = None
    catch_prediction: None = None


def in_window(station: str, day: date) -> bool:
    if station == "41":
        return day.month in {6, 7, 8}
    return any(
        (run.count_location_id, run.species_id) == (40, 420) for run in active_fish_count_runs(day)
    )


def station_evidence(report: Report, station: str, checks: dict[str, Receipt]) -> Station:
    now = report.generated_at
    today = now.astimezone(ALASKA).date()
    expected = next(c for c in coverage() if c.count_station_id == station)
    base = Station(
        station_id=station,
        river=expected.water,
        reach=expected.reach,
        source_url=expected.count_source_url,
        state="unsupported",
        observation=None,
    )
    registered = [c for c in report.fishery_coverage if c.id == expected.id]
    if registered != [expected]:
        return base
    if not in_window(station, today):
        return base.model_copy(update={"state": "off_season"})
    receipt = checks.get(SOURCES[station])
    if not receipt or receipt.status == "unverified":
        return base.model_copy(update={"state": "unverified"})
    if receipt.status != "ok":
        return base.model_copy(update={"state": "failed"})
    if now - receipt.fetched_at >= timedelta(hours=FRESHNESS_LIMIT_HOURS[KENAI]):
        return base.model_copy(update={"state": "stale"})

    audit = receipt.counts
    if audit is not None:
        if audit.station != station or audit.state == "malformed":
            return base.model_copy(update={"state": "unverified"})
        if audit.state != "checked":
            return base.model_copy(update={"state": audit.state})
        if not audit.days or audit.days[max(audit.days)] is None:
            return base.model_copy(update={"state": "missing"})

    trend = "unavailable"
    if station == "40":
        rows = [r for r in report.run_comparisons if (r.station_id, r.run_id) == ("40", "420")]
        if len(rows) > 1:
            return base.model_copy(update={"state": "conflicting"})
        if not rows:
            return base.model_copy(update={"state": "missing"})
        day, count = rows[0].observed_on, rows[0].daily_count
        scoped = [
            row
            for row in report.fish_counts
            if (row.count_location_id, row.species_id) == ("40", "420")
        ]
        if day is not None and count is not None:
            if not scoped or max(row.observation_date for row in scoped) < day:
                return base.model_copy(update={"state": "unverified"})
            latest = [row for row in scoped if row.observation_date >= day]
            if any(
                row.parser_degraded or row.manual_review_required or row.daily_count is None
                for row in latest
            ):
                return base.model_copy(update={"state": "unverified"})
            if any(row.observation_date != day or row.daily_count != count for row in latest):
                return base.model_copy(update={"state": "conflicting"})
        if report.run_passage and report.run_passage.observed_on == day:
            trend = report.run_passage.trend
    else:
        context = report.kasilof_context
        if not context:
            return base.model_copy(update={"state": "missing"})
        day, count = context.sockeye_observed_on, context.sockeye_daily_count
    if day is None or count is None:
        return base.model_copy(update={"state": "missing"})
    if day > receipt.fetched_at.astimezone(ALASKA).date() or not in_window(station, day):
        return base.model_copy(update={"state": "conflicting"})
    if (today - day).days > 3:
        return base.model_copy(update={"state": "stale"})
    if audit is not None:
        if max(audit.days) != day or audit.days[day] != count:
            return base.model_copy(update={"state": "conflicting"})
        if any(audit.days.get(day - timedelta(days=i)) is None for i in range(6)):
            trend = "unavailable"
    observation = Observation(day=day, daily_count=count)
    return base.model_copy(update={"state": "observed", "observation": observation, "trend": trend})


def places(report: Report) -> list[Place]:
    result = []
    for location in report.locations:
        if location.id not in WATERS:
            raise ValueError(f"Unknown location {location.id}")
        check = location.nws_check
        weather = "unverified"
        if check and check.notices:
            weather = "notices"
        elif check and check.verified and check.checked_at.tzinfo:
            age = report.generated_at - check.checked_at
            if timedelta() <= age < timedelta(hours=FRESHNESS_LIMIT_HOURS["nws"]):
                weather = "checked"
        result.append(
            Place(
                id=location.id,
                name=location.name,
                kind="navigation_only" if location.id in FACILITIES else "reach",
                waters={key: label for key, label, _ in WATERS[location.id]},
                weather=weather,
            )
        )
    if len({p.id for p in result}) != len(result):
        raise ValueError("Duplicate place")
    return result


def project(report: Report, attempts: list[Receipt], *, synthetic: bool) -> Evidence:
    now = report.generated_at
    if not now.tzinfo or report.expires_at <= now:
        raise ValueError("Invalid issue interval")
    today = now.astimezone(ALASKA).date()
    checks = {row.source: row for row in attempts}
    if len(checks) != len(attempts) or any(row.fetched_at > now for row in attempts):
        raise ValueError("Duplicate source or future receipt")
    rules = report.spot_rules
    deadlines = [
        report.expires_at,
        datetime.combine(today + timedelta(days=1), datetime.min.time(), ALASKA),
    ]
    for row in attempts:
        if row.counts is not None:
            observed = row.counts.days
            captured = row.fetched_at.astimezone(ALASKA).date()
            if SOURCES[row.counts.station] != row.source or any(
                day > captured or day.year != captured.year for day in observed
            ):
                raise ValueError("Count evidence outside its capture scope")
        source = {KASILOF: KENAI, KasilofGaugeAdapter.source_name: "usgs"}.get(
            row.source, row.source
        )
        if source in FRESHNESS_LIMIT_HOURS:
            end = row.fetched_at + timedelta(hours=FRESHNESS_LIMIT_HOURS[source])
            if end > now:
                deadlines.append(end)
    for location in report.locations:
        check = location.nws_check
        if check and check.checked_at.tzinfo:
            end = check.checked_at + timedelta(hours=FRESHNESS_LIMIT_HOURS["nws"])
            if end > now:
                deadlines.append(end)
    boundaries = [time for alert in report.alerts for time in (alert.effective, alert.expires)]
    boundaries.extend(
        time
        for loc in report.locations
        if loc.nws_check
        for notice in loc.nws_check.notices
        for time in (notice.effective, notice.expires)
    )
    for boundary in boundaries:
        if boundary:
            try:
                at = datetime.fromisoformat(boundary)
            except ValueError:
                continue  # Preserve ambiguous text for review.
            if at.tzinfo and at > now:
                deadlines.append(at)
    return Evidence(
        mode="synthetic" if synthetic else "local_research",
        issued_at=now,
        expires_at=min(deadlines),
        alaska_date=today,
        stations=[station_evidence(report, station, checks) for station in SOURCES],
        places=places(report),
        notice_count=len(report.priority_notices),
        unresolved_orders=len(rules.unresolved_orders) if rules else None,
        rule_check="review_required" if rules and rules.alaska_date == today else "unavailable",
    )
