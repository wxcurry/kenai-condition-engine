"""Package a scoped planner without raw inventory or credentials."""

import argparse
import hashlib
import json
import re
import shutil
from datetime import date, datetime, time, timedelta
from pathlib import Path

from cloudflare_trial import SITE, copy_assets, runtime
from live import ITINERARY_FILES

from kenai_engine.peninsula.activity_catalog import DATABASE, INVENTORY, directory, load, replay
from kenai_engine.peninsula.wildlife import CHECKED, HISTORY_CHECKED, REVIEW_BY
from kenai_engine.peninsula_context import ALASKA
from kenai_engine.utils.time import utc_now


def directory_versions(catalog, now):
    """Compile only reviewed directory copy, including Alaska review-day downgrades."""
    dates = {s.next_review for s in catalog.sources}
    for closure in catalog.closures:
        dates.add(closure.start)
        if closure.end < date.max:
            dates.add(closure.end + timedelta(days=1))
    if any(a.category == "wildlife" for a in catalog.activities):
        dates.update((CHECKED, HISTORY_CHECKED, REVIEW_BY))
    moments = {datetime.combine(day, time.min, ALASKA) for day in dates}
    moments.update(w.close_at for w in catalog.windows if w.event and not w.canceled)
    versions = {}
    previous = None
    for moment in [now, *sorted(d for d in moments if d > now)]:
        body = json.dumps(directory(catalog, moment), separators=(",", ":"), ensure_ascii=False)
        if body != previous:
            versions[int(moment.timestamp())] = body
            previous = body
    return versions


FISHING_FILES = {
    "index.html": "fishing.html",
    **{
        f"src/{name}": f"src/{name}"
        for name in (
            "site.css",
            "images/sockeye.webp",
            "fishing.mjs",
            "contract.mjs",
            "pilot.mjs",
            "brief.mjs",
            "trip.mjs",
        )
    },
}


# Local-only assets are never added to the hosted package implicitly.
PRIVATE_FILES = {
    *ITINERARY_FILES,
    "index.html",
    "activities.html",
    "offline.js",
    "economics.html",
    *(
        "src/" + name
        for name in (
            "images/sockeye.webp",
            "images/outdoors.webp",
            "activity-browser.css",
            "images/activity-fishing.webp",
            "images/activity-exit-trail.webp",
            "images/activity-bear.webp",
            "images/activity-kayak.webp",
            "images/activity-tent.webp",
            "images/activity-aquarium.webp",
            "icons.svg",
            "site.css",
            "preview.mjs",
            "scout.mjs",
            "pilot.mjs",
            "brief.mjs",
            "contract.mjs",
            "library.mjs",
            "itinerary.mjs",
            "seward.mjs",
            "transfer-fields.mjs",
            "bay.mjs",
            "today.mjs",
            "day-plan.mjs",
            "economics.mjs",
            "trip.mjs",
            "backup.mjs",
            "directory.mjs",
            "wildlife.mjs",
        )
    ),
}


def build(folder: Path, namespace: str | None, *, profile="private", economics=None):
    if profile not in ("private", "public", "fishing"):
        raise ValueError("Unsupported planner scope")
    public = profile == "public"
    full = profile != "fishing"
    if public and economics:
        raise ValueError("Operator tools cannot be published")
    if full and not re.fullmatch("[a-f0-9]{32}", namespace or ""):
        raise ValueError("Expected the dedicated planner namespace")
    if not full and (namespace is not None or economics):
        raise ValueError("Fishing rehearsal cannot use production storage or operator tools")
    if economics is None:
        economics = profile == "private"
    versions = {}
    files = FISHING_FILES.copy()
    if full:
        catalog = replay(DATABASE, load(INVENTORY))
        now = utc_now()
        if any(s.captured_at > now for s in catalog.sources):
            raise ValueError("Review future-dated sources before deployment")
        versions = directory_versions(catalog, now)
        files = {path: path for path in PRIVATE_FILES}
        if not economics:
            del files["economics.html"], files["src/economics.mjs"]
    routes = {"/", *("/" + path for path in files)}
    if economics:
        routes.add("/economics")
    apis = {"/api/v1/readings", "/api/v1/refresh"}
    if full:
        apis.update(("/api/v1/activities", "/api/v1/vacation"))
    folder.mkdir(mode=0o700)
    config = runtime(folder, None)
    if full:
        config.update(name="kenai-scout", workers_dev=True)
        config["vars"]["PLANNER_ORIGIN"] = "https://kenai-scout.wxcurry.workers.dev"
        config["kv_namespaces"][0]["id"] = namespace
    else:
        config.update(name="kenai-scout-rehearsal")
        config["vars"]["PLANNER_ORIGIN"] = "http://127.0.0.1:18796"
    config["observability"] = {"enabled": False}
    config["assets"].update(binding="ASSETS", run_worker_first=True)
    copy_assets(folder, files)
    shutil.copyfile(SITE / "cloudflare/entry.py", folder / "src/api.py")
    with (folder / "src/api.py").open("a") as module:
        module.write(f"\nPUBLIC_ACCESS = {public!r}\nDIRECTORY = {versions!r}\n")
        module.write(f"SITE_ROUTES = {sorted(routes)!r}\nSITE_APIS = {sorted(apis)!r}\n")
    shutil.copyfile(SITE / "cloudflare/restricted.py", folder / "src/entry.py")
    (folder / "wrangler.jsonc").write_text(json.dumps(config))
    # Keep operational evidence outside the asset binding.
    manifest = dict(
        profile=profile,
        origin=config["vars"]["PLANNER_ORIGIN"],
        routes=sorted(routes),
        apis=sorted(apis),
        economics=economics,
        directory_versions=len(versions),
        authentication="none" if public else "required",
        scope=f"{profile} planner"
        if full
        else "Soldotna, today in Alaska, Kenai and Kasilof sockeye from shore",
        storage="private browser saves" if full else "no planner saves or offline reader",
        hashes={
            str(path.relative_to(folder)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(folder.rglob("*"))
            if path.is_file()
        },
    )
    (folder / "scope.json").write_text(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--profile", choices=("private", "public", "fishing"), default="private")
    parser.add_argument("--without-economics", action="store_true")
    parser.add_argument("--namespace-file", type=Path)
    args = parser.parse_args()
    build(
        args.folder,
        args.namespace_file.read_text().strip() if args.namespace_file else None,
        profile=args.profile,
        economics=False if args.without_economics else None,
    )
