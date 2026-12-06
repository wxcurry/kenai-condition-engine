from datetime import UTC, date, datetime, timedelta

from kenai_engine.delivery import prepare_public_report
from kenai_engine.models import FishCount, UsgsObservation
from kenai_engine.report_builder import build_condition_report


def test_observed_context_does_not_change_ratings(tmp_path):
    now = datetime(2026, 7, 22, 15, tzinfo=UTC)

    def stage(hours, value, station="15266300"):
        return UsgsObservation(
            site_id=station,
            site_name="Gauge",
            parameter_code="00065",
            parameter_name="stage",
            observed_at=now - timedelta(hours=hours),
            value=value,
            unit="ft",
        )

    def count(year, value, station="40"):
        return FishCount(
            species="Sockeye",
            location="Kenai",
            count=value,
            daily_count=value,
            species_id="420",
            count_location_id=station,
            observation_date=date(year, 7, 22),
        )

    baseline = build_condition_report(now, fish_counts=[count(2026, 0)])
    report = build_condition_report(
        now,
        fish_counts=[count(2026, 0)],
        stage_history=[stage(0, 5), stage(3, 5.5), stage(6, 4), stage(3, 99, "15258000")],
        fish_history=[
            count(2026, 0),
            count(2025, 30),
            count(2024, 20),
            count(2023, 10),
            count(2024, 1000, "13"),
        ],
    )
    assert report.score_receipt == baseline.score_receipt
    assert report.overall_score == baseline.overall_score
    for old, new in zip(baseline.locations, report.locations, strict=True):
        assert old.model_dump(exclude={"gauge_context"}) == new.model_dump(
            exclude={"gauge_context"}
        )
    mouth = next(loc.gauge_context for loc in report.locations if loc.id == "kenai_river_mouth")
    assert "Upstream reference" in mouth.relationship
    assert [c.inches for c in mouth.stage_changes] == [-6, 12]
    assert all(c.inches is None for c in report.locations[0].gauge_context.stage_changes)
    run = next(r for r in report.run_comparisons if r.run_id == "420")
    assert (run.daily_count, run.historical_median, run.comparison_years) == (
        0,
        20,
        [2023, 2024, 2025],
    )
    html = prepare_public_report(report, tmp_path).with_name("report.html").read_text()
    assert "Fell 6 inches" in html and "difference: -20 fish" in html
