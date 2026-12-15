"""Build isolated research captures and reproducible synthetic contract fixtures."""

import argparse
import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from kenai_engine import cli
from kenai_engine.config import Settings
from kenai_engine.db import connect
from kenai_engine.models import FishCount, KasilofContext
from kenai_engine.peninsula.archive import archive, digest, reconcile, verify
from kenai_engine.peninsula.evidence import KASILOF, KENAI, Receipt, receipts
from kenai_engine.report_builder import build_condition_report

ROOT = Path("data/reports/peninsula")


def fixture(root: Path, scenario: str) -> Path:
    winter = scenario == "winter"
    now = datetime(2026, 12 if winter else 7, 17, 18, tzinfo=UTC)
    history = (
        []
        if winter
        else [
            FishCount(
                species="Sockeye",
                location="Kenai River",
                count=n,
                daily_count=n,
                observation_date=now.date() - timedelta(days=i),
                count_location_id="40",
                species_id="420",
                method="sonar",
            )
            for i, n in enumerate([150, 140, 130, 100, 100, 100])
        ]
    )
    report = build_condition_report(
        now,
        fish_counts=history,
        fish_history=history,
        regulations=[],
        alerts=[],
    )
    failed = scenario == "outage"
    report.kasilof_context = (
        KasilofContext()
        if winter or failed
        else KasilofContext(
            sockeye_daily_count=0,
            sockeye_observed_on=now.date() - timedelta(days=1),
        )
    )
    attempts = (
        []
        if winter
        else [
            Receipt(
                source=name,
                fetched_at=now,
                sha256=digest(f"{name}-{scenario}".encode()),
                status="error" if failed and name == KASILOF else "ok",
            )
            for name in (KENAI, KASILOF)
        ]
    )
    return archive(root, report, attempts, synthetic=True)


def collect(root: Path) -> Path:
    # A cold build avoids stale normalized rows and never writes to the Pages tree.
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        settings = replace(
            Settings.from_env(),
            db_path=folder / "cold.sqlite3",
            raw_dir=folder / "raw",
            public_dir=folder / "public",
            output_dir=folder / "reports",
        )
        cli.fetch(settings)
        cli.normalize(settings)
        report = cli.build_report(settings)
        with connect(settings.db_path) as connection:
            attempts = receipts(connection)
        return archive(root, report, attempts, synthetic=False)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("collect", help="Use current adapters in an isolated local build")
    commands.add_parser("fixture").add_argument("scenario", choices=["winter", "summer", "outage"])
    commands.add_parser("verify").add_argument("release", type=Path)
    compare = commands.add_parser("reconcile", help="Check private day-ahead targets")
    compare.add_argument("origin", type=Path)
    compare.add_argument("followups", type=Path, nargs="+")
    args = parser.parse_args()
    if args.command == "verify":
        print(verify(args.release).model_dump_json(indent=2))
    elif args.command == "reconcile":
        print(
            json.dumps(
                reconcile(args.origin, args.followups),
                indent=2,
            )
        )
    elif args.command == "fixture":
        print(fixture(ROOT, args.scenario))
    else:
        print(collect(ROOT))


if __name__ == "__main__":
    main()
