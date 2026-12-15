"""Observed daily sockeye passage and historical windows for the two pilot counters."""

from bisect import bisect_left
from datetime import date, timedelta
from itertools import accumulate
from statistics import median
from typing import Literal, Self

from pydantic import Field, model_validator

from kenai_engine.peninsula.evidence import SOURCES, Contract, Evidence, Station, in_window

Counts = dict[date, int | None]
Series = dict[str, Counts]
MIN_YEARS = 3
LIMIT = (
    "Station passage only. Matching station and run IDs assume comparable methods across "
    "years. Independent review is pending. Catch, access and fishing rules need separate evidence."
)


class HistoricalRange(Contract):
    years: list[int]
    missing_years: list[int]
    sample_size: int = Field(ge=1, le=4)
    minimum: int | None
    median: float | None
    maximum: int | None
    percentile: float | None = Field(ge=0, le=100)


class CalendarDay(Contract):
    day: date
    state: Literal["observed", "gap", "future", "unavailable"]
    daily_count: int | None = Field(ge=0)
    cumulative_count: int | None = Field(ge=0)
    history: HistoricalRange | None


class Season(Contract):
    year: int
    total: int = Field(gt=0)
    first_tenth: date
    midpoint: date
    first_nine_tenths: date
    first_peak: date


class ObservedTrend(Contract):
    through: date
    prior_three: int
    recent_three: int
    direction: Literal["rising", "steady", "fading", "unavailable"]


class ForecastDay(Contract):
    day: date
    state: Literal["off_season", "unapproved"]
    predicted_count: None = None


class StationCalendar(Contract):
    station_id: Literal["40", "41"]
    run_id: Literal["420"] = "420"
    days: list[CalendarDay]
    complete_seasons: list[Season]
    excluded_seasons: dict[str, Literal["incomplete", "zero_total"]]
    observed_trend: ObservedTrend | None
    forecast: list[ForecastDay] = Field(min_length=7, max_length=7)


class HistoricalContext(Contract):
    schema_version: Literal["1.0.0"] = "1.0.0"
    mode: Literal["synthetic", "local_research"]
    alaska_date: date
    prior_years: list[int]
    minimum_years: int = MIN_YEARS
    limitation: str = LIMIT


class Calendar(HistoricalContext):
    stations: list[StationCalendar] = Field(min_length=2, max_length=2)
    latest_observations: Literal["same_date", "different_dates", "unavailable"]
    latest_shared_day: date | None
    comparison: Literal["independent_station_counts_only"] = "independent_station_counts_only"
    ranking: None = None
    methods: str = (
        "Daily gaps stop cumulative totals. Same-date ranges need three prior years. "
        "Percentiles give half credit for ties. Kenai trend compares consecutive three-day "
        "totals. Above 120% is rising and below 80% is fading when the base is positive. "
        "Season milestones need complete monitoring and positive passage."
    )


def _prior(evidence: Evidence) -> list[int]:
    year = evidence.alaska_date.year
    return list(range(year - 4, year))


def _stations(evidence: Evidence, series: Series) -> list[tuple[Station, Counts]]:
    """Join by ID and reject ambiguous or invalid inputs before deriving historical values."""
    stations = {s.station_id: s for s in evidence.stations}
    if len(evidence.stations) != len(SOURCES) or stations.keys() != SOURCES.keys():
        raise ValueError("Expected a single 420 series for each pilot station")
    if series.keys() - SOURCES.keys():
        raise ValueError("Unknown calendar station")
    result = []
    for key in SOURCES:
        station = stations[key]
        counts = series.get(key, {}).copy()
        for day, count in counts.items():
            if (
                type(day) is not date
                or day > evidence.alaska_date
                or (count is not None and (type(count) is not int or count < 0))
            ):
                raise ValueError("Invalid or future calendar observation")
        if station.state == "observed":
            obs = station.observation
            if (
                obs is None
                or obs.day.year != evidence.alaska_date.year
                or obs.day > evidence.alaska_date
                or not in_window(key, obs.day)
                or counts.get(obs.day, obs.daily_count) != obs.daily_count
                or any(day > obs.day and n is not None for day, n in counts.items())
            ):
                raise ValueError("Calendar conflicts with the latest observation")
            counts[obs.day] = obs.daily_count
        elif station.observation is not None:
            raise ValueError("Unexpected observation for unavailable station")
        if station.state == "unsupported":
            counts = {}
        result.append((station, counts))
    return result


def _range(
    day: date, current: int | None, counts: Counts, years: list[int]
) -> HistoricalRange | None:
    sample = {y: n for y in years if (n := counts.get(day.replace(year=y))) is not None}
    if not sample:
        return None
    values = list(sample.values())
    enough = len(values) >= MIN_YEARS
    percentile = None
    if enough and current is not None:
        lower = sum(n < current for n in values)
        percentile = round(100 * (lower + values.count(current) / 2) / len(values), 1)
    return HistoricalRange(
        years=list(sample),
        missing_years=[y for y in years if y not in sample],
        sample_size=len(sample),
        minimum=min(values) if enough else None,
        median=median(values) if enough else None,
        maximum=max(values) if enough else None,
        percentile=percentile,
    )


def _seasons(
    counts: Counts, dates: list[date], years: list[int]
) -> tuple[list[Season], dict[str, Literal["incomplete", "zero_total"]]]:
    seasons, excluded = [], {}
    for year in years:
        prior = [d.replace(year=year) for d in dates]
        values = [n for d in prior if (n := counts.get(d)) is not None]
        if len(values) != len(dates):
            excluded[str(year)] = "incomplete"
            continue
        total = sum(values)
        if total == 0:
            excluded[str(year)] = "zero_total"
            continue
        # Integer comparisons preserve the first exact crossing even on a plateau.
        curve = [10 * n for n in accumulate(values)]
        milestones = [prior[bisect_left(curve, share * total)] for share in (1, 5, 9)]
        seasons.append(
            Season(
                year=year,
                total=total,
                first_tenth=milestones[0],
                midpoint=milestones[1],
                first_nine_tenths=milestones[2],
                first_peak=prior[values.index(max(values))],
            )
        )

    return seasons, excluded


def _trend(station: Station, counts: Counts) -> ObservedTrend | None:
    obs = station.observation
    if obs is None:
        return None
    recent = []
    for i in range(6):
        day = obs.day - timedelta(days=i)
        count = counts.get(day)
        if not in_window(station.station_id, day) or count is None:
            return None
        recent.append(count)
    base = sum(recent[3:])
    return ObservedTrend(
        through=obs.day,
        prior_three=base,
        recent_three=sum(recent[:3]),
        direction=station.trend if base else "unavailable",
    )


def _calendar(station: Station, counts: Counts, today: date, years: list[int]) -> StationCalendar:
    key = station.station_id
    first = date(today.year, 1, 1)
    size = (date(today.year + 1, 1, 1) - first).days
    year = (first + timedelta(days=i) for i in range(size))
    dates = [d for d in year if in_window(key, d)]
    days = []
    total: int | None = 0
    for day in dates:
        count = counts.get(day) if station.state == "observed" else None
        state = "observed" if count is not None else "gap"
        if day > today:
            state = "future"
        elif station.state != "observed":
            state = "unavailable"
        total = total + count if total is not None and count is not None else None
        days.append(
            CalendarDay(
                day=day,
                daily_count=count,
                state=state,
                cumulative_count=total,
                history=_range(day, count, counts, years),
            )
        )

    seasons, excluded = _seasons(counts, dates, years)
    forecast = [
        ForecastDay(day=day, state="unapproved" if in_window(key, day) else "off_season")
        for day in (today + timedelta(days=i) for i in range(1, 8))
    ]
    return StationCalendar(
        station_id=key,
        days=days,
        complete_seasons=seasons,
        excluded_seasons=excluded,
        observed_trend=_trend(station, counts),
        forecast=forecast,
    )


def build_calendar(evidence: Evidence, series: Series) -> Calendar:
    years = _prior(evidence)
    stations = [
        _calendar(s, rows, evidence.alaska_date, years) for s, rows in _stations(evidence, series)
    ]
    observed = [{d.day for d in row.days if d.daily_count is not None} for row in stations]
    alignment = "unavailable"
    if all(observed):
        alignment = "same_date" if max(observed[0]) == max(observed[1]) else "different_dates"
    return Calendar(
        mode=evidence.mode,
        alaska_date=evidence.alaska_date,
        prior_years=years,
        stations=stations,
        latest_observations=alignment,
        latest_shared_day=max(observed[0] & observed[1], default=None),
    )


class VacationRequest(Contract):
    start: date
    end: date
    length_days: int = Field(ge=1, le=31)
    minimum_count: int = Field(ge=1)
    minimum_days: int = Field(default=1, ge=1)
    unavailable: list[date] = Field(default_factory=list, max_length=62)

    @model_validator(mode="after")
    def check_dates(self) -> Self:
        if (
            self.start.year != self.end.year
            or not self.length_days <= (self.end - self.start).days + 1 <= 62
        ):
            raise ValueError("Choose up to 62 days in one year containing the requested trip")
        if self.minimum_days > self.length_days:
            raise ValueError("Requested minimum days exceed trip length")
        if len(set(self.unavailable)) != len(self.unavailable) or any(
            not self.start <= day <= self.end for day in self.unavailable
        ):
            raise ValueError("Unavailable dates must be unique and inside the requested range")
        return self


class HistoricalWindow(Contract):
    station_id: Literal["40", "41"]
    run_id: Literal["420"] = "420"
    start: date
    end: date
    available_days: int
    state: Literal["unavailable", "off_season", "insufficient_history", "supported"]
    qualifying_days_by_year: dict[str, int | None]
    matched_years: int
    complete_years: int
    historical_fraction: float | None = Field(ge=0, le=1)


class VacationComparison(HistoricalContext):
    request: VacationRequest
    windows: list[HistoricalWindow]
    method: str = (
        "Count available days reaching the chosen station threshold within each historical "
        "window. Exclude a year if any required day is missing. Compare like years only."
    )


def compare_dates(
    request: VacationRequest, evidence: Evidence, series: Series
) -> VacationComparison:
    if request.start.year not in (evidence.alaska_date.year, evidence.alaska_date.year + 1):
        raise ValueError("Choose the issue year or following year")
    years = _prior(evidence)
    stations = _stations(evidence, series)
    windows = []
    day_count = (request.end - request.start).days + 1
    for offset in range(day_count - request.length_days + 1):
        start = request.start + timedelta(days=offset)
        dates = [start + timedelta(days=i) for i in range(request.length_days)]
        available = [d for d in dates if d not in request.unavailable]
        for station, counts in stations:
            state = "insufficient_history"
            by_year = {}
            if len(available) < request.minimum_days:
                state = "unavailable"
            elif not all(in_window(station.station_id, d) for d in available):
                state = "off_season"
            else:
                for year in years:
                    sample = [
                        n for d in available if (n := counts.get(d.replace(year=year))) is not None
                    ]
                    by_year[str(year)] = (
                        sum(n >= request.minimum_count for n in sample)
                        if len(sample) == len(available)
                        else None
                    )
            complete = [n for n in by_year.values() if n is not None]
            matched = sum(n >= request.minimum_days for n in complete)
            if len(complete) >= MIN_YEARS:
                state = "supported"
            windows.append(
                HistoricalWindow(
                    station_id=station.station_id,
                    start=start,
                    end=dates[-1],
                    available_days=len(available),
                    state=state,
                    qualifying_days_by_year=by_year,
                    matched_years=matched,
                    complete_years=len(complete),
                    historical_fraction=matched / len(complete) if state == "supported" else None,
                )
            )
    return VacationComparison(
        mode=evidence.mode,
        alaska_date=evidence.alaska_date,
        prior_years=years,
        request=request,
        windows=windows,
    )
