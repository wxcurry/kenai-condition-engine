"""Monitoring dates used for the two Peninsula counters."""

from datetime import date

from kenai_engine.seasonal_sources import active_fish_count_runs


def prior_years(year: int) -> range:
    return range(year - 4, year)


def in_window(station: str, day: date) -> bool:
    if station == "41":
        return day.month in {6, 7, 8}
    return any(
        (run.count_location_id, run.species_id) == (40, 420) for run in active_fish_count_runs(day)
    )
