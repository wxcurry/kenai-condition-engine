"""Check the synthetic hosting package without an account, browser or remote writes."""

import asyncio
import base64
import json
import secrets
import sqlite3
import sys
from pathlib import Path
from runpy import run_path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest

from kenai_engine.peninsula.archive import digest


@pytest.fixture
def preview(tmp_path, monkeypatch):
    scripts = Path(__file__).resolve().parents[1] / "website/scripts"
    monkeypatch.syspath_prepend(str(scripts))
    build = run_path(str(scripts / "cloudflare_preview.py"))["build"]
    folder = tmp_path / "test"
    build(folder)
    return folder, build


def test_preview_separates_assets_and_publication_target(preview, tmp_path):
    folder, build = preview
    config = json.loads((folder / "wrangler.jsonc").read_text())
    assert not config["workers_dev"] and not config["preview_urls"]
    assert config["assets"] == {
        "directory": "./assets",
        "binding": "ASSETS",
        "run_worker_first": True,
    }
    assert {p.name for p in (folder / "assets").iterdir()} == {
        "index.html",
        "check.mjs",
        "sample.mjs",
        "contract.mjs",
        "_headers",
    }
    with pytest.raises(FileExistsError):
        build(folder)
    remote = tmp_path / "remote"
    with pytest.raises(ValueError):
        build(remote, namespace="a" * 32)
    with pytest.raises(ValueError):
        build(remote, namespace="a" * 32, subdomain="example.org")
    build(remote, namespace="a" * 32, subdomain="example")
    config = json.loads((remote / "wrangler.jsonc").read_text())
    assert config["workers_dev"] and not config["preview_urls"]
    assert config["vars"]["TEST_ORIGIN"] == "https://kenai-scout-test.example.workers.dev"
    assert "PREVIEW_PASSWORD" not in config["vars"]
    pair = json.loads((remote / "issue.json").read_text())
    assert pair["deadline"] - pair["issued"] == 86400
    assert pair["mode"] == "synthetic"
    assert set(json.loads(pair["readings"])["data"]) == {"alaska_date", "mode", "stations"}
    assert set(pair["series"]) == {"40", "41"}


def test_authentication_precedes_assets_and_kv(preview, monkeypatch):
    folder, _ = preview
    config = json.loads((folder / "wrangler.jsonc").read_text())
    raw = (folder / "issue.json").read_text()
    pair = json.loads(raw)
    mock_workers = SimpleNamespace(
        WorkerEntrypoint=object,
        Response=lambda body, status, headers: httpx.Response(
            status, content=body, headers=headers
        ),
    )
    monkeypatch.setitem(sys.modules, "workers", mock_workers)
    api = run_path(str(folder / "src/api.py"))
    monkeypatch.setitem(sys.modules, "api", SimpleNamespace(**api))
    worker = run_path(str(folder / config["main"]))["Default"]()
    get = AsyncMock(return_value=raw)
    fetch = AsyncMock(return_value=httpx.Response(200))
    env = worker.env = SimpleNamespace(
        **config["vars"], ASSETS=SimpleNamespace(fetch=fetch), RELEASES=SimpleNamespace(get=get)
    )

    def request(path, auth="", *, origin=env.TEST_ORIGIN, body=None):
        req = SimpleNamespace(
            url=origin + path,
            method="GET" if body is None else "POST",
            headers={
                "Origin": origin,
                "Authorization": auth,
                "Content-Length": str(len(body or b"")),
                "Content-Type": "application/json",
                "X-Kenai-Release": pair["release"],
            },
            bytes=AsyncMock(return_value=body),
        )
        return asyncio.run(worker.fetch(req))

    assert request("/").status_code == 503
    env.PREVIEW_PASSWORD = secrets.token_hex(4)
    assert request("/").status_code == 503
    env.PREVIEW_PASSWORD = secrets.token_urlsafe(32)
    auth = "Basic " + base64.b64encode(("scout:" + env.PREVIEW_PASSWORD).encode()).decode()
    for path in (
        "/",
        "/check.mjs",
        "/sample.mjs",
        "/contract.mjs",
        "/api/v1/readings",
        "/api/v1/vacation",
    ):
        assert request(path).status_code == 401
        assert request(path, "Basic invalid").status_code == 401
    assert request("/", auth, origin="https://example.org").status_code == 403
    assert request("/issue.json", auth).status_code == 404
    get.assert_not_awaited()
    fetch.assert_not_awaited()
    assert request("/", auth).status_code == 200
    fetch.assert_awaited_once_with(env.TEST_ORIGIN + "/")
    readings = request("/api/v1/readings", auth)
    assert readings.json()["data"]["mode"] == "synthetic"
    assert request("/api/v1/refresh", auth, body=b"").content == readings.content
    assert readings.json()["schema_version"] == "1.0.0"
    assert [s["day"] for s in readings.json()["data"]["stations"]] == ["2026-07-17", "2026-07-16"]
    dates = json.dumps(readings.json()["criteria"]).encode()
    result = request("/api/v1/vacation", auth, body=dates).json()
    assert result["vacation"]["mode"] == "synthetic"
    assert [(r["matched_years"], r["complete_years"]) for r in result["vacation"]["windows"]] == [
        (0, 4),
        (1, 4),
    ]
    assert result["release"] == pair["release"]
    for invalid in (dict(pair, mode="local_research"), dict(pair, release="0" * 64)):
        get.return_value = json.dumps(invalid)
        env.PAIR_SHA256 = digest(get.return_value.encode())
        assert request("/api/v1/readings", auth).status_code == 503
    env.TEST_UNTIL = "0"
    assert request("/", auth).status_code == 503
    assert request("/api/v1/readings", auth).status_code == 503


def test_private_site_requires_auth_and_valid_current_pair(tmp_path, monkeypatch):
    scripts = Path(__file__).resolve().parents[1] / "website/scripts"
    monkeypatch.syspath_prepend(str(scripts))
    from kenai_engine.peninsula import activity_catalog as ac

    inventory = tmp_path / "example.json"
    inventory.write_text(
        json.dumps(
            {
                "mode": "research",
                "sources": [
                    dict(
                        id="agency",
                        url="https://example.org",
                        owner="Test",
                        reviewer="Internal reviewer",
                        review_owner="Fixture editor",
                        captured_at="2025-01-01T00:00:00Z",
                        next_review="2025-01-02",
                        rights="Test",
                        refresh="Manual",
                    )
                ],
                "places": [
                    dict(id="park", source_id="agency", name="Park", hub="Town", manager="Test")
                ],
                "activities": [
                    dict(
                        id="walk",
                        source_id="agency",
                        place_id="park",
                        name="Walk",
                        category="walk",
                        listed=True,
                        checks=["Private check"],
                        indoor=True,
                        verified_detail="Walk indoors",
                        fact_sources={"verified_detail": "agency"},
                    )
                ],
            }
        )
    )
    monkeypatch.setattr(ac, "INVENTORY", inventory)
    monkeypatch.setattr(ac, "DATABASE", tmp_path / "inventory.sqlite3")
    package = run_path(str(scripts / "cloudflare_site.py"))
    build = package["build"]
    versions = package["directory_versions"](
        ac.load(inventory), ac.datetime.fromisoformat("2025-01-01T18:00:00+00:00")
    )
    before, after = [json.loads(body)["items"][0] for body in versions.values()]
    assert before["indoor"] and before["detail"]
    assert after["level"] == "Listed" and not after["indoor"] and after["detail"] is None
    assert max(versions) == ac.datetime.fromisoformat("2025-01-02T09:00:00+00:00").timestamp()
    folder = tmp_path / "site"
    with pytest.raises(ValueError):
        build(folder, "local")
    with pytest.raises(sqlite3.OperationalError):
        build(folder, "a" * 32)
    assert not folder.exists()
    catalog = ac.load(inventory)
    ac.replace_snapshot(ac.DATABASE, catalog.canonical(), set(catalog.links()))
    build(folder, "a" * 32)
    config = json.loads((folder / "wrangler.jsonc").read_text())
    assert config["assets"]["run_worker_first"] and not config["preview_urls"]
    assert not (folder / "issue.json").exists()
    assert (folder / "assets/src/images/sockeye.webp").is_file()
    assert (folder / "assets/src/images/outdoors.webp").is_file()
    assert set(config["vars"]) == {"PLANNER_ORIGIN"}
    origin = config["vars"]["PLANNER_ORIGIN"]
    mock_workers = SimpleNamespace(
        WorkerEntrypoint=object,
        Response=lambda body, status, headers: httpx.Response(
            status, content=body, headers=headers
        ),
    )
    monkeypatch.setitem(sys.modules, "workers", mock_workers)
    api = run_path(str(folder / "src/api.py"))
    monkeypatch.setitem(sys.modules, "api", SimpleNamespace(**api))
    worker = run_path(str(folder / config["main"]))["Default"]()
    fetch = AsyncMock(return_value=httpx.Response(200))
    current = SimpleNamespace(value=None, metadata=None)
    get = AsyncMock(return_value=current)
    token = secrets.token_hex(4)
    worker.env = SimpleNamespace(
        **config["vars"],
        PREVIEW_PASSWORD=token,
        ASSETS=SimpleNamespace(fetch=fetch),
        RELEASES=SimpleNamespace(getWithMetadata=get),
    )
    headers = {}

    def request(path):
        return asyncio.run(
            worker.fetch(SimpleNamespace(url=origin + path, headers=headers, method="GET"))
        )

    worker.env.PREVIEW_PASSWORD = token[:-1]
    assert request("/").status_code == 503
    worker.env.PREVIEW_PASSWORD = token
    headers["Authorization"] = (
        "Basic " + base64.b64encode(("scout:" + token + "x").encode()).decode()
    )
    assert request("/").status_code == 401
    headers.clear()
    for path in (
        "/",
        "/offline.js",
        "/src/images/sockeye.webp",
        "/api/v1/readings",
        "/api/v1/activities",
    ):
        assert request(path).status_code == 401
    fetch.assert_not_awaited()
    get.assert_not_awaited()
    headers["Authorization"] = "Basic " + base64.b64encode(("scout:" + token).encode()).decode()
    activities = request("/api/v1/activities")
    assert activities.status_code == 200
    assert activities.json()["items"] == [after]
    assert "Private check" not in activities.text
    assert "review_owner" not in activities.text
    get.assert_not_awaited()
    assert request("/?destination=both").status_code == 200
    fetch.assert_awaited_once_with(origin + "/")
    headers.update(
        {"Sec-Fetch-Site": "cross-site", "Sec-Fetch-Mode": "navigate", "Sec-Fetch-Dest": "document"}
    )
    assert request("/?destination=both").status_code == 200
    assert request("/api/v1/readings").status_code == 403
    headers["Sec-Fetch-Dest"] = "iframe"
    assert request("/").status_code == 403
    headers["Sec-Fetch-Site"] = "same-origin"
    route = "/api/v1/readings"
    assert request(route).status_code == 503
    now = api["datetime"].now(api["UTC"]).timestamp()
    readings = dict(
        schema_version="2.0.0", release="a" * 64, data=dict(mode="public", alaska_date="2026-12-15")
    )
    pair = dict(
        issued=now - 60,
        deadline=now + 60,
        release=readings["release"],
        readings=readings,
        series={"40": {}, "41": {}},
    )

    def install():
        current.value = json.dumps(pair)
        current.metadata = SimpleNamespace(sha256=digest(current.value.encode()))

    install()
    assert request(route).json() == readings
    current.value += " "
    assert request(route).status_code == 503
    pair["release"] = "b" * 64
    install()
    assert request(route).status_code == 503
    pair.update(release=readings["release"], deadline=now - 1)
    install()
    assert request(route).status_code == 503
