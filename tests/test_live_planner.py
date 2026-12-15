"""Exercise the planner boundary offline. All archives here stay in pytest's temp directory."""

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path
from runpy import run_path
from threading import Thread

import httpx
import pytest

from kenai_engine.models import Report
from kenai_engine.peninsula.__main__ import fixture
from kenai_engine.peninsula.archive import archive, digest, planning_inputs

planner = run_path(str(Path(__file__).resolve().parents[1] / "website/scripts/live.py"))
Feed = planner["Feed"]
DATES = {
    "start": "2027-07-13",
    "end": "2027-07-19",
    "length_days": 3,
    "minimum_count": 100,
    "minimum_days": 2,
    "unavailable": ["2027-07-14"],
}


@pytest.fixture
def capture(tmp_path):
    example = fixture(tmp_path, "winter")
    _, _, _, frozen = planning_inputs(example)

    def build(minutes=0):
        report = Report.model_validate(frozen.report)
        report.generated_at = frozen.issued_at + timedelta(minutes=minutes)
        return archive(tmp_path, report, frozen.receipts, synthetic=False)

    return example, frozen.issued_at, build


def test_replay_before_serving_and_first_expiry(tmp_path, capture):
    example, issued, build = capture
    with pytest.raises(ValueError, match="real collection"):
        Feed(tmp_path, release=example, clock=lambda: issued)
    path = build()
    data, _, plan, _ = planning_inputs(path)
    ends = [g.expires_at for g in plan.conditions.stages if g.expires_at]
    pier = plan.conditions.lower_kenai_pier
    ends.extend(t.predicted_at for t in (pier.next_low, pier.next_high) if t)
    deadline = min(data.expires_at, *ends)
    for now in (issued - timedelta(seconds=1), deadline, data.expires_at):
        with pytest.raises(ValueError, match="validity interval"):
            Feed(tmp_path, release=path, clock=lambda now=now: now)
    (path / "web/v1/planning.json").write_bytes(b"{}")
    with pytest.raises(ValueError, match="Release mismatch"):
        Feed(tmp_path, release=path, clock=lambda: issued)


def test_refresh_serializes_retries_and_compares_only_intact_issues(tmp_path, capture):
    example, now, build = capture
    first, second, third = build(), build(2), build(18)
    queue = iter([first, second, example, third])
    feed = Feed(tmp_path, clock=lambda: now, fetch=lambda root: next(queue))
    with ThreadPoolExecutor(max_workers=4) as pool:
        responses = list(pool.map(lambda _: feed.readings(), range(4)))
    assert len(set(responses)) == 1
    assert json.loads(responses[0])["release"] == first.name
    now += timedelta(seconds=119)
    assert feed.readings(refresh=True) == responses[0]
    now += timedelta(seconds=1)
    assert feed.readings() == responses[0]
    newer = json.loads(feed.readings(refresh=True))
    assert newer["delta"]["previous_release_id"] == first.name
    assert newer["delta"]["release_id"] == newer["release"] == second.name
    now += timedelta(minutes=15)
    with pytest.raises(ValueError, match="real collection"):
        feed.readings()
    with pytest.raises(RuntimeError, match="unavailable"):
        feed.readings(refresh=True)
    with pytest.raises(ValueError, match="No verified"):
        feed.vacation(second.name, json.dumps(DATES).encode())
    now += timedelta(minutes=1)
    recovered = json.loads(feed.readings())
    assert recovered["release"] == third.name
    assert recovered["delta"]["previous_release_id"] == second.name


def test_private_planner_and_release_bound_calendar(tmp_path, capture):
    _, now, build = capture
    path = build()
    feed = Feed(tmp_path, release=path, clock=lambda: now, fetch=lambda root: None)
    with planner["PlannerServer"](("127.0.0.1", 0), planner["handler"](feed)) as server:
        thread = Thread(target=server.serve_forever)
        thread.start()
        origin = f"http://127.0.0.1:{server.server_port}"
        try:
            with httpx.Client(base_url=origin, trust_env=False) as client:
                assert client.get("/?example=summer").status_code == 200
                assert client.get("/src/preview.mjs").status_code == 200
                for url in (
                    "/input.json",
                    "/fixtures/pilot.json",
                    "/src/practice.json",
                    "/src/pins.mjs",
                    "/scripts/live.py",
                    "/scripts/fixtures.mjs",
                    "/%2e%2e/README.md",
                ):
                    assert client.get(url).status_code == 404
                api = "/api/v1/readings"
                navigation = {
                    "Sec-Fetch-Site": "cross-site",
                    "Sec-Fetch-Mode": "navigate",
                    "Sec-Fetch-Dest": "document",
                }
                assert client.get("/?start=2027-07-15", headers=navigation).status_code == 200
                assert client.get("/src/preview.mjs", headers=navigation).status_code == 403
                assert client.get(api, headers=navigation).status_code == 403
                assert client.get(api, headers={"Host": "other.test"}).status_code == 403
                assert client.get(api, headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
                assert client.post("/api/v1/refresh").status_code == 403
                headers = {"Origin": origin, "X-Kenai-Release": path.name}
                assert (
                    client.post("/api/v1/refresh", headers=headers, json=DATES).status_code == 400
                )
                response = client.get(api)
                assert response.status_code == 200
                assert response.headers["cache-control"] == "no-store"
                assert response.headers["x-kenai-sha256"] == digest(response.content)
                assert client.post("/api/v1/refresh", headers=headers).content == response.content
                payload = response.json()
                assert set(payload) == {
                    "schema_version",
                    "data",
                    "context",
                    "planning",
                    "release",
                    "delta",
                }
                assert payload["data"]["mode"] == "local_research"
                assert payload["planning"]["vacation_example"] is None
                assert payload["release"] == payload["context"]["release_id"] == path.name
                assert payload["delta"] is None
                route = "/api/v1/vacation"
                assert client.post(route, json=DATES).status_code == 403
                assert client.post(route, headers={"Origin": origin}, json=DATES).status_code == 400
                assert client.post(route, headers=headers, content=b"{}").status_code == 415
                result = client.post(route, headers=headers, json=DATES)
                assert result.headers["x-kenai-sha256"] == digest(result.content)
                assert result.json()["release"] == path.name
                comparison = result.json()["vacation"]
                assert comparison["request"] == DATES
                assert len(comparison["windows"]) == 10
                assert {w["station_id"] for w in comparison["windows"]} == {"40", "41"}
                assert comparison["windows"][0]["available_days"] == 2
                for bad in (
                    {"origin": "Soldotna"},
                    {"minimum_count": 0},
                    {"start": "2020-07-01"},
                    {"unavailable": ["2027-07-20"]},
                    {"length_days": 8},
                ):
                    assert client.post(route, headers=headers, json=DATES | bad).status_code == 400
                now += timedelta(days=1)
                assert client.post(route, headers=headers, json=DATES).status_code == 400
                assert client.get(api).status_code == 503
        finally:
            server.shutdown()
            thread.join()
