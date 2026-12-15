"""Build an isolated, password-protected synthetic check. Never upload local releases."""

import argparse
import json
import re
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from cloudflare_trial import SITE, runtime

from kenai_engine.peninsula.__main__ import fixture
from kenai_engine.peninsula.archive import digest, encode, planning_inputs
from kenai_engine.peninsula.calendar import historical_series
from kenai_engine.peninsula.history import station_series
from kenai_engine.utils.time import utc_now

NAME = "kenai-scout-test"
LOCAL = "http://127.0.0.1:8788"


def test_pair() -> bytes:
    # No file, release path, API key or upstream source is accepted from the caller.
    with TemporaryDirectory() as tmp:
        data, context, plan, frozen = planning_inputs(fixture(Path(tmp), "summer"))
    if not frozen.synthetic or any(x.mode != "synthetic" for x in (data, context, plan)):
        raise ValueError("A generated scenario is required")
    series = historical_series(data, station_series(data, frozen.receipts, frozen.history or []))
    sample = {
        "mode": "synthetic",
        "alaska_date": data.alaska_date.isoformat(),
        "stations": [
            {
                "station_id": s.station_id,
                "daily_count": s.observation.daily_count,
                "day": s.observation.day.isoformat(),
            }
            for s in data.stations
        ],
    }
    rows = {
        key: {day.isoformat(): n for day, n in counts.items()} for key, counts in series.items()
    }
    # Limit the test session independently of the fixed example's historical dates.
    issued = int(utc_now().timestamp())
    release = digest(encode({"sample": sample, "series": rows, "issued": issued}))
    return encode(
        {
            "release": release,
            "mode": sample["mode"],
            "issued": issued,
            "deadline": issued + 86400,
            "alaska_date": sample["alaska_date"],
            "readings": json.dumps(
                {
                    "schema_version": "1.0.0",
                    "release": release,
                    "data": sample,
                    "criteria": {
                        "start": "2027-07-13",
                        "end": "2027-07-15",
                        "length_days": 3,
                        "minimum_count": 100,
                        "minimum_days": 2,
                        "unavailable": [],
                    },
                }
            ),
            "series": rows,
        }
    )


def build(folder: Path, *, namespace=None, subdomain=None):
    remote = namespace is not None or subdomain is not None
    if remote and not (
        re.fullmatch("[a-f0-9]{32}", namespace or "")
        and re.fullmatch("[a-z0-9][a-z0-9-]{0,61}[a-z0-9]", subdomain or "")
    ):
        raise ValueError("Provide a dedicated test namespace and workers.dev subdomain together")
    # Never reuse a directory that might contain local assets, secrets or another configuration.
    folder.mkdir(mode=0o700)
    pair = test_pair()
    config = runtime(folder, pair)
    config["vars"]["TEST_UNTIL"] = str(json.loads(pair)["deadline"])
    config["name"] = NAME
    config["workers_dev"] = remote
    config["vars"]["TEST_ORIGIN"] = f"https://{NAME}.{subdomain}.workers.dev" if remote else LOCAL
    config["kv_namespaces"][0]["id"] = namespace or "local"
    config["assets"].update(binding="ASSETS", run_worker_first=True)
    config["observability"] = {"enabled": False}
    shutil.copyfile(SITE / "cloudflare/entry.py", folder / "src/api.py")
    shutil.copyfile(SITE / "cloudflare/restricted.py", folder / "src/entry.py")
    assets = folder / "assets"
    assets.mkdir()
    for name in ("index.html", "check.mjs", "sample.mjs"):
        shutil.copyfile(SITE / "cloudflare" / name, assets / name)
    shutil.copyfile(SITE / "src/contract.mjs", assets / "contract.mjs")
    (assets / "_headers").write_text(
        "/*\n  Cache-Control: no-store\n  Referrer-Policy: no-referrer\n"
        "  X-Robots-Tag: noindex, nofollow\n  X-Content-Type-Options: nosniff\n"
        "  Content-Security-Policy: default-src 'none'; script-src 'self'; connect-src 'self'; "
        "style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'\n"
    )
    (folder / "issue.json").write_bytes(pair)
    (folder / "wrangler.jsonc").write_text(json.dumps(config))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--namespace")
    parser.add_argument("--subdomain")
    args = parser.parse_args()
    build(args.folder, namespace=args.namespace, subdomain=args.subdomain)
