import json
from datetime import date

import pytest
from pydantic import ValidationError

from kenai_engine.peninsula.__main__ import fixture
from kenai_engine.peninsula.context import Context
from kenai_engine.peninsula.evidence import Evidence
from kenai_engine.peninsula.preferences import PersonalDecision, PersonalRequest, personalize
from kenai_engine.peninsula.trips import TripDecision, TripRequest, plan_trip, presets


def inputs(root, scenario):
    directory = fixture(root, scenario) / "web/v1"
    data = Evidence.model_validate_json((directory / "evidence.json").read_bytes())
    context = Context.model_validate_json((directory / "context.json").read_bytes())
    return data, context


@pytest.fixture(scope="module")
def summer(tmp_path_factory):
    return inputs(tmp_path_factory.mktemp("summer"), "summer")


def decision(bundle, estimate, **overrides):
    values = {
        "start": "2026-07-17",
        "origin": "Soldotna",
        "departure": "12:00",
        "deadline": "16:00",
        "minimum": 60,
        "destination": "40",
        "estimates": [{"station_id": "40", **estimate}],
        **overrides,
    }
    request = TripRequest.model_validate_json(json.dumps(values))
    return plan_trip(request, *bundle).options[0]


def test_presets_keep_fishing_and_logistics_separate(summer):
    data, context = summer
    short, half_day, full = presets(*summer)
    assert [d.request.hours for d in (short, half_day, full)] == [2, 4, 8]
    assert not short.ranking and "Postpone" in short.fallback
    assert [o.state for o in short.options] == ["needs_verification", "blocked"]
    assert [o.usable_minutes for o in half_day.options] == [190, 150]
    assert all(o.permission == "not_verified" for o in half_day.options)
    assert half_day.options[0].water_id == "soldotna_creek_park_kenai"
    assert half_day.options[1].water_id is None
    assert "evidence interval" in " ".join(full.options[0].checks)
    assert TripDecision.model_validate_json(half_day.model_dump_json()) == half_day

    actual = presets(*(obj.model_copy(update={"mode": "local_research"}) for obj in summer))
    for preset in actual:
        assert preset.request.estimates == [] and preset.request.departure is None
        assert all(o.state == "planning_only" and o.usable_minutes is None for o in preset.options)
    with pytest.raises(ValueError, match="Mismatched"):
        plan_trip(short.request, data, context.model_copy(update={"mode": "local_research"}))


def test_worked_example_honors_early_access_end_and_total_cost(summer):
    option = decision(
        summer,
        {
            "travel_minutes": 360,
            "before_fishing_minutes": 180,
            "cost_cents": 6300,
            "unavailable_at_water": [{"start": "11:00", "end": "15:00"}],
        },
        departure="06:00",
        deadline="15:00",
        hours=9,
        minimum=180,
        budget_cents=6000,
    )
    assert option.state == "blocked" and option.cost_status == "over_limit"
    assert len(option.blockers) == 2
    assert option.usable_minutes == 120
    assert option.window_start.isoformat() == "2026-07-17T09:00:00-08:00"
    assert option.window_end.isoformat() == "2026-07-17T11:00:00-08:00"


def test_overlapping_exclusions_and_uneven_buffers(summer):
    option = decision(
        summer,
        {
            "before_fishing_minutes": 20,
            "travel_minutes": 60,
            "travel_max_minutes": 80,
            "unavailable_at_water": [
                {"start": "12:40", "end": "13:00"},
                {"start": "12:30", "end": "12:50"},
            ],
        },
        minimum=130,
    )
    assert option.state == "needs_verification"
    assert (option.usable_minutes, option.possible_minutes) == (120, 140)
    assert option.window_start.hour == 13
    assert "depends on delays" in " ".join(option.checks)


def test_closure_and_missing_estimate_are_scoped_to_one_river(summer):
    request = TripRequest(
        start=date(2026, 7, 17),
        origin="Soldotna",
        departure="12:00",
        deadline="16:00",
        access="Step-free route",
        estimates=[{"station_id": "40", "travel_minutes": 60, "blocked_by": "road"}],
    )
    kenai, kasilof = plan_trip(request, *summer).options
    assert kenai.state == "blocked" and "road" in kenai.blockers[0]
    assert kasilof.state == "planning_only" and kasilof.usable_minutes is None
    assert all("Step-free route" in " ".join(o.checks) for o in (kenai, kasilof))


def test_missing_inputs_and_out_of_scope(summer):
    assert decision(summer, {}, departure=None).state == "planning_only"
    assert decision(summer, {}, deadline=None).state == "planning_only"
    assert decision(summer, {"travel_minutes": 200}, deadline=None).state == "blocked"
    assert decision(summer, {}, deadline="11:00").state == "blocked"
    assert decision(summer, {}, activity="boat").state == "unavailable"
    assert decision(summer, {"travel_minutes": 60}, start="2027-07-17").state == "planning_only"
    assert decision(summer, {"travel_minutes": 60}, end="2026-07-18").usable_minutes is None
    option = decision(summer, {"travel_minutes": 60, "travel_max_minutes": 80}, hours=2)
    assert (option.usable_minutes, option.possible_minutes) == (40, 60)
    assert option.window_start is None


@pytest.mark.parametrize(
    ("estimate", "status"),
    [
        ({}, "unknown"),
        ({"cost_cents": 0}, "within_estimate"),
        ({"cost_cents": 0, "cost_max_cents": 1}, "verify"),
        ({"cost_cents": 0, "cost_incomplete": True}, "verify"),
        ({"cost_cents": 1, "cost_incomplete": True}, "over_limit"),
    ],
)
def test_cost_zero_and_incomplete_bounds(summer, estimate, status):
    assert decision(summer, estimate, budget_cents=0).cost_status == status


def test_alaska_dst_uses_elapsed_time_and_rejects_unclear_clocks(summer):
    for day, minutes, bad_clock in [("2026-03-08", 120, "02:30"), ("2026-11-01", 240, "01:30")]:
        option = decision(
            summer, {"travel_minutes": 60}, start=day, departure="00:00", deadline="04:00", hours=6
        )
        assert option.usable_minutes == minutes
        with pytest.raises(ValueError, match="unambiguous"):
            decision(summer, {"travel_minutes": 60}, start=day, departure=bad_clock)


@pytest.mark.parametrize(
    "bad",
    [
        {"deadline": "24:00"},
        {"hours": "4"},
        {"budget_cents": True},
        {"end": date(2026, 7, 16)},
        {"estimates": [{"station_id": "40"}, {"station_id": "40"}]},
        {"destination": "40", "estimates": [{"station_id": "41"}]},
        {"estimates": [{"station_id": "40", "cost_cents": 5, "cost_max_cents": 3}]},
        {"estimates": [{"station_id": "40", "travel_minutes": 5, "before_fishing_minutes": 10}]},
        {
            "estimates": [
                {"station_id": "40", "unavailable_at_water": [{"start": "05:00", "end": "06:00"}]}
            ]
        },
    ],
)
def test_reject_invalid_requests(bad):
    with pytest.raises(ValidationError):
        TripRequest(start=date(2026, 7, 17), **bad)


def test_notice_and_source_gaps_are_visible(tmp_path):
    warning = presets(*inputs(tmp_path, "advisory"))[0]
    checks = " ".join(warning.options[0].checks)
    assert "priority notices" in checks and "unresolved orders" in checks
    assert "weather notices" in checks
    outage = presets(*inputs(tmp_path, "outage"))[1]
    assert "No current count" in " ".join(outage.options[1].checks)
    assert "No current count" not in " ".join(outage.options[0].checks)


def personal(bundle, **patch):
    values = {
        "start": "2026-07-17",
        "origin": "Soldotna",
        "departure": "12:00",
        "deadline": "16:00",
        "minimum": 45,
        "estimates": [
            {
                "station_id": "40",
                "travel_minutes": 50,
                "travel_max_minutes": 70,
                "cost_cents": 2601,
                "before_fishing_minutes": 20,
            },
            {
                "station_id": "41",
                "travel_minutes": 100,
                "travel_max_minutes": 120,
                "cost_cents": 1000,
                "cost_max_cents": 1500,
            },
        ],
        **patch,
    }
    return personalize(PersonalRequest.model_validate_json(json.dumps(values)), *bundle)


def test_private_compare_is_one_explicit_measure_with_no_weights(summer):
    baseline = personal(summer)
    assert baseline.comparison.state == "not_requested"
    for key, lower, gap in [
        ("travel", "40", (30, 70)),
        ("time", "41", (30, 70)),
        ("cost", "41", (1101, 1601)),
    ]:
        result = personal(summer, priority=key)
        assert result.options == baseline.options
        assert result.ranking is None and result.comparison.state == "separated"
        assert result.comparison.lower_station_id == lower
        assert (result.comparison.gap_min, result.comparison.gap_max) == gap
        assert result.comparison.unit == ("party_cents" if key == "cost" else "minutes")
        assert PersonalDecision.model_validate_json(result.model_dump_json()) == result
    with pytest.raises(ValidationError):
        personal(summer, weights={"cost": 1})
    with pytest.raises(ValidationError):
        personal(summer, preferred_travel_minutes=70, max_travel_minutes=69)
    with pytest.raises(ValidationError):
        personal(summer, priority="cost", quiet_extra_minutes=0)


@pytest.mark.parametrize(
    ("extra", "state"),
    [
        (0, "exceeds"),
        (29, "exceeds"),
        (30, "uncertain"),
        (45, "uncertain"),
        (70, "within"),
        (None, None),
    ],
)
def test_quiet_trip_only_compares_travel_allowance(summer, extra, state):
    result = personal(summer, priority="quiet", quiet_extra_minutes=extra)
    assert result.comparison.state == "crowds_unknown"
    assert result.comparison.quiet_allowance == state
    assert result.comparison.crowd_evidence == "unavailable"
    assert all("Crowd level unknown" in " ".join(o.checks) for o in result.options)
    assert result.ranking is None


def test_personal_hard_limits_precede_comparison(summer):
    result = personal(summer, priority="cost", preferred_travel_minutes=55, max_travel_minutes=60)
    first, second = result.options
    assert first.state == "needs_verification"
    assert "longer than preferred" in " ".join(first.checks)
    assert "could exceed" in " ".join(first.checks)
    assert second.state == "blocked" and result.comparison.state == "blocked"
    assert result.comparison.gap_min is None
    assert personal(summer, max_travel_minutes=0).options[0].window_start is None
    assert personal(summer, priority="time", budget_cents=2600).comparison.state == "blocked"
    assert personal(summer, priority="quiet", activity="boat").comparison.state == "unsupported"
    assert personal(summer, priority="cost", end="2026-07-18").comparison.state == "unsupported"
    assert personal(summer, priority="travel", origin=None).comparison.state == "missing"
    assert personal(summer, priority="time", departure=None).comparison.state == "missing"
    single = personal(summer, priority="quiet", destination="40", estimates=[])
    assert single.comparison.state == "single_route"


def test_touching_ranges_and_unknown_costs_never_break_ties(summer):
    rows = [
        {"station_id": "41", "travel_minutes": 70, "cost_cents": 0},
        {
            "station_id": "40",
            "travel_minutes": 50,
            "travel_max_minutes": 70,
            "cost_cents": 0,
            "cost_incomplete": True,
        },
    ]
    comparison = personal(summer, priority="travel", estimates=rows).comparison
    assert comparison.state == "overlap" and comparison.lower_station_id is None
    assert (comparison.gap_min, comparison.gap_max) == (0, 20)
    assert personal(summer, priority="cost", estimates=rows).comparison.state == "missing"
    rows[1]["cost_incomplete"] = False
    equal = personal(summer, priority="cost", estimates=rows).comparison
    assert equal.state == "overlap" and equal.gap_max == 0
