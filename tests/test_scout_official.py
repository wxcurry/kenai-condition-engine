from datetime import UTC, datetime, timedelta

import pytest

from kenai_engine.peninsula.official import project_weather, trusted_url


def period(start, end, temp, daytime=True):
    return {
        "startTime": start,
        "endTime": end,
        "temperatureUnit": "F",
        "temperature": temp,
        "isDaytime": daytime,
        "shortForecast": "Light snow",
    }


def test_alaska_dates_and_missing_daytime_are_not_invented():
    now = datetime(2026, 12, 17, 3, tzinfo=UTC)
    periods = [
        period("2026-12-16T06:00:00-09:00", "2026-12-16T18:00:00-09:00", 11),
        period("2026-12-16T18:00:00-09:00", "2026-12-17T06:00:00-09:00", 2, False),
        period("2026-12-17T06:00:00-09:00", "2026-12-17T18:00:00-09:00", 16),
        period("2026-12-21T06:00:00-09:00", "2026-12-21T18:00:00-09:00", 22),
    ]
    payload = {"properties": {"updateTime": now.isoformat(), "periods": periods}}
    days = project_weather(payload, now)
    assert [(str(x.day), x.high_f, x.low_f) for x in days] == [
        ("2026-12-16", None, 2),
        ("2026-12-17", 16, None),
    ]
    payload["properties"]["updateTime"] = (now - timedelta(days=1)).isoformat()
    with pytest.raises(ValueError, match="Stale"):
        project_weather(payload, now)


def test_rejects_wrong_source_or_protocol():
    assert trusted_url(
        "https://www.adfg.alaska.gov/sf/EONR/index.cfm?Year=2026",
        "www.adfg.alaska.gov",
        "/sf/eonr/",
    )
    for url in (
        "https://www.adfg.alaska.gov.example/sf/EONR/",
        "http://www.adfg.alaska.gov/sf/EONR/",
        "https://www.adfg.alaska.gov/static/EONR/",
        "https://user@www.adfg.alaska.gov/sf/EONR/",
    ):
        assert not trusted_url(url, "www.adfg.alaska.gov", "/sf/eonr/")


def test_official_checks_round_trip_in_verified_hosted_export(tmp_path):
    import json

    from kenai_engine.models import Report
    from kenai_engine.peninsula.__main__ import fixture
    from kenai_engine.peninsula.archive import archive, planning_inputs
    from kenai_engine.peninsula.official import Forecast, ForecastDay, OfficialChecks, Orders
    from kenai_engine.peninsula.public import export, validate

    _, _, _, frozen = planning_inputs(fixture(tmp_path, "winter"))
    now = frozen.issued_at
    report = Report.model_validate(frozen.report)
    report.generated_at = now
    report.spot_rules = None
    checks = OfficialChecks(
        weather=Forecast(
            checked_at=now,
            status="ok",
            days=[ForecastDay(day=now.date(), low_f=2, summary="Light snow")],
        ),
        orders=Orders(checked_at=now, status="unavailable", items=[]),
    )
    path = archive(tmp_path, report, frozen.receipts, synthetic=False, official=checks)
    raw = export(path)
    validate(path, raw, now)
    readings = json.loads(raw)["readings"]
    assert readings["official"]["weather"]["days"][0]["high_f"] is None
    assert readings["official"]["orders"]["status"] == "unavailable"
    assert readings["data"]["rule_check"] == "unavailable"
    assert readings["data"]["unresolved_orders"] is None
