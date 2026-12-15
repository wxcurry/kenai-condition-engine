"""Private expansion review. No output from this module enters the planner."""

import hashlib
from collections import defaultdict
from datetime import date, datetime

from kenai_engine.peninsula.activity_catalog import Catalog, Id, Text
from kenai_engine.peninsula.archive import encode
from kenai_engine.peninsula.evidence import Contract
from kenai_engine.peninsula_context import ALASKA


class LocationReview(Contract):
    place: Id
    fingerprint: str
    reviewed: date
    expires: date
    reviewer: Text
    support_test: Text
    community_evidence: Text
    surfaces_checked: Text
    support_confirmed: bool
    impact_accepted: bool
    surfaces_passed: bool


def audit_hub(catalog: Catalog, hub: str, now: datetime, reviews: list[LocationReview]) -> dict:
    today = now.astimezone(ALASKA).date()
    places = {p.id: p for p in catalog.places if p.hub == hub}
    if not places:
        raise ValueError("Unknown hub")
    evidence = {r.place: r for r in reviews}
    if len(evidence) != len(reviews) or not evidence.keys() <= places.keys():
        raise ValueError("Duplicate or out-of-hub review")

    tables = catalog.tables()
    dependents = defaultdict(set)
    citations = defaultdict(set)
    for kind, key, target, ref in catalog.links():
        if target == "sources":
            citations[kind, key].add(ref)
        else:
            dependents[target, ref].add((kind, key))

    locations = []
    sources = {}
    for key, place in sorted(places.items()):
        pending = [("places", key)]
        records = {}
        refs = set()
        while pending:
            kind, ident = pending.pop()
            path = f"{kind}/{ident}"
            if path in records:
                continue
            row = tables[kind][ident]
            if kind in {"windows", "travel"} and row.day < today:
                continue
            if kind == "closures" and row.end < today:
                continue
            records[path] = row.model_dump(mode="json")
            refs.update(citations[kind, ident])
            pending.extend(dependents[kind, ident])
        issues = []
        if place.manager_pending:
            issues.append("manager")
        for ref in sorted(refs):
            s = tables["sources"][ref]
            records["sources/" + ref] = s.model_dump(mode="json")
            if not s.review_owner or not s.reviewer:
                issues.append("ownership:" + ref)
            if s.status != "ok" or s.captured_at > now or today >= s.next_review:
                issues.append("source:" + ref)
            sources[ref] = dict(
                owner=s.owner,
                review_owner=s.review_owner,
                cadence=s.refresh,
                expires=s.next_review.isoformat(),
            )
        fingerprint = hashlib.sha256(encode(records)).hexdigest()
        review = evidence.get(key)
        due = min(tables["sources"][ref].next_review for ref in refs)
        if review:
            due = min(due, review.expires)
            latest_capture = max(
                tables["sources"][ref].captured_at.astimezone(ALASKA).date() for ref in refs
            )
            if (
                review.fingerprint != fingerprint
                or not latest_capture <= review.reviewed <= today < review.expires
            ):
                issues.append("renew_review")
        if not review or not review.support_confirmed:
            issues.append("support")
        if not review or not review.impact_accepted:
            issues.append("community_impact")
        if not review or not review.surfaces_passed:
            issues.append("surface_checks")
        if any(path.startswith("closures/") for path in records):
            issues.append("closure_review")
        locations.append(
            dict(
                place=key,
                manager=place.manager,
                sources=sorted(refs),
                fingerprint=fingerprint,
                review_by=due.isoformat(),
                issues=issues,
            )
        )
    return dict(
        hub=hub,
        day=today.isoformat(),
        locations=locations,
        sources=sources,
        status="hold"
        if catalog.mode != "research" or any(r["issues"] for r in locations)
        else "ready_for_manual_review",
    )


def main():
    import argparse
    import json
    from pathlib import Path

    from pydantic import TypeAdapter, ValidationError

    from kenai_engine.peninsula.activity_catalog import DATABASE, INVENTORY, load, replay
    from kenai_engine.utils.time import utc_now

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("hub")
    parser.add_argument("--reviews", type=Path)
    args = parser.parse_args()
    catalog = replay(DATABASE, load(INVENTORY))
    try:
        reviews = (
            TypeAdapter(list[LocationReview]).validate_json(args.reviews.read_bytes())
            if args.reviews
            else []
        )
        report = audit_hub(catalog, args.hub, utc_now(), reviews)
    except (ValidationError, OSError):
        parser.error("Cannot read or validate private location reviews")
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2))
    if report["status"] == "hold":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
