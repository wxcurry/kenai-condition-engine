"""One dated alternative from already resolved, dated public activity facts."""

from datetime import date, datetime, timedelta
from typing import Annotated, Literal

from pydantic import AwareDatetime, Field, ValidationError

from kenai_engine.peninsula.evidence import Contract
from kenai_engine.peninsula.trips import Cents, Clock, Minutes, TripRequest, _instant
from kenai_engine.peninsula_context import ALASKA

Journey = Literal["day", "camp", "boat", "transfer"]
Admission = Literal["included", "quote", "reserved"]
Disruption = Literal["fishing", "outing", "place", "entrance"]
Name = Annotated[str, Field(min_length=1)]
SourceURL = Annotated[str, Field(pattern=r"^https://[^\s@]+$")]


ActivityId = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_-]{0,95}$")]


class BackupRequest(TripRequest):
    """One freshly checked private-car outing. Never reuse a fishing cost or saved consent."""

    confirmed_activity: ActivityId | None = None
    recheck_activity: ActivityId | None = None
    round_trip_cents: Cents | None = None
    party_quote_cents: Cents | None = None
    booked_start: Clock | None = None
    booked_end: Clock | None = None
    check_in_lead: Minutes | None = None
    booking_confirmed: bool = False
    shore_arrival: Clock | None = None
    pickup: Clock | None = None
    pickup_lead: Minutes | None = None
    return_confirmed: bool = False
    offline_plan_confirmed: bool = False

    trail_confirmed: bool = False


class FishingRequest(BackupRequest):
    fishery: Name
    rules_confirmed: bool = False
    bank_confirmed: bool = False
    ice_checked_on: date | None = None
    ice_plan_confirmed: bool = False
    guide_confirmed: bool = False
    marine_confirmed: bool = False


class PublicActivity(Contract):
    activity_id: Name
    activity: Name
    place_id: Name
    place: Name
    entrance_id: Name
    entrance: Name
    sources: list[SourceURL]
    next_check: date
    unknowns: list[str] = []


class Candidate(PublicActivity):
    """One entrance and service window. Times use slowest legs and fees cover the party."""

    category: Name
    origin: Name
    day: date
    opens: Clock | None = None
    closes: Clock | None = None
    last_start: Clock | None = None
    outbound_minutes: Minutes | None = None
    parking_minutes: Minutes | None = None
    visit_minutes: Annotated[int, Field(gt=0, le=1440)] | None = None
    return_minutes: Minutes | None = None
    cost_cents: Cents | None = None
    cost_max_cents: Cents | None = None
    step_free: bool | None = None
    short_walk: bool | None = None
    toilets: bool | None = None
    checks: list[str] = []
    closed: bool = False
    drive_scope: Name | None = None
    admission: Admission = "included"
    minimum_quote: Cents = 0
    arrival_minutes: Minutes = 0
    journey: Journey = "day"
    fishery: Name | None = None
    turnaround_minutes: Minutes | None = None
    wildlife_reviewed: bool = False


class Alternative(PublicActivity):
    reason: str
    latest_departure: Clock
    outbound_minutes: Minutes
    parking_minutes: Minutes
    visit_minutes: Minutes
    return_minutes: Minutes
    contingency_minutes: Minutes
    cost_cents: Cents
    cost_max_cents: Cents


class BackupDecision(Contract):
    schema_version: Literal["1.0.0"] = "1.0.0"
    issued_at: AwareDatetime
    day: date
    deadline: Clock | None
    state: Literal["match", "no_match"]
    checks: list[str]
    alternative: Alternative | None


def _checks(
    c: Candidate, request: TripRequest, disruption: Disruption, affected_id: str | None
) -> list[str]:
    if c.day != request.start or c.origin != request.origin:
        return ["Verify service and travel for this date and starting town."]
    if c.closed or (disruption == "place" and affected_id == c.place_id):
        return ["The venue or activity is closed."]
    if disruption == "entrance" and affected_id == c.entrance_id:
        return ["This route uses the closed entrance."]
    if disruption == "outing":
        if (
            not isinstance(request, FishingRequest)
            or not c.drive_scope
            or request.confirmed_activity != c.activity_id
            or c.category != "fishing"
            or c.fishery != request.fishery
        ):
            return ["Choose a reviewed water, species and method."]
        if not request.rules_confirmed:
            return ["Confirm licenses, current rules and emergency orders for this fishery."]
        method = request.fishery.rsplit("_", 1)[-1]
        if method == "bank":
            if not request.bank_confirmed:
                return ["Confirm legal access, stable dry bank and open water today."]
        elif method == "ice":
            if request.ice_checked_on != c.day or not request.ice_plan_confirmed:
                return ["Confirm today’s professional ice check and your safety plan."]
        elif method in {"guided", "offshore"}:
            if c.journey != "boat" or c.admission != "reserved" or not request.guide_confirmed:
                return ["Verify the licensed operator, launch and booked return."]
            if method == "offshore" and not request.marine_confirmed:
                return ["Confirm marine conditions, charter permits and federal rules."]
        else:
            return ["Choose a reviewed fishing method."]
    elif "fish" in c.category.casefold():
        return ["This activity depends on fishing."]
    checks = list(c.checks)
    if c.category == "hiking" and not (
        isinstance(request, BackupRequest)
        and request.trail_confirmed
        and request.confirmed_activity == c.activity_id
        and c.turnaround_minutes
        and c.visit_minutes
        and 2 * c.turnaround_minutes < c.visit_minutes
    ):
        checks.append("Confirm the trail, daylight, equipment, hazards and turnaround limit.")
    if c.category == "wildlife" and not c.wildlife_reviewed:
        checks.append("Confirm wildlife publication clearance.")
    if not c.sources or c.next_check <= (request.end or request.start):
        checks.append("Refresh the supporting evidence before this visit.")
    if not c.opens or not c.closes:
        checks.append("Confirm opening and closing hours.")
    if c.outbound_minutes is None:
        checks.append("Verify the outbound route.")
    if c.return_minutes is None:
        checks.append("Verify the return route.")
    if c.parking_minutes is None:
        checks.append("Check parking and arrival time.")
    if c.visit_minutes is None:
        checks.append("Confirm the minimum visit duration.")
    if request.access:
        supported = {
            "Step-free route": c.step_free,
            "Short walk": c.short_walk,
            "Toilets": c.toilets,
        }[request.access]
        if supported is None:
            checks.append(f"Verify the requirement for the entire outing ({request.access}).")
        elif not supported:
            checks.append(f"The outing does not meet the requirement ({request.access}).")
    maximum = c.cost_max_cents if c.cost_max_cents is not None else c.cost_cents
    if c.cost_cents is None or maximum < c.cost_cents:
        checks.append("Confirm the total party cost including travel.")
    elif request.budget_cents is not None and maximum > request.budget_cents:
        checks.append("The upper party cost exceeds the budget.")
    return checks


def _schedule(
    c: Candidate, departure: datetime, deadline: datetime, contingency: int, disruption: Disruption
) -> Alternative | str:
    before = timedelta(minutes=c.outbound_minutes + c.parking_minutes + c.arrival_minutes)
    after = timedelta(minutes=c.return_minutes + contingency)
    visit = timedelta(minutes=c.visit_minutes)
    first = _instant(c.day, c.opens)
    finish_day = c.day + timedelta(days=c.journey == "camp")
    last = _instant(finish_day, c.closes) - visit
    if c.last_start:
        last = min(last, _instant(c.day, c.last_start))
    earliest = max(first, departure + before)
    if earliest > last:
        return "The visit misses the last start or runs beyond closing."
    latest = min(last, deadline - after - visit) - before
    if earliest + visit + after > deadline:
        return "The visit and round trip exceed the available time."
    if latest.astimezone(ALASKA).date() != c.day:
        return "The outbound trip would fall outside the selected departure date."
    clock = latest.astimezone(ALASKA).strftime("%H:%M")
    # A repeated local hour cannot be represented by the public clock alone.
    _instant(c.day, clock)
    reasons = {
        "outing": "Time and cost fit. Recheck fishing rules and conditions.",
        "fishing": "This visit fits the return deadline and does not require fishing.",
        "place": "This visit avoids the closed place and fits the return deadline.",
        "entrance": "This route avoids the closed entrance and fits the return deadline.",
    }
    return Alternative(
        **c.model_dump(include=set(PublicActivity.model_fields)),
        reason=reasons[disruption]
        + (
            f" Turn back within {c.turnaround_minutes} minutes of starting the hike."
            " Return earlier if conditions change."
            if c.turnaround_minutes
            else ""
        )
        + (
            f" Estimated drives and visit from town center. {c.drive_scope}"
            if c.drive_scope
            else ""
        ),
        latest_departure=clock,
        outbound_minutes=c.outbound_minutes,
        parking_minutes=c.parking_minutes + c.arrival_minutes,
        visit_minutes=c.visit_minutes,
        return_minutes=c.return_minutes,
        contingency_minutes=contingency,
        cost_cents=c.cost_cents,
        cost_max_cents=c.cost_max_cents if c.cost_max_cents is not None else c.cost_cents,
    )


def _private_drive(c: Candidate, request: BackupRequest) -> Candidate | str:
    if request.round_trip_cents is None:
        return "Enter the party’s round-trip driving cost for this backup."
    if c.cost_cents is None or c.cost_max_cents is None:
        return "Verify all parking and admission charges."
    extra = request.round_trip_cents
    updates = {}
    if c.admission != "included":
        quote = request.party_quote_cents
        if quote is None or quote < c.minimum_quote:
            return "Confirm the full party price including taxes and booking fees."
        extra += quote
    elif request.party_quote_cents is not None:
        return "Check the activity selection before including a separate price."
    if c.admission == "reserved":
        slot = request.booked_start
        end = request.booked_end
        if (
            not request.booking_confirmed
            or slot is None
            or end is None
            or request.check_in_lead is None
        ):
            return "Confirm a reservation for this date, its times and check-in lead."
        if not c.opens or not c.last_start or not c.opens <= slot <= c.last_start:
            return "The reserved start falls outside the reviewed visit window."
        finish_day = c.day
        if c.journey != "day" and not (request.return_confirmed and request.offline_plan_confirmed):
            return "Confirm the return, contingency arrangements and offline trip details."
        if c.journey == "camp":
            finish_day += timedelta(days=1)
            if not "08:00" <= end <= "11:00":
                return "Choose a confirmed next-day departure between 08:00 and 11:00."
        elif not c.closes or not slot < end <= c.closes or not c.visit_minutes:
            return "The reserved visit must end after its start and before closing."
        try:
            booked_minutes = int(
                (_instant(finish_day, end) - _instant(c.day, slot)).total_seconds() / 60
            )
        except ValueError as error:
            return str(error)
        if c.journey == "transfer":
            arrival, pickup = request.shore_arrival, request.pickup
            if (
                not arrival
                or not pickup
                or request.pickup_lead is None
                or not slot < arrival < pickup < end
            ):
                return "Confirm both legs, destination arrival, return departure and check-in."
            try:
                ashore = _instant(c.day, pickup) - _instant(c.day, arrival)
            except ValueError as error:
                return str(error)
            return_lead = max(30, request.pickup_lead)
            if ashore < timedelta(minutes=c.visit_minutes + return_lead):
                return (
                    "The visit and return check-in do not fit between arrival and return departure."
                )
            c = c.model_copy(
                update={
                    "drive_scope": f"{c.drive_scope} Arrive at destination {arrival}, "
                    f"return departure {pickup}. Allow {return_lead} minutes for check-in."
                }
            )
        if c.journey == "boat" and booked_minutes != c.visit_minutes:
            return "Confirm the published round-trip sailing times."
        if c.journey == "camp":
            updates["closes"] = end
        lead = max(c.arrival_minutes, request.check_in_lead)
        updates.update(
            opens=slot,
            visit_minutes=max(booked_minutes, c.visit_minutes),
            last_start=slot,
            arrival_minutes=lead,
            drive_scope=f"{c.drive_scope} Start {c.day} at {slot}, "
            f"finish {finish_day} at {end} Alaska time. "
            f"Allow {lead} minutes for check-in in addition to parking.",
        )
    elif (
        request.booking_confirmed
        or request.booked_start
        or request.booked_end
        or request.check_in_lead is not None
    ):
        return "This visit has no reviewed reservation slot."
    if c.cost_max_cents + extra > 99_999_999:
        return "Party cost exceeds the supported range."
    return c.model_copy(
        update={
            **updates,
            "cost_cents": c.cost_cents + extra,
            "cost_max_cents": c.cost_max_cents + extra,
        }
    )


def decide_backup(
    request: TripRequest,
    candidates: list[Candidate],
    *,
    issued_at: datetime,
    disruption: Disruption = "fishing",
    affected_id: str | None = None,
    contingency_minutes: int = 15,
) -> BackupDecision:
    """Return the first feasible supplied option, keeping trip details out of the export."""
    if issued_at.utcoffset() is None:
        raise ValueError("A timezone is required for the issue time")
    if disruption not in ("place", "entrance", "fishing", "outing"):
        raise ValueError("Unknown disruption")
    if type(contingency_minutes) is not int or not 0 <= contingency_minutes <= 1440:
        raise ValueError("Invalid contingency")
    base = dict(issued_at=issued_at, day=request.start, deadline=request.deadline)

    def gap(checks: list[str]) -> BackupDecision:
        return BackupDecision(
            **base, state="no_match", checks=list(dict.fromkeys(checks)), alternative=None
        )

    checks = []
    if disruption in ("place", "entrance") and not affected_id:
        checks.append("Identify the affected place or entrance.")
    overnight = request.end is not None and request.end != request.start
    if overnight and request.end != request.start + timedelta(days=1):
        checks.append("Choose one day or one campground night.")
    if not request.origin:
        checks.append("Choose a starting town.")
    if not request.departure or not request.deadline:
        checks.append("Provide departure and return times.")
    if not candidates:
        checks.append(
            "No reviewed opening hours and round-trip route for this date. "
            "Confirm both with the venue."
        )
    if checks:
        return gap(checks)
    try:
        departure = _instant(request.start, request.departure)
        deadline = min(
            _instant(request.end or request.start, request.deadline),
            departure + timedelta(hours=request.hours),
        )
    except ValueError as error:
        return gap([str(error)])
    if departure < issued_at:
        return gap(["Choose a departure that has not already passed."])
    if departure >= deadline:
        return gap(["Return must follow departure."])
    target = request.confirmed_activity if isinstance(request, BackupRequest) else None
    recheck = request.recheck_activity if isinstance(request, BackupRequest) else None
    if recheck and target:
        return gap(["Recheck a saved activity separately from a new confirmation."])
    if target or recheck:
        candidates = [c for c in candidates if c.activity_id == (target or recheck)]
        if not candidates:
            return gap(["No reviewed route and opening for the selected activity on this date."])
    if recheck:
        candidates = [c for c in candidates if c.origin == request.origin]
        if not candidates:
            return gap(["Verify the saved route from this starting town."])
    for c in candidates:
        if recheck:
            if c.closed:
                checks.append("The saved venue, activity or entrance is closed.")
                continue
            if c.drive_scope:
                checks.extend(c.checks)
                checks.append("Re-enter the trip cost and confirm this outing again today.")
                continue
        if overnight != (c.journey == "camp"):
            checks.append(
                "Camping requires the next day as the end date. Other visits require one day."
            )
            continue
        if c.journey != "day" and (not c.drive_scope or c.admission != "reserved"):
            checks.append("Confirm both travel legs and the booking.")
            continue
        if c.drive_scope:
            if not target or request.start != issued_at.astimezone(ALASKA).date():
                checks.append("Choose an outing and confirm current access and conditions today.")
                continue
            prepared = _private_drive(c, request)
            if isinstance(prepared, str):
                checks.append(prepared)
                continue
            c = prepared
        problems = _checks(c, request, disruption, affected_id)
        if problems:
            checks.extend(problems)
            continue
        try:
            buffer = max(30, contingency_minutes) if c.drive_scope else contingency_minutes
            option = _schedule(c, departure, deadline, buffer, disruption)
        except ValidationError:
            raise
        except ValueError as error:
            checks.append(str(error))
            continue
        if isinstance(option, str):
            checks.append(option)
            continue
        return BackupDecision(**base, state="match", checks=[], alternative=option)
    return gap(checks)
