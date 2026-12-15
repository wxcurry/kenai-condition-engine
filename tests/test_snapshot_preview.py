from http.server import ThreadingHTTPServer
from pathlib import Path
from runpy import run_path
from threading import Thread

import httpx
import pytest

from kenai_engine.models import Report
from kenai_engine.peninsula.__main__ import fixture
from kenai_engine.peninsula.archive import archive, planning_inputs

preview = run_path(str(Path(__file__).resolve().parents[1] / "website/scripts/snapshot.py"))


def test_snapshot_replays_only_intact_research_releases(tmp_path):
    example = fixture(tmp_path, "advisory")
    with pytest.raises(ValueError, match="research snapshot"):
        preview["render"](example)
    _, _, _, frozen = planning_inputs(example)
    report = Report.model_validate(frozen.report)
    report.generated_at = frozen.issued_at
    report.alerts[0].title = "<script>example</script>"
    release = archive(tmp_path, report, frozen.receipts, synthetic=False)
    html = preview["render"](release).decode()
    assert "Local snapshot" in html and "Release expiry" in html
    assert "&lt;script&gt;" in html and "<script>" not in html
    assert "Kenai River" in html and "Kasilof River" in html
    assert "localStorage" not in html and "input.json" not in html
    (release / "web/v1/context.json").write_bytes(b"{}")
    with pytest.raises(ValueError, match="Release mismatch"):
        preview["render"](release)


def test_only_snapshot_page_is_served():
    with ThreadingHTTPServer(("127.0.0.1", 0), preview["handler"](b"page")) as server:
        thread = Thread(target=server.serve_forever)
        thread.start()
        try:
            with httpx.Client(
                base_url=f"http://127.0.0.1:{server.server_port}", trust_env=False
            ) as client:
                response = client.get("/")
                assert response.content == b"page"
                assert response.headers["cache-control"] == "no-store"
                for path in ["/input.json", "/shadow.json", "/fixtures/", "/?example=summer"]:
                    assert client.get(path).status_code == 404
                assert client.get("/", headers={"Host": "other.test"}).status_code == 404
        finally:
            server.shutdown()
            thread.join()
