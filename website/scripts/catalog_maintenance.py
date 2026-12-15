"""Private editorial worklist and read-only Mac monitor schedule."""

import argparse
import hashlib
import json
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

from cloudflare_site import directory_versions

from kenai_engine.peninsula.activity_catalog import DATABASE, INVENTORY, load, replay
from kenai_engine.peninsula.source_permissions import audit
from kenai_engine.peninsula.wildlife import REVIEW_BY
from kenai_engine.peninsula_context import ALASKA
from kenai_engine.utils.time import utc_now


def worklist(catalog, now):
    today = now.astimezone(ALASKA).date()
    evidence = {r["source"]: r for r in audit(catalog, now, [])["sources"]}
    rows = []
    for s in sorted(catalog.sources, key=lambda s: (s.next_review, s.id)):
        reasons = []
        if s.status != "ok":
            reasons.append(s.status)
        if not s.reviewer or not s.review_owner:
            reasons.append("review required")
        if s.captured_at > now:
            reasons.append("future capture")
        if s.next_review <= today + timedelta(days=14):
            reasons.append("expired" if s.next_review <= today else "due soon")
        if reasons:
            rows.append(
                dict(
                    source=s.id,
                    due=s.next_review.isoformat(),
                    reasons=reasons,
                    owner=s.review_owner,
                    check=s.refresh,
                    url=s.url,
                    links=evidence[s.id]["references"],
                    scope=evidence[s.id]["scope"],
                    listings=evidence[s.id]["listings"],
                )
            )
    changes = []
    previous = {}
    for stamp, body in directory_versions(catalog, now).items():
        data = json.loads(body)
        current = {i["id"]: i for i in data["items"]}
        changes.append(
            dict(
                at=datetime.fromtimestamp(stamp, ALASKA).isoformat(),
                verified=sum(bool(i["detail"]) for i in current.values()),
                guides=len(data["wildlife"]),
                removed=sorted(previous.keys() - current.keys()),
                restored=sorted(current.keys() - previous.keys()) if previous else [],
                downgraded=sorted(
                    k
                    for k in previous.keys() & current.keys()
                    if previous[k]["detail"] and not current[k]["detail"]
                ),
            )
        )
        previous = current
    sources = catalog.tables()["sources"]
    events = []
    for w in sorted(catalog.windows, key=lambda row: (row.day, row.id)):
        if not w.event or w.canceled or w.close_at <= now:
            continue
        refs = {w.source_id, *w.fact_sources.values()}
        due = sorted(ref for ref in refs if sources[ref].next_review <= w.day)
        if due:
            events.append(dict(window=w.id, date=w.day.isoformat(), renew_before_visit=due))
    return dict(day=today.isoformat(), sources=rows, event_checks=events, directory=changes)


def schedule(catalog, now):
    dates = Counter(s.next_review.isoformat() for s in catalog.sources)
    if any(a.category == "wildlife" for a in catalog.activities):
        dates[REVIEW_BY.isoformat()] += 1
    return dict(
        deadlines=dates,
        versions={
            str(stamp): hashlib.sha256(body.encode()).hexdigest()
            for stamp, body in directory_versions(catalog, now).items()
        },
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--install-monitor-schedule", action="store_true")
    args = parser.parse_args()
    inventory = replay(DATABASE, load(INVENTORY))
    now = utc_now()
    if args.install_monitor_schedule:
        folder = Path.home() / "Library/Application Support/Kenai Scout/Monitor"
        if not (folder / "monitor-planner.py").is_file():
            parser.error("Install the private monitor first")
        from tempfile import TemporaryDirectory

        with TemporaryDirectory(dir=folder) as temp:
            target = Path(temp) / "catalog-schedule.json"
            target.write_text(json.dumps(schedule(inventory, now)))
            target.chmod(0o600)
            target.replace(folder / target.name)
    else:
        print(json.dumps(worklist(inventory, now), indent=2))
