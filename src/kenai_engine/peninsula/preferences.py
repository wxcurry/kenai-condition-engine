"""P21 private comparisons of traveler estimates. No scores or crowd observations."""

from typing import Literal, Self

from pydantic import model_validator

from kenai_engine.peninsula.context import Context
from kenai_engine.peninsula.evidence import Contract, Evidence
from kenai_engine.peninsula.trips import (
    Minutes,
    StationId,
    TripDecision,
    TripEstimate,
    TripOption,
    TripRequest,
    plan_trip,
)


class PersonalRequest(TripRequest):
    priority: Literal["travel", "time", "cost", "quiet"] | None = None
    preferred_travel_minutes: Minutes | None = None
    max_travel_minutes: Minutes | None = None
    quiet_extra_minutes: Minutes | None = None

    @model_validator(mode="after")
    def check_preferences(self) -> Self:
        if (
            self.preferred_travel_minutes is not None
            and self.max_travel_minutes is not None
            and self.preferred_travel_minutes > self.max_travel_minutes
        ):
            raise ValueError("Preferred travel exceeds the hard maximum")
        if self.quiet_extra_minutes is not None and self.priority != "quiet":
            raise ValueError("Extra travel allowance requires the quiet priority")
        return self


class Comparison(Contract):
    state: Literal[
        "not_requested",
        "single_route",
        "blocked",
        "unsupported",
        "missing",
        "overlap",
        "separated",
        "crowds_unknown",
    ]
    unit: Literal["minutes", "party_cents"] | None = None
    # Absolute difference between the two intervals, including zero if they touch.
    gap_min: int | None = None
    gap_max: int | None = None
    lower_station_id: StationId | None = None
    quiet_allowance: Literal["within", "exceeds", "uncertain"] | None = None
    crowd_evidence: Literal["unavailable"] = "unavailable"


class PersonalDecision(TripDecision):
    request: PersonalRequest
    comparison: Comparison


def _travel_limits(request: PersonalRequest, row: TripEstimate, option: TripOption) -> TripOption:
    checks = list(option.checks)
    blockers = list(option.blockers)
    low = row.travel_minutes
    high = row.travel_max_minutes if row.travel_max_minutes is not None else low
    maximum = request.max_travel_minutes
    preferred = request.preferred_travel_minutes
    if maximum is not None:
        if low is None:
            checks.append("Travel time unknown. Verify your round-trip limit.")
        elif low > maximum:
            blockers.append("Even the shortest round trip exceeds your travel limit.")
        elif high is not None and high > maximum:
            checks.append("Delays could exceed your travel limit.")
    if preferred is not None and low is not None and high is not None:
        if low > preferred:
            checks.append("The round trip is longer than preferred.")
        elif high > preferred:
            checks.append("Delays could make the round trip longer than preferred.")
    if request.priority == "quiet":
        checks.append("Crowd level unknown. Check the exact site and time.")
    updates: dict = {"checks": checks, "blockers": blockers}
    if blockers or option.state == "unavailable":
        updates.update(window_start=None, window_end=None)
    if blockers:
        updates["state"] = "blocked"
    return option.model_copy(update=updates)


def _interval(
    request: PersonalRequest, row: TripEstimate, option: TripOption
) -> tuple[int, int] | None:
    if request.priority == "time":
        if option.usable_minutes is None or option.possible_minutes is None:
            return None
        return option.usable_minutes, option.possible_minutes
    if request.priority == "cost":
        if row.cost_incomplete:
            return None
        low, high = row.cost_cents, row.cost_max_cents
    else:
        low, high = row.travel_minutes, row.travel_max_minutes
    if low is None:
        return None
    return low, high if high is not None else low


def _compare(
    request: PersonalRequest, options: list[TripOption], estimates: dict[StationId, TripEstimate]
) -> Comparison:
    if not request.priority:
        return Comparison(state="not_requested")
    if len(options) != 2:
        return Comparison(state="single_route")
    if any(option.blockers for option in options):
        return Comparison(state="blocked")
    if request.activity != "bank" or request.end not in (None, request.start):
        return Comparison(state="unsupported")
    a, b = [_interval(request, estimates[o.station_id], o) for o in options]
    if not request.origin or a is None or b is None:
        return Comparison(state="missing")
    minimum = max(0, a[0] - b[1], b[0] - a[1])
    maximum = max(a[1] - b[0], b[1] - a[0])
    allowance = request.quiet_extra_minutes
    quiet = None
    if allowance is not None:
        quiet = (
            "within" if maximum <= allowance else "exceeds" if minimum > allowance else "uncertain"
        )
    state = "separated" if minimum else "overlap"
    return Comparison(
        state="crowds_unknown" if request.priority == "quiet" else state,
        unit="party_cents" if request.priority == "cost" else "minutes",
        gap_min=minimum,
        gap_max=maximum,
        lower_station_id=options[0 if a[1] < b[0] else 1].station_id if minimum else None,
        quiet_allowance=quiet,
    )


def personalize(request: PersonalRequest, evidence: Evidence, context: Context) -> PersonalDecision:
    """Apply private limits after P11 feasibility without changing archived preset schemas."""
    base = plan_trip(request, evidence, context)
    estimates = {row.station_id: row for row in request.estimates}
    options = []
    for option in base.options:
        key = option.station_id
        estimates.setdefault(key, TripEstimate(station_id=key))
        options.append(_travel_limits(request, estimates[key], option))
    return PersonalDecision(
        **base.model_dump(exclude={"request", "options"}),
        request=request,
        options=options,
        comparison=_compare(request, options, estimates),
    )
