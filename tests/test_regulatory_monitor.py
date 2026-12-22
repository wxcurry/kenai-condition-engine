from datetime import UTC, datetime

import httpx
import pytest

from kenai_engine.peninsula import regulatory_monitor as monitor
from kenai_engine.utils.http import SourceClient


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        ("", "pending"),
        ("adoption", "review"),
        ("attachment", "review"),
        ("pdf", "review"),
        ("blocked", "unavailable"),
        ("redirect", "unavailable"),
        ("meeting", "review"),
    ],
)
def test_monitor(monkeypatch, change, expected):
    body = b'<article id="maincontentarticle">Draft <a href="old">notice</a></article>'
    draft = b"%PDF-draft"
    evidence = {monitor.MEETING: body, monitor.DRAFT: draft}
    monkeypatch.setattr(
        monitor,
        "EVIDENCE",
        {url: monitor._fingerprint(url, value) for url, value in evidence.items()},
    )
    day = 19 if change == "meeting" else 18
    monkeypatch.setattr(monitor, "utc_now", lambda: datetime(2027, 1, day, 12, tzinfo=UTC))

    def respond(request):
        assert request.headers["Accept"] == "text/html,application/pdf"
        if str(request.url) == monitor.DRAFT:
            return httpx.Response(200, content=draft + b"revision" if change == "pdf" else draft)
        if change == "redirect":
            return httpx.Response(302, headers={"Location": "https://example.com"})
        return httpx.Response(
            200,
            content={
                "blocked": b"Request Rejected",
                "adoption": body.replace(b"Draft", b"Effective January 20"),
                "attachment": body.replace(b"old", b"new"),
            }.get(change, body),
        )

    with SourceClient(
        transport=httpx.MockTransport(respond),
        follow_redirects=False,
        headers={"Accept": "application/geo+json"},
    ) as client:
        assert monitor.check_proposal(client) == expected
