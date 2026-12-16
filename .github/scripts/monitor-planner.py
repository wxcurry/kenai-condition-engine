"""Read-only hourly publication and private website checks, independent of both timers."""

import base64
import hashlib
import json
import os
import runpy
import subprocess
from datetime import UTC, date, datetime, timedelta
from http.client import HTTPSConnection
from pathlib import Path
from zoneinfo import ZoneInfo

SITE = "kenai-scout.wxcurry.workers.dev"
RUNS = "/repos/wxcurry/kenai-condition-engine/actions/workflows/publish-planner.yml/runs"
PUBLISHER = runpy.run_path(str(Path(__file__).with_name("publish-planner.py")))


def check_headers(headers):
    for name, directive in (
        ("Cache-Control", "no-store"),
        ("X-Robots-Tag", "noindex"),
        ("Referrer-Policy", "no-referrer"),
    ):
        values = {part.strip().lower() for part in headers.get(name, "").split(",")}
        if directive not in values:
            raise RuntimeError("Private response policy missing")


def read(host, path, auth=None):
    headers = {"User-Agent": "KenaiScoutMonitor"}
    if auth:
        headers["Authorization"] = auth
    connection = HTTPSConnection(host, timeout=20)
    try:
        connection.request("GET", path, headers=headers)
        response = connection.getresponse()
        if host == SITE:
            check_headers(response.headers)
        return response.status, response.getheader("X-Kenai-SHA256"), response.read(2_000_001)
    finally:
        connection.close()


def check_site(now, login):
    paths = ("/", "/src/preview.mjs", "/api/v1/readings", "/api/v1/refresh", "/api/v1/vacation")
    if any(read(SITE, path)[0] != 401 for path in paths):
        raise RuntimeError("Private access check failed")
    auth = login()
    status, _, page = read(SITE, "/", auth)
    if status != 200 or b"./src/preview.mjs" not in page:
        raise RuntimeError("Planner unavailable")
    status, digest, body = read(SITE, "/api/v1/readings", auth)
    if status != 200 or hashlib.sha256(body).hexdigest() != digest:
        raise RuntimeError("Readings unavailable or damaged")
    record = json.loads(body)
    data = record["data"]
    age = (now - datetime.fromisoformat(data["issued_at"])).total_seconds()
    conditions = record["planning"]["conditions"]
    pier = conditions["lower_kenai_pier"] or {}
    deadlines = [data["expires_at"]]
    deadlines.extend(g["expires_at"] for g in conditions["stages"] if g["state"] == "observed")
    deadlines.extend(pier[k]["predicted_at"] for k in ("next_high", "next_low") if pier.get(k))
    if not 0 <= age <= 4500 or now >= min(map(datetime.fromisoformat, deadlines)):
        raise RuntimeError("Stale readings")


def login():
    secret = subprocess.check_output(
        [
            "/usr/bin/security",
            "find-generic-password",
            "-a",
            "scout",
            "-s",
            os.environ["PLANNER_KEYCHAIN_SERVICE"],
            "-w",
        ],
        timeout=15,
        stderr=subprocess.DEVNULL,
    ).rstrip(b"\n")
    return "Basic " + base64.b64encode(b"scout:" + secret).decode()


def problems(now):
    issues = []
    try:
        check_site(now, login)
    except Exception:
        issues.append("Check private access and reading freshness")
    try:
        status, _, body = read(
            "api.github.com", RUNS + "?branch=main&event=workflow_dispatch&per_page=20"
        )
        if status != 200:
            raise RuntimeError("History unavailable")
        PUBLISHER["check_cloudflare"](json.loads(body), now)
    except Exception:
        issues.append("Check hourly publication on GitHub")
    return issues


def catalog_checks(now, schedule, credentials):
    path = "/api/v1/activities"
    if read(SITE, path)[0] != 401:
        raise RuntimeError("Catalog access check failed")
    status, digest, body = read(SITE, path, credentials())
    versions = schedule["versions"]
    current = max(int(t) for t in versions if int(t) <= now.timestamp())
    if (
        status != 200
        or digest != versions[str(current)]
        or digest != hashlib.sha256(body).hexdigest()
    ):
        raise RuntimeError("Catalog does not match reviewed projection")
    day = now.astimezone(ZoneInfo("America/Anchorage")).date()
    deadlines = {date.fromisoformat(d): n for d, n in schedule["deadlines"].items()}
    if not deadlines:
        raise ValueError("No review schedule")
    overdue = sum(n for d, n in deadlines.items() if d <= day)
    soon = sum(n for d, n in deadlines.items() if day < d <= day + timedelta(days=2))
    if overdue or soon:
        return f"Catalog reviews · {overdue} overdue, {soon} due within two days"
    return ""


def notify(message, state):
    previous = state.read_text() if state.exists() else ""
    if previous != message:
        subprocess.run(
            [
                "/usr/bin/osascript",
                "-e",
                "on run argv\n"
                'display notification (item 1 of argv) with title "Kenai Scout"\nend run',
                message or "Kenai Scout check recovered",
            ],
            check=True,
            timeout=15,
        )
        state.write_text(message)


if __name__ == "__main__":
    now = datetime.now(UTC)
    issues = problems(now)
    folder = Path(__file__).parent
    try:
        reminder = catalog_checks(
            now, json.loads((folder / "catalog-schedule.json").read_text()), login
        )
    except Exception:
        issues.append("Check private catalog, schedule and deployment")
        reminder = None
    if os.environ.get("PLANNER_MAC_ALERTS") == "1":
        notify(". ".join(issues), folder / "last-alert")
        if reminder is not None:
            notify(reminder, folder / "last-catalog-reminder")
    if issues:
        raise SystemExit(". ".join(issues))
