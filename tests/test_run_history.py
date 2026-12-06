import json
from datetime import UTC, datetime, timedelta

from kenai_engine.run_history import RUN_LIMIT, record_run, summarize_run


def test_history_keeps_distinct_runs_and_preserves_missing_readings(tmp_path):
    path = tmp_path / "run-history.json"
    water = {"nwis_site_id": "123", "gage_height_ft": 0, "data_status": "current"}
    location = {"id": "reach", "score": 0, "status": "poor", "water": water}
    start = datetime(2026, 7, 1, tzinfo=UTC)
    for i in range(RUN_LIMIT + 1):
        at = start + timedelta(minutes=i)
        report = {"expires_at": (at + timedelta(hours=6)).isoformat(), "locations": [location]}
        run = summarize_run(report, at)
        record_run(path, run)
    water["data_status"] = "unavailable"
    record_run(path, summarize_run(report, at))
    runs = json.loads(path.read_text())
    assert len(runs) == RUN_LIMIT
    assert runs[0]["at"] == (start + timedelta(minutes=1)).isoformat()
    assert runs[-2]["spots"]["reach"]["stage_ft"] == 0
    assert runs[-1]["spots"]["reach"]["stage_ft"] is None
    assert runs[-1]["spots"]["reach"]["score"] == 0


def test_archives_height_observation_time_independently_of_newer_flow():
    from kenai_engine.models import UsgsObservation
    from kenai_engine.report_builder import build_condition_report

    now = datetime(2026, 7, 22, 15, tzinfo=UTC)
    stage_time = now - timedelta(minutes=30)

    def reading(code, unit, at):
        return UsgsObservation(
            site_id="15266300",
            site_name="Soldotna",
            parameter_code=code,
            parameter_name=code,
            value=1,
            unit=unit,
            observed_at=at,
        )

    report = build_condition_report(
        now, usgs_observations=[reading("00065", "ft", stage_time), reading("00060", "cfs", now)]
    ).model_dump(mode="json")
    spot = summarize_run(report, now)["spots"]["cunningham_park"]
    assert datetime.fromisoformat(spot["observed_at"]) == now
    assert datetime.fromisoformat(spot["stage_observed_at"]) == stage_time
