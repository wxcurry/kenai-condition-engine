import json
from datetime import UTC, date, datetime, timedelta

from kenai_engine.models import FishCount, TidePrediction
from kenai_engine.peninsula_context import moon_phase, pier_tides, sockeye_passage
from kenai_engine.report_builder import build_condition_report
from kenai_engine.sources.kasilof import kasilof_context
from kenai_engine.sources.usgs import parse_usgs_statistics_payload


def test_published_moon_date_is_in_alaska_and_moon_is_never_a_score_input():
    now = datetime(2025, 7, 24, 23, tzinfo=UTC)
    report = build_condition_report(now)
    assert report.moon_phase.phase == "New moon"
    assert report.moon_phase.alaska_date == date(2025, 7, 24)
    assert report.moon_phase.affects_score is False
    assert "moon_phase" not in report.score_receipt.inputs.model_dump()
    assert moon_phase(datetime(2040, 1, 1, tzinfo=UTC)).phase is None


def test_tides_are_chronological_and_do_not_mix_stations():
    now = datetime(2026, 7, 13, 12, tzinfo=UTC)

    def tide(station, hours, kind):
        return TidePrediction(
            station_id=station, predicted_at=now + timedelta(hours=hours),
            height_ft=5, tide_type=kind,
        )

    high = tide("9455742", 2, "H")
    low = tide("9455742", 10, "L")
    result = pier_tides(now, [low, high, tide("9999999", 1, "H"), tide("9455742", -1, "L")])
    assert result.next_high == high
    assert result.next_low == low
    assert pier_tides(now, [tide("9999999", 1, "H")]) is None


def test_modern_daily_percentiles_sorted_and_keyed_to_gauge():
    def row(day, values):
        return {
            "time_of_year": day, "time_of_year_type": "day_of_year",
            "percentiles": ["25", "50", "75", "90", "95"], "values": values,
            "approval_status": "approved", "computation": "percentile",
        }

    document = {"type": "FeatureCollection", "next": None, "features": [{
        "properties": {
            "monitoring_location_id": "USGS-15266300",
            "data": [{
                "parameter_code": "00060", "parent_statistic_id": "00003",
                "unit_of_measure": "ft^3/s",
                "values": [row("07-01", [10, 20, 30, 40, 50]), row("07-02", [6, 8, 7, 9, 10])],
            }],
        }
    }]}
    item, = parse_usgs_statistics_payload(json.dumps(document))
    assert (item.site_id, item.month, item.day, item.p90) == ("15266300", 7, 1, 40)


def test_passage_does_not_mix_runs_or_treat_missing_as_zero():
    day = date(2026, 7, 17)

    def record(offset, count, station="40"):
        return FishCount(
            species="sockeye", location="Kenai/Russian test", count=count, daily_count=count,
            count_location_id=station, species_id="420",
            observation_date=day - timedelta(days=offset),
            method="sonar",
        )

    rows = [record(i, 200 if i < 3 else 100) for i in range(6)]
    stats = sockeye_passage(day, [record(0, 1, "13"), *rows])
    assert stats.trend == "rising"
    assert max(stats.historical_years) == 2025
    assert sockeye_passage(day, rows[:-1]).trend == "unavailable"
    assert sockeye_passage(day + timedelta(days=4), rows).trend == "unavailable"


def test_kasilof_counts_do_not_attach_to_the_kenai_rating_or_mix_counter_ids():
    now = datetime(2026, 7, 17, 18, tzinfo=UTC)
    payload = json.dumps({
        "COLUMNS": ["YEAR", "COUNTDATE", "FISHCOUNT", "SPECIESID", "COUNTLOCATIONID"],
        "DATA": [
            [2026, "July, 16 2026 00:00:00", 2000, 420, 41],
            [2026, "July, 17 2026 00:00:00", 7000, 420, 40],
        ],
    })
    report = build_condition_report(now)
    report.kasilof_context = kasilof_context(now, None, payload)
    assert report.kasilof_context.sockeye_daily_count == 2000
    assert report.kasilof_context.affects_score is False
    assert not any(loc.id.startswith("kasilof") for loc in report.locations)
    assert kasilof_context(now + timedelta(days=5), None, payload).sockeye_daily_count is None
