import json
from datetime import UTC, date, datetime

import httpx
import pytest

from kenai_engine.peninsula.coast import bulletin, notices, review, tide_day

NOW = datetime(2026, 12, 15, 17, tzinfo=UTC)
ZONE = "PKZ741"
SECTION = """PKZ741-160130-
Kachemak Bay-
353 AM AKST Tue Dec 15 2026

.TODAY...Sample forecast.
$$
"""


def test_zone_scope_and_expiration():
    args = (ZONE, "Kachemak Bay")
    result = bulletin(SECTION, *args, NOW)
    assert result["expires"].isoformat() == "2026-12-16T01:30:00+00:00"
    for body in [SECTION * 2, SECTION.replace(ZONE, "PKZ714"), SECTION.replace("AKST", "AKDT")]:
        with pytest.raises(ValueError):
            bulletin(body, *args, NOW)
    with pytest.raises(ValueError):
        bulletin(SECTION, *args, result["expires"])


def test_tide_day_uses_local_midnight_and_preserves_both_fall_back_hours():
    rows = [
        dict(t="2026-11-01 " + stamp, v="-1.0", type="L")
        for stamp in ["07:59", "08:00", "09:30", "10:30"]
    ]
    rows.append(dict(t="2026-11-02 09:00", v="1", type="H"))

    def parse(events):
        return tide_day(json.dumps(dict(predictions=events)), "9455558", date(2026, 11, 1))

    result = parse(rows)
    assert len(result) == 3 and result[0]["local"].hour == 0
    assert result[0]["feet_mllw"] == -1
    assert result[1]["local"].hour == result[2]["local"].hour == 1
    assert result[1]["local"].utcoffset() != result[2]["local"].utcoffset()
    for invalid in [rows[:-1], rows[:1] + rows, rows[1:]]:
        with pytest.raises(ValueError):
            parse(invalid)


def test_mixed_alert_feed_keeps_current_notices_and_reports_exclusions():
    p = dict(
        geocode={"UGC": [ZONE]},
        status="Actual",
        sent="2026-12-15T16:00:00Z",
        expires="2026-12-15T20:00:00Z",
        messageType="Alert",
        headline="fixture",
        effective=NOW.isoformat(),
        event="test",
        id="fixture",
    )
    doc = dict(
        type="FeatureCollection",
        updated=NOW.isoformat(),
        features=[dict(properties=p), dict(properties=dict(p, expires=NOW.isoformat()))],
    )
    result = notices(doc, ZONE, NOW)
    assert result["excluded"] == 1 and len(result["notices"]) == 1
    with pytest.raises(ValueError):
        notices(doc, "PKZ714", NOW)
    with pytest.raises(ValueError):
        notices(doc | dict(updated=p["sent"]), ZONE, NOW)


def test_partial_failure_does_not_substitute_another_zone():
    def respond(request):
        if request.url.host == "tgftp.nws.noaa.gov":
            return httpx.Response(200, text=SECTION)
        return httpx.Response(503)

    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        result = review(client, NOW.date(), NOW)
    assert result["ports"]["Homer"]["forecast"]["status"] == "received"
    assert result["ports"]["Seward"]["forecast"]["status"] == "unverified"
    assert result["ports"]["Homer"]["alerts"]["value"] is None
    assert result["publication"] == "withheld"
