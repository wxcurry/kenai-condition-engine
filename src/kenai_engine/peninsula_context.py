"""Informational fields; never used by the scoring or regulatory layers."""

from bisect import bisect_right
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from kenai_engine.models import Coverage, FishCount, MoonPhase, Passage, PierTides, TidePrediction
from kenai_engine.moon_ephemeris import USNO_PHASES_UTC
from kenai_engine.seasonal_sources import active_fish_count_runs

ALASKA = ZoneInfo("America/Anchorage")
_PHASES = tuple(
    (datetime.fromisoformat(t).replace(tzinfo=UTC), int(p))
    for t, p in (row.split() for row in USNO_PHASES_UTC.strip().splitlines())
)
_PHASE_TIMES = tuple(t for t, _ in _PHASES)
_PRIMARY = ("New moon", "First quarter", "Full moon", "Last quarter")
_BETWEEN = ("Waxing crescent", "Waxing gibbous", "Waning gibbous", "Waning crescent")
_MIDPOINTS = {
    2014: (7, 29), 2015: (7, 30), 2016: (7, 23), 2017: (7, 29), 2018: (8, 4),
    2019: (7, 28), 2020: (8, 5), 2021: (8, 3), 2022: (7, 23), 2023: (7, 29),
    2024: (7, 21), 2025: (7, 26), 2026: (7, 25),
}


def moon_phase(now: datetime) -> MoonPhase:
    alaska_day = now.astimezone(ALASKA).date()
    point = bisect_right(_PHASE_TIMES, now)
    if not 0 < point < len(_PHASES):
        return MoonPhase(alaska_date=alaska_day)
    before, after = _PHASES[point - 1], _PHASES[point]
    for t, p in (before, after):
        if t.astimezone(ALASKA).date() == alaska_day:
            return MoonPhase(alaska_date=alaska_day, phase=_PRIMARY[p], primary_phase_at=t)
    return MoonPhase(alaska_date=alaska_day, phase=_BETWEEN[before[1]])


def pier_tides(now: datetime, rows: list[TidePrediction]) -> PierTides | None:
    events = sorted(
        (r for r in rows if r.station_id == "9455742"
         and now <= r.predicted_at <= now + timedelta(hours=30)),
        key=lambda row: row.predicted_at,
    )
    if not events:
        return None
    return PierTides(
        next_high=next((r for r in events if r.tide_type == "H"), None),
        next_low=next((r for r in events if r.tide_type == "L"), None),
    )


def coverage() -> list[Coverage]:
    records = [
        ("kenai_late_sockeye", "Kenai River", "RM 19 sonar", "sockeye", "late",
         "15266300", 40, 420, "monitored"),
        ("russian_early_sockeye", "Russian River", "Russian River counter", "sockeye", "early",
         None, 13, 421, "monitored"),
        ("russian_late_sockeye", "Russian River", "Russian River counter", "sockeye", "late",
         None, 13, 422, "monitored"),
        ("kenai_early_chinook", "Kenai River", "RM 14 sonar", "chinook", "early",
         "15266300", 72, 411, "monitored"),
        ("kenai_late_chinook", "Kenai River", "RM 14 sonar", "chinook", "late",
         "15266300", 72, 412, "monitored"),
        ("kasilof_sockeye", "Kasilof River", "RM 8 sonar", "sockeye", None,
         "15242000", 41, 420, "context_only"),
    ]
    url = "https://www.adfg.alaska.gov/sf/FishCounts/index.cfm?ADFG=main.displayResults"
    return [
        Coverage(
            id=ident, water=water, reach=reach, species=species, run=run, gauge_id=gauge,
            count_station_id=str(site), count_run_id=str(run_id), status=status,
            count_source_url=f"{url}&COUNTLOCATIONID={site}&SPECIESID={run_id}",
        )
        for ident, water, reach, species, run, gauge, site, run_id, status in records
    ]


def sockeye_passage(today: date, counts: list[FishCount]) -> Passage | None:
    season = next(
        (r for r in active_fish_count_runs(today) if (r.count_location_id, r.species_id)
         == (40, 420)), None,
    )
    if not season:
        return None
    prior = {y: date(today.year, *d) for y, d in _MIDPOINTS.items() if y < today.year}
    result = Passage(
        historical_midpoint_start=min(prior.values()) if len(prior) >= 5 else None,
        historical_midpoint_end=max(prior.values()) if len(prior) >= 5 else None,
        historical_years=sorted(prior),
    )
    days = {}
    for record in counts:
        d = record.observation_date
        if (
            record.count_location_id == "40" and record.species_id == "420"
            and d.year == today.year and d <= today and season.is_active_on(d)
            and not record.manual_review_required and not record.parser_degraded
        ):
            days.setdefault(d, record)
    last = max(days, default=None)
    if last is None or today - last > timedelta(days=3):
        return result
    result.observed_on = last
    last_six = [days.get(last - timedelta(days=i)) for i in range(6)]
    if any(r is None or r.daily_count is None or r.method != days[last].method for r in last_six):
        return result
    numbers = [r.daily_count for r in last_six if r is not None and r.daily_count is not None]
    a, b = sum(numbers[:3]), sum(numbers[3:])
    result.trend = "rising" if a > b * 1.2 else "fading" if a < b * 0.8 else "steady"
    return result
