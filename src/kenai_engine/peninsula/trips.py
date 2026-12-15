"""P11. Same-day arithmetic using explicit assumptions, never a fishing recommendation."""

from datetime import UTC, date, datetime, time, timedelta
from typing import Annotated, Literal, Self

from pydantic import AwareDatetime, Field, model_validator

from kenai_engine.peninsula.context import Context
from kenai_engine.peninsula.evidence import Contract, Evidence
from kenai_engine.peninsula_context import ALASKA

Clock = Annotated[str, Field(pattern=r"^(?:[01][0-9]|2[0-3]):[0-5][0-9]$")]
Minutes = Annotated[int, Field(ge=0, le=1440)]
Cents = Annotated[int, Field(ge=0, le=99_999_999)]
StationId = Literal["40", "41"]


class Exclusion(Contract):
    start: Clock
    end: Clock


class TripEstimate(Contract):
    """Private inputs scoped to one river. Times include delays and all non-fishing overhead."""

    station_id: StationId
    blocked_by: Literal["road", "access", "rules", "weather", "cancellation"] | None = None
    travel_minutes: Minutes | None = None
    travel_max_minutes: Minutes | None = None
    before_fishing_minutes: Minutes | None = Field(
        default=None,
        description="Fixed outbound minutes with all buffers. Remaining range covers return.",
    )
    unavailable_at_water: list[Exclusion] = Field(default_factory=list, max_length=24)
    cost_cents: Cents | None = None
    cost_max_cents: Cents | None = None
    cost_incomplete: bool = False

    @model_validator(mode="after")
    def check_ranges(self) -> Self:
        for lower, upper in (
            (self.travel_minutes, self.travel_max_minutes),
            (self.cost_cents, self.cost_max_cents),
        ):
            if upper is not None and (lower is None or upper < lower):
                raise ValueError("An upper estimate requires a lower or equal starting value")
        if self.cost_incomplete and (self.cost_max_cents is not None or self.cost_cents is None):
            raise ValueError("A partial cost requires only a known subtotal")
        if self.before_fishing_minutes is not None and (
            self.travel_minutes is None or self.before_fishing_minutes > self.travel_minutes
        ):
            raise ValueError("Outbound time must fit the round trip")
        if self.unavailable_at_water and self.before_fishing_minutes is None:
            raise ValueError("Split the round trip to evaluate unavailable periods")
        if any(block.end <= block.start for block in self.unavailable_at_water):
            raise ValueError("Unavailable periods must end later on the same day")
        return self


class TripRequest(Contract):
    start: date = Field(le=date(9998, 12, 31))
    end: date | None = None
    destination: Literal["both", "40", "41"] = "both"
    activity: Literal["bank", "boat", "personal"] = "bank"
    origin: Literal["Soldotna", "Kenai", "Anchorage", "Other"] | None = None
    access: Literal["Step-free route", "Short walk", "Toilets"] | None = None
    hours: int = Field(default=4, ge=1, le=24)
    departure: Clock | None = None
    deadline: Clock | None = None
    minimum: int | None = Field(default=None, ge=1, le=1440)
    budget_cents: Cents | None = None
    estimates: list[TripEstimate] = Field(default_factory=list, max_length=2)

    @model_validator(mode="after")
    def check_scope(self) -> Self:
        if self.end is not None and self.end < self.start:
            raise ValueError("End date precedes start date")
        stations = {estimate.station_id for estimate in self.estimates}
        if len(stations) != len(self.estimates) or (
            self.destination != "both" and stations - {self.destination}
        ):
            raise ValueError("Duplicate estimate or estimate outside the trip scope")
        return self


class TripOption(Contract):
    station_id: StationId
    place_id: str | None
    water_id: str | None
    state: Literal["blocked", "needs_verification", "planning_only", "unavailable"]
    usable_minutes: Minutes | None
    possible_minutes: Minutes | None
    window_start: AwareDatetime | None
    window_end: AwareDatetime | None
    cost_status: Literal["unknown", "no_limit", "within_estimate", "over_limit", "verify"]
    blockers: list[str]
    checks: list[str]
    permission: Literal["not_verified"] = "not_verified"


class TripDecision(Contract):
    schema_version: Literal["1.0.0"] = "1.0.0"
    release_id: str
    mode: Literal["synthetic", "local_research"]
    issued_at: AwareDatetime
    expires_at: AwareDatetime
    request: TripRequest
    options: list[TripOption]
    fallback: str
    ranking: None = None


def _instant(day: date, clock: str) -> datetime:
    local = datetime.combine(day, time.fromisoformat(clock), ALASKA)
    if local.utcoffset() != local.replace(fold=1).utcoffset():
        raise ValueError("Use an unambiguous Alaska time outside the clock change")
    return local.astimezone(UTC)


def _minutes(span: timedelta) -> int:
    return max(0, span // timedelta(minutes=1))


def _longest(start: datetime, end: datetime, blocks: list[tuple[datetime, datetime]]):
    """Compare contiguous intervals in elapsed time. Earlier wins equal durations."""
    best = (start, start)
    for left, right in [*sorted(blocks), (end, end)]:
        stop = min(left, end)
        if stop - start > best[1] - best[0]:
            best = (start, stop)
        start = max(start, right)
    return best


def _schedule(
    request: TripRequest,
    estimate: TripEstimate,
    evidence: Evidence,
    blockers: list[str],
    checks: list[str],
) -> tuple[int | None, int | None, datetime | None, datetime | None]:
    unknown = (None, None, None, None)
    if request.end and request.end != request.start:
        checks.append("Choose one day for departure and return.")
        return unknown
    if request.departure is None:
        checks.append("Add your departure time.")
    if request.deadline is None:
        checks.append("Add a same-day return deadline.")
    if request.minimum is None:
        checks.append("Set a minimum fishing duration to test your schedule.")
    minimum = request.minimum or 1
    travel = estimate.travel_minutes
    if travel is None:
        checks.append("Estimate both drives, delays, parking, walking, setup and packing.")
    if not request.departure or not request.deadline:
        if (travel or 0) + minimum > request.hours * 60:
            blockers.append("The available hours cannot cover travel and fishing.")
        return unknown
    depart = _instant(request.start, request.departure)
    end = min(_instant(request.start, request.deadline), depart + timedelta(hours=request.hours))
    if end <= depart:
        blockers.append("Return must be later than departure on the same day.")
        return unknown
    if depart < evidence.issued_at or end >= evidence.expires_at:
        checks.append("The evidence interval misses part of this outing. Recheck before travel.")
    if travel is None:
        if _minutes(end - depart) < minimum:
            blockers.append("The outing is too short even before travel.")
        return unknown
    maximum = estimate.travel_max_minutes if estimate.travel_max_minutes is not None else travel
    before = estimate.before_fishing_minutes
    first = last = None
    if before is None:
        low = max(0, _minutes(end - depart) - maximum)
        high = max(0, _minutes(end - depart) - travel)
    else:
        blocks = [
            (_instant(request.start, b.start), _instant(request.start, b.end))
            for b in estimate.unavailable_at_water
        ]
        arrival = depart + timedelta(minutes=before)
        finish = end - timedelta(minutes=travel - before)
        delay = timedelta(minutes=maximum - travel)
        first, last = _longest(arrival, finish - delay, blocks)
        a, b = _longest(arrival, finish, blocks)
        low, high = _minutes(last - first), _minutes(b - a)
        first, last = (first.astimezone(ALASKA), last.astimezone(ALASKA)) if low else (None, None)
    if high < minimum:
        blockers.append("No continuous window meets the minimum fishing time.")
    elif low < minimum:
        checks.append("The minimum fishing time depends on delays. Confirm both legs.")
    return low, high, first, last


def _cost(estimate: TripEstimate, budget: int | None, blockers: list[str], checks: list[str]):
    lower = estimate.cost_cents
    if lower is None:
        if budget is not None:
            checks.append("Add the total party cost to check the budget.")
        return "unknown"
    if budget is None:
        if estimate.cost_incomplete:
            checks.append("Only a subtotal is known. Confirm the remaining expenses.")
        return "no_limit"
    if lower > budget:
        blockers.append("The known party cost exceeds the budget.")
        return "over_limit"
    if estimate.cost_incomplete or (estimate.cost_max_cents or lower) > budget:
        checks.append("Confirm the full party cost before relying on the budget.")
        return "verify"
    return "within_estimate"


def _option(
    request: TripRequest, estimate: TripEstimate, evidence: Evidence, context: Context
) -> TripOption:
    station_id = estimate.station_id
    blockers: list[str] = []
    checks: list[str] = []
    if estimate.blocked_by:
        blockers.append(f"Excluded by the trip request ({estimate.blocked_by}).")
    if context.priority_notices or context.alerts or evidence.notice_count:
        checks.append("Read the priority notices and check their location and timing.")
    if context.unresolved_orders:
        checks.append("Review unresolved orders before choosing a water.")
    if request.origin is None:
        checks.append("Choose a starting town.")
    unsupported = request.activity != "bank"
    if unsupported:
        checks.append("Only sport bank fishing for sockeye is covered.")
    station = next((s for s in evidence.stations if s.station_id == station_id), None)
    if request.start != evidence.alaska_date:
        checks.append("No trip-specific evidence for this date.")
    elif not station or station.state != "observed":
        checks.append("No current count. Check the station date and monitoring status.")
    reference = next(
        (
            r
            for r in context.access_references
            if station_id == "40"
            and r.place_id == "soldotna_creek_park"
            and r.water_id == "soldotna_creek_park_kenai"
        ),
        None,
    )
    if reference is None:
        checks.append("No reviewed access reference for this river.")
    else:
        water = next(
            (
                w
                for w in context.waters
                if w.place_id == reference.place_id and w.water_id == reference.water_id
            ),
            None,
        )
        if not water or water.orders_check_status != "current":
            checks.append("The emergency order check for this water is incomplete.")
        if water and water.orders:
            checks.append("Check which matched orders apply to sockeye and your method.")
        check = context.point_checks.get(reference.place_id)
        if check and check.notices:
            checks.append("Read the weather notices for the access point.")
    if request.access:
        checks.append(f"No confirmed match for your requirement ({request.access}).")
    checks.extend(
        [
            "Verify sockeye rules and emergency orders for the exact water.",
            "Confirm entrance, hours, weather, road conditions and return route.",
        ]
    )
    low, high, first, last = _schedule(request, estimate, evidence, blockers, checks)
    cost_status = _cost(estimate, request.budget_cents, blockers, checks)
    if blockers:
        state = "blocked"
    elif unsupported:
        state = "unavailable"
    elif not request.origin or low is None or request.start != evidence.alaska_date:
        state = "planning_only"
    else:
        state = "needs_verification"
    return TripOption(
        station_id=station_id,
        place_id=reference.place_id if reference else None,
        water_id=reference.water_id if reference else None,
        state=state,
        usable_minutes=low,
        possible_minutes=high,
        window_start=None if estimate.blocked_by else first,
        window_end=None if estimate.blocked_by else last,
        cost_status=cost_status,
        blockers=blockers,
        checks=checks,
    )


def plan_trip(request: TripRequest, evidence: Evidence, context: Context) -> TripDecision:
    """Evaluate one private request against a verified release without saving it."""
    if (context.mode, context.issued_at, context.expires_at) != (
        evidence.mode,
        evidence.issued_at,
        evidence.expires_at,
    ):
        raise ValueError("Mismatched evidence and context")
    estimates = {row.station_id: row for row in request.estimates}
    options = [
        _option(request, estimates.get(key, TripEstimate(station_id=key)), evidence, context)
        for key in ("40", "41")
        if request.destination in {"both", key}
    ]
    return TripDecision(
        release_id=context.release_id,
        mode=context.mode,
        issued_at=context.issued_at,
        expires_at=context.expires_at,
        request=request,
        options=options,
        fallback=(
            "No verified alternative. Postpone fishing and check orders, access and travel "
            "again before selecting another time."
        ),
    )


def presets(evidence: Evidence, context: Context) -> list[TripDecision]:
    """Only fictional examples have transport and price estimates."""
    demo = evidence.mode == "synthetic"
    estimates = (
        [
            TripEstimate(
                station_id="40",
                travel_minutes=50,
                before_fishing_minutes=25,
                cost_cents=1500,
                cost_max_cents=2500,
            ),
            TripEstimate(
                station_id="41",
                travel_minutes=90,
                before_fishing_minutes=45,
                cost_cents=2500,
                cost_incomplete=True,
            ),
        ]
        if demo
        else []
    )
    return [
        plan_trip(
            TripRequest(
                start=evidence.alaska_date,
                origin="Soldotna",
                hours=hours,
                minimum=60,
                departure="12:00" if demo else None,
                deadline="20:00" if demo else None,
                budget_cents=3000 if demo else None,
                estimates=estimates,
            ),
            evidence,
            context,
        )
        for hours in (2, 4, 8)
    ]
