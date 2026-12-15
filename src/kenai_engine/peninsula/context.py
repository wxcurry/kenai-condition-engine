"""Supplement the small comparison with scoped notices and evidence for review."""

from typing import Literal

from pydantic import AwareDatetime

from kenai_engine.models import (
    Alert,
    PriorityNotice,
    Regulation,
    Report,
    SourceFreshnessStatus,
    SourceStatus,
    SourceWarning,
    SpotWeatherCheck,
)
from kenai_engine.peninsula.evidence import Contract, Evidence, Receipt


class Check(Contract):
    source: str
    fetched_at: AwareDatetime
    status: Literal["ok", "degraded", "error", "unverified"]
    report_status: SourceStatus | None
    freshness: SourceFreshnessStatus | None
    last_success_at: AwareDatetime | None
    count_audit: Literal["checked", "missing", "malformed", "conflicting"] | None
    rows_seen: int | None
    season_days: int | None
    explicit_gaps: int | None


class WaterCheck(Contract):
    place_id: str
    water_id: str
    orders_check_status: str
    attempted_at: AwareDatetime | None
    checked_at: AwareDatetime | None
    unmatched: int
    orders: list[Regulation]
    source: str
    permission: Literal["not_verified"] = "not_verified"


class AccessReference(Contract):
    place_id: str
    water_id: str
    guide_year: int
    official_map: str
    visitor_guide: str
    documented: list[str]
    needs_field_check: list[str]


class Context(Contract):
    schema_version: Literal["1.0.0"] = "1.0.0"
    release_id: str
    mode: Literal["synthetic", "local_research"]
    issued_at: AwareDatetime
    expires_at: AwareDatetime
    priority_notices: list[PriorityNotice]
    alerts: list[Alert]
    warnings: list[SourceWarning]
    emergency_orders: list[Regulation]
    unresolved_orders: list[Regulation] | None
    reviewed_notices: list[Regulation] | None
    orders_url: str | None
    waters: list[WaterCheck]
    point_checks: dict[str, SpotWeatherCheck | None]
    sources: list[Check]
    access_references: list[AccessReference]
    # No current rule or access conclusion is supported by the pilot.
    decision: Literal["information_only"] = "information_only"


def context(report: Report, data: Evidence, attempts: list[Receipt], release_id: str) -> Context:
    rules = report.spot_rules
    expected = {place.id: set(place.waters) for place in data.places}
    waters = []
    if rules:
        seen = set()
        for spot in rules.spots:
            keys = {water.water_id for water in spot.waters}
            if (
                spot.location_id in seen
                or expected.get(spot.location_id) != keys
                or len(keys) != len(spot.waters)
            ):
                raise ValueError("Ambiguous place or water scope")
            seen.add(spot.location_id)
            for water in spot.waters:
                waters.append(
                    WaterCheck(
                        place_id=spot.location_id,
                        water_id=water.water_id,
                        orders_check_status=water.orders_check_status,
                        attempted_at=water.orders_last_attempt_at,
                        checked_at=water.orders_last_checked_at,
                        unmatched=water.unmatched_notice_count,
                        orders=water.matched_orders,
                        source=water.rulebook_url,
                    )
                )
        if seen != set(expected):
            raise ValueError("Incomplete water crosswalk")

    health = {(item.source, item.last_checked_at): item for item in report.source_health}
    sources = []
    for row in attempts:
        counts = row.counts
        check = health.get((row.source, row.fetched_at)) if data.mode == "local_research" else None
        sources.append(
            Check(
                source=row.source,
                fetched_at=row.fetched_at,
                status=row.status,
                report_status=check.status if check else None,
                freshness=check.freshness_status if check else None,
                last_success_at=check.last_success_at if check else None,
                count_audit=counts.state if counts else None,
                rows_seen=counts.rows if counts else None,
                season_days=len(counts.days) if counts else None,
                explicit_gaps=sum(value is None for value in counts.days.values())
                if counts
                else None,
            )
        )
    access = []
    if "soldotna_creek_park_kenai" in expected.get("soldotna_creek_park", set()):
        access.append(
            AccessReference(
                place_id="soldotna_creek_park",
                water_id="soldotna_creek_park_kenai",
                guide_year=2025,
                official_map=(
                    "https://www.adfg.alaska.gov/static/regulations/fishregulations/"
                    "PDFs/southcentral/2026sc_sfregs_kenai_river.pdf#page=6"
                ),
                visitor_guide=(
                    "https://visitsoldotna.com/wp-content/uploads/2025/05/"
                    "2025-Soldotna-Visitor-Guide-compressed.pdf#page=55"
                ),
                documented=["boardwalk", "stairs", "toilets", "picnic tables"],
                needs_field_check=[
                    "step-free route",
                    "walking distance",
                    "parking",
                    "open amenities",
                ],
            )
        )
    return Context(
        access_references=access,
        release_id=release_id,
        mode=data.mode,
        issued_at=data.issued_at,
        expires_at=data.expires_at,
        priority_notices=report.priority_notices,
        alerts=report.alerts,
        warnings=report.warnings,
        emergency_orders=report.emergency_orders,
        unresolved_orders=rules.unresolved_orders if rules else None,
        reviewed_notices=rules.reviewed_regional_notices if rules else None,
        orders_url=rules.orders_url if rules else None,
        waters=waters,
        point_checks={loc.id: loc.nws_check for loc in report.locations},
        sources=sources,
    )
