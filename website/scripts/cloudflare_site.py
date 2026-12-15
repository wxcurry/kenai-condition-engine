"""Package the private planner without raw inventory, credentials or a public access switch."""

import argparse
import json
import re
import shutil
from datetime import date, datetime, time, timedelta
from pathlib import Path

from cloudflare_trial import SITE, copy_assets, runtime

from kenai_engine.peninsula.activity_catalog import DATABASE, INVENTORY, directory, load, replay
from kenai_engine.peninsula.wildlife import CHECKED, REVIEW_BY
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
        dates.update((CHECKED, REVIEW_BY))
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


def build(folder: Path, namespace: str):
    if not re.fullmatch("[a-f0-9]{32}", namespace):
        raise ValueError("Expected the dedicated planner namespace")
    catalog = replay(DATABASE, load(INVENTORY))
    now = utc_now()
    if any(s.captured_at > now for s in catalog.sources):
        raise ValueError("Review future-dated sources before deployment")
    versions = directory_versions(catalog, now)
    folder.mkdir(mode=0o700)
    config = runtime(folder, None)
    config.update(name="kenai-scout", workers_dev=True, observability={"enabled": False})
    config["vars"]["PLANNER_ORIGIN"] = "https://kenai-scout.wxcurry.workers.dev"
    config["kv_namespaces"][0]["id"] = namespace
    config["assets"].update(binding="ASSETS", run_worker_first=True)
    copy_assets(folder)
    shutil.copyfile(SITE / "cloudflare/entry.py", folder / "src/api.py")
    with (folder / "src/api.py").open("a") as module:
        module.write(f"\nDIRECTORY = {versions!r}\n")
    shutil.copyfile(SITE / "cloudflare/restricted.py", folder / "src/entry.py")
    (folder / "wrangler.jsonc").write_text(json.dumps(config))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--namespace-file", required=True, type=Path)
    args = parser.parse_args()
    build(args.folder, args.namespace_file.read_text().strip())
