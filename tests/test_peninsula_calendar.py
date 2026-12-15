from datetime import date, timedelta

import pytest
from pydantic import ValidationError

from kenai_engine.peninsula.__main__ import fixture
from kenai_engine.peninsula.archive import verify
from kenai_engine.peninsula.calendar import (
    Calendar,
    VacationComparison,
    VacationRequest,
    build_calendar,
    compare_dates,
)

TODAY = date(2026, 7, 17)
YESTERDAY = TODAY - timedelta(days=1)


@pytest.fixture(scope="module")
def summer(tmp_path_factory):
    return verify(fixture(tmp_path_factory.mktemp("calendar"), "summer"))


def test_independent_history_and_different_dates(summer):
    series = {
        "40": {
            **{TODAY.replace(year=y): n for y, n in enumerate([999, 0, 150, 150, 200], 2021)},
            TODAY: 150,
            YESTERDAY: 140,
        },
        "41": {YESTERDAY.replace(year=y): n for y, n in enumerate([None, 0, 2, 5], 2022)},
    }
    calendar = build_calendar(summer, series)
    assert Calendar.model_validate_json(calendar.model_dump_json()) == calendar
    assert calendar.latest_observations == "different_dates"
    assert calendar.latest_shared_day == YESTERDAY and calendar.ranking is None
    kenai, kasilof = calendar.stations
    latest = next(d for d in kenai.days if d.day == TODAY)
    assert latest.daily_count == 150 and latest.cumulative_count is None
    assert latest.history.sample_size == 4
    assert (latest.history.minimum, latest.history.median, latest.history.maximum) == (0, 150, 200)
    assert latest.history.percentile == 50
    zero = next(d for d in kasilof.days if d.day == YESTERDAY)
    assert zero.daily_count == 0 and zero.history.percentile == 16.7
    assert zero.history.missing_years == [2022] and zero.history.median == 2
    assert next(d for d in kasilof.days if d.day == TODAY).state == "gap"
    assert kenai.days[-1].state == "future"
    assert all(f.state == "unapproved" and f.predicted_count is None for f in kenai.forecast)
    assert kenai.forecast[0].day == TODAY + timedelta(days=1)
    assert kenai.forecast[-1].day == TODAY + timedelta(days=7)


def test_shared_date_and_station_order_do_not_create_a_winner(summer):
    k, f = summer.stations
    other = f.model_copy(update={"observation": f.observation.model_copy(update={"day": TODAY})})
    data = summer.model_copy(update={"stations": [other, k]})
    rows = {TODAY - timedelta(days=i): n for i, n in enumerate([0, 0, 1, 1, 2, 3])}
    calendar = build_calendar(data, {"41": rows})
    assert calendar.latest_observations == "same_date"
    assert calendar.latest_shared_day == TODAY and calendar.ranking is None
    assert [s.station_id for s in calendar.stations] == ["40", "41"]
    trend = calendar.stations[1].observed_trend
    assert (trend.prior_three, trend.recent_three) == (6, 1)
    assert trend.direction == "unavailable"
    with pytest.raises(ValueError, match="single"):
        build_calendar(summer.model_copy(update={"stations": [k, k]}), {})


def test_gaps_stop_cumulative_counts_and_invalidate_trend(summer):
    rows = {TODAY - timedelta(days=i): n for i, n in enumerate([150, 140, 130, 100, 100, 100])}
    rows.update(
        {date(2026, 7, 1): 0, date(2026, 7, 2): 1, date(2026, 7, 3): None, date(2026, 7, 4): 4}
    )
    kenai = build_calendar(summer, {"40": rows}).stations[0]
    assert [d.cumulative_count for d in kenai.days[:4]] == [0, 1, None, None]
    assert kenai.observed_trend.direction == "rising"
    assert (kenai.observed_trend.recent_three, kenai.observed_trend.prior_three) == (420, 300)
    rows[YESTERDAY] = None
    assert build_calendar(summer, {"40": rows}).stations[0].observed_trend is None
    rows[YESTERDAY] = 140
    rows.update({TODAY - timedelta(days=i): 0 for i in (3, 4, 5)})
    assert (
        build_calendar(summer, {"40": rows}).stations[0].observed_trend.direction == "unavailable"
    )


def test_annual_milestones_require_complete_positive_seasons(summer):
    rows = {date(y, 7, 1) + timedelta(days=i): 0 for y in (2022, 2023, 2024) for i in range(60)}
    rows[date(2022, 7, 1)] = 1
    rows[date(2022, 7, 2)] = rows[date(2022, 8, 1)] = 4
    rows[date(2022, 8, 29)] = 1
    rows[date(2024, 7, 1)] = None
    station = build_calendar(summer, {"40": rows}).stations[0]
    assert station.excluded_seasons == {
        "2023": "zero_total",
        "2024": "incomplete",
        "2025": "incomplete",
    }
    (season,) = station.complete_seasons
    assert season.first_tenth == date(2022, 7, 1) and season.total == 10
    assert season.midpoint == season.first_peak == date(2022, 7, 2)
    assert season.first_nine_tenths == date(2022, 8, 1)
    assert station.days[0].history.sample_size == 2
    assert station.days[0].history.median is None


def test_unavailable_station_never_uses_unverified_current_values(tmp_path):
    outage = verify(fixture(tmp_path, "outage"))
    result = build_calendar(outage, {"41": {YESTERDAY: 0}})
    assert result.latest_observations == "unavailable"
    assert result.latest_shared_day is None
    assert all(day.daily_count is None for day in result.stations[1].days)
    winter = verify(fixture(tmp_path, "winter"))
    history = {date(y, 7, 1): 10 for y in range(2022, 2026)}
    station = build_calendar(winter, {"40": history}).stations[0]
    assert all(f.state == "off_season" for f in station.forecast)
    assert station.days[0].history.median == 10
    assert station.days[0].state == "unavailable" and station.days[0].daily_count is None


@pytest.mark.parametrize(
    "series",
    [
        {"13": {}},
        {"40": {TODAY: 0}},
        {"41": {YESTERDAY: None}},
        {"40": {TODAY + timedelta(days=1): 0}},
        {"40": {YESTERDAY: True}},
        {"40": {YESTERDAY: -1}},
    ],
)
def test_reject_invalid_and_conflicting_rows(summer, series):
    with pytest.raises(ValueError):
        build_calendar(summer, series)


def test_historical_windows_preserve_bookings_and_years(summer):
    start = date(2027, 7, 11)
    request = VacationRequest(
        start=start,
        end=date(2027, 7, 15),
        length_days=3,
        minimum_count=100,
        minimum_days=2,
        unavailable=[date(2027, 7, 12)],
    )
    counts = {
        date(year, 7, day): value
        for year, season in enumerate(
            [
                [100, None, 100, None, 100],
                [100, None, 90, 0, 0],
                [0, None, 0, 0, 0],
                [100, None, 200, None, None],
            ],
            2022,
        )
        for day, value in enumerate(season, 11)
    }
    comparison = compare_dates(request, summer, {"40": counts})
    assert VacationComparison.model_validate_json(comparison.model_dump_json()) == comparison
    assert len(comparison.windows) == 6
    first, other, second, _, third, _ = comparison.windows
    assert first.start == start and first.end == date(2027, 7, 13)
    assert first.available_days == 2 and first.state == "supported"
    assert first.qualifying_days_by_year == {"2022": 2, "2023": 1, "2024": 0, "2025": 2}
    assert first.matched_years == 2 and first.complete_years == 4
    assert first.historical_fraction == 0.5
    assert other.state == "insufficient_history" and other.complete_years == 0
    assert second.qualifying_days_by_year["2022"] is None and second.complete_years == 2
    assert third.historical_fraction is None and third.end == request.end


def test_restrict_calendar_scope_and_unavailable_days(summer):
    for day, state in [(date(2026, 8, 28), "unavailable"), (date(2027, 2, 28), "off_season")]:
        request = VacationRequest(
            start=day,
            end=day,
            length_days=1,
            minimum_count=10,
            unavailable=[day] if state == "unavailable" else [],
        )
        result = compare_dates(request, summer, {})
        assert all(w.state == state and w.historical_fraction is None for w in result.windows)
    with pytest.raises(ValueError, match="issue year"):
        day = date(2028, 2, 29)
        compare_dates(
            VacationRequest(start=day, end=day, length_days=1, minimum_count=1), summer, {}
        )


@pytest.mark.parametrize(
    "changes",
    [
        {"minimum_days": 3},
        {"minimum_count": 0},
        {"minimum_count": True},
        {"end": YESTERDAY},
        {"start": date(2025, 12, 31)},
        {"length_days": 32},
        {"end": date(2026, 10, 1)},
        {"unavailable": [TODAY, TODAY]},
        {"unavailable": [date(2026, 7, 15)]},
        {"species": "other"},
    ],
)
def test_invalid_date_requests(changes):
    args = dict(start=YESTERDAY, end=TODAY, length_days=2, minimum_count=1)
    with pytest.raises(ValidationError):
        VacationRequest(**(args | changes))
