"""Kenai Peninsula activity inventory, evidence gates and local catalog tooling."""

import argparse
import json
import re
import sqlite3
from collections import Counter
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Annotated, Literal, Self

from pydantic import AwareDatetime, Field, StringConstraints, TypeAdapter, model_validator

from kenai_engine.peninsula.activity_store import read_snapshot, replace_snapshot
from kenai_engine.peninsula.archive import encode
from kenai_engine.peninsula.backup import (
    Admission,
    BackupRequest,
    Candidate,
    FishingRequest,
    Journey,
    decide_backup,
)
from kenai_engine.peninsula.evidence import Contract
from kenai_engine.peninsula.trips import Cents, Clock, Minutes, TripRequest
from kenai_engine.peninsula.wildlife import seasonal_guide
from kenai_engine.peninsula_context import ALASKA
from kenai_engine.utils.time import utc_now

ROOT = Path(__file__).resolve().parents[3]
INVENTORY = ROOT / "data/config/activities"
DATABASE = ROOT / "data/reports/activities.sqlite3"
Id = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_-]{0,95}$")]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class Source(Contract):
    id: Id
    url: Annotated[str, Field(pattern=r"^https://[^\s@]+$")]
    owner: Text
    review_owner: Text | None = None
    public_facts: bool = False
    reviewer: Text | None
    captured_at: AwareDatetime
    next_review: date
    rights: Text
    refresh: Text
    status: Literal["ok", "changed", "broken", "disputed"] = "ok"

    @model_validator(mode="after")
    def dates(self) -> Self:
        if self.next_review <= self.captured_at.astimezone(ALASKA).date():
            raise ValueError("Review must follow capture")
        return self


class Record(Contract):
    id: Id
    source_id: Id
    fact_sources: dict[Text, Id] = {}


class Place(Record):
    name: Text
    hub: Text
    manager: Text
    aliases: list[Text] = []
    external_ids: list[Text] = []
    # Editorial context only. A facility schedule cannot establish activity availability.
    street_address: Text | None = None
    visit_notes: Text | None = None
    routine_hours: Text | None = None
    admission_notes: Text | None = None

    @property
    def manager_pending(self) -> bool:
        return self.manager in {
            "Manager confirmation pending",
            "Manager to verify",
            "Organizer to verify",
        }


class Entrance(Record):
    place_id: Id
    name: Text
    modes: list[Text] = Field(min_length=1)
    public_location: Text
    toilets: bool | None = None
    shelter: bool | None = None
    parking: Text | None = None
    transit: Text | None = None


class Activity(Record):
    listed: bool = False
    listing_note: Text | None = None
    verified_detail: Text | None = None
    place_id: Id
    name: Text
    category: Text
    checks: list[Text]
    indoor: bool | None = None
    entrance_ids: list[Id] = []
    minimum_minutes: Annotated[int, Field(gt=0, le=1440)] | None = None
    typical_minutes: Minutes | None = None
    reservation: bool | None = None
    check_in_minutes: Minutes | None = None
    cancellation: Text | None = None
    weather_exposure: Text | None = None
    equipment: Text | None = None
    pets: Text | None = None
    age_limits: Text | None = None
    contact: Text | None = None
    access_notes: Text | None = None
    schedule_notes: Text | None = None
    fee_notes: Text | None = None

    @model_validator(mode="after")
    def durations(self) -> Self:
        if self.verified_detail and "verified_detail" not in self.fact_sources:
            raise ValueError("A verified directory detail needs a specific source")
        if self.typical_minutes is not None and self.typical_minutes < (self.minimum_minutes or 1):
            raise ValueError("Typical visit shorter than minimum")
        return self


class Window(Record):
    """One Alaska service date. A canceled event affects just that occurrence."""

    activity_id: Id
    fishery: Id | None = None
    orders_required: bool = False
    day: date
    opens: Clock
    closes: Clock
    last_start: Clock | None
    admission: Admission = "included"
    journey: Journey = "day"
    turnaround_minutes: Annotated[int, Field(gt=0)] | None = None
    wildlife_reviewed: bool = False
    minimum_quote: Cents = 0
    estimated_visit_minutes: Annotated[int, Field(gt=0, le=720)] | None = None
    event_name: Text | None = None
    event_details: Text | None = None
    party_cents: Cents | None
    maximum_cents: Cents | None = None
    canceled: bool = False
    event: bool = False

    @property
    def close_at(self) -> datetime:
        return datetime.combine(self.day, time.fromisoformat(self.closes), ALASKA)

    @model_validator(mode="after")
    def intervals(self) -> Self:
        if self.fishery:
            method = self.fishery.rsplit("_", 1)[-1]
            if method in {"guided", "offshore"}:
                if self.journey != "boat" or self.admission != "reserved" or not self.minimum_quote:
                    raise ValueError("Guided fishing needs a reserved boat and price floor")
            elif method not in {"ice", "bank"} or self.journey != "day":
                raise ValueError("Unknown or incompatible fishing method")
        if self.last_start is None and not (self.event and self.event_name):
            raise ValueError("Only named event leads can lack a last start")
        if not self.event and (self.event_name or self.event_details):
            raise ValueError("Event metadata requires an event")
        if not self.opens <= (self.last_start or self.opens) < self.closes:
            raise ValueError("Invalid service interval")
        for clock in {self.opens, self.last_start or self.opens, self.closes}:
            local = datetime.combine(self.day, time.fromisoformat(clock), ALASKA)
            if local.utcoffset() != local.replace(fold=1).utcoffset():
                raise ValueError("Ambiguous or nonexistent Alaska service time")
        if self.maximum_cents is not None and (
            self.party_cents is None or self.maximum_cents < self.party_cents
        ):
            raise ValueError("Invalid party fee range")
        return self


class Travel(Record):
    entrance_id: Id
    day: date
    origin: Text
    direction: Literal["out", "back"]
    mode: Text
    minimum_minutes: Minutes
    maximum_minutes: Minutes
    parking_minutes: Minutes
    party_cents: Cents | None
    step_free: bool | None = None
    short_walk: bool | None = None

    @model_validator(mode="after")
    def bounds(self) -> Self:
        if self.minimum_minutes > self.maximum_minutes:
            raise ValueError("Reversed travel interval")
        return self


class Closure(Record):
    reason: Literal["closure", "weather", "fishing_order"] = "closure"
    scope: Literal["places", "entrances", "activities", "wildlife_hubs"]
    subject_id: Id
    start: date
    end: date

    @model_validator(mode="after")
    def ordered(self) -> Self:
        if self.end < self.start:
            raise ValueError("Closure ends before it starts")
        return self


class Review(Record):
    """Explicit release gate for a particular combination of evidence and routes."""

    window_id: Id
    outbound_id: Id
    return_id: Id
    effective_from: date
    effective_until: date
    route_step_free: bool | None = None
    route_short_walk: bool | None = None
    checks: list[Text]
    approved: bool = False
    drive_scope: Text | None = None

    @model_validator(mode="after")
    def dates(self) -> Self:
        if self.effective_until < self.effective_from:
            raise ValueError("Reversed review interval")
        return self


def normalized(name: str) -> str:
    return " ".join(re.findall(r"\w+", name.casefold()))


class Catalog(Contract):
    schema_version: Literal["1.0.0"] = "1.0.0"
    mode: Literal["research", "synthetic"] = "research"
    sources: list[Source] = Field(min_length=1)
    places: list[Place] = Field(min_length=1)
    activities: list[Activity] = Field(min_length=1)
    entrances: list[Entrance] = []
    windows: list[Window] = []
    travel: list[Travel] = []
    closures: list[Closure] = []
    reviews: list[Review] = []

    def tables(self):
        return {key: {row.id: row for row in rows} for key, rows in self if isinstance(rows, list)}

    def links(self):
        for kind, rows in self.tables().items():
            if kind != "sources":
                for row in rows.values():
                    yield kind, row.id, "sources", row.source_id
                    for field, ref in row.fact_sources.items():
                        if field not in type(row).model_fields or getattr(row, field) is None:
                            raise ValueError(f"Unknown or missing cited fact: {field}")
                        yield kind, row.id, "sources", ref
        for item in self.activities:
            yield "activities", item.id, "places", item.place_id
            for entrance in item.entrance_ids:
                yield "activities", item.id, "entrances", entrance
        for entrance in self.entrances:
            yield "entrances", entrance.id, "places", entrance.place_id
        for window in self.windows:
            yield "windows", window.id, "activities", window.activity_id
        for leg in self.travel:
            yield "travel", leg.id, "entrances", leg.entrance_id
        for closure in self.closures:
            if closure.scope == "wildlife_hubs":
                members = [p for p in self.places if p.hub == closure.subject_id]
                if not members:
                    raise ValueError("Unknown wildlife hub")
                for place in members:
                    yield "closures", closure.id, "places", place.id
            else:
                yield "closures", closure.id, closure.scope, closure.subject_id
        for review in self.reviews:
            yield "reviews", review.id, "windows", review.window_id
            yield "reviews", review.id, "travel", review.outbound_id
            yield "reviews", review.id, "travel", review.return_id

    @model_validator(mode="after")
    def integrity(self) -> Self:
        tables = self.tables()
        for kind, rows in tables.items():
            if len(rows) != len(getattr(self, kind)):
                raise ValueError(f"Duplicate {kind} ID")
        for kind, key, target, ref in self.links():
            if ref not in tables[target]:
                raise ValueError(f"{kind}/{key} missing {target}/{ref}")
        for restriction in self.closures:
            if restriction.reason == "fishing_order" and (
                restriction.scope != "activities"
                or tables["activities"][restriction.subject_id].category != "fishing"
            ):
                raise ValueError("Fishing orders must target a fishing activity")
        names = set()
        for place in self.places:
            for name in [place.name, *place.aliases]:
                pair = (normalized(place.hub), normalized(name))
                if not pair[1] or pair in names:
                    raise ValueError(f"Duplicate or empty place alias: {name}")
                names.add(pair)
        if len({i for p in self.places for i in p.external_ids}) != sum(
            len(p.external_ids) for p in self.places
        ):
            raise ValueError("Repeated external place identity")
        for item in self.activities:
            if any(tables["entrances"][key].place_id != item.place_id for key in item.entrance_ids):
                raise ValueError("Entrance belongs to another place")
        for review in self.reviews:
            window = tables["windows"][review.window_id]
            activity = tables["activities"][window.activity_id]
            out = tables["travel"][review.outbound_id]
            back = tables["travel"][review.return_id]
            entrance = tables["entrances"][out.entrance_id]
            if not (
                out.direction == "out"
                and back.direction == "back"
                and out.day == window.day
                and (back.day - out.day).days == int(window.journey == "camp")
                and ((window.journey == "camp") == (activity.category == "camping"))
                and (window.journey == "day" or window.admission == "reserved")
                and (bool(window.fishery) == (activity.category == "fishing"))
                and (
                    not window.fishery
                    or (
                        window.orders_required
                        and {"fishery", "orders_required"} <= window.fact_sources.keys()
                    )
                )
                and (not window.turnaround_minutes or activity.category == "hiking")
                and (not window.wildlife_reviewed or activity.category == "wildlife")
                and out.origin == back.origin
                and out.mode == back.mode
                and out.mode in entrance.modes
                and (out.mode == "estimated_drive") == bool(review.drive_scope)
                and bool(review.drive_scope) == bool(window.estimated_visit_minutes)
                and (window.admission == "included" or review.drive_scope)
                and out.entrance_id == back.entrance_id
                and entrance.id in activity.entrance_ids
                and review.effective_from <= window.day <= review.effective_until
            ):
                raise ValueError("Review must join a compatible two-way trip")
        return self

    def canonical(self) -> dict:
        data = self.model_dump(mode="json")
        for rows in data.values():
            if isinstance(rows, list):
                rows.sort(key=lambda r: r["id"])
        return data

    def candidates(self, day: date, now: datetime) -> list[Candidate]:
        """Only consider combinations explicitly released by an editor for this date."""
        by = self.tables()
        canceled = {
            w.activity_id for w in self.windows if w.day == day and w.canceled and not w.event
        }
        result = []
        for review in sorted(self.reviews, key=lambda r: r.id):
            w = by["windows"][review.window_id]
            if not review.approved or day != w.day or w.last_start is None:
                continue
            if w.event and w.close_at <= now:
                continue
            a = by["activities"][w.activity_id]
            p = by["places"][a.place_id]
            out = by["travel"][review.outbound_id]
            back = by["travel"][review.return_id]
            e = by["entrances"][out.entrance_id]
            refs = {
                key
                for row in [review, w, a, p, out, back, e]
                for key in (row.source_id, *row.fact_sources.values())
            }
            sources = [by["sources"][key] for key in sorted(refs)]
            if not all(
                s.public_facts
                and s.review_owner
                and s.reviewer
                and s.status == "ok"
                and s.captured_at <= now
                and s.next_review > now.astimezone(ALASKA).date()
                for s in sources
            ):
                continue
            checks = []
            if review.checks or a.checks:
                checks.append("Confirm outstanding activity and access restrictions.")
            if w.admission == "reserved":
                if a.reservation is not True or a.check_in_minutes is None or not a.cancellation:
                    checks.append("Verify reservation, cancellation and check-in terms.")
            elif a.reservation is not False or a.check_in_minutes != 0:
                checks.append("Confirm reservation and arrival requirements.")
            scopes = {("places", p.id), ("activities", a.id), ("entrances", e.id)}
            if a.category == "wildlife":
                scopes.add(("wildlife_hubs", p.hub))
            restrictions = {
                c.reason
                for c in self.closures
                if (c.scope, c.subject_id) in scopes and c.start <= back.day and c.end >= day
            }
            if "weather" in restrictions:
                checks.append("A dated weather restriction affects this outing or its return.")
            if "fishing_order" in restrictions:
                checks.append("A fishing order affects this activity. Review current agency rules.")
            if w.journey == "camp" and any(
                v.day == back.day and v.activity_id == a.id and v.canceled and not v.event
                for v in self.windows
            ):
                checks.append("A closure affects the overnight return date.")
            if out.party_cents is None or back.party_cents is None or w.party_cents is None:
                low = high = None
            else:
                travel = out.party_cents + back.party_cents
                low = travel + w.party_cents
                high = travel + (w.maximum_cents if w.maximum_cents is not None else w.party_cents)
            result.append(
                Candidate(
                    activity_id=a.id,
                    drive_scope=review.drive_scope,
                    admission=w.admission,
                    journey=w.journey,
                    fishery=w.fishery,
                    turnaround_minutes=w.turnaround_minutes,
                    wildlife_reviewed=w.wildlife_reviewed,
                    minimum_quote=w.minimum_quote,
                    arrival_minutes=a.check_in_minutes or 0,
                    activity=w.event_name or a.name,
                    category=a.category,
                    place_id=p.id,
                    place=p.name,
                    entrance_id=e.id,
                    entrance=e.name,
                    origin=out.origin,
                    day=day,
                    sources=sorted({s.url for s in sources}),
                    next_check=min(s.next_review for s in sources),
                    opens=w.opens,
                    closes=w.closes,
                    last_start=w.last_start,
                    outbound_minutes=out.maximum_minutes,
                    parking_minutes=out.parking_minutes + back.parking_minutes,
                    visit_minutes=max(w.estimated_visit_minutes or 0, a.minimum_minutes or 0)
                    or None,
                    return_minutes=back.maximum_minutes,
                    cost_cents=low,
                    cost_max_cents=high,
                    step_free=_route(review.route_step_free, out.step_free, back.step_free),
                    short_walk=_route(review.route_short_walk, out.short_walk, back.short_walk),
                    toilets=e.toilets,
                    checks=checks,
                    closed=w.canceled or "closure" in restrictions or a.id in canceled,
                    unknowns=[
                        msg
                        for fact, msg in [
                            (e.shelter, "Shelter unverified"),
                            (e.toilets, "Toilets unverified"),
                        ]
                        if fact is None
                    ],
                )
            )
        return result


def _route(*legs: bool | None) -> bool | None:
    if False in legs:
        return False
    return None if None in legs else True


class DriveTimes(Contract):
    outbound: Annotated[int, Field(gt=0, le=720)]
    back: Annotated[int, Field(gt=0, le=720)]


class DayVisit(Contract):
    event_id: Id | None = None
    event_name: Text | None = None
    event_details: Text | None = None
    fishery: Id | None = None
    regulations_id: Id | None = None
    orders_id: Id | None = None
    entrance_id: Id
    source_id: Id
    status_id: Id
    fee_id: Id
    first: date
    last: date
    parking_cents: Cents
    admission: Admission = "included"
    journey: Journey = "day"
    turnaround_minutes: Annotated[int, Field(gt=0)] | None = None
    wildlife_reviewed: bool = False
    minimum_quote: Cents = 0
    opens: Clock = "11:00"
    closes: Clock = "15:00"
    scope: Text
    visit_minutes: dict[Id, Annotated[int, Field(gt=0, le=720)]]
    drives: dict[Literal["Kenai", "Soldotna"], DriveTimes]
    approved: bool = False

    def expand(self, combined):
        """Materialize conservative local planning intervals into the normal reviewed joins."""
        span = (self.last - self.first).days
        if self.event_id and (span or len(self.visit_minutes) != 1 or not self.event_name):
            raise ValueError("A named event must cover one activity on one date")
        if not 0 <= span <= 30 or not self.drives or not self.visit_minutes:
            raise ValueError("Expected a bounded day visit with drives and activities")
        for offset in range(span + 1):
            day = self.first + timedelta(days=offset)
            for activity, minutes in self.visit_minutes.items():
                window = f"{activity}_{day}"
                latest = datetime.combine(day, time.fromisoformat(self.closes)) - timedelta(
                    minutes=minutes
                )
                if latest < datetime.combine(day, time.fromisoformat(self.opens)):
                    raise ValueError("Visit does not fit the dated service window")
                combined["windows"].append(
                    Window(
                        id=self.event_id or window,
                        event=bool(self.event_id),
                        event_name=self.event_name,
                        event_details=self.event_details,
                        activity_id=activity,
                        source_id=self.status_id,
                        day=day,
                        opens=self.opens,
                        closes=self.closes,
                        admission=self.admission,
                        journey=self.journey,
                        turnaround_minutes=self.turnaround_minutes,
                        fishery=self.fishery,
                        orders_required=bool(self.fishery),
                        wildlife_reviewed=self.wildlife_reviewed,
                        minimum_quote=self.minimum_quote,
                        last_start=latest.strftime("%H:%M"),
                        party_cents=self.parking_cents,
                        fact_sources={
                            "party_cents": self.fee_id,
                            **(
                                {"fishery": self.regulations_id, "orders_required": self.orders_id}
                                if self.fishery
                                else {}
                            ),
                        },
                        estimated_visit_minutes=minutes,
                    )
                )
            for origin, drive in self.drives.items():
                route = f"{self.entrance_id}_{origin.lower()}_{day}"
                if self.admission != "included":
                    route += f"_{self.admission}"
                if (
                    self.fishery
                    or (self.event_id and self.admission == "included")
                    or self.turnaround_minutes
                    or self.wildlife_reviewed
                    or self.journey != "day"
                ):
                    route = f"{min(self.visit_minutes)}_{origin.lower()}_{day}"
                for direction, duration in (("out", drive.outbound), ("back", drive.back)):
                    combined["travel"].append(
                        Travel(
                            id=f"{route}_{direction}",
                            entrance_id=self.entrance_id,
                            day=day
                            + timedelta(days=direction == "back" and self.journey == "camp"),
                            origin=origin,
                            direction=direction,
                            mode="estimated_drive",
                            minimum_minutes=duration,
                            maximum_minutes=duration,
                            parking_minutes=15 if direction == "out" else 0,
                            party_cents=0,
                            source_id=self.source_id,
                        )
                    )
                for activity in self.visit_minutes:
                    combined["reviews"].append(
                        Review(
                            id=f"{activity}_{origin.lower()}_{day}",
                            source_id=self.source_id,
                            window_id=self.event_id or f"{activity}_{day}",
                            outbound_id=f"{route}_out",
                            return_id=f"{route}_back",
                            effective_from=self.first,
                            effective_until=self.last,
                            drive_scope=self.scope,
                            checks=[],
                            approved=self.approved,
                        )
                    )


def load(path: Path) -> Catalog:
    if not path.is_dir():
        return Catalog.model_validate_json(path.read_bytes())
    combined = {}
    for name in ("soldotna.json", "peninsula.json"):
        part = Catalog.model_validate_json((path / name).read_bytes())
        if part.mode != "research":
            raise ValueError("Research inventory cannot include fixtures")
        for kind, rows in part.tables().items():
            combined.setdefault(kind, []).extend(rows.values())
    plans = path / "day_visits.json"
    if plans.exists():
        for plan in TypeAdapter(list[DayVisit]).validate_json(plans.read_bytes()):
            plan.expand(combined)
    return Catalog.model_validate(combined)


def replay(path: Path, catalog: Catalog) -> Catalog:
    stored = read_snapshot(path, expected_links=set(catalog.links()))
    if stored != catalog.canonical():
        raise ValueError("Database differs from the reviewed catalog")
    return Catalog.model_validate_json(encode(stored))


def directory(catalog: Catalog, now: datetime) -> dict:
    """Only expose directory copy. Recommendations are private, trip-specific decisions."""
    if catalog.mode != "research":
        raise ValueError("Directory requires research records")
    tables = catalog.tables()
    today = now.astimezone(ALASKA).date()
    holds = {(c.scope, c.subject_id) for c in catalog.closures if c.start <= today <= c.end}
    suppressed = {key for kind, key in holds if kind == "wildlife_hubs"}
    items = []
    for activity in catalog.activities:
        if not activity.listed:
            continue
        place = tables["places"][activity.place_id]
        scopes = {("places", place.id), ("activities", activity.id)}
        scopes.update(("entrances", e.id) for e in catalog.entrances if e.place_id == place.id)
        if activity.category == "wildlife":
            scopes.add(("wildlife_hubs", place.hub))
        if not holds.isdisjoint(scopes):
            if activity.category == "wildlife":
                suppressed.add(place.hub)
            continue
        source = tables["sources"][activity.source_id]
        place_source = tables["sources"][place.source_id]
        if any(
            s.status != "ok" or not s.reviewer or s.captured_at > now
            for s in [source, place_source]
        ):
            continue
        primary_due = min(source.next_review, place_source.next_review)
        event_end = None
        if activity.category == "event":
            dates = [w for w in catalog.windows if w.activity_id == activity.id and w.event]
            # A recurring venue description is distinct from a specific dated event.
            if len(dates) > 1:
                # One listing cannot identify which occurrence its copy describes.
                primary_due = today
            elif dates:
                window = dates[0]
                refs = [
                    tables["sources"][ref]
                    for ref in {window.source_id, *window.fact_sources.values()}
                ]
                primary_due = min(primary_due, *(s.next_review for s in refs))
                if (
                    window.canceled
                    or window.close_at <= now
                    or any(s.status != "ok" or not s.reviewer or s.captured_at > now for s in refs)
                ):
                    primary_due = today
                else:
                    event_end = window.close_at.isoformat()
        note = activity.listing_note if today < primary_due else None
        if note:
            reference = tables["sources"][
                activity.fact_sources.get("listing_note", activity.source_id)
            ]
            if (
                reference.status == "ok"
                and reference.reviewer
                and reference.captured_at <= now
                and today < reference.next_review
            ):
                source = reference
            else:
                note = None
        detail = activity.verified_detail if today < primary_due else None
        if detail:
            evidence = tables["sources"][activity.fact_sources["verified_detail"]]
            if (
                evidence.status == "ok"
                and evidence.reviewer
                and evidence.captured_at <= now
                and today < evidence.next_review
            ):
                source = evidence
            else:
                detail = None
        setting = tables["sources"][activity.fact_sources.get("indoor", activity.source_id)]
        indoor = bool(
            activity.indoor
            and detail
            and setting.status == "ok"
            and setting.reviewer
            and setting.captured_at <= now
            and today < setting.next_review
        )
        items.append(
            {
                "id": activity.id,
                **({"event_end": event_end} if detail and event_end else {}),
                "indoor": indoor,
                "indoor_source": setting.url if indoor else None,
                "name": activity.name,
                "place": place.name,
                "hub": place.hub.replace("_", " ").title(),
                "category": activity.category.title(),
                "level": "Verified" if detail else "Listed",
                "detail": detail,
                "note": note,
                "source": source.url,
                "publisher": source.owner,
                "checked": source.captured_at.astimezone(ALASKA).date().isoformat()
                if detail
                else None,
                "review_by": min(
                    primary_due, source.next_review, setting.next_review if indoor else primary_due
                ).isoformat()
                if detail
                else None,
            }
        )
    if not any(item["id"] == "refuge_exhibits" and item["detail"] for item in items):
        suppressed.add("soldotna")
    return {
        "schema_version": "1.0.0",
        "items": sorted(items, key=lambda i: (i["hub"], i["name"])),
        "wildlife": seasonal_guide(today, suppressed)
        if any(a.category == "wildlife" for a in catalog.activities)
        else [],
    }


def live_directory(now: datetime) -> dict:
    return directory(replay(DATABASE, load(INVENTORY)), now)


def backup_for_trip(request: TripRequest, now: datetime) -> dict:
    """Live requests never write to the catalog or fall back to fixtures."""
    try:
        catalog = replay(DATABASE, load(INVENTORY))
        if catalog.mode != "research":
            raise ValueError("Unexpected catalog mode")
        options = catalog.candidates(request.start, now)
    except (OSError, sqlite3.Error, ValueError, KeyError, TypeError):
        options = []
    return decide_backup(
        request,
        options,
        issued_at=now,
        disruption="outing" if isinstance(request, FishingRequest) else "fishing",
    ).model_dump(mode="json")


def pilot_coverage(catalog: Catalog, now: datetime) -> dict:
    """Count distinct alternatives for the fixed Soldotna noon-to-four pilot."""
    today = now.astimezone(ALASKA).date()
    dates = sorted({w.day for w in catalog.windows if w.day >= today})
    usable = set()
    monthly = {}
    conditional = set()
    hikes = set()
    quoted = set()
    booked = set()
    travel_cents = 2000
    quote_cents = 4500
    booking = dict(booked_start="13:00", booked_end="14:30", check_in_lead=20)
    for day in dates:
        trip = TripRequest(start=day, origin="Soldotna", departure="12:00", deadline="16:00")
        month = monthly.setdefault(day.strftime("%Y-%m"), set())
        for candidate in catalog.candidates(day, now):
            if candidate.drive_scope:
                if day != today or candidate.journey != "day" or candidate.fishery:
                    continue
                inputs = trip.model_dump()
                group = conditional
                if candidate.admission != "included":
                    inputs["party_quote_cents"] = quote_cents
                    group = quoted
                if candidate.admission == "reserved":
                    inputs.update(booking_confirmed=True, **booking)
                    group = booked
                if candidate.category == "hiking":
                    inputs["trail_confirmed"] = True
                    if candidate.admission == "included":
                        group = hikes
                scenario = BackupRequest(
                    **inputs,
                    confirmed_activity=candidate.activity_id,
                    round_trip_cents=travel_cents,
                )
                if decide_backup(scenario, [candidate], issued_at=now).state == "match":
                    group.add(candidate.activity_id)
                continue
            decision = decide_backup(trip, [candidate], issued_at=now)
            if decision.state == "match":
                usable.add(candidate.activity_id)
                month.add(candidate.activity_id)
    return {
        **(
            {"conditional_drives_with_20_dollars_travel": sorted(conditional)}
            if conditional
            else {}
        ),
        **(
            {
                "additional_conditional_scenarios": {
                    "day": today.isoformat(),
                    "travel_cents": travel_cents,
                    "trail_confirmed": sorted(hikes),
                    "party_quote_cents": quote_cents,
                    "quote_only": sorted(quoted),
                    "booking": {
                        **booking,
                        "activities": sorted(booked),
                    },
                }
            }
            if hikes or quoted or booked
            else {}
        ),
        "usable_alternatives": len(usable),
        "usable_by_month": {month: len(ids) for month, ids in monthly.items()},
    }


def hub_coverage(catalog: Catalog, now: datetime) -> dict:
    """Report evidence gaps without assuming a party, price or traveler consent."""
    tables = catalog.tables()
    today = now.astimezone(ALASKA).date()
    hubs = {a.id: tables["places"][a.place_id].hub for a in catalog.activities}
    approved = {r.window_id for r in catalog.reviews if r.approved}
    dated = {}
    for w in catalog.windows:
        if w.canceled or w.day < today or (w.event and w.close_at <= now):
            continue
        dated.setdefault(w.day, []).append(w)

    result = {}
    for hub in sorted({p.hub for p in catalog.places}):
        ids = {key for key, value in hubs.items() if value == hub}
        result[hub] = {
            "places": sum(p.hub == hub for p in catalog.places),
            "activities": len(ids),
            "without_window": sorted(ids - {w.activity_id for ws in dated.values() for w in ws}),
            "months": {},
        }
    for day, windows in sorted(dated.items()):
        month = day.strftime("%Y-%m")
        for w in windows:
            group = result[hubs[w.activity_id]]["months"].setdefault(
                month,
                {
                    "dated": set(),
                    "approved": set(),
                    "current_routes": set(),
                    "indoor": set(),
                    "step_free": set(),
                    "known_total": set(),
                },
            )
            group["dated"].add(w.activity_id)
            if w.id in approved:
                group["approved"].add(w.activity_id)
        for c in catalog.candidates(day, now):
            end = day + timedelta(days=c.journey == "camp")
            if c.closed or c.checks or c.next_check <= end:
                continue
            group = result[hubs[c.activity_id]]["months"][month]
            group["current_routes"].add(c.activity_id)
            if tables["activities"][c.activity_id].indoor is True:
                group["indoor"].add(c.activity_id)
            if c.step_free is True:
                group["step_free"].add(c.activity_id)
            if not c.drive_scope and c.admission == "included" and c.cost_max_cents is not None:
                group["known_total"].add(c.activity_id)
    for summary in result.values():
        for group in summary["months"].values():
            group["approved_without_current_route"] = group["approved"] - group["current_routes"]
            for key, ids in group.items():
                group[key] = sorted(ids)
    return result


def review_queue(catalog: Catalog, now: datetime) -> dict:
    day = now.astimezone(ALASKA).date()
    queue = []

    def add(key, reason):
        queue.append({"id": key, "reason": reason})

    for closure in catalog.closures:
        if closure.end >= day:
            add(closure.id, closure.reason)
    for s in catalog.sources:
        if s.status != "ok":
            add(s.id, s.status)
        if not s.review_owner:
            add(s.id, "assign editor")
        if not s.reviewer:
            add(s.id, "pending evidence review")
        if not s.public_facts:
            add(s.id, "check reuse")
        if s.next_review <= day + timedelta(days=14):
            add(s.id, "expired" if s.next_review <= day else "expiring")
    counts = Counter(expired_sources=sum(s.next_review <= day for s in catalog.sources))
    tables = catalog.tables()
    windows = tables["windows"]
    expired = {s.id for s in catalog.sources if s.next_review <= day}
    counts["expired_facts"] = sum(
        row.fact_sources.get(field, row.source_id) in expired
        for kind, rows in tables.items()
        if kind != "sources"
        for row in rows.values()
        for field in type(row).model_fields.keys() - {"id", "source_id", "fact_sources", "checks"}
        if getattr(row, field) not in (None, [])
    )
    counts["reviewed_sources"] = sum(bool(s.reviewer) and s.status == "ok" for s in catalog.sources)
    counts["reviewed_activities"] = len(
        {windows[r.window_id].activity_id for r in catalog.reviews if r.approved}
    )
    for w in catalog.windows:
        if w.event and (w.canceled or w.close_at <= now):
            counts["retired_events"] += 1
        elif w.day >= day and not w.canceled:
            counts[f"windows_{w.day:%Y-%m}"] += 1
            if w.last_start is None:
                add(w.id, "verify latest start, participation rules and visit length")
            if w.day <= day + timedelta(days=14):
                add(w.id, "recheck seasonal opening and exceptions")
    for p in catalog.places:
        counts[f"{p.hub}_places"] += 1
        if p.manager_pending:
            counts["unresolved_managers"] += 1
            add(p.id, "verify responsible manager or organizer")
    seen = set()
    for a in catalog.activities:
        hub = tables["places"][a.place_id].hub
        counts[f"{hub}_activities"] += 1
        key = (a.place_id, normalized(a.name))
        if key in seen:
            add(a.id, "possible duplicate")
        seen.add(key)
        counts[f"indoor_{a.indoor}"] += 1
        if a.checks:
            add(a.id, "; ".join(a.checks))
        if not a.entrance_ids:
            add(a.id, "verify entrance")
        dates = [
            w for w in catalog.windows if w.activity_id == a.id and w.day >= day and not w.canceled
        ]
        if not dates:
            add(a.id, "verify season and exceptions")
        if not any(w.party_cents is not None for w in dates):
            counts["unknown_fee"] += 1
        if not any(
            r.route_step_free is not None
            for r in catalog.reviews
            if r.window_id in {w.id for w in dates}
        ):
            counts["unknown_step_free_route"] += 1
    return {
        "places": len(catalog.places),
        "activities": len(catalog.activities),
        "approved_reviews": sum(r.approved for r in catalog.reviews),
        "soldotna_noon_to_four": pilot_coverage(catalog, now),
        "coverage": dict(counts),
        "by_hub": hub_coverage(catalog, now),
        "queue": queue,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["build", "verify", "review"])
    parser.add_argument("--catalog", type=Path, default=INVENTORY)
    parser.add_argument("--database", type=Path, default=DATABASE)
    args = parser.parse_args()
    catalog = load(args.catalog)
    if args.action == "build":
        if catalog.mode == "synthetic" and args.database.resolve() == DATABASE.resolve():
            parser.error("Use a separate scratch database for synthetic tests")
        report = replace_snapshot(args.database, catalog.canonical(), set(catalog.links()))
    elif args.action == "verify":
        replay(args.database, catalog)
        report = {"verified": True}
    else:
        report = review_queue(catalog, utc_now())
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
