from datetime import UTC, datetime, timedelta

import pytest

from kenai_engine.models import KasilofContext, PierTides, TidePrediction
from kenai_engine.peninsula.context import context
from kenai_engine.peninsula.evidence import Receipt, project
from kenai_engine.peninsula.local_conditions import local_conditions
from kenai_engine.report_builder import build_condition_report

NOW = datetime(2026, 12, 17, 18, tzinfo=UTC)


def sample():
    report = build_condition_report(NOW, fish_counts=[], regulations=[], alerts=[])
    report.kasilof_context = KasilofContext(
        gage_height_ft=0, stage_observed_at=NOW - timedelta(hours=4)
    )
    water = next(loc.water for loc in report.locations if loc.id == "soldotna")
    water.update(gage_height_ft=1.25, stage_observed_at=NOW.isoformat())
    report.lower_kenai_tides = PierTides(
        next_high=TidePrediction(
            predicted_at=NOW + timedelta(hours=2), height_ft=6.1, tide_type="H"
        )
    )
    checks = [
        Receipt(source=key, fetched_at=NOW, status="ok", sha256="a" * 64)
        for key in ("usgs", "kasilof_usgs", "noaa_tides")
    ]
    evidence = project(report, checks, synthetic=True)
    return report, context(report, evidence, checks, "1" * 64)


def test_navigation_only_and_dated_stages():
    report, info = sample()
    output = local_conditions(report, info)
    assert len(output.navigation) == 10
    assert "soldotna" not in output.navigation
    assert output.navigation["soldotna_creek_park"].purpose == "facility_navigation"
    kenai, kasilof = output.stages
    assert kenai.feet == 1.25 and kenai.gauge_id == "15266300"
    assert kasilof.feet == 0 and kasilof.expires_at == NOW + timedelta(hours=2)
    assert output.lower_kenai_pier.next_high.height_ft == 6.1

    loc = next(loc for loc in report.locations if loc.id == "soldotna_creek_park")
    loc.access_pin.lat = 0
    with pytest.raises(ValueError, match="facility pin"):
        local_conditions(report, info)


def test_independent_failures_and_stale_values():
    report, info = sample()
    info.sources[0] = info.sources[0].model_copy(update={"status": "degraded"})
    report.kasilof_context.stage_observed_at = NOW - timedelta(hours=6)
    report.lower_kenai_tides.next_high.station_id = "other"
    output = local_conditions(report, info)
    assert [s.state for s in output.stages] == ["unverified", "stale"]
    assert all(s.feet is None for s in output.stages)
    assert output.lower_kenai_pier is None


@pytest.mark.parametrize("bad", [NOW + timedelta(seconds=1), NOW.replace(tzinfo=None), None])
def test_bad_stage_time_cannot_borrow_receipt_time(bad):
    report, info = sample()
    report.kasilof_context.stage_observed_at = bad
    assert local_conditions(report, info).stages[1].state == "unverified"
