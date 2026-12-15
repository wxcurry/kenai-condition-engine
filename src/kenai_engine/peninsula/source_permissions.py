"""Private review of catalog evidence. Never authorizes publication or modifies sources."""

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path
from typing import Literal

from pydantic import TypeAdapter, ValidationError

from kenai_engine.peninsula.activity_catalog import (
    DATABASE,
    INVENTORY,
    Catalog,
    Id,
    Text,
    directory_identity,
    load,
    replay,
)
from kenai_engine.peninsula.archive import encode
from kenai_engine.peninsula.evidence import Contract
from kenai_engine.peninsula_context import ALASKA
from kenai_engine.utils.time import utc_now

Use = Literal["directory", "offline", "commercial"]


class Permission(Contract):
    source: Id
    fingerprint: Text
    reviewer: Text
    reviewed: date
    expires: date
    authority: Text
    attribution: Text
    fetch: Text
    transformation: Text
    retention: Text
    processing_allowed: bool
    directory: bool
    offline: bool
    commercial: bool


def audit(catalog: Catalog, now: datetime, receipts: list[Permission], use: Use = "directory"):
    """Bind each decision to the exact evidence and records it supports."""
    today = now.astimezone(ALASKA).date()
    tables = catalog.tables()
    decisions = {r.source: r for r in receipts}
    if len(decisions) != len(receipts) or not decisions.keys() <= tables["sources"].keys():
        raise ValueError("Duplicate or unknown source decision")
    links = defaultdict(set)
    for kind, key, target, ref in catalog.links():
        if target == "sources":
            links[ref].add((kind, key))

    # Include suspended listings, since a closure can lift without a new deployment.
    listings = defaultdict(set)
    for item in catalog.activities:
        if not item.listed:
            continue
        place = tables["places"][item.place_id]
        refs = directory_identity(item, place)
        refs.update(
            item.fact_sources[f]
            for f in ("verified_detail", "listing_note", "indoor")
            if f in item.fact_sources
        )
        if item.category == "event":
            for w in catalog.windows:
                if w.event and w.activity_id == item.id:
                    refs.update((w.source_id, *w.fact_sources.values()))
        for ref in refs:
            listings[ref].add(item.id)

    rows = []
    for key, s in sorted(tables["sources"].items()):
        linked = sorted(links[key])
        records = {
            f"{kind}/{ident}": tables[kind][ident].model_dump(mode="json") for kind, ident in linked
        }
        affected = sorted(listings[key])
        payload = dict(source=s.model_dump(mode="json"), records=records, listings=affected)
        fingerprint = hashlib.sha256(encode(payload)).hexdigest()
        issues = []
        if s.status != "ok":
            issues.append(s.status)
        if not s.reviewer or not s.review_owner:
            issues.append("incomplete_review")
        if s.captured_at > now or s.next_review <= today:
            issues.append("outside_review_window")
        decision = decisions.get(key)
        deadline = s.next_review
        if not decision:
            issues.append("missing_permission")
        else:
            deadline = min(deadline, decision.expires)
            if decision.fingerprint != fingerprint:
                issues.append("changed_evidence")
            if (
                not s.captured_at.astimezone(ALASKA).date()
                <= decision.reviewed
                <= today
                < decision.expires
            ):
                issues.append("renew_permission")
            if (
                not decision.processing_allowed
                or not decision.directory
                or not getattr(decision, use)
            ):
                issues.append("use_denied")
        rows.append(
            dict(
                source=key,
                publisher=s.owner,
                review_owner=s.review_owner,
                follow_up=s.refresh,
                url=s.url,
                rights=s.rights,
                private_visit_flag=s.public_facts,
                review_by=deadline.isoformat(),
                fingerprint=fingerprint,
                issues=issues,
                listings=affected,
                references=Counter(kind for kind, _ in linked),
                evidence_records=sorted(records) if not s.current_at(now) else [],
                scope="directory" if affected else "internal" if linked else "unlinked",
            )
        )
    blocked = sorted({ident for row in rows if row["issues"] for ident in row["listings"]})
    pending = sorted(p.id for p in catalog.places if p.manager_pending)
    return dict(
        use=use,
        day=today.isoformat(),
        sources=rows,
        scopes=Counter(r["scope"] for r in rows),
        blocked_listings=blocked,
        pending_managers=pending,
        status="hold"
        if catalog.mode != "research" or not listings or blocked or pending
        else "ready_for_manual_review",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipts", type=Path)
    parser.add_argument(
        "--use", choices=("directory", "offline", "commercial"), default="directory"
    )
    args = parser.parse_args()
    catalog = replay(DATABASE, load(INVENTORY))
    try:
        receipts = (
            TypeAdapter(list[Permission]).validate_json(args.receipts.read_bytes())
            if args.receipts
            else []
        )
        report = audit(catalog, utc_now(), receipts, args.use)
    except (OSError, ValidationError):
        parser.error("Cannot read private permission records")
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2))
    if report["status"] == "hold":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
