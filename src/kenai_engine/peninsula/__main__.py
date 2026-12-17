"""Build isolated research captures and reproducible synthetic contract fixtures."""

import argparse
import json
import sys
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from kenai_engine import cli
from kenai_engine.config import Settings
from kenai_engine.db import connect
from kenai_engine.models import (
    Alert,
    FishCount,
    KasilofContext,
    PierTides,
    Regulation,
    SpotWeatherCheck,
    SpotWeatherNotice,
    TidePrediction,
)
from kenai_engine.peninsula.archive import (
    archive,
    digest,
    encode,
    planning_inputs,
    reconcile,
    verify,
)
from kenai_engine.peninsula.calendar import VacationComparison, VacationRequest, compare_dates
from kenai_engine.peninsula.changes import ChangeSet, compare_releases
from kenai_engine.peninsula.context import Context
from kenai_engine.peninsula.counts import CountAudit
from kenai_engine.peninsula.effort import PracticeLog
from kenai_engine.peninsula.evidence import KASILOF, KENAI, Evidence, Receipt, receipts
from kenai_engine.peninsula.history import (
    HistoricalExport,
    collect_history,
    prior_years,
    station_series,
)
from kenai_engine.peninsula.official import OfficialChecks
from kenai_engine.peninsula.planning import Planning
from kenai_engine.peninsula.preferences import PersonalRequest, personalize
from kenai_engine.peninsula.trips import TripDecision, TripRequest, plan_trip
from kenai_engine.report_builder import build_condition_report
from kenai_engine.sources.kasilof import KasilofGaugeAdapter

ROOT = Path("data/reports/peninsula")
SCENARIOS = ("summer", "winter", "outage", "advisory")


def _demo_history(now: datetime) -> list[HistoricalExport]:
    exports = []
    for station in ("40", "41"):
        # Only a short sample. One incomplete year demonstrates the denominator.
        days = {
            date(year, 7, day): (day - 10) * (year - 2020) * (4 if station == "40" else 5)
            for year in prior_years(now.year)
            for day in range(12, 21)
        }
        days[date(now.year - 2, 7, 16)] = None
        exports.append(
            HistoricalExport(
                mode="synthetic",
                as_of=now,
                station=station,
                sha256=None,
                audit=CountAudit(station=station, state="checked", rows=len(days), days=days),
            )
        )
    return exports


def fixture(root: Path, scenario: str) -> Path:
    if scenario not in SCENARIOS:
        raise ValueError("Unknown synthetic fixture")
    winter = scenario == "winter"
    now = datetime(2026, 12 if winter else 7, 17, 19 if scenario == "advisory" else 18, tzinfo=UTC)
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
    alerts = []
    orders = []
    if scenario == "advisory":
        alerts.append(
            Alert(
                title="Example weather warning",
                severity="warning",
                source="nws",
                summary="Synthetic example. Verify the affected area.",
                weather_hazard=True,
                effective=now.isoformat(),
                expires=(now + timedelta(hours=2)).isoformat(),
            )
        )
        orders.append(
            Regulation(
                title="Example order awaiting review",
                status="unknown",
                manual_review_required=True,
                summary="Synthetic example with unresolved boundaries.",
                content_type="pdf",
                source_url="https://www.adfg.alaska.gov/sf/EONR/",
            )
        )
    report = build_condition_report(
        now,
        fish_counts=history,
        fish_history=history,
        regulations=orders,
        alerts=alerts,
    )
    if scenario == "advisory":
        report.spot_rules.unresolved_orders = orders
        park = next(loc for loc in report.locations if loc.id == "soldotna_creek_park")
        park.nws_check = SpotWeatherCheck(
            point=f"{park.lat},{park.lon}",
            checked_at=now,
            verified=False,
            notices=[SpotWeatherNotice(title=alerts[0].title, status="needs_review")],
            reason="Synthetic point check incomplete.",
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
                counts=CountAudit(
                    station="40" if name == KENAI else "41",
                    state="checked",
                    rows=len(history) if name == KENAI else 1,
                    days={r.observation_date: r.daily_count for r in history}
                    if name == KENAI
                    else {now.date() - timedelta(days=1): 0},
                )
                if scenario == "advisory" or name == KENAI
                else None,
            )
            for name in (KENAI, KASILOF)
        ]
    )
    if winter:
        source = KasilofGaugeAdapter.source_name
        for name in (source, "usgs", "noaa_tides"):
            attempts.append(
                Receipt(
                    source=name,
                    fetched_at=now,
                    status="ok",
                    sha256=digest(f"winter-{name}".encode()),
                )
            )
        observed = now - timedelta(minutes=30)
        report.kasilof_context = KasilofContext(gage_height_ft=3.1, stage_observed_at=observed)
        place = next(loc for loc in report.locations if loc.id == "soldotna")
        place.water.update(gage_height_ft=2.0, stage_observed_at=observed.isoformat())
        report.lower_kenai_tides = PierTides(
            next_high=TidePrediction(
                predicted_at=now + timedelta(hours=1), height_ft=12, tide_type="H"
            ),
            next_low=TidePrediction(
                predicted_at=now + timedelta(hours=7), height_ft=2, tide_type="L"
            ),
        )
    return archive(root, report, attempts, synthetic=True, history=_demo_history(now))


def collect(
    root: Path, *, only: frozenset[str] | None = None, official: OfficialChecks | None = None
) -> Path:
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
        if only is None:
            cli.fetch(settings)
        else:
            cli.fetch(settings, only=only)
        cli.normalize(settings)
        history = collect_history(settings)
        report = cli.build_report(settings)
        with connect(settings.db_path) as connection:
            attempts = receipts(connection)
        return archive(root, report, attempts, synthetic=False, history=history, official=official)


def handoff(root: Path) -> Path:
    """Stage verified synthetic fixtures only. Never copy a caller-provided archive."""
    releases = {name: fixture(root, name) for name in SCENARIOS}
    bundle = {}
    for name, release in releases.items():
        if verify(release).mode != "synthetic":
            raise ValueError("Only synthetic examples may be exported")
        for file in ("manifest.json", "evidence.json", "context.json", "planning.json"):
            bundle[f"{name}/{file}"] = (release / "web/v1" / file).read_bytes()
    schemas = {
        "context": Context,
        "evidence": Evidence,
        "planning": Planning,
        "changes": ChangeSet,
        "practice-log": PracticeLog,
        "trip-request": TripRequest,
        "trip-decision": TripDecision,
        "vacation-request": VacationRequest,
        "vacation-comparison": VacationComparison,
    }
    for name, schema in schemas.items():
        bundle[f"{name}.schema.json"] = encode(schema.model_json_schema())
    bundle["summer-to-advisory.json"] = encode(
        changes(releases["summer"], releases["advisory"]).model_dump(mode="json")
    )
    bundle["pilot.json"] = encode(
        {
            "schema_version": "1.0.0",
            "mode": "synthetic",
            "files": {
                name: {"sha256": digest(raw), "bytes": len(raw)} for name, raw in bundle.items()
            },
        }
    )
    identity = digest(encode({key: digest(value) for key, value in bundle.items()}))
    target = root / "handoff" / identity
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        with TemporaryDirectory(dir=target.parent) as tmp:
            stage = Path(tmp) / identity
            for name, content in bundle.items():
                file = stage / name
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_bytes(content)
            stage.rename(target)
    actual = {
        str(item.relative_to(target)): item.read_bytes()
        for item in target.rglob("*")
        if item.is_file() and not item.is_symlink()
    }
    if target.is_symlink() or actual != bundle or any(p.is_symlink() for p in target.rglob("*")):
        raise ValueError("Damaged synthetic handoff")
    return target


def changes(before: Path, after: Path) -> ChangeSet:
    first, first_context, first_plan, _ = planning_inputs(before)
    second, second_context, second_plan, _ = planning_inputs(after)
    return compare_releases(
        first, first_context, second, second_context, plans=(first_plan, second_plan)
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("collect", help="Use current adapters in an isolated local build")
    commands.add_parser("handoff", help="Stage only verified website examples and schema")
    commands.add_parser("fixture").add_argument("scenario", choices=SCENARIOS)
    commands.add_parser("verify").add_argument("release", type=Path)
    compare = commands.add_parser("reconcile", help="Check private day-ahead targets")
    compare.add_argument("origin", type=Path)
    compare.add_argument("followups", type=Path, nargs="+")
    for command in ("plan", "personalize", "vacation"):
        request = commands.add_parser(command, help="Read a private JSON request from stdin")
        request.add_argument("release", type=Path)
    diff = commands.add_parser("changes", help="Compare two complete local planning releases")
    diff.add_argument("before", type=Path)
    diff.add_argument("after", type=Path)
    args = parser.parse_args()
    if args.command == "verify":
        print(verify(args.release).model_dump_json(indent=2))
    elif args.command in ("plan", "personalize", "vacation"):
        data, context, _, frozen = planning_inputs(args.release)
        raw = sys.stdin.buffer.read(65537)
        if len(raw) > 65536:
            parser.error("Request exceeds 64 KiB")
        try:
            if args.command == "plan":
                request = TripRequest.model_validate_json(raw)
                result = plan_trip(request, data, context)
            elif args.command == "personalize":
                result = personalize(PersonalRequest.model_validate_json(raw), data, context)
            else:
                request = VacationRequest.model_validate_json(raw)
                series = station_series(data, frozen.receipts, frozen.history or [])
                result = compare_dates(request, data, series)
        except ValueError:
            parser.error("Invalid request. Check the schema, dates and Alaska clock times.")
        print(result.model_dump_json(indent=2))
    elif args.command == "changes":
        print(changes(args.before, args.after).model_dump_json(indent=2))
    elif args.command == "reconcile":
        print(
            json.dumps(
                reconcile(args.origin, args.followups),
                indent=2,
            )
        )
    elif args.command == "handoff":
        print(handoff(ROOT))
    elif args.command == "fixture":
        print(fixture(ROOT, args.scenario))
    else:
        print(collect(ROOT))


if __name__ == "__main__":
    main()
