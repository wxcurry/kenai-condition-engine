import httpx

from kenai_engine.sources.spot_weather import check_point


def test_point_check_separates_active_uncertain_expired_and_failed():
    props = {
        "event": "Wind",
        "status": "Actual",
        "messageType": "Alert",
        "effective": "2001-01-01T00:00:00Z",
        "expires": "2099-01-01T00:00:00Z",
        "areaDesc": "Kenai",
    }

    def handle(request):
        if request.url.params["point"] == "failed":
            return httpx.Response(503)
        return httpx.Response(
            200,
            json={
                "type": "FeatureCollection",
                "features": [
                    {"properties": p}
                    for p in [
                        props,
                        dict(props, areaDesc=""),
                        dict(props, expires="2002-01-01T00:00:00Z"),
                    ]
                ],
            },
        )

    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        check = check_point(client, "60.5000,-151.0000")
        assert check.verified and check.checked_at.tzinfo
        assert [n.status for n in check.notices] == ["active", "needs_review"]
        assert "area" in check.notices[1].reason
        failed = check_point(client, "failed")
        assert not failed.verified and failed.reason and failed.checked_at
