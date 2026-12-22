import httpx
import pytest

from kenai_engine.utils.http import SourceClient


def test_retry_get(monkeypatch):
    delays = []
    monkeypatch.setattr("kenai_engine.utils.http.time.sleep", delays.append)
    responses = iter([503, 429, 200])

    def handler(request):
        status = next(responses)
        headers = {"Retry-After": "4"} if status == 429 else {}
        return httpx.Response(status, headers=headers)

    with SourceClient(transport=httpx.MockTransport(handler)) as client:
        assert client.get("https://example.org").status_code == 200
    assert delays == [1, 4]


def test_timeout_exhaustion(monkeypatch, caplog):
    delays = []
    monkeypatch.setattr("kenai_engine.utils.http.time.sleep", delays.append)

    def handler(request):
        raise httpx.ReadTimeout("timeout", request=request)

    with (
        SourceClient(transport=httpx.MockTransport(handler)) as client,
        pytest.raises(httpx.ReadTimeout),
    ):
        client.get("https://example.org?private=value")
    assert delays == [1, 2]
    assert "ReadTimeout retries=2" in caplog.text
    assert "private" not in caplog.text


@pytest.mark.parametrize(("status", "headers"), [(400, {}), (429, {"Retry-After": "120"})])
def test_no_retry(monkeypatch, status, headers):
    monkeypatch.setattr("kenai_engine.utils.http.time.sleep", lambda _: pytest.fail("retry"))
    transport = httpx.MockTransport(lambda request: httpx.Response(status, headers=headers))
    with SourceClient(transport=transport) as client:
        assert client.get("https://example.org").status_code == status
