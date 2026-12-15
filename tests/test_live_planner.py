"""Exercise the planner boundary offline. All archives here stay in pytest's temp directory."""

import asyncio
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path
from runpy import run_path
from threading import Thread
from types import SimpleNamespace
from unittest.mock import AsyncMock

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


def test_private_planner_and_release_bound_calendar(tmp_path, capture, monkeypatch):
    monkeypatch.setattr(
        "kenai_engine.peninsula.activity_catalog.DATABASE", tmp_path / "missing.sqlite3"
    )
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
                assert client.get("/src/directory.mjs").status_code == 200
                assert client.get("/api/v1/activities").status_code == 503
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
                route = "/api/v1/backup"
                trip = dict(
                    start="2027-07-17", origin="Soldotna", departure="12:00", deadline="16:00"
                )
                assert client.post(route, json=trip).status_code == 403
                stale = {**headers, "X-Kenai-Release": "stale"}
                assert client.post(route, headers=stale, json=trip).status_code == 400
                backup = client.post(route, headers=headers, json=trip)
                assert backup.status_code == 200
                assert backup.headers["cache-control"] == "no-store"
                assert backup.headers["x-kenai-sha256"] == digest(backup.content)
                assert backup.json()["release"] == path.name
                assert backup.json()["backup"]["state"] == "no_match"
                assert backup.json()["backup"]["deadline"] == "16:00"
                assert "Soldotna" not in backup.text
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


def test_trial_projects_only_paired_readings_and_read_only_code(tmp_path, capture, monkeypatch):
    _, issued, build = capture
    path = build()
    feed = Feed(release=path, clock=lambda: issued)
    site = planner["SITE"]
    monkeypatch.syspath_prepend(str(site / "scripts"))
    trial = run_path(str(site / "scripts/cloudflare_trial.py"))
    trial["stage"](tmp_path, feed)
    config = json.loads((tmp_path / "wrangler.jsonc").read_text())
    assert not config["workers_dev"] and not config["preview_urls"]
    public = tmp_path / config["assets"]["directory"]
    files = {str(p.relative_to(public)) for p in public.rglob("*") if p.is_file()}
    assert files == set(planner["ASSETS"].values()) | {"_headers"}
    assert {p.name for p in (tmp_path / "src").rglob("*.py")} == {
        "entry.py",
        "monitoring.py",
        "window_math.py",
        "seasonal_sources.py",
    }

    raw = (tmp_path / "issue.json").read_text()
    assert digest(raw.encode()) == config["vars"]["PAIR_SHA256"]
    pair = json.loads(raw)
    assert set(pair) == {
        "mode",
        "issued",
        "deadline",
        "alaska_date",
        "series",
        "readings",
        "release",
    }
    assert pair["readings"].encode() == feed.payload
    assert pair["deadline"] == feed.deadline(feed.issue).timestamp()

    # Exercise the staged handler without a network connection or a Cloudflare account.
    def response(body, status, headers):
        return httpx.Response(status, content=body, headers=headers)

    monkeypatch.setitem(
        sys.modules, "workers", SimpleNamespace(Response=response, WorkerEntrypoint=object)
    )
    worker = run_path(str(tmp_path / config["main"]))["Default"]()
    get = AsyncMock(return_value=raw)
    worker.env = SimpleNamespace(RELEASES=SimpleNamespace(get=get), **config["vars"])
    _now = issued
    monkeypatch.setitem(worker.fetch.__globals__, "datetime", SimpleNamespace(now=lambda tz: _now))
    origin = "http://127.0.0.1:8787"

    def call(route, body=b"", **headers):
        request = SimpleNamespace(
            url=f"{origin}/api/v1/{route}",
            method="GET" if route == "readings" else "POST",
            headers={
                "Origin": origin,
                "Content-Length": str(len(body)),
                "Content-Type": "application/json",
                "X-Kenai-Release": path.name,
                **headers,
            },
            bytes=AsyncMock(return_value=body),
        )
        return asyncio.run(worker.fetch(request))

    for route in ("readings", "refresh"):
        result = call(route)
        assert result.content == feed.payload
        assert result.headers["X-Kenai-SHA256"] == digest(feed.payload)
        assert result.headers["Cache-Control"] == "no-store"
    body = json.dumps(DATES).encode()
    assert call("vacation", body).json() == json.loads(feed.vacation(path.name, body))
    assert call("vacation", body, **{"X-Kenai-Release": "old"}).status_code == 409
    assert call("vacation", body, Origin="https://example.org").status_code == 403
    assert call("vacation", b" " * 8193).status_code == 413
    assert call("vacation", b"{}").status_code == 400
    for change in (
        {"minimum_count": True},
        {"length_days": 32},
        {"minimum_days": 0},
        {"start": "20260715"},
        {"unavailable": [False]},
        {"other": 1},
        {"unavailable": [DATES["start"], DATES["start"]]},
    ):
        assert call("vacation", json.dumps({**DATES, **change}).encode()).status_code == 400
    assert call("refresh", b"{}").status_code == 400
    assert call("issue.json").status_code == 404
    for invalid in (None, raw + " "):
        get.return_value = invalid
        assert call("readings").status_code == 503
    get.return_value = raw
    for _now in (issued - timedelta(seconds=1), feed.deadline(feed.issue)):
        assert call("refresh").status_code == 503
        assert call("vacation", body).status_code == 503
