from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from kenai_engine.peninsula import activity_catalog as ac
from kenai_engine.peninsula.activity_store import replace_snapshot
from kenai_engine.peninsula.archive import encode
from kenai_engine.peninsula.backup import BackupRequest, decide_backup
from kenai_engine.peninsula.trips import TripRequest

inventory_required = pytest.mark.skipif(
    not ac.INVENTORY.exists(), reason="Private P30 inventory is absent from public checkouts"
)

DAY = date(2027, 7, 17)
NOW = datetime(2027, 7, 17, 18, tzinfo=UTC)
REQUEST = TripRequest(
    start=DAY,
    origin="Soldotna",
    departure="12:00",
    deadline="16:00",
    access="Step-free route",
    budget_cents=0,
)


@pytest.fixture
def sample():
    def row(key, **values):
        return dict(id=key, source_id="agency", **values)

    def leg(key, minutes):
        return row(
            key,
            day=str(DAY),
            direction=key,
            origin="Soldotna",
            entrance_id="gate",
            mode="drive",
            minimum_minutes=10,
            maximum_minutes=minutes,
            parking_minutes=10 if key == "out" else 0,
            party_cents=0,
            step_free=True,
        )

    return dict(
        mode="synthetic",
        sources=[
            dict(
                id="agency",
                url="https://example.org/park",
                owner="Test",
                review_owner="Test",
                reviewer="Private editor",
                public_facts=True,
                captured_at="2027-07-16T10:00:00Z",
                next_review="2027-07-20",
                rights="Example",
                refresh="Manual",
            )
        ],
        places=[
            row("park", name="Park", hub="Soldotna", manager="Manager", aliases=["Old park"]),
            row("museum", name="Museum", hub="Soldotna", manager="Manager"),
        ],
        entrances=[
            row(
                "gate",
                place_id="park",
                name="Gate",
                modes=["drive"],
                public_location="Example road",
                toilets=True,
            )
        ],
        activities=[
            row(
                "walk",
                place_id="park",
                name="Walk",
                category="walk",
                checks=[],
                indoor=False,
                minimum_minutes=60,
                reservation=False,
                check_in_minutes=0,
                entrance_ids=["gate"],
            ),
            row(
                "game",
                place_id="park",
                name="Game",
                category="event",
                checks=["Confirm cancellation"],
            ),
            row(
                "exhibit",
                place_id="museum",
                name="Exhibit",
                category="history",
                indoor=True,
                checks=["Confirm hours"],
            ),
        ],
        windows=[
            row(
                "open",
                day=str(DAY),
                activity_id="walk",
                opens="09:00",
                closes="17:00",
                last_start="16:00",
                party_cents=0,
            ),
            row(
                "canceled",
                day=str(DAY),
                activity_id="game",
                opens="12:00",
                closes="13:00",
                last_start="12:00",
                party_cents=0,
                canceled=True,
                event=True,
            ),
        ],
        travel=[leg("out", 25), leg("back", 30)],
        reviews=[
            row(
                "permit",
                window_id="open",
                outbound_id="out",
                return_id="back",
                effective_from=str(DAY),
                effective_until=str(DAY),
                checks=[],
                approved=True,
                route_step_free=True,
            )
        ],
    )


def parse(data):
    return ac.Catalog.model_validate_json(encode(data))


def decision(catalog):
    return decide_backup(REQUEST, catalog.candidates(DAY, NOW), issued_at=NOW)


def test_replay_rejects_self_consistent_snapshot_with_missing_relationship(sample, tmp_path):
    catalog = parse(sample)
    path = tmp_path / "incomplete.sqlite3"
    links = set(catalog.links())
    links.pop()
    replace_snapshot(path, catalog.canonical(), links)
    with pytest.raises(ValueError, match="relationships"):
        ac.replay(path, catalog)
    replace_snapshot(path, catalog.canonical(), set(catalog.links()))
    assert decision(ac.replay(path, catalog)) == decision(catalog)


def test_snapshot_to_public_projection(sample, tmp_path, monkeypatch):
    path = tmp_path / "activities.sqlite3"
    catalog = parse(sample)
    replace_snapshot(path, catalog.canonical(), set(catalog.links()))
    projected = decision(ac.replay(path, catalog))
    assert projected == decision(catalog)
    assert projected.alternative.latest_departure == "13:40"
    assert projected.alternative.cost_cents == 0
    assert "Private editor" not in projected.model_dump_json()
    assert ac.review_queue(catalog, NOW)["coverage"]["retired_events"] == 1
    source = tmp_path / "test.json"
    source.write_bytes(encode(sample))
    monkeypatch.setattr(ac, "INVENTORY", source)
    monkeypatch.setattr(ac, "DATABASE", path)
    assert ac.backup_for_trip(REQUEST, NOW)["state"] == "no_match"
    sample["activities"][0]["name"] = "Changed"
    with pytest.raises(ValueError, match="differs"):
        ac.replay(path, parse(sample))


@pytest.mark.parametrize(
    ("kind", "field", "value"),
    [
        ("sources", "status", "broken"),
        ("sources", "reviewer", None),
        ("sources", "public_facts", False),
        ("sources", "next_review", str(DAY)),
        ("activities", "checks", ["Confirm access"]),
        ("travel", "step_free", None),
        ("travel", "party_cents", None),
        ("windows", "party_cents", None),
        ("windows", "canceled", True),
        ("reviews", "approved", False),
        ("reviews", "route_step_free", None),
        ("reviews", "route_step_free", False),
    ],
)
def test_unresolved_or_ineligible(sample, kind, field, value):
    sample[kind][0][field] = value
    assert decision(parse(sample)).state == "no_match"


def close_for_holiday(sample, kind, key):
    sample["closures"] = [
        dict(
            id="holiday",
            source_id="agency",
            scope=kind,
            subject_id=key,
            start=str(DAY),
            end=str(DAY),
        )
    ]


def test_public_backup_examples_replay_across_closure(sample, tmp_path):
    path = tmp_path / "activities.sqlite3"

    def export():
        catalog = parse(sample)
        replace_snapshot(path, catalog.canonical(), set(catalog.links()))
        return decision(ac.replay(path, catalog)).model_dump(mode="json")

    examples = {"available": export()}
    close_for_holiday(sample, "entrances", "gate")
    examples["closed_entrance"] = export()
    fixture = Path(__file__).parent / "fixtures" / "p30_backup_v1.json"
    assert encode(examples) == fixture.read_bytes()


@pytest.mark.parametrize(
    ("kind", "key"), [("places", "park"), ("entrances", "gate"), ("activities", "walk")]
)
def test_scoped_holiday_closure(sample, kind, key):
    close_for_holiday(sample, kind, key)
    catalog = parse(sample)
    assert decision(catalog).state == "no_match"
    assert ac.review_queue(catalog, NOW)["queue"][0]["reason"] == "closure"


@pytest.mark.parametrize(
    ("kind", "field", "value"),
    [
        ("activities", "source_id", "absent"),
        ("activities", "fact_sources", {"name": "missing"}),
        ("places", "aliases", ["MUSEUM!"]),
        ("windows", "last_start", "07:00"),
        ("travel", "maximum_minutes", 2),
        ("reviews", "return_id", "out"),
        ("sources", "captured_at", "2027-07-01T10:00:00"),
    ],
)
def test_invalid_links_times_and_aliases(sample, kind, field, value):
    sample[kind][0][field] = value
    with pytest.raises(ValueError):
        parse(sample)


@pytest.mark.parametrize(("day", "clock"), [("2027-03-14", "02:30"), ("2027-11-07", "01:30")])
def test_service_clock_boundaries(sample, day, clock):
    sample["windows"][0].update(day=day, opens=clock)
    with pytest.raises(ValueError, match="Alaska service time"):
        parse(sample)


@inventory_required
def test_soldotna_inventory():
    catalog = ac.load(ac.INVENTORY / "soldotna.json")
    assert catalog.mode == "research"
    assert len(catalog.activities) >= 25
    assert "soldotna_creek_park" in catalog.tables()["places"]
    assert not catalog.candidates(DAY, NOW)


def test_facility_hours_do_not_authorize_an_activity(sample):
    sample["places"][0].update(routine_hours="Daily 09:00–17:00", admission_notes="Free entry")
    sample.update(windows=[], reviews=[])
    catalog = parse(sample)
    assert not catalog.candidates(DAY, NOW)
    assert decision(catalog).state == "no_match"
    assert ac.review_queue(catalog, NOW)["coverage"]["unknown_fee"] == len(catalog.activities)


def test_editor_assignment_does_not_resolve_missing_place_manager(sample):
    sample["places"][0]["manager"] = "Manager confirmation pending"
    report = ac.review_queue(parse(sample), NOW)
    assert report["coverage"]["unresolved_managers"] == 1
    assert {"id": "park", "reason": "verify responsible manager or organizer"} in report["queue"]


def test_pilot_expiry_drill(sample):
    catalog = parse(sample)
    current = ac.review_queue(catalog, NOW)
    assert current["soldotna_noon_to_four"] == {
        "usable_alternatives": 1,
        "usable_by_month": {"2027-07": 1},
    }
    assert current["coverage"]["expired_facts"] == 0
    sample["sources"][0]["next_review"] = DAY.isoformat()
    expired = ac.review_queue(parse(sample), NOW)
    assert expired["approved_reviews"] == current["approved_reviews"]
    assert expired["coverage"]["expired_facts"] > 0
    assert expired["soldotna_noon_to_four"]["usable_by_month"] == {"2027-07": 0}
    assert {"id": "agency", "reason": "expired"} in expired["queue"]


def test_assigned_editor_does_not_approve_internet_leads(sample):
    sample["sources"][0].update(reviewer=None)
    sample["activities"][0].update(fee_notes="Free admission", schedule_notes="Daily")
    sample["windows"][0]["party_cents"] = None
    catalog = parse(sample)
    queue = ac.review_queue(catalog, NOW)["queue"]
    assert {"id": "agency", "reason": "pending evidence review"} in queue
    assert {"id": "agency", "reason": "assign editor"} not in queue
    assert not catalog.candidates(DAY, NOW)
    sample["sources"][0]["reviewer"] = "Test reviewer"
    assert decision(parse(sample)).state == "no_match"


def test_event_requires_verified_start_and_retires_at_close(sample):
    window = sample["windows"][0]
    window.update(event=True, event_name="Example", last_start=None)
    catalog = parse(sample)
    assert not catalog.candidates(DAY, NOW)
    assert any(entry["id"] == window["id"] for entry in ac.review_queue(catalog, NOW)["queue"])
    window["last_start"] = "16:00"
    catalog = parse(sample)
    assert decision(catalog).state == "match"
    close = datetime.combine(DAY, ac.time.fromisoformat(window["closes"]), ac.ALASKA)
    assert not catalog.candidates(DAY, close)
    assert ac.review_queue(catalog, close)["coverage"]["retired_events"] == 2


def test_canceled_occurrence_does_not_cancel_other_sessions(sample):
    window = sample["windows"][0]
    window.update(event=True, event_name="Open session")
    other = sample["windows"][1]
    other["activity_id"] = window["activity_id"]
    assert decision(parse(sample)).state == "match"
    window["canceled"] = True
    assert decision(parse(sample)).state == "no_match"
    window["canceled"] = False
    other["event"] = False
    assert decision(parse(sample)).state == "no_match"


@inventory_required
def test_combined_inventory_replay_and_research_boundaries(tmp_path):
    catalog = ac.load(ac.INVENTORY)
    path = tmp_path / "peninsula.sqlite3"
    replace_snapshot(path, catalog.canonical(), set(catalog.links()))
    assert ac.replay(path, catalog).canonical() == catalog.canonical()
    hubs = {place.hub for place in catalog.places}
    assert {
        "kenai",
        "sterling",
        "soldotna",
        "hope",
        "moose_pass",
        "cooper_landing",
        "seward",
        "exit_glacier",
        "kasilof",
        "ninilchik",
        "anchor_point",
        "homer",
        "kachemak_bay",
        "seldovia",
    } <= hubs
    assert any(s.reviewer and not s.public_facts for s in catalog.sources)
    assert not catalog.candidates(date(2026, 12, 22), datetime(2026, 12, 15, 18, tzinfo=UTC))


@inventory_required
def test_inventory_rejects_duplicate_part_or_fixture(tmp_path, sample):
    soldotna = (ac.INVENTORY / "soldotna.json").read_bytes()
    (tmp_path / "soldotna.json").write_bytes(soldotna)
    region = tmp_path / "peninsula.json"
    region.write_bytes(soldotna)
    with pytest.raises(ValueError, match="Duplicate"):
        ac.load(tmp_path)
    region.write_bytes(encode(sample))
    with pytest.raises(ValueError, match="fixtures"):
        ac.load(tmp_path)


def test_directory_is_a_separate_projection_with_expiring_claims(sample):
    sample.update(mode="research")
    sample["sources"][0].update(public_facts=False)
    row = sample["activities"][0]
    row.update(listed=True, verified_detail="Published walk", checks=["Private note"])
    with pytest.raises(ValueError, match="specific source"):
        parse(sample)
    row["fact_sources"] = {"verified_detail": "agency"}
    catalog = parse(sample)
    result = ac.directory(catalog, NOW)
    assert len(result["items"]) == 1
    assert result["items"][0]["level"] == "Verified"
    assert b"Private" not in encode(result)
    assert decision(catalog).state == "no_match"
    expired = ac.directory(catalog, datetime(2027, 7, 20, 8, tzinfo=UTC))["items"][0]
    assert expired["level"] == "Listed" and expired["detail"] is None
    sample["sources"][0]["status"] = "disputed"
    assert not ac.directory(parse(sample), NOW)["items"]
    sample["mode"] = "synthetic"
    with pytest.raises(ValueError, match="research"):
        ac.directory(parse(sample), NOW)


def test_directory_requires_review_of_each_secondary_citation(sample):
    sample.update(mode="research")
    sample["sources"].append(dict(sample["sources"][0], id="secondary", reviewer=None))
    sample["activities"][0].update(
        listed=True,
        verified_detail="Operator detail",
        listing_note="Season update",
        fact_sources={"verified_detail": "secondary", "listing_note": "secondary"},
    )
    item = ac.directory(parse(sample), NOW)["items"][0]
    assert item["level"] == "Listed" and item["detail"] is None and item["note"] is None
    sample["sources"][-1]["reviewer"] = "Fixture reviewer"
    verified = ac.directory(parse(sample), NOW)["items"][0]
    assert verified["level"] == "Verified" and verified["detail"] == "Operator detail"


@inventory_required
def test_all_reviewed_directory_records_visible_and_distinct():
    catalog = ac.load(ac.INVENTORY)
    now = max(source.captured_at for source in catalog.sources)
    items = ac.directory(catalog, now)["items"]
    assert len(items) >= 169
    assert {item["id"] for item in items} == {a.id for a in catalog.activities if a.listed}
    assert {item["level"] for item in items} == {"Verified"}
    last_review = max(source.next_review for source in catalog.sources)
    expired = ac.directory(catalog, datetime.combine(last_review, now.timetz()).replace(hour=18))[
        "items"
    ]
    assert {item["id"] for item in expired} == {item["id"] for item in items}
    assert all(item["level"] == "Listed" and item["detail"] is None for item in expired)
    assert all(item["source"].startswith("https://") for item in items)
    assert all(bool(item["detail"]) == (item["level"] == "Verified") for item in items)
    assert all(not item["indoor"] and item["indoor_source"] is None for item in expired)
    assert all("review_owner" not in item and "reviewer" not in item for item in items)


@inventory_required
def test_estimated_visits_are_private_and_require_fresh_confirmation(tmp_path, monkeypatch):
    catalog = ac.load(ac.INVENTORY)
    db = tmp_path / "pilot.sqlite3"
    replace_snapshot(db, catalog.canonical(), set(catalog.links()))
    monkeypatch.setattr(ac, "DATABASE", db)
    now = datetime(2026, 12, 15, 18, tzinfo=UTC)
    trip = BackupRequest(
        start=date(2026, 12, 15),
        origin="Soldotna",
        departure="12:00",
        deadline="16:00",
        confirmed_activity="morgans_landing_walking",
        round_trip_cents=2000,
        budget_cents=2500,
    )
    result = ac.backup_for_trip(trip, now)
    assert result["state"] == "match"
    choice = result["alternative"]
    assert choice["cost_max_cents"] == 2500
    assert choice["contingency_minutes"] == 30
    assert choice["latest_departure"] == "12:50"
    assert "Estimated" in choice["reason"]
    assert (
        ac.backup_for_trip(trip.model_copy(update={"departure": "12:50"}), now)["state"] == "match"
    )
    for edit in (
        {"departure": "12:51"},
        {"budget_cents": 2499},
        {"confirmed_activity": None},
        {"round_trip_cents": None},
        {"round_trip_cents": 99_999_999},
        {"access": "Step-free route"},
        {"origin": "Other"},
        {"confirmed_activity": "unknown"},
        {"start": date(2026, 12, 16)},
        {"confirmed_activity": "captain_cook_walking"},
    ):
        assert ac.backup_for_trip(trip.model_copy(update=edit), now)["state"] == "no_match"
    assert ac.backup_for_trip(trip, datetime(2026, 12, 16, 18, tzinfo=UTC))["state"] == "no_match"
    coverage = ac.pilot_coverage(catalog, now)
    assert coverage["usable_alternatives"] == 0
    assert len(coverage["conditional_drives_with_20_dollars_travel"]) == 19


@inventory_required
def test_pilot_reports_hikes_and_bookings_separately_and_only_before_departure():
    catalog = ac.load(ac.INVENTORY)
    report = ac.pilot_coverage(catalog, datetime(2026, 12, 15, 18, tzinfo=UTC))
    extra = report["additional_conditional_scenarios"]
    assert extra["day"] == "2026-12-15"
    assert extra["trail_confirmed"] == ["headquarters_lake_walk"]
    assert extra["quote_only"] == []
    assert extra["booking"]["activities"] == [
        "museum_damon_hall",
        "museum_homestead",
        "museum_schoolhouse",
    ]
    assert extra["booking"]["booked_start"] == "13:00"
    assert extra["party_quote_cents"] == 4500
    standard = report["conditional_drives_with_20_dollars_travel"]
    assert not set(standard).intersection(extra["trail_confirmed"] + extra["booking"]["activities"])
    assert report["usable_alternatives"] == 0
    after = ac.pilot_coverage(catalog, datetime(2026, 12, 15, 21, 1, tzinfo=UTC))
    assert "additional_conditional_scenarios" not in after
    assert "conditional_drives_with_20_dollars_travel" not in after


@inventory_required
def test_day_visits_have_independent_routes_and_no_implicit_release():
    catalog = ac.load(ac.INVENTORY)
    now = datetime(2026, 12, 15, 18, tzinfo=UTC)
    day = date(2026, 12, 15)
    options = catalog.candidates(day, now)
    targets = {c.activity_id for c in options if c.admission == "included" and not c.fishery}
    assert len(targets) == 44
    for target in targets:
        for origin in ["Soldotna", "Kenai"]:
            trip = BackupRequest(
                start=day,
                origin=origin,
                departure="09:30",
                deadline="20:00",
                hours=11,
                trail_confirmed=True,
                confirmed_activity=target,
                round_trip_cents=2000,
            )
            result = decide_backup(trip, options, issued_at=now)
            assert result.state == "match" and result.alternative.activity_id == target
            assert (
                decide_backup(
                    trip,
                    options,
                    issued_at=now,
                    disruption="entrance",
                    affected_id=result.alternative.entrance_id,
                ).state
                == "no_match"
            )
    raw = catalog.canonical()
    next(s for s in raw["sources"] if s["id"] == "ak_park_open")["status"] = "disputed"
    assert not any(c.place_id == "morgans_landing" for c in parse(raw).candidates(day, now))
    raw["reviews"][0]["drive_scope"] = None
    with pytest.raises(ValueError, match="compatible"):
        parse(raw)


@inventory_required
def test_winter_visit_dates_and_current_access_sources():
    catalog = ac.load(ac.INVENTORY)

    def eligible(day):
        now = datetime(2026, 12, day, 18, tzinfo=UTC)
        return {c.activity_id for c in catalog.candidates(now.date(), now)}

    assert {"exit_winter_skiing", "anchor_beach_scenic"} <= eligible(15) - eligible(16)
    assert "kenai_cultural_history" in eligible(18) - eligible(19)
    assert "tsalteshi_snowshoe" in eligible(19)
    assert "homer_pioneer_art" in eligible(19) - eligible(20)
    assert "seward_museum_history" in eligible(18) & eligible(19) - eligible(17)
    assert "seward_museum_history" not in eligible(20)
    friday = datetime(2026, 12, 18, 18, tzinfo=UTC)
    for origin in ["Soldotna", "Kenai"]:
        trip = BackupRequest(
            start=friday.date(),
            origin=origin,
            departure="09:30",
            deadline="20:00",
            hours=11,
            confirmed_activity="seward_museum_history",
            round_trip_cents=2000,
        )
        assert (
            decide_backup(trip, catalog.candidates(trip.start, friday), issued_at=friday).state
            == "match"
        )
    assert not {"tsalteshi_running", "tsalteshi_biking"} & eligible(15)
    raw = catalog.canonical()
    next(s for s in raw["sources"] if s["id"] == "seward_path")["status"] = "changed"
    catalog = parse(raw)
    assert not any(key.startswith("seward_waterfront") for key in eligible(15))


@inventory_required
def test_private_admission_prices_and_booked_visits():
    catalog = ac.load(ac.INVENTORY)
    now = datetime(2026, 12, 15, 17, 15, tzinfo=UTC)
    options = catalog.candidates(now.date(), now)
    paid = {
        c.activity_id: c.admission
        for c in options
        if c.admission != "included" and c.journey == "day"
    }
    assert len(paid) == 13
    for target, mode in paid.items():
        for origin in ("Kenai", "Soldotna"):
            request = BackupRequest(
                start=now.date(),
                origin=origin,
                departure="08:30",
                deadline="21:00",
                hours=13,
                confirmed_activity=target,
                round_trip_cents=2000,
            )
            assert decide_backup(request, options, issued_at=now).state == "no_match"
            request = request.model_copy(update={"party_quote_cents": 4500})
            if mode == "reserved":
                assert decide_backup(request, options, issued_at=now).state == "no_match"
                request = request.model_copy(
                    update={
                        "booking_confirmed": True,
                        "booked_start": "12:00",
                        "booked_end": "13:30",
                        "check_in_lead": 20,
                    }
                )
            result = decide_backup(request, options, issued_at=now)
            assert result.state == "match", (target, origin, result.checks)
            total = 7000 if target in ("johnson_lake_picnic", "clam_gulch_sra_picnic") else 6500
            assert result.alternative.cost_max_cents == total
            assert (
                decide_backup(
                    request.model_copy(update={"budget_cents": total - 1}), options, issued_at=now
                ).state
                == "no_match"
            )


@inventory_required
def test_timed_entry_never_moves_or_shortens_and_expires():
    catalog = ac.load(ac.INVENTORY)
    now = datetime(2026, 12, 17, 17, tzinfo=UTC)
    trip = BackupRequest(
        start=now.date(),
        origin="Kenai",
        departure="08:30",
        hours=14,
        deadline="22:00",
        confirmed_activity="alaska_sealife_aquarium",
        round_trip_cents=2000,
        party_quote_cents=6000,
        booking_confirmed=True,
        booked_start="13:00",
        booked_end="15:30",
        check_in_lead=25,
    )
    options = catalog.candidates(trip.start, now)
    result = decide_backup(trip, options, issued_at=now)
    assert result.state == "match"
    assert result.alternative.visit_minutes == 150
    assert result.alternative.latest_departure == "08:40"
    assert result.alternative.parking_minutes == 40
    for change in (
        {"booking_confirmed": False},
        {"booked_start": "11:00"},
        {"booked_end": "17:01"},
        {"booked_end": "13:00"},
        {"booked_end": None},
        {"departure": "08:41"},
        {"check_in_lead": None},
        {"party_quote_cents": 0},
        {"deadline": "19:44"},
    ):
        assert (
            decide_backup(trip.model_copy(update=change), options, issued_at=now).state
            == "no_match"
        )
    assert not catalog.candidates(date(2027, 6, 15), now)
    assert any(
        w.day == date(2027, 6, 15) and w.activity_id == "resurrection_bay_marine"
        for w in catalog.windows
    )


@inventory_required
def test_overnight_return_requires_both_dates_and_secured_site():
    catalog = ac.load(ac.INVENTORY)
    now = datetime(2026, 12, 15, 18, tzinfo=UTC)
    trip = BackupRequest(
        start=now.date(),
        end=date(2026, 12, 16),
        origin="Kenai",
        departure="12:00",
        hours=24,
        deadline="12:00",
        confirmed_activity="johnson_lake_camping",
        round_trip_cents=2000,
        party_quote_cents=3000,
        booking_confirmed=True,
        booked_start="14:30",
        booked_end="09:00",
        check_in_lead=15,
        return_confirmed=True,
        offline_plan_confirmed=True,
    )

    def check(**changes):
        return decide_backup(
            trip.model_copy(update=changes), catalog.candidates(trip.start, now), issued_at=now
        )

    targets = {c.activity_id for c in catalog.candidates(trip.start, now) if c.journey == "camp"}
    assert len(targets) == 4
    for target in targets:
        for town in ["Kenai", "Soldotna"]:
            result = check(confirmed_activity=target, origin=town)
            assert result.state == "match", result.checks
            assert result.alternative.visit_minutes == 1110
            assert "2026-12-16" in result.alternative.reason
    for edit in (
        {"end": None},
        {"end": date(2026, 12, 17)},
        {"booking_confirmed": False},
        {"offline_plan_confirmed": False},
        {"return_confirmed": False},
        {"hours": 18},
        {"deadline": "10:34"},
        {"booked_end": "12:30"},
        {"confirmed_activity": "morgans_landing_walking"},
    ):
        assert check(**edit).state == "no_match"
    raw = catalog.canonical()
    raw["closures"].append(
        dict(
            id="return_closed",
            source_id="ak_park_open",
            scope="places",
            subject_id="johnson_lake",
            start="2026-12-16",
            end="2026-12-16",
        )
    )
    catalog = parse(raw)
    assert check().state == "no_match"
    raw["closures"].pop()
    next(s for s in raw["sources"] if s["id"] == "ak_park_open")["next_review"] = "2026-12-16"
    catalog = parse(raw)
    assert check().state == "no_match"


@inventory_required
def test_marine_return_and_wildlife_gates():
    catalog = ac.load(ac.INVENTORY)
    now = datetime(2026, 12, 18, 14, tzinfo=UTC)
    trip = BackupRequest(
        start=now.date(),
        origin="Kenai",
        departure="06:00",
        deadline="21:00",
        hours=15,
        confirmed_activity="resurrection_bay_wildlife",
        round_trip_cents=4000,
        party_quote_cents=50000,
        booked_start="11:00",
        booked_end="14:30",
        booking_confirmed=True,
        check_in_lead=30,
        return_confirmed=True,
        offline_plan_confirmed=True,
    )
    options = catalog.candidates(trip.start, now)
    cruise = next(
        c for c in options if c.activity_id == trip.confirmed_activity and c.origin == trip.origin
    )

    def check(candidate=cruise, **changes):
        return decide_backup(trip.model_copy(update=changes), [candidate], issued_at=now).state

    assert check() == "match"
    assert check(cruise.model_copy(update={"wildlife_reviewed": False})) == "no_match"
    for edit in (
        {"booked_start": "11:01"},
        {"booked_end": "14:20"},
        {"return_confirmed": False},
        {"offline_plan_confirmed": False},
        {"deadline": "18:44"},
    ):
        assert check(**edit) == "no_match"
    transfer = cruise.model_copy(update={"journey": "transfer", "visit_minutes": 60})
    legs = dict(shore_arrival="11:45", pickup="13:15", pickup_lead=15)
    assert check(transfer, **legs) == "match"
    for edit in (
        {"pickup": "13:14"},
        {"pickup": None},
        {"pickup_lead": 31},
        {"shore_arrival": "10:30"},
    ):
        assert check(transfer, **(legs | edit)) == "no_match"
    for target, start, end in [
        ("sealife_puffin", "14:30", "15:00"),
        ("sealife_mammal", "13:45", "14:15"),
    ]:
        booked = trip.model_copy(
            update=dict(
                confirmed_activity=target,
                booked_start=start,
                booked_end=end,
                return_confirmed=False,
                offline_plan_confirmed=False,
            )
        )
        assert decide_backup(booked, options, issued_at=now).state == "match"


@pytest.mark.parametrize(
    "target", ["johnson_lake_fishing", "morgans_landing_fishing", "crooked_creek_fishing"]
)
@inventory_required
def test_bank_outings_are_explicit_and_never_fishing_backups(target):
    from kenai_engine.peninsula.backup import FishingRequest

    now = datetime(2026, 12, 15, 18, tzinfo=UTC)
    options = ac.load(ac.INVENTORY).candidates(now.date(), now)
    bank = next(c for c in options if c.activity_id == target and c.origin == "Kenai")
    trip = FishingRequest(
        start=now.date(),
        origin="Kenai",
        departure="10:00",
        deadline="19:00",
        hours=9,
        confirmed_activity=target,
        round_trip_cents=2000,
        fishery=bank.fishery,
        rules_confirmed=True,
        bank_confirmed=True,
    )
    assert decide_backup(trip, options, issued_at=now).state == "no_match"

    def check(**changes):
        return decide_backup(
            trip.model_copy(update=changes), options, issued_at=now, disruption="outing"
        )

    result = check()
    assert result.state == "match" and result.alternative.cost_max_cents == 2500
    assert any("EONR" in url for url in result.alternative.sources)
    assert check(rules_confirmed=False).state == "no_match"
    assert check(bank_confirmed=False).state == "no_match"
    assert check(fishery="different_water").state == "no_match"
    assert (
        check(confirmed_activity="headquarters_lake_walk", trail_confirmed=True).state == "no_match"
    )
    assert check(budget_cents=2499).state == "no_match"
    assert not any(
        c.fishery
        for c in ac.load(ac.INVENTORY).candidates(
            now.date(), datetime(2026, 12, 16, 18, tzinfo=UTC)
        )
    )


@inventory_required
def test_winter_hike_needs_fresh_trail_check_and_return_margin():
    now = datetime(2026, 12, 15, 18, tzinfo=UTC)
    hike = next(
        c
        for c in ac.load(ac.INVENTORY).candidates(now.date(), now)
        if c.activity_id == "headquarters_lake_walk" and c.origin == "Soldotna"
    )
    trip = BackupRequest(
        start=now.date(),
        origin=hike.origin,
        departure="11:00",
        deadline="16:00",
        hours=5,
        confirmed_activity=hike.activity_id,
        round_trip_cents=0,
    )
    assert decide_backup(trip, [hike], issued_at=now).state == "no_match"
    confirmed = trip.model_copy(update={"trail_confirmed": True})
    assert (
        "Turn back within 30" in decide_backup(confirmed, [hike], issued_at=now).alternative.reason
    )
    late = hike.model_copy(update={"turnaround_minutes": 45})
    assert decide_backup(confirmed, [late], issued_at=now).state == "no_match"


@inventory_required
def test_every_hub_loses_routes_when_evidence_expires():
    catalog = ac.load(ac.INVENTORY)
    now = max(source.captured_at for source in catalog.sources)
    current = ac.hub_coverage(catalog, now)
    assert current.keys() == {p.hub for p in catalog.places}
    assert sum(h["activities"] for h in current.values()) == len(catalog.activities)
    # Age the evidence in a copy so even one-day routes face the same service date.
    raw = catalog.canonical()
    for source in raw["sources"]:
        source["captured_at"] = "2026-12-14T18:00:00Z"
        source["next_review"] = "2026-12-15"
    expired = ac.hub_coverage(parse(raw), now)
    for hub, report in current.items():
        for month, group in report["months"].items():
            assert set(group["current_routes"]) <= set(group["approved"]) <= set(group["dated"])
            assert not group["known_total"]
            if month == "2027-06":
                assert not group["current_routes"]
            assert group["current_routes"] == group["approved"]
            group = expired[hub]["months"][month]
            assert group["approved"] == report["months"][month]["approved"]
            assert group["approved_without_current_route"] == group["approved"]
            assert not group["current_routes"]


@inventory_required
def test_saved_drive_rechecks_only_its_own_closure_without_consent():
    now = datetime(2026, 12, 15, 18, tzinfo=UTC)
    options = ac.load(ac.INVENTORY).candidates(now.date(), now)
    trip = BackupRequest(
        start=now.date(),
        origin="Soldotna",
        departure="12:00",
        deadline="16:00",
        recheck_activity="morgans_landing_walking",
    )
    saved = next(
        c for c in options if c.activity_id == trip.recheck_activity and c.origin == trip.origin
    )
    result = decide_backup(trip, options, issued_at=now)
    assert result.state == "no_match" and "Re-enter" in result.checks[0]
    closed = [c.model_copy(update={"closed": True}) if c == saved else c for c in options]
    result = decide_backup(trip, closed, issued_at=now)
    assert result.state == "no_match" and "closed" in result.checks[0]
    assert result.deadline == "16:00"
    mixed = trip.model_copy(update={"confirmed_activity": saved.activity_id, "round_trip_cents": 0})
    assert decide_backup(mixed, options, issued_at=now).state == "no_match"


def test_weather_hold_applies_only_to_its_entrance_and_dates(sample):
    close_for_holiday(sample, "entrances", "gate")
    hold = sample["closures"][0]
    hold["reason"] = "weather"
    catalog = parse(sample)
    result = decision(catalog)
    assert result.state == "no_match" and "weather" in result.checks[0]
    assert ac.review_queue(catalog, NOW)["queue"][0]["reason"] == "weather"
    hold.update(start="2027-07-16", end="2027-07-16")
    assert decision(parse(sample)).state == "match"
    hold.update(start=str(DAY), end=str(DAY), scope="places", subject_id="museum")
    assert decision(parse(sample)).state == "match"


@inventory_required
def test_fishing_order_cannot_block_unrelated_walk_or_be_overridden_by_consent():
    from kenai_engine.peninsula.backup import FishingRequest

    now = datetime(2026, 12, 15, 18, tzinfo=UTC)
    raw = ac.load(ac.INVENTORY).canonical()
    target = "morgans_landing_fishing"
    order = dict(
        id="sample_order",
        reason="fishing_order",
        scope="activities",
        subject_id=target,
        start=str(now.date()),
        end=str(now.date()),
        source_id="northern_orders",
    )
    raw["closures"].append(order)
    options = parse(raw).candidates(now.date(), now)
    trip = BackupRequest(
        start=now.date(),
        origin="Soldotna",
        departure="12:00",
        deadline="16:00",
        confirmed_activity="morgans_landing_walking",
        round_trip_cents=2000,
    )
    assert decide_backup(trip, options, issued_at=now).state == "match"
    fishing = FishingRequest(
        **{**trip.model_dump(), "confirmed_activity": target},
        fishery="morgans_landing_rainbow_bank",
        rules_confirmed=True,
        bank_confirmed=True,
    )
    blocked = decide_backup(fishing, options, issued_at=now, disruption="outing")
    assert blocked.state == "no_match" and any("fishing order" in x for x in blocked.checks)
    order["subject_id"] = trip.confirmed_activity
    with pytest.raises(ValueError, match="Fishing orders"):
        parse(raw)
    order.update(scope="places", subject_id="morgans_landing")
    with pytest.raises(ValueError, match="Fishing orders"):
        parse(raw)


@pytest.mark.parametrize("origin", ["Soldotna", "Kenai"])
@inventory_required
def test_homer_bird_class_has_its_own_fixed_window_and_return(origin):
    catalog = ac.load(ac.INVENTORY)
    now = datetime(2026, 12, 17, 18, tzinfo=UTC)
    trip = BackupRequest(
        start=now.date(),
        origin=origin,
        departure="13:30",
        deadline="23:00",
        hours=10,
        confirmed_activity="islands_ocean_ranger",
        round_trip_cents=2000,
    )
    options = catalog.candidates(trip.start, now)
    result = decide_backup(trip, options, issued_at=now)
    assert result.state == "match"
    assert result.alternative.visit_minutes == 90
    assert result.alternative.activity == "Winter bird identification class"
    assert result.alternative.cost_max_cents == 2000
    assert (
        decide_backup(trip.model_copy(update={"deadline": "21:00"}), options, issued_at=now).state
        == "no_match"
    )
    for day in [16, 18]:
        check = datetime(2026, 12, day, 18, tzinfo=UTC)
        assert not any(
            c.activity_id == trip.confirmed_activity
            for c in catalog.candidates(check.date(), check)
        )


@pytest.mark.parametrize("origin", ["Soldotna", "Kenai"])
@inventory_required
def test_coal_point_requires_party_price_and_travel(origin):
    now = datetime(2026, 12, 15, 18, tzinfo=UTC)
    options = ac.load(ac.INVENTORY).candidates(now.date(), now)
    trip = BackupRequest(
        start=now.date(),
        origin=origin,
        departure="09:30",
        deadline="20:00",
        hours=11,
        confirmed_activity="homer_spit_food",
        round_trip_cents=2000,
    )
    for quote in [None, 0, 4500]:
        result = decide_backup(
            trip.model_copy(update={"party_quote_cents": quote}), options, issued_at=now
        )
        if quote:
            assert result.state == "match" and result.alternative.cost_max_cents == 6500
        else:
            assert result.state == "no_match"


@pytest.mark.parametrize("origin", ["Kenai", "Soldotna"])
@inventory_required
def test_homer_timed_visits_require_full_slot_and_confirmed_return(origin):
    catalog = ac.load(ac.INVENTORY)

    def check(trip, **changes):
        now = datetime.combine(trip.start, datetime.min.time(), UTC).replace(hour=17)
        return decide_backup(
            trip.model_copy(update=changes), catalog.candidates(trip.start, now), issued_at=now
        ).state

    reading = BackupRequest(
        start=date(2027, 1, 10),
        origin=origin,
        departure="09:00",
        deadline="21:00",
        hours=12,
        confirmed_activity="homer_pioneer_event",
        round_trip_cents=2000,
    )
    assert check(reading) == "match"
    assert check(reading, departure="11:00") == "no_match"
    cruise = BackupRequest(
        start=date(2026, 12, 16),
        origin=origin,
        departure="08:30",
        deadline="20:00",
        hours=12,
        confirmed_activity="kachemak_bay_sp_boating",
        round_trip_cents=2000,
        party_quote_cents=40000,
        booked_start="13:00",
        booked_end="15:00",
        booking_confirmed=True,
        check_in_lead=45,
        return_confirmed=True,
        offline_plan_confirmed=True,
    )
    assert check(cruise) == "match"
    assert check(cruise, return_confirmed=False) == "no_match"
    assert check(cruise, party_quote_cents=39999) == "no_match"


@pytest.mark.parametrize("origin", ["Kenai", "Soldotna"])
@inventory_required
def test_seldovia_transfer_requires_ground_time_and_return_check_in(origin):
    now = datetime(2026, 12, 16, 15, tzinfo=UTC)
    options = ac.load(ac.INVENTORY).candidates(now.date(), now)
    for activity in (
        "outside_beach_picnic",
        "outside_beach_walking",
        "seldovia_town_art",
        "seldovia_town_history",
    ):
        trip = BackupRequest(
            start=now.date(),
            origin=origin,
            hours=14,
            departure="06:30",
            deadline="20:00",
            confirmed_activity=activity,
            round_trip_cents=2000,
            party_quote_cents=40000,
            booking_confirmed=True,
            return_confirmed=True,
            offline_plan_confirmed=True,
            booked_start="11:20",
            booked_end="14:40",
            check_in_lead=60,
            shore_arrival="11:35",
            pickup="14:20",
            pickup_lead=30,
        )
        result = decide_backup(trip, options, issued_at=now)
        assert result.state == "match"
        assert result.alternative.activity_id == activity
        assert result.alternative.cost_max_cents == 42000
        for change in (
            {"pickup_lead": 46},
            {"pickup": "14:04", "pickup_lead": 0},
            {"pickup": None},
            {"party_quote_cents": 17999},
            {"return_confirmed": False},
            {"offline_plan_confirmed": False},
        ):
            modified = trip.model_copy(update=change)
            assert decide_backup(modified, options, issued_at=now).state == "no_match"


@pytest.mark.parametrize("origin", ["Kenai", "Soldotna"])
@inventory_required
def test_tonsina_forest_approach_requires_trail_check_and_upper_lot(origin):
    now = datetime(2026, 12, 16, 15, tzinfo=UTC)
    catalog = ac.load(ac.INVENTORY)
    options = catalog.candidates(now.date(), now)
    trip = BackupRequest(
        start=now.date(),
        origin=origin,
        hours=13,
        departure="07:30",
        deadline="20:00",
        confirmed_activity="lowell_point_srs_hiking",
        round_trip_cents=2000,
    )
    assert decide_backup(trip, options, issued_at=now).state == "no_match"
    confirmed = trip.model_copy(update={"trail_confirmed": True})
    result = decide_backup(confirmed, options, issued_at=now)
    assert result.state == "match"
    assert result.alternative.entrance_id == "tonsina_upper_lot"
    assert result.alternative.cost_max_cents == 2500
    assert "30 minutes" in result.alternative.reason
    assert "No beach" in result.alternative.reason
    raw = catalog.canonical()
    next(s for s in raw["sources"] if s["id"] == "tonsina_winter")["status"] = "changed"
    changed = parse(raw).candidates(now.date(), now)
    assert decide_backup(confirmed, changed, issued_at=now).state == "no_match"


@pytest.mark.parametrize("origin", ["Soldotna", "Kenai"])
@inventory_required
def test_method_specific_fishing_confirmations(origin):
    from kenai_engine.peninsula.backup import FishingRequest

    catalog = ac.load(ac.INVENTORY)
    now = datetime(2026, 12, 15, 19, tzinfo=UTC)
    trip = FishingRequest(
        start=now.date(),
        origin=origin,
        departure="10:30",
        deadline="18:00",
        hours=8,
        confirmed_activity="stormy_lake_fishing_visit",
        round_trip_cents=4000,
        fishery="stormy_rainbow_ice",
        rules_confirmed=True,
        ice_checked_on=now.date(),
        ice_plan_confirmed=True,
    )
    options = catalog.candidates(trip.start, now)

    def check(request, candidates, when, **changes):
        return decide_backup(
            request.model_copy(update=changes), candidates, issued_at=when, disruption="outing"
        )

    assert check(trip, options, now).state == "match"
    assert decide_backup(trip, options, issued_at=now).state == "no_match"
    for change in [
        {"bank_confirmed": True, "ice_checked_on": None},
        {"ice_checked_on": date(2026, 12, 14)},
        {"ice_plan_confirmed": False},
        {"rules_confirmed": False},
    ]:
        assert check(trip, options, now, **change).state == "no_match"

    departure_day = datetime(2026, 12, 17, 13, tzinfo=UTC)
    charter = FishingRequest(
        start=departure_day.date(),
        origin=origin,
        departure="05:00",
        deadline="22:00",
        hours=17,
        confirmed_activity="homer_spit_fishing_charter",
        round_trip_cents=5000,
        fishery="homer_halibut_offshore",
        rules_confirmed=True,
        guide_confirmed=True,
        marine_confirmed=True,
        party_quote_cents=55000,
        booked_start="10:00",
        booked_end="16:00",
        check_in_lead=60,
        booking_confirmed=True,
        return_confirmed=True,
        offline_plan_confirmed=True,
    )
    routes = catalog.candidates(charter.start, departure_day)
    result = check(charter, routes, departure_day)
    assert result.state == "match"
    assert result.alternative.cost_max_cents == 60000
    assert decide_backup(charter, routes, issued_at=departure_day).state == "no_match"
    assert not any(
        c.fishery == charter.fishery for c in catalog.candidates(date(2026, 12, 16), now)
    )
    for change in [
        {"bank_confirmed": True, "guide_confirmed": False},
        {"marine_confirmed": False},
        {"rules_confirmed": False},
        {"return_confirmed": False},
        {"booking_confirmed": False},
        {"party_quote_cents": 27499},
        {"offline_plan_confirmed": False},
        {"booked_end": "15:59"},
        {"fishery": "upper_kenai_rainbow_guided"},
        {"budget_cents": 59999},
    ]:
        assert check(charter, routes, departure_day, **change).state == "no_match"
    # Exercise the river method without approving an unreviewed summer date.
    boat = next(c for c in routes if c.fishery == charter.fishery and c.origin == origin)
    drift = boat.model_copy(update={"fishery": "test_trout_guided"})
    guided = charter.model_copy(update={"fishery": drift.fishery, "marine_confirmed": False})
    assert check(guided, [drift], departure_day).state == "match"
    assert check(guided, [drift], departure_day, guide_confirmed=False).state == "no_match"
    assert not any(c.fishery for c in catalog.candidates(date(2027, 7, 15), now))


def test_wildlife_hold_on_alaska_day(sample, monkeypatch):
    import json

    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "website/scripts"))
    from cloudflare_site import directory_versions

    sample.update(mode="research")
    sample["places"][0].update(hub="soldotna")
    sample["activities"][0].update(category="wildlife", listed=True)
    sample["windows"][0].update(wildlife_reviewed=True)
    close_for_holiday(sample, "wildlife_hubs", "unknown")
    with pytest.raises(ValueError, match="Unknown wildlife hub"):
        parse(sample)
    close_for_holiday(sample, "wildlife_hubs", "soldotna")
    catalog = parse(sample)
    assert decision(catalog).state == "no_match"
    before = NOW.replace(hour=7, minute=59)
    versions = directory_versions(catalog, before)
    for moment, count in [(before, 1), (NOW.replace(hour=8), 0), (NOW.replace(day=18, hour=8), 1)]:
        body = json.loads(versions[int(moment.timestamp())])
        assert len(body["items"]) == count
    assert not ac.directory(catalog, NOW.replace(day=18, hour=7))["items"]


def test_seasonal_guide_has_only_broad_reviewed_copy():
    from kenai_engine.peninsula.wildlife import CHECKED, REVIEW_BY, SEASONS, seasonal_guide

    cards = seasonal_guide(CHECKED, set())
    assert {s for card in cards for s in card["seasons"]} == set(SEASONS)
    assert {c["topic"] for c in cards} == {"Exhibits", "Marine life", "Birds", "Salmon"}
    for card in cards:
        assert set(card) == {
            "area",
            "topic",
            "seasons",
            "title",
            "description",
            "publisher",
            "source",
            "checked",
            "review_by",
        }
        assert card["source"].startswith("https://")
    assert not seasonal_guide(REVIEW_BY, set())
    assert not seasonal_guide(CHECKED, {"kachemak_bay", "seward", "soldotna", "cooper_landing"})


def test_location_audit_requires_current_per_place_evidence(sample):
    from kenai_engine.peninsula.hub_audit import LocationReview, audit_hub

    sample.update(mode="research")
    catalog = parse(sample)

    def audit(reviews, data=catalog):
        return audit_hub(data, "Soldotna", NOW, reviews)

    with pytest.raises(ValueError, match="Unknown hub"):
        audit_hub(catalog, "missing", NOW, [])
    first = audit([])
    assert first["status"] == "hold"
    assert {r["place"] for r in first["locations"]} == {"park", "museum"}
    reviews = [
        LocationReview(
            place=r["place"],
            fingerprint=r["fingerprint"],
            reviewed=DAY,
            expires=date(2027, 7, 19),
            reviewer="Reviewer",
            support_test="Drill A",
            community_evidence="Record B",
            surfaces_checked="Exercise C",
            support_confirmed=True,
            impact_accepted=True,
            surfaces_passed=True,
        )
        for r in first["locations"]
    ]
    assert audit(reviews)["status"] == "ready_for_manual_review"
    assert audit(reviews[:1])["status"] == "hold"
    with pytest.raises(ValueError, match="Duplicate"):
        audit(reviews * 2)
    with pytest.raises(ValueError, match="out-of-hub"):
        audit([reviews[0].model_copy(update={"place": "elsewhere"})])
    for field, value in [
        ("support_confirmed", False),
        ("impact_accepted", False),
        ("surfaces_passed", False),
        ("expires", DAY),
        ("reviewed", date(2027, 7, 15)),
        ("reviewed", date(2027, 7, 18)),
    ]:
        assert audit([reviews[0].model_copy(update={field: value}), reviews[1]])["status"] == "hold"
    close_for_holiday(sample, "entrances", "gate")
    result = audit(reviews, parse(sample))
    assert result["status"] == "hold"
    park = next(r for r in result["locations"] if r["place"] == "park")
    assert "closure_review" in park["issues"] and "renew_review" in park["issues"]


@pytest.mark.parametrize("kind", ["places", "activities"])
def test_secondary_detail_cannot_extend_primary_review(sample, kind):
    sample.update(mode="research")
    sample["sources"].append(dict(sample["sources"][0], id="short", next_review="2027-07-17"))
    sample[kind][0]["source_id"] = "short"
    sample["activities"][0].update(
        listed=True,
        verified_detail="Hours",
        listing_note="Note",
        fact_sources={"verified_detail": "agency", "listing_note": "agency"},
    )
    catalog = parse(sample)
    before = ac.directory(catalog, NOW.replace(hour=7))["items"][0]
    assert before["review_by"] == "2027-07-17"
    after = ac.directory(catalog, NOW.replace(hour=8))["items"][0]
    assert after["level"] == "Listed" and after["detail"] is None and after["note"] is None


def test_dated_event_and_monitor_schedule(sample, monkeypatch):
    import hashlib
    import json
    import runpy

    root = Path(__file__).resolve().parents[1]
    monkeypatch.syspath_prepend(str(root / "website/scripts"))
    from catalog_maintenance import directory_versions, schedule, worklist

    sample.update(mode="research")
    sample["activities"][1].update(
        listed=True, verified_detail="Festival", fact_sources={"verified_detail": "agency"}
    )
    assert ac.directory(parse(sample), NOW)["items"][0]["level"] == "Listed"
    sample["windows"][1]["canceled"] = False
    catalog = parse(sample)
    end = catalog.windows[1].close_at
    versions = directory_versions(catalog, NOW)
    assert json.loads(versions[int(NOW.timestamp())])["items"][0]["event_end"] == end.isoformat()
    after = json.loads(versions[int(end.timestamp())])["items"][0]
    assert after["level"] == "Listed" and "event_end" not in after
    report = worklist(catalog, NOW)
    assert report["directory"][1]["downgraded"] == ["game"]
    assert report["sources"][0]["links"]["windows"] == 2
    assert not report["event_checks"]
    sample["windows"][1]["day"] = "2027-07-20"
    assert worklist(parse(sample), NOW)["event_checks"][0]["renew_before_visit"] == ["agency"]
    sample["windows"].append(dict(sample["windows"][1], id="repeat", day="2027-07-21"))
    assert ac.directory(parse(sample), NOW)["items"][0]["level"] == "Listed"
    plan = schedule(catalog, NOW)
    assert "agency" not in json.dumps(plan)
    check = runpy.run_path(str(root / ".github/scripts/monitor-planner.py"))["catalog_checks"]
    data = versions[int(NOW.timestamp())].encode()

    def read(host, path):
        return (200, hashlib.sha256(data).hexdigest(), data)

    monkeypatch.setitem(check.__globals__, "read", read)
    assert check(NOW, plan) == ""
    with pytest.raises(RuntimeError):
        check(end, plan)
    data = versions[int(end.timestamp())].encode()
    assert "1 due" in check(NOW.replace(day=18), plan)
    assert "1 overdue" in check(NOW.replace(day=20), plan)
    monkeypatch.setitem(check.__globals__, "read", lambda *args: (200, None, b""))
    with pytest.raises(RuntimeError):
        check(NOW, plan)


def test_distribution_decisions_are_distinct_from_private_visit_eligibility(sample):
    from kenai_engine.peninsula.source_permissions import Permission, audit

    sample.update(mode="research")
    sample["activities"][0].update(listed=True)
    sample["sources"].append(
        dict(sample["sources"][0], id="unused", status="disputed", reviewer=None)
    )
    catalog = parse(sample)
    report = audit(catalog, NOW, [])
    assert report["status"] == "hold"
    assert report["blocked_listings"] == ["walk"]
    assert report["scopes"] == {"directory": 1, "unlinked": 1}
    assert report["sources"][0]["private_visit_flag"]
    assert "disputed" in report["sources"][1]["issues"]
    receipt = Permission(
        source="agency",
        fingerprint=report["sources"][0]["fingerprint"],
        reviewed=DAY,
        expires=date(2027, 7, 19),
        reviewer="Reviewer",
        authority="Private receipt",
        attribution="Test owner",
        fetch="Manual",
        transformation="Summary",
        retention="30 days",
        processing_allowed=True,
        directory=True,
        offline=False,
        commercial=False,
    )
    assert audit(catalog, NOW, [receipt])["status"] == "ready_for_manual_review"
    for use in ("offline", "commercial"):
        assert audit(catalog, NOW, [receipt], use)["blocked_listings"] == ["walk"]
    for edits in (
        dict(directory=False),
        dict(processing_allowed=False),
        dict(expires=DAY),
        dict(reviewed=date(2027, 7, 15)),
        dict(reviewed=date(2027, 7, 18)),
    ):
        assert audit(catalog, NOW, [receipt.model_copy(update=edits)])["status"] == "hold"
    for records in ([receipt, receipt], [receipt.model_copy(update={"source": "missing"})]):
        with pytest.raises(ValueError, match="Duplicate or unknown"):
            audit(catalog, NOW, records)
    sample["activities"][0]["name"] = "Updated"
    changed = audit(parse(sample), NOW, [receipt])
    assert "changed_evidence" in changed["sources"][0]["issues"]
    sample["places"][0]["manager"] = "Manager to verify"
    assert audit(parse(sample), NOW, [])["pending_managers"] == ["park"]


def test_citations_for_identity_and_review_ownership_are_enforced(sample):
    from kenai_engine.peninsula.source_permissions import audit

    sample.update(mode="research")
    sample["activities"][0].update(
        listed=True, verified_detail="Detail", fact_sources={"verified_detail": "agency"}
    )
    sample["sources"].append(dict(sample["sources"][0], id="identity", status="disputed"))
    sample["places"][0]["fact_sources"] = {"name": "identity"}
    catalog = parse(sample)
    assert not ac.directory(catalog, NOW)["items"]
    assert audit(catalog, NOW, [])["sources"][1]["listings"] == ["walk"]
    sample["sources"][1].update(status="ok", review_owner=None)
    assert not ac.directory(parse(sample), NOW)["items"]
    sample["sources"][1].update(review_owner="Editor")
    assert ac.directory(parse(sample), NOW)["items"][0]["level"] == "Verified"
    sample["activities"][0]["fact_sources"]["verified_detail"] = "identity"
    sample["places"][0]["fact_sources"] = {}
    sample["sources"][1]["review_owner"] = None
    assert ac.directory(parse(sample), NOW)["items"][0]["level"] == "Listed"
    assert ac.review_queue(parse(sample), NOW)["coverage"]["reviewed_sources"] == 1


def test_regional_history_is_suppressed_and_contains_no_encounter_locations():
    from kenai_engine.peninsula.wildlife import HISTORY_CHECKED, REVIEW_BY, wildlife_history

    tour = {"id": "resurrection_bay_wildlife", "category": "Wildlife", "level": "Verified"}
    day = HISTORY_CHECKED
    (area,) = wildlife_history(day, set(), [tour])
    assert set(area) == {"area", "species", "activities", "review_by"}
    assert area["activities"] == [tour["id"]]
    for row in area["species"]:
        assert set(row) == {"name", "provider", "seasons"}
        assert "Winter" not in row["seasons"]
    assert not wildlife_history(day, {"lowell_point"}, [tour])
    assert not wildlife_history(day, set(), [dict(tour, level="Listed")])
    assert not wildlife_history(REVIEW_BY, set(), [tour])
    assert not wildlife_history(day, set(), [])


def test_wildlife_history_keeps_one_source_per_species_and_withholds_sparse_seasons():
    from kenai_engine.peninsula.wildlife import HISTORY, HISTORY_CHECKED, wildlife_history

    seen = {}
    for area, _, ids, records in HISTORY:
        items = [dict(id=key, category="Wildlife", level="Verified") for key in ids]
        groups = wildlife_history(HISTORY_CHECKED, set(), items)
        group = next(g for g in groups if g["area"] == area)
        for name, source, counts in records:
            assert seen.setdefault(name, source) == source
            row = next(r for r in group["species"] if r["name"] == name)
            assert len(row["seasons"]) == sum(count >= 10 for count in counts)
    assert set(seen.values()) == {"GBIF", "OBIS", "iNaturalist"}
