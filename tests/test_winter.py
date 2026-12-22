from datetime import date

import pytest

from kenai_engine.peninsula.winter import STERLING, observations, project


def test_snow_uses_completed_days_and_distinguishes_zero_from_missing():
    series = {
        "stationElement": {"elementCode": "SNWD", "durationName": "DAILY", "storedUnitCode": "in"},
        "values": [
            {"date": "2026-12-14", "value": 10},
            {"date": "2026-12-15", "value": 0},
            {"date": "2026-12-16", "value": -9999},
            {"date": "2026-12-20"},
            {"date": "2026-12-21", "value": 24},
            {"date": "2026-12-22", "value": 12},
        ],
    }
    day = date(2026, 12, 22)
    assert observations(series, day) == {
        "2026-12-15": 0,
        "2026-12-16": None,
        "2026-12-20": None,
        "2026-12-21": 24,
    }
    series["stationElement"]["storedUnitCode"] = "cm"
    with pytest.raises(ValueError):
        observations(series, day)


def test_unpublished_or_changed_project_requires_review():
    row = {"globalid": STERLING, "Alaska_511": "No"}
    export = {"features": [{"attributes": row}]}
    with pytest.raises(ValueError):
        project(export, date(2026, 12, 22))
    row.update(Alaska_511="Yes", Route_Name="Sterling Highway", Alaska_511_Timestamp=0)
    with pytest.raises(ValueError):
        project(export, date(2026, 12, 22))
