"""Pure historical window comparison shared with the isolated planner runtime."""

from datetime import date, timedelta
from typing import Literal, Self

from pydantic import Field, model_validator

from kenai_engine.peninsula.base import Contract
from kenai_engine.peninsula.monitoring import in_window, prior_years

Counts = dict[date, int | None]
Series = dict[str, Counts]
MIN_YEARS = 3
LIMIT = (
    "Station passage only. Matching station and run IDs assume comparable methods across "
    "years. Independent review is pending. Catch, access and fishing rules need separate evidence."
)


class HistoricalContext(Contract):
    schema_version: Literal["1.0.0"] = "1.0.0"
    mode: Literal["synthetic", "local_research"]
    alaska_date: date
    prior_years: list[int]
    minimum_years: int = MIN_YEARS
    limitation: str = LIMIT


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


def compare_windows(
    request: VacationRequest,
    mode: Literal["synthetic", "local_research"],
    alaska_date: date,
    stations: Series,
) -> VacationComparison:
    """Compare already validated station series, without access to the source archive."""
    if request.start.year not in (alaska_date.year, alaska_date.year + 1):
        raise ValueError("Choose the issue year or following year")
    years = list(prior_years(alaska_date.year))
    windows = []
    day_count = (request.end - request.start).days + 1
    days = [request.start + timedelta(days=i) for i in range(day_count)]
    blocked = set(request.unavailable)
    # Overlapping trips share up to 30 days. Resolve each counter/date/year just once.
    samples = {
        station_id: {
            day: {year: counts.get(day.replace(year=year)) for year in years}
            for day in days
            if day not in blocked and in_window(station_id, day)
        }
        for station_id, counts in stations.items()
    }
    for offset in range(day_count - request.length_days + 1):
        dates = days[offset : offset + request.length_days]
        available = [d for d in dates if d not in blocked]
        for station_id, history in samples.items():
            state = "insufficient_history"
            by_year = {}
            if len(available) < request.minimum_days:
                state = "unavailable"
            elif not all(d in history for d in available):
                state = "off_season"
            else:
                for year in years:
                    sample = [n for d in available if (n := history[d][year]) is not None]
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
                    station_id=station_id,
                    start=dates[0],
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
        mode=mode,
        alaska_date=alaska_date,
        prior_years=years,
        request=request,
        windows=windows,
    )
