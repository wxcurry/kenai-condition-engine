"""Descriptive observations only; these values never enter the scoring model."""

from datetime import date, datetime, timedelta
from math import isfinite
from statistics import median

from kenai_engine.models import FishCount, GaugeContext, RunComparison, StageChange, UsgsObservation
from kenai_engine.seasonal_sources import active_fish_count_runs

STATIONS = {
    "15258000": "Local gauge at Cooper Landing",
    "15266010": "Nearby main-river gauge below the Russian River confluence",
    "15266110": "Nearby main-river gauge below Skilak Lake outlet",
    "15266300": "Local gauge at Soldotna",
}


def gauge_context(
    station: str, segment: str, history: list[UsgsObservation], now: datetime
) -> GaugeContext:
    relationship = STATIONS.get(station, "Gauge relationship not verified")
    if station == "15266300" and segment in {"lower", "mouth"}:
        relationship = "Upstream reference at Soldotna; not a local tidewater measurement"
    readings = {
        r.observed_at: r.value
        for r in history
        if r.site_id == station
        and r.parameter_code == "00065"
        and r.unit.lower() in {"ft", "feet"}
        and r.observed_at.tzinfo
        and r.observed_at <= now
        and isfinite(r.value)
        and r.value != -999999
    }
    end = max(readings, default=None)
    changes = []
    for hours in (3, 6):
        change = StageChange(hours=hours)
        if end and now - end <= timedelta(hours=1):
            target = end - timedelta(hours=hours)
            start = min(readings, key=lambda t: (abs(t - target), t))
            if abs(start - target) <= timedelta(minutes=15):
                change = StageChange(
                    hours=hours,
                    start=start,
                    end=end,
                    inches=round(12 * (readings[end] - readings[start]), 2),
                )
        changes.append(change)
    return GaugeContext(station_id=station, relationship=relationship, stage_changes=changes)


def compare_runs(today: date, history: list[FishCount]) -> list[RunComparison]:
    result = []
    for run in active_fish_count_runs(today):
        station, species = str(run.count_location_id), str(run.species_id)
        row = RunComparison(run=run.label, station_id=station, run_id=species)
        result.append(row)
        # Newest normalized revision comes first. Never pool stations or early/late runs.
        dates: dict[date, FishCount] = {}
        for record in history:
            day = record.observation_date
            if (
                record.count_location_id == station
                and record.species_id == species
                and day <= today
                and run.is_active_on(day)
                and not record.manual_review_required
                and not record.parser_degraded
            ):
                dates.setdefault(day, record)
        current = dates.get(max(dates)) if dates else None
        if not current or (today - current.observation_date).days > 3:
            continue
        row.observed_on = current.observation_date
        row.daily_count = current.daily_count
        if row.daily_count is None:
            continue
        prior = {
            d.year: r.daily_count
            for d, r in dates.items()
            if today.year - 4 <= d.year < today.year
            and r.daily_count is not None
            and (d.month, d.day) == (row.observed_on.month, row.observed_on.day)
            and r.method == current.method
        }
        row.comparison_years = sorted(prior)
        if len(prior) >= 3:
            row.historical_median = median(prior.values())
    return result
