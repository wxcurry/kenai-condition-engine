from datetime import timedelta

import pytest

from kenai_engine.models import Report
from kenai_engine.peninsula.__main__ import fixture
from kenai_engine.peninsula.archive import FrozenInput, archive
from kenai_engine.peninsula.scorecard import scorecard


def test_exclusions_and_zero_do_not_pool_stations(tmp_path):
    first = fixture(tmp_path, "summer")
    frozen = FrozenInput.model_validate_json((first / "input.json").read_bytes())
    report = Report.model_validate(frozen.report)
    report.generated_at = frozen.issued_at + timedelta(days=1)
    report.expires_at += timedelta(days=1)
    report.kasilof_context.sockeye_observed_on = report.generated_at.date()
    report.kasilof_context.sockeye_daily_count = 3
    receipts = [r.model_copy(update={"fetched_at": report.generated_at}) for r in frozen.receipts]
    second = archive(tmp_path, report, receipts, synthetic=True)
    result = scorecard([second, first])
    kenai, kasilof = result["series"]
    assert kenai["mae"] is None and kenai["states"] == {"unmatched": 1}
    assert kasilof["bias"] == -3 and kasilof["mae"] == 3
    assert kasilof["cases"][0]["issued_at"] == frozen.issued_at.isoformat()
    assert kasilof["cases"][0]["seasonal_years"] == [2022, 2023, 2024, 2025]
    assert kasilof["paired"] == {
        "scored": 1,
        "insufficient_history": 0,
        "persistence": {"mae": 3, "bias": -3},
        "seasonal_median": {"mae": 137, "bias": 137},
    }
    assert kenai["paired"]["seasonal_median"]["mae"] is None
    assert result["publication"] == "withheld"
    assert scorecard([first, second, first]) == result
    with pytest.raises(ValueError, match="simultaneous"):
        scorecard([first, fixture(tmp_path, "outage"), second])
    report.generated_at += timedelta(hours=1)
    report.kasilof_context.sockeye_daily_count = 4
    revised = archive(tmp_path, report, receipts, synthetic=True)
    disputed = scorecard([first, second, revised])["series"][1]
    assert disputed["states"] == {"revised": 1}
    assert disputed["scored"] == 0 and disputed["mae"] is None
    assert disputed["paired"]["scored"] == 0
    assert disputed["paired"]["persistence"]["mae"] is None


def test_later_history_cannot_fill_sparse_issue_time_baseline(tmp_path):
    source = fixture(tmp_path, "summer")
    frozen = FrozenInput.model_validate_json((source / "input.json").read_bytes())
    report = Report.model_validate(frozen.report)
    report.generated_at = frozen.issued_at
    first = archive(tmp_path, report, frozen.receipts, synthetic=True)
    report.generated_at += timedelta(days=1)
    report.expires_at += timedelta(days=1)
    report.kasilof_context.sockeye_observed_on = report.generated_at.date()
    report.kasilof_context.sockeye_daily_count = 0
    receipts = [r.model_copy(update={"fetched_at": report.generated_at}) for r in frozen.receipts]
    later = archive(tmp_path, report, receipts, synthetic=True, history=frozen.history)
    row = scorecard([first, later])["series"][1]
    assert row["scored"] == 1 and row["mae"] == 0
    assert row["paired"]["scored"] == 0 and row["paired"]["insufficient_history"] == 1
    assert row["paired"]["seasonal_median"]["mae"] is None
