"""Publish one replayed issue and confirm its digest after KV propagation."""

import hashlib
import json
import os
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import httpx

URL = "https://kenai-scout-publish.wxcurry.workers.dev/current"


def publish(client, raw, sleep=time.sleep):
    response = client.put(URL, content=raw)
    if response.status_code != 204:
        raise RuntimeError(f"Publication failed with HTTP {response.status_code}")

    expected = hashlib.sha256(raw).hexdigest()
    # A different edge may still see a previous value. Never retry a write here.
    for delay in (0, 5, 15, 20, 30, 30):
        if delay:
            sleep(delay)
        response = client.head(URL, headers={"If-Match": f'"{expected}"'})
        if response.status_code == 204:
            return
        if response.status_code not in (412, 503):
            break
    raise RuntimeError(f"Release readback failed with HTTP {response.status_code}")


def report(issue):
    deadline = datetime.fromtimestamp(issue["deadline"], UTC)
    available = (deadline - datetime.now(UTC)).total_seconds()
    if available <= 0:
        raise RuntimeError("The release expired during publication")
    rows = [
        "### Verified planner release",
        f"Release `{issue['release']}`",
        f"Recheck by {deadline.isoformat()}",
        "",
        "| Source | Status |",
        "| --- | --- |",
    ]
    for receipt in issue["readings"]["context"]["sources"]:
        name, state = receipt["source"], receipt["status"]
        rows.append(f"| {name} | {state} |")
        if state != "ok":
            print(f"::warning::Planner source {name} needs review")
    if available < 4500:
        print("::warning::This release may expire before the next hourly run. Check coverage.")
    if summary := os.getenv("GITHUB_STEP_SUMMARY"):
        with Path(summary).open("a") as output:
            print("\n".join(rows), file=output)


if __name__ == "__main__":
    raw = Path(sys.argv[1]).read_bytes()
    with httpx.Client(
        headers={"Authorization": "Bearer " + os.environ["PUBLISH_TOKEN"]},
        timeout=20,
        follow_redirects=False,
        trust_env=False,
    ) as client:
        publish(client, raw)
    report(json.loads(raw))
