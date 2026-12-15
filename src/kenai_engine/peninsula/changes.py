"""Compare two pinned web releases without copying notice text or personal trip details."""

from typing import Annotated, Literal

from pydantic import AwareDatetime, Field

from kenai_engine.peninsula.archive import Hash, digest, encode
from kenai_engine.peninsula.context import Context
from kenai_engine.peninsula.evidence import SOURCES, Contract, Evidence, Station
from kenai_engine.peninsula.planning import Planning
from kenai_engine.peninsula_context import ALASKA

Identifier = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]{0,99}$")]
Reason = Literal[
    "orders_changed",
    "water_checks_changed",
    "notices_changed",
    "weather_changed",
    "places_changed",
    "source_checks_changed",
    "count_revised",
    "count_advanced",
    "count_regressed",
    "station_coverage_changed",
    "trend_changed",
    "previous_expired",
    "earlier_expiry",
    "stage_changed",
    "pier_tides_changed",
    "history_changed",
]
ACTIONS: dict[Reason, str] = {
    "orders_changed": "Recheck official orders and unresolved boundaries for your date.",
    "water_checks_changed": "Review the order check and rulebook for the exact water.",
    "notices_changed": "Review the latest official notices and source warnings before travel.",
    "weather_changed": "Recheck point weather coverage and notices at the selected place.",
    "places_changed": "Confirm the place, water and access details with the manager.",
    "source_checks_changed": "Inspect affected sources for gaps, failures and freshness.",
    "count_revised": "Review the revised station count for the same observation date.",
    "count_advanced": "Compare the new observation date with the trip date.",
    "count_regressed": "Only an older observation is shown. Check the official counter.",
    "station_coverage_changed": "Check station coverage before using a count.",
    "trend_changed": "Review the updated station trend and its coverage.",
    "previous_expired": "The saved report expired. Review the latest dated evidence.",
    "earlier_expiry": "The new report expires sooner. Recheck before departure.",
    "stage_changed": "Review the reference gauge and the time of the reading.",
    "pier_tides_changed": "Review the latest Kenai City Pier prediction times and heights.",
    "history_changed": "Recheck this station's historical range and the years included.",
}


class WaterScope(Contract):
    place_id: Identifier
    water_id: Identifier


class Change(Contract):
    event_id: Hash
    reason: Reason
    action: str
    station_id: Literal["40", "41"] | None = None
    run_id: Literal["420"] | None = None
    places: list[Identifier] = Field(default_factory=list)
    waters: list[WaterScope] = Field(default_factory=list)
    sources: list[Identifier] = Field(default_factory=list)


class ChangeSet(Contract):
    schema_version: Literal["1.0.0"] = "1.0.0"
    mode: Literal["synthetic", "local_research"]
    previous_release_id: Hash
    previous_issued_at: AwareDatetime
    previous_expires_at: AwareDatetime
    release_id: Hash
    issued_at: AwareDatetime
    expires_at: AwareDatetime
    events: list[Change]


def validate_pair(data: Evidence, context: Context) -> None:
    stations = {s.station_id: s for s in data.stations}
    places = {p.id: p for p in data.places}
    sources = {s.source: s.status for s in context.sources}
    waters = {(w.place_id, w.water_id) for w in context.waters}
    expected_waters = {(p.id, w) for p in data.places for w in p.waters}
    unresolved = context.unresolved_orders
    if (
        data.mode != context.mode
        or data.issued_at != context.issued_at
        or data.expires_at != context.expires_at
        or data.issued_at >= data.expires_at
        or data.alaska_date != data.issued_at.astimezone(ALASKA).date()
        or data.notice_count != len(context.priority_notices)
        or data.unresolved_orders != (None if unresolved is None else len(unresolved))
    ):
        raise ValueError("Mismatched evidence and context")
    if (
        len(places) != len(data.places)
        or places.keys() != context.point_checks.keys()
        or len(waters) != len(context.waters)
        or waters != (expected_waters if unresolved is not None else set())
        or any((a.place_id, a.water_id) not in expected_waters for a in context.access_references)
    ):
        raise ValueError("Mismatched place or water scope")
    for key, place in places.items():
        check = context.point_checks[key]
        if (place.weather == "notices") != bool(check and check.notices) or (
            place.weather == "checked" and not (check and check.verified)
        ):
            raise ValueError("Mismatched point coverage")
    if (
        len(stations) != len(data.stations)
        or stations.keys() != SOURCES.keys()
        or len(sources) != len(context.sources)
    ):
        raise ValueError("Mismatched station or source scope")
    for key, station in stations.items():
        status = sources.get(SOURCES[key])
        if (
            (station.state == "observed") != (station.observation is not None)
            or (station.state == "observed" and status != "ok")
            or (station.state == "failed" and status not in {"error", "degraded"})
        ):
            raise ValueError("Mismatched station coverage")


def _records(rows) -> list[str] | None:
    # Ignore feed ordering and exact repeats while detecting edits under the same URL.
    return sorted({row.model_dump_json() for row in rows}) if rows is not None else None


def _orders(data: Evidence, context: Context) -> tuple:
    return (
        data.rule_check,
        context.orders_url,
        _records(context.emergency_orders),
        _records(context.unresolved_orders),
        _records(context.reviewed_notices),
    )


def _waters(data: Evidence, context: Context) -> dict:
    # Each water normally repeats the regional unresolved total. Report it once above.
    return {
        (w.place_id, w.water_id): (
            w.source,
            w.orders_check_status,
            _records(w.orders),
            w.unmatched if w.unmatched != data.unresolved_orders else None,
        )
        for w in context.waters
    }


def _notices(context: Context) -> tuple:
    return _records(context.priority_notices), _records(context.alerts), _records(context.warnings)


def _weather(data: Evidence, context: Context) -> dict:
    result = {}
    for place in data.places:
        check = context.point_checks[place.id]
        result[place.id] = (
            (place.weather, check.verified, _records(check.notices))
            if check
            else (place.weather, None, None)
        )
    return result


def _places(data: Evidence, context: Context) -> dict:
    return {
        place.id: (
            place.model_dump(exclude={"weather"}),
            _records(r for r in context.access_references if r.place_id == place.id),
        )
        for place in data.places
    }


def _sources(context: Context) -> dict:
    return {
        s.source: (s.status, s.report_status, s.freshness, s.count_audit, s.explicit_gaps)
        for s in context.sources
    }


def _station_change(old: Station, new: Station) -> Reason | None:
    a, b = old.observation, new.observation
    if (old.state, old.reach, old.river, old.source_url) != (
        new.state,
        new.reach,
        new.river,
        new.source_url,
    ):
        return "station_coverage_changed"
    if a and b and a != b:
        if a.day == b.day:
            return "count_revised"
        return "count_advanced" if b.day > a.day else "count_regressed"
    return "trend_changed" if old.trend != new.trend else None


def validate_planning(data: Evidence, context: Context, plan: Planning) -> None:
    expected = {(s.station_id, s.run_id) for s in data.stations}
    if (
        plan.mode != data.mode
        or plan.release_id != context.release_id
        or plan.issued_at != data.issued_at
        or plan.expires_at != data.expires_at
        or plan.alaska_date != data.alaska_date
        or {(s.station_id, s.run_id) for s in plan.calendar.stations} != expected
        or not plan.conditions.navigation.keys()
        <= {p.id for p in data.places if p.kind == "navigation_only"}
    ):
        raise ValueError("Mixed planning release")


def _physical_and_historical(plan: Planning) -> dict:
    # A new fetch instant alone should never generate an event.
    stages = {s.source: (s.gauge_id, s.state, s.feet) for s in plan.conditions.stages}
    histories = {}
    for station in plan.calendar.stations:
        histories[station.station_id] = (
            plan.calendar.prior_years,
            [
                d.history.model_dump(exclude={"percentile"}) if d.history else None
                for d in station.days
            ],
            [season.model_dump(mode="json") for season in station.complete_seasons],
            station.excluded_seasons,
        )
    pier = plan.conditions.lower_kenai_pier
    return {
        "stage_changed": stages,
        "history_changed": histories,
        "pier_tides_changed": {"noaa_tides": pier.model_dump(mode="json") if pier else None},
    }


def compare_releases(
    before: Evidence,
    before_context: Context,
    after: Evidence,
    after_context: Context,
    *,
    plans: tuple[Planning, Planning] | None = None,
) -> ChangeSet:
    """Compare manifest-verified pairs in issue order, using only their issue clocks."""
    validate_pair(before, before_context)
    validate_pair(after, after_context)
    same_id = before_context.release_id == after_context.release_id
    if (
        before.mode != after.mode
        or (same_id and (before != after or before_context != after_context))
        or (not same_id and after.issued_at <= before.issued_at)
    ):
        raise ValueError("Incompatible releases or ambiguous issue order")

    events = []

    def add(reason: Reason, transition, **scope):
        key = {"mode": after.mode, "reason": reason, "transition": transition}
        events.append(
            Change(event_id=digest(encode(key)), reason=reason, action=ACTIONS[reason], **scope)
        )

    def scoped(reason: Reason, field: str, old: dict, new: dict):
        keys = sorted(k for k in old.keys() | new.keys() if old.get(k) != new.get(k))
        if keys:
            scope = (
                [WaterScope(place_id=p, water_id=w) for p, w in keys] if field == "waters" else keys
            )
            add(reason, [(k, old.get(k), new.get(k)) for k in keys], **{field: scope})

    previous, current = (before, before_context), (after, after_context)
    orders = _orders(*previous), _orders(*current)
    if orders[0] != orders[1]:
        add("orders_changed", orders)
    scoped("water_checks_changed", "waters", _waters(*previous), _waters(*current))
    notices = _notices(before_context), _notices(after_context)
    if notices[0] != notices[1]:
        add("notices_changed", notices)
    scoped("weather_changed", "places", _weather(*previous), _weather(*current))
    if after.issued_at >= before.expires_at:
        add("previous_expired", before_context.release_id)
    elif after.expires_at < before.expires_at:
        add("earlier_expiry", [before.expires_at.isoformat(), after.expires_at.isoformat()])
    scoped("places_changed", "places", _places(*previous), _places(*current))
    scoped("source_checks_changed", "sources", _sources(before_context), _sources(after_context))
    stations = {s.station_id: s for s in before.stations}
    for new in sorted(after.stations, key=lambda s: s.station_id):
        old = stations[new.station_id]
        reason = _station_change(old, new)
        if reason:
            add(
                reason,
                [old.model_dump_json(), new.model_dump_json()],
                station_id=new.station_id,
                run_id=new.run_id,
            )
    if plans:
        old_plan, new_plan = plans
        validate_planning(*previous, old_plan)
        validate_planning(*current, new_plan)
        if same_id and old_plan != new_plan:
            raise ValueError("Conflicting planning data for the same release")
        past = _physical_and_historical(old_plan)
        for reason, values in _physical_and_historical(new_plan).items():
            if reason != "history_changed":
                scoped(reason, "sources", past[reason], values)
                continue
            for key in sorted(past[reason].keys() | values.keys()):
                old_value, new_value = past[reason].get(key), values.get(key)
                if old_value != new_value:
                    add(reason, [key, old_value, new_value], station_id=key, run_id="420")
    return ChangeSet(
        mode=after.mode,
        previous_release_id=before_context.release_id,
        previous_issued_at=before.issued_at,
        previous_expires_at=before.expires_at,
        release_id=after_context.release_id,
        issued_at=after.issued_at,
        expires_at=after.expires_at,
        events=events,
    )
