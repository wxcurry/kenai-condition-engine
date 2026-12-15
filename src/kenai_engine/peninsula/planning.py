"""Phase 1 website companion. All decisions stay scoped to one evidence release."""

from datetime import date
from typing import Literal, Self

from pydantic import AwareDatetime, Field, model_validator

from kenai_engine.models import Report
from kenai_engine.peninsula.calendar import (
    Calendar,
    VacationComparison,
    VacationRequest,
    build_calendar,
    compare_dates,
)
from kenai_engine.peninsula.context import Context
from kenai_engine.peninsula.evidence import SOURCES, Contract, Evidence, Receipt
from kenai_engine.peninsula.history import HistoricalExport, station_series
from kenai_engine.peninsula.local_conditions import LocalConditions, local_conditions
from kenai_engine.peninsula.trips import TripDecision, presets


class HistoryCheck(Contract):
    station_id: Literal["40", "41"]
    run_id: Literal["420"] = "420"
    state: Literal["checked", "conflicting", "missing", "malformed", "failed", "unavailable"]
    checked_at: AwareDatetime | None
    days: int = Field(ge=0)


class Method(Contract):
    id: Literal["M01", "M02", "M03", "M04", "M05", "M06", "M07", "M08"]
    target: str
    limitation: str
    forecast: Literal["withheld"] = "withheld"
    accuracy: None = None


METHODS = (
    Method(
        id="M01",
        target="Run acceleration",
        limitation="Only changes between observed periods are supported.",
    ),
    Method(
        id="M02",
        target="Run timing",
        limitation="Past passage milestones cannot establish this year's midpoint.",
    ),
    Method(
        id="M03",
        target="Daily passage",
        limitation=(
            "No independently validated forecast or error bounds. "
            "The one-day benchmark repeats the last observed daily count."
        ),
    ),
    Method(
        id="M04",
        target="River comparison",
        limitation="The two counters measure different runs. Matched catch and effort are missing.",
    ),
    Method(
        id="M05",
        target="Similar seasons",
        limitation="Historical date windows show past overlap only.",
    ),
    Method(
        id="M06", target="Crowds and parking", limitation="No independently checked occupancy feed."
    ),
    Method(
        id="M07",
        target="Dipnet productivity",
        limitation="Verified net-hours and catches are unavailable.",
    ),
    Method(
        id="M08",
        target="Reach and catch",
        limitation="No validated travel times or representative catches per angler-hour.",
    ),
)


class Planning(Contract):
    schema_version: Literal["1.0.0"] = "1.0.0"
    release_id: str = Field(pattern="^[a-f0-9]{64}$")
    mode: Literal["synthetic", "local_research"]
    issued_at: AwareDatetime
    expires_at: AwareDatetime
    alaska_date: date
    conditions: LocalConditions
    history_checks: list[HistoryCheck]
    calendar: Calendar
    presets: list[TripDecision]
    vacation_example: VacationComparison | None
    methods: list[Method]
    decision: Literal["information_only"] = "information_only"

    @model_validator(mode="after")
    def same_issue(self) -> Self:
        if self.issued_at >= self.expires_at or any(
            (trip.release_id, trip.mode, trip.issued_at, trip.expires_at)
            != (self.release_id, self.mode, self.issued_at, self.expires_at)
            for trip in self.presets
        ):
            raise ValueError("Trip preset from a different issue")
        for row in (self.calendar, self.vacation_example):
            if row and (row.alaska_date != self.alaska_date or row.mode != self.mode):
                raise ValueError("Calendar from a different issue")
        if self.mode != "synthetic" and self.vacation_example:
            raise ValueError("Example date request outside the synthetic pilot")
        return self


def planning(
    report: Report,
    evidence: Evidence,
    context: Context,
    attempts: list[Receipt],
    history: list[HistoricalExport],
) -> Planning:
    series = station_series(evidence, attempts, history)
    exports = {item.station: item for item in history}
    checks = []
    for key in SOURCES:
        item = exports.get(key)
        audit = item.audit if item else None
        checks.append(
            HistoryCheck(
                station_id=key,
                state=audit.state if audit else "failed" if item else "unavailable",
                checked_at=item.as_of if item else None,
                days=len(audit.days) if audit else 0,
            )
        )

    example = None
    if evidence.mode == "synthetic":
        year = evidence.alaska_date.year + 1
        example = compare_dates(
            VacationRequest(
                start=date(year, 7, 13),
                end=date(year, 7, 19),
                length_days=3,
                minimum_count=100,
                minimum_days=2,
            ),
            evidence,
            series,
        )
    return Planning(
        release_id=context.release_id,
        mode=evidence.mode,
        issued_at=evidence.issued_at,
        expires_at=evidence.expires_at,
        alaska_date=evidence.alaska_date,
        conditions=local_conditions(report, context),
        history_checks=checks,
        calendar=build_calendar(evidence, series),
        presets=presets(evidence, context),
        vacation_example=example,
        methods=list(METHODS),
    )
