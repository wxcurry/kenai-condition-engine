"""Publish one replayed issue and confirm its digest after KV propagation."""

import hashlib
import json
import os
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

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


def hourly_runs(history):
    # Dispatch events include manual refreshes, drills and paused jobs.
    return [
        run for run in history["workflow_runs"]
        if run["event"] == "workflow_dispatch" and run["display_title"] == "Kenai Scout hourly"
    ]


def check_cloudflare(history, now):
    for run in hourly_runs(history):
        # GitHub returns newest first. A pending run can rely on its predecessor,
        # but a completed failure must never be masked by an earlier success.
        if run["conclusion"] is None:
            continue
        if run["conclusion"] == "success" and run["run_started_at"]:
            age = (now - datetime.fromisoformat(run["run_started_at"])).total_seconds()
            if 0 <= age <= 4500:
                print(f"Latest successful hourly run: {run['id']}")
                return
        break
    raise RuntimeError("No successful Cloudflare planner publication in the last 75 minutes")


def check_schedule(history, run_id, cloudflare=False):
    runs = hourly_runs(history) if cloudflare else history["workflow_runs"]
    if not runs or runs[0]["id"] != run_id or not runs[0]["run_started_at"]:
        raise RuntimeError("Cannot verify the current scheduled planner run")
    if len(runs) == 1:
        print("First scheduled planner run. An hourly interval requires two starts.")
        return
    current, previous = (datetime.fromisoformat(r["run_started_at"]) for r in runs[:2])
    minutes = (current - previous).total_seconds() / 60
    print(f"Scheduled planner starts were {minutes:.1f} minutes apart.")
    if not 0 < minutes <= 75:
        raise RuntimeError("Planner published, but scheduled starts were outside hourly tolerance")


if __name__ == "__main__":
    if sys.argv[1] == "--check-cloudflare":
        check_cloudflare(json.loads(Path(sys.argv[2]).read_bytes()), datetime.now(UTC))
        sys.exit(0)
    if sys.argv[1] == "--check-schedule":
        check_schedule(
            json.loads(Path(sys.argv[2]).read_bytes()),
            int(os.environ["GITHUB_RUN_ID"]),
            cloudflare=os.environ["GITHUB_EVENT_NAME"] == "workflow_dispatch",
        )
        sys.exit(0)
    import httpx

    raw = Path(sys.argv[1]).read_bytes()
    with httpx.Client(
        headers={"Authorization": "Bearer " + os.environ["PUBLISH_TOKEN"]},
        timeout=20,
        follow_redirects=False,
        trust_env=False,
    ) as client:
        publish(client, raw)
    report(json.loads(raw))
