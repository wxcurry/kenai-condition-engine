"""Standard-library comparison kernel for the validated engine and read-only Worker."""

from datetime import date, timedelta

from kenai_engine.peninsula.monitoring import in_window, prior_years

Counts = dict[date, int | None]
Series = dict[str, Counts]
MIN_YEARS = 3
LIMIT = (
    "Station passage only. Matching station and run IDs assume comparable methods across "
    "years. Independent review is pending. Catch, access and fishing rules need separate evidence."
)


METHOD = (
    "Count available days reaching the chosen station threshold within each historical "
    "window. Exclude a year if any required day is missing. Compare like years only."
)


def check_dates(request):
    if (
        request.start.year != request.end.year
        or not request.length_days <= (request.end - request.start).days + 1 <= 62
    ):
        raise ValueError("Choose up to 62 days in one year containing the requested trip")
    if request.minimum_days > request.length_days:
        raise ValueError("Requested minimum days exceed trip length")
    if len(set(request.unavailable)) != len(request.unavailable) or any(
        not request.start <= day <= request.end for day in request.unavailable
    ):
        raise ValueError("Unavailable dates must be unique and inside the requested range")


def compare(request, alaska_date: date, stations: Series):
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
                dict(
                    run_id="420",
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
    return dict(
        schema_version="1.0.0",
        alaska_date=alaska_date,
        prior_years=years,
        minimum_years=MIN_YEARS,
        limitation=LIMIT,
        method=METHOD,
        windows=windows,
    )
