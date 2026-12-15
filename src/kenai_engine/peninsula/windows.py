"""Pure historical window comparison shared with the isolated planner runtime."""

from datetime import date
from typing import Literal, Self

from pydantic import Field, model_validator

from kenai_engine.peninsula.base import Contract
from kenai_engine.peninsula.window_math import LIMIT, METHOD, MIN_YEARS, check_dates, compare
from kenai_engine.peninsula.window_math import Counts as Counts
from kenai_engine.peninsula.window_math import Series as Series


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
        check_dates(self)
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
    method: str = METHOD


def compare_windows(
    request: VacationRequest,
    mode: Literal["synthetic", "local_research"],
    alaska_date: date,
    stations: Series,
) -> VacationComparison:
    """Compare already validated station series, without access to the source archive."""
    return VacationComparison(mode=mode, request=request, **compare(request, alaska_date, stations))
