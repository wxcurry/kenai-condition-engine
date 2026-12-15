"""Stage one replay-verified issue in a disposable, local Wrangler sandbox."""

import argparse
import contextlib
import json
import os
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from live import ASSETS, SITE, Feed

from kenai_engine.peninsula.archive import digest
from kenai_engine.peninsula.calendar import historical_series
from kenai_engine.peninsula.history import station_series

WRANGLER = ["npx", "--yes", "wrangler@4.173.1"]
MODULES = (
    "seasonal_sources.py",
    "peninsula/base.py",
    "peninsula/monitoring.py",
    "peninsula/windows.py",
)


def stage(folder: Path, feed: Feed) -> None:
    data, context, _, frozen = feed.issue
    series = historical_series(data, station_series(data, frozen.receipts, frozen.history or []))
    pair = json.dumps(
        {
            "mode": data.mode,
            "release": context.release_id,
            "issued": data.issued_at.timestamp(),
            "deadline": feed.deadline(feed.issue).timestamp(),
            "alaska_date": data.alaska_date.isoformat(),
            "readings": feed.payload.decode(),
            "series": {
                key: {day.isoformat(): n for day, n in rows.items()} for key, rows in series.items()
            },
        }
    ).encode()
    (folder / "issue.json").write_bytes(pair)
    for asset in set(ASSETS.values()):
        src = SITE / asset
        if not src.resolve().is_relative_to(SITE):
            raise ValueError("Asset outside the website")
        dest = folder / "assets" / asset
        dest.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(src, dest)
    (folder / "assets/_headers").write_text(
        "/*\n  Referrer-Policy: no-referrer\n  X-Content-Type-Options: nosniff\n"
        "  Cross-Origin-Resource-Policy: same-origin\n  Cache-Control: no-store\n"
        "  Content-Security-Policy: default-src 'self'; style-src 'self' 'unsafe-inline'; "
        "object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'\n"
    )
    config = runtime(folder, pair)
    shutil.copyfile(SITE / "cloudflare/entry.py", folder / "src/entry.py")
    (folder / "wrangler.jsonc").write_text(json.dumps(config))


def runtime(folder: Path, pair: bytes) -> dict:
    """Copy only the pure comparison dependencies into a new Worker package."""
    for module in MODULES:
        dest = folder / "src/kenai_engine" / module
        dest.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(SITE.parent / "src/kenai_engine" / module, dest)
    (folder / "pyproject.toml").write_text(
        '[project]\nname="kenai-scout-trial"\nversion="0.0.1"\n'
        'requires-python=">=3.12"\ndependencies=["pydantic>=2.7"]\n'
    )
    return {
        "name": "kenai-scout-local",
        "main": "src/entry.py",
        "compatibility_date": "2025-10-01",
        "compatibility_flags": ["python_workers"],
        "workers_dev": False,
        "preview_urls": False,
        "assets": {"directory": "./assets"},
        "kv_namespaces": [{"binding": "RELEASES", "id": "local"}],
        "vars": {"PAIR_SHA256": digest(pair)},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", required=True, type=Path)
    args = parser.parse_args()
    with TemporaryDirectory(prefix="scout-") as tmp:
        stage(Path(tmp), Feed(release=args.release))

        def run(command):
            subprocess.run(
                command,
                check=True,
                cwd=tmp,
                env={
                    **os.environ,
                    "WRANGLER_SEND_METRICS": "false",
                    "WRANGLER_LOG": "error",
                },
            )

        run(["uvx", "--from", "workers-py==1.17.10", "pywrangler", "sync"])
        run(
            [
                *WRANGLER,
                "kv",
                "key",
                "put",
                "current",
                "--binding",
                "RELEASES",
                "--path",
                "issue.json",
                "--local",
            ]
        )
        print("Starting local Kenai Scout trial at http://127.0.0.1:8787/", flush=True)
        run(
            [
                *WRANGLER,
                "dev",
                "--local",
                "--ip",
                "127.0.0.1",
                "--port",
                "8787",
                "--show-interactive-dev-session=false",
            ]
        )


if __name__ == "__main__":
    with contextlib.suppress(KeyboardInterrupt):
        main()
