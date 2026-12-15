"""Read-only hourly publication and private website checks, independent of both timers."""

import base64
import hashlib
import json
import os
import runpy
import subprocess
from datetime import UTC, datetime
from http.client import HTTPSConnection
from pathlib import Path

SITE = "kenai-scout.wxcurry.workers.dev"
RUNS = "/repos/wxcurry/kenai-condition-engine/actions/workflows/publish-planner.yml/runs"
PUBLISHER = runpy.run_path(str(Path(__file__).with_name("publish-planner.py")))


def read(host, path, auth=None):
    headers = {"User-Agent": "KenaiScoutMonitor"}
    if auth:
        headers["Authorization"] = auth
    connection = HTTPSConnection(host, timeout=20)
    try:
        connection.request("GET", path, headers=headers)
        response = connection.getresponse()
        return response.status, response.getheader("X-Kenai-SHA256"), response.read(2_000_001)
    finally:
        connection.close()


def check_site(now, login):
    if read(SITE, "/")[0] != 401 or read(SITE, "/api/v1/readings")[0] != 401:
        raise RuntimeError("Private access check failed")
    status, digest, body = read(SITE, "/api/v1/readings", login())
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


if __name__ == "__main__":
    issues = problems(datetime.now(UTC))
    if os.environ.get("PLANNER_MAC_ALERTS") == "1":
        state = Path(__file__).with_name("last-alert")
        previous = state.read_text() if state.exists() else ""
        message = ". ".join(issues)
        if previous != message:
            subprocess.run(
                [
                    "/usr/bin/osascript",
                    "-e",
                    "on run argv\n"
                    'display notification (item 1 of argv) with title "Kenai Scout"\nend run',
                    message or "Hourly publication and private readings recovered",
                ],
                check=True,
                timeout=15,
            )
            state.write_text(message)
    if issues:
        raise SystemExit(". ".join(issues))
