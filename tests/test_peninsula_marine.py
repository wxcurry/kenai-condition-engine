import json
import subprocess
import sys
from datetime import UTC, datetime, timedelta

import pytest

from kenai_engine.peninsula.marine import Review, compare

NOW = datetime(2026, 7, 1, 15, tzinfo=UTC)


def at(minutes):
    return (NOW + timedelta(minutes=minutes)).isoformat()


def period(zone, start, end, wave, **changes):
    return dict(
        dict(
            source_id="fixture",
            zone=zone,
            issued=at(-10),
            expires=at(120),
            start=at(start),
            end=at(end),
            wave_ft=wave,
        ),
        **changes,
    )


def request():
    legs = [
        dict(segment="bay", zone="A", exposure="sheltered", minimum_minutes=10, maximum_minutes=20),
        dict(segment="outer", zone="B", exposure="exposed", minimum_minutes=20, maximum_minutes=40),
    ]
    route = dict(
        route_id="example",
        vessel="test",
        status="reviewed",
        earliest=at(0),
        latest=at(10),
        legs=legs,
    )
    return dict(
        as_of=at(0),
        routes=[route],
        forecasts=[
            period("A", 0, 30, 0),
            period("B", 0, 10, 50),
            period("B", 10, 40, 3),
            period("B", 40, 70, 8),
            period("B", 70, 80, 60),
        ],
    )


def review(data):
    return compare(Review.model_validate_json(json.dumps(data)))


def test_distinct_zones_and_all_possible_intervals():
    data = request()
    out = review(data)
    bay, outer = out["routes"][0]["segments"]
    assert bay["reported_ranges"]["wave_ft"] == [0, 0]
    assert outer["reported_ranges"]["wave_ft"] == [3, 8]
    assert outer["start"].isoformat() == at(10)
    assert outer["end"].isoformat() == at(70)
    assert not outer["gaps"] and "missing_period_seconds" in outer["issues"]
    assert out["comfort_rating"] is out["departure_advice"] is None
    assert out["advisories"] == "unverified"


def test_expired_future_and_conflicting_periods_cannot_hide_a_gap():
    data = request()
    data["forecasts"][3]["expires"] = at(0)
    data["forecasts"].extend([period("B", 20, 30, 5), period("B", 40, 70, 11, issued=at(1))])
    outer = review(data)["routes"][0]["segments"][1]
    assert outer["reported_ranges"]["wave_ft"] == [3, 5]
    assert outer["gaps"] == [[datetime.fromisoformat(at(40)), datetime.fromisoformat(at(70))]]
    assert {"outside_issue_validity", "overlapping_forecasts", "forecast_gap"} <= set(
        outer["issues"]
    )


@pytest.mark.parametrize("status", ["canceled", "rerouted", "unconfirmed"])
def test_changed_route_has_no_inherited_forecast(status):
    data = request()
    data["routes"][0]["status"] = status
    assert review(data)["routes"][0]["segments"] == []


def test_unknown_zone_does_not_borrow_harbor_values():
    data = request()
    data["routes"][0]["legs"][1]["zone"] = None
    outer = review(data)["routes"][0]["segments"][1]
    assert outer["reported_ranges"] == {} and "unmatched_zone" in outer["issues"]


def test_private_cli_and_strict_inputs():
    data = request()
    result = subprocess.run(
        [sys.executable, "-m", "kenai_engine.peninsula.marine"],
        input=json.dumps(data),
        text=True,
        capture_output=True,
        check=True,
    )
    assert json.loads(result.stdout)["publication"] == "withheld"
    for invalid in [
        dict(as_of="2026-01-01T00:00:00"),
        dict(routes=data["routes"] * 2),
        dict(latitude=0),
    ]:
        with pytest.raises(ValueError):
            review(data | invalid)


def test_empty_period_does_not_close_an_offshore_gap():
    data = request()
    data["forecasts"][3]["wave_ft"] = None
    route = review(data)["routes"][0]
    assert route["earliest"].isoformat() == at(0)
    outer = route["segments"][1]
    assert {"forecast_gap", "empty_period"} <= set(outer["issues"])
    assert outer["reported_ranges"]["wave_ft"] == [3, 3]


def test_unknown_exposure_is_included_in_upper_bound_and_wind_is_not_averaged():
    data = request()
    data["routes"][0]["legs"][0]["exposure"] = "unknown"
    data["forecasts"][2].update(wind_from_degrees=355, visibility_nm=2, swell_ft=4)
    data["forecasts"][3].update(wind_from_degrees=5, visibility_nm=1, swell_ft=6)
    route = review(data)["routes"][0]
    assert route["duration_minutes"] == [30, 60]
    assert route["exposed_minutes"] == [20, 60]
    outer = route["segments"][1]
    assert outer["reported_ranges"]["visibility_nm"] == [1, 2]
    assert outer["reported_ranges"]["swell_ft"] == [4, 6]
    assert [p["wind_from_degrees"] for p in outer["periods"]] == [355, 5]
