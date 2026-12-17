"""Local, content-addressed releases. Keep frozen research inputs outside website files."""

import hashlib
import json
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Annotated, Literal

from pydantic import AwareDatetime, Field

from kenai_engine.models import Report
from kenai_engine.peninsula.context import Context, context
from kenai_engine.peninsula.evidence import SOURCES, Contract, Evidence, Receipt, in_window, project
from kenai_engine.peninsula.history import HistoricalExport
from kenai_engine.peninsula.official import OfficialChecks
from kenai_engine.peninsula.planning import Planning, planning
from kenai_engine.peninsula_context import ALASKA

POLICY = "peninsula-phase0-v1"


def digest(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def encode(value: dict) -> bytes:
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def producer_digests() -> dict[str, str]:
    package = Path(__file__).resolve().parents[1]
    sources = {str(p.relative_to(package)): digest(p.read_bytes()) for p in package.rglob("*.py")}
    settings = {
        p.name: digest(p.read_bytes())
        for p in Path("data/config").glob("*")
        if p.is_file() and p.suffix in {".csv", ".json"}
    }
    return {"python": digest(encode(sources)), "config": digest(encode(settings))}


Hash = Annotated[str, Field(pattern="^[a-f0-9]{64}$")]


class FrozenInput(Contract):
    producer: dict[Literal["python", "config"], Hash] = Field(min_length=2)
    issued_at: AwareDatetime
    synthetic: bool
    engine_version: str
    policy: Literal["peninsula-phase0-v1"] = POLICY
    receipts: list[Receipt]
    report: dict
    context_version: Literal["1.0.0"] | None = None
    planning_version: Literal["1.0.0"] | None = None
    history: list[HistoricalExport] | None = None
    official: OfficialChecks | None = None


def shadow(evidence: Evidence) -> dict:
    """Private day-ahead persistence benchmark. Never issued as a public forecast."""
    targets = []
    tomorrow = evidence.alaska_date + timedelta(days=1)
    for station in evidence.stations:
        if station.observation and in_window(station.station_id, tomorrow):
            targets.append(
                {
                    "target_day": tomorrow.isoformat(),
                    "station": station.station_id,
                    "run": station.run_id,
                    "observed_on": station.observation.day.isoformat(),
                    "fish_per_day": station.observation.daily_count,
                }
            )
    return {
        "model": "last-observation-v1",
        "mode": evidence.mode,
        "issued_at": evidence.issued_at.isoformat(),
        "targets": targets,
    }


def artifacts(frozen: FrozenInput) -> dict[str, bytes]:
    report = Report.model_validate(frozen.report)
    # V1 serializes generated_at as a date. Only the original producer knows the instant.
    if report.generated_at.date() != frozen.issued_at.date():
        raise ValueError("Inconsistent report date")
    if report.engine_version != frozen.engine_version:
        raise ValueError("Inconsistent engine version")
    report.generated_at = frozen.issued_at
    if frozen.context_version and not frozen.synthetic:
        for receipt in frozen.receipts:
            if receipt.source in SOURCES.values() and receipt.status == "ok":
                station = next(k for k, v in SOURCES.items() if v == receipt.source)
                if (
                    in_window(station, frozen.issued_at.astimezone(ALASKA).date())
                    and receipt.counts is None
                ):
                    raise ValueError("A research count requires an audited export")
    data = project(report, frozen.receipts, synthetic=frozen.synthetic)
    raw = encode(frozen.model_dump(mode="json", exclude_none=True))
    payload = encode(data.model_dump(mode="json"))
    Evidence.model_validate_json(payload)
    manifest = {
        "schema_version": data.schema_version,
        "policy": POLICY,
        "release_id": digest(raw),
        "engine_version": report.engine_version,
        "mode": data.mode,
        "issued_at": data.issued_at.isoformat(),
        "expires_at": data.expires_at.isoformat(),
        "file": "evidence.json",
        "sha256": digest(payload),
        "bytes": len(payload),
    }
    extra = {}
    if frozen.planning_version and not frozen.context_version:
        raise ValueError("Planning requires the context companion")
    if (frozen.history is None) != (frozen.planning_version is None):
        raise ValueError("History requires a matching planning version")
    if frozen.context_version:
        supplement = context(report, data, frozen.receipts, digest(raw))
        contents = encode(supplement.model_dump(mode="json"))
        extra["web/v1/context.json"] = contents
        manifest["context"] = {
            "file": "context.json",
            "schema_version": frozen.context_version,
            "bytes": len(contents),
            "sha256": digest(contents),
        }
        if frozen.planning_version:
            plan = planning(report, data, supplement, frozen.receipts, frozen.history or [])
            contents = encode(plan.model_dump(mode="json"))
            Planning.model_validate_json(contents)
            extra["web/v1/planning.json"] = contents
            manifest["planning"] = {
                "file": "planning.json",
                "schema_version": plan.schema_version,
                "bytes": len(contents),
                "sha256": digest(contents),
            }
    return {
        **extra,
        "input.json": raw,
        "shadow.json": encode(shadow(data)),
        "web/v1/manifest.json": encode(manifest),
        "web/v1/evidence.json": payload,
    }


def _verified_files(path: Path) -> tuple[dict[str, bytes], FrozenInput]:
    if path.is_symlink() or any(item.is_symlink() for item in path.rglob("*")):
        raise ValueError("Linked release files are not allowed")
    raw = (path / "input.json").read_bytes()
    if path.name != digest(raw):
        raise ValueError("Input digest differs from release ID")
    frozen = FrozenInput.model_validate_json(raw)
    expected = artifacts(frozen)
    files = {str(entry.relative_to(path)) for entry in path.rglob("*") if entry.is_file()}
    if files != expected.keys():
        raise ValueError("Missing or unexpected release files")
    for name, content in expected.items():
        item = path / name
        if item.read_bytes() != content:
            raise ValueError(f"Release mismatch in {name}")
    return expected, frozen


def _read(path: Path) -> tuple[Evidence, FrozenInput]:
    files, frozen = _verified_files(path)
    return Evidence.model_validate_json(files["web/v1/evidence.json"]), frozen


def verify(path: Path) -> Evidence:
    return _read(path)[0]


def planning_inputs(path: Path) -> tuple[Evidence, Context, Planning, FrozenInput]:
    files, frozen = _verified_files(path)
    if not frozen.planning_version:
        raise ValueError("This release predates the planning contract")
    return (
        Evidence.model_validate_json(files["web/v1/evidence.json"]),
        Context.model_validate_json(files["web/v1/context.json"]),
        Planning.model_validate_json(files["web/v1/planning.json"]),
        frozen,
    )


def archive(
    root: Path,
    report: Report,
    attempts: list[Receipt],
    *,
    synthetic: bool,
    history: list[HistoricalExport] | None = None,
    official: OfficialChecks | None = None,
) -> Path:
    frozen = FrozenInput(
        producer=producer_digests(),
        context_version="1.0.0",
        planning_version="1.0.0",
        history=sorted(history or [], key=lambda row: row.station),
        issued_at=report.generated_at,
        synthetic=synthetic,
        engine_version=report.engine_version,
        official=official,
        receipts=sorted(attempts, key=lambda row: row.source),
        report=report.model_dump(mode="json"),
    )
    files = artifacts(frozen)
    root.mkdir(parents=True, exist_ok=True)
    release = root / digest(files["input.json"])
    if not release.exists():
        with TemporaryDirectory(dir=root) as folder:
            stage = Path(folder) / release.name
            for name, content in files.items():
                item = stage / name
                item.parent.mkdir(parents=True, exist_ok=True)
                item.write_bytes(content)
            verify(stage)
            stage.rename(release)
    verify(release)
    return release


def reconcile(origin: Path, followups: list[Path]) -> dict:
    """Compare one frozen issue with subsequent dated observations, never pooled."""
    forecast = verify(origin)
    history = sorted(
        ((*_read(path), path.name) for path in set(followups)),
        key=lambda pair: (pair[0].issued_at, pair[2]),
    )
    return reconcile_verified(origin.name, forecast, history)


def reconcile_verified(
    origin_id: str, forecast: Evidence, history: list[tuple[Evidence, FrozenInput, str]]
) -> dict:
    """Evaluate verified, chronologically ordered inputs without repeating file reads."""
    for evidence, _, _ in history:
        if evidence.mode != forecast.mode or evidence.issued_at <= forecast.issued_at:
            raise ValueError("Expected later releases in the same mode")
    results = []
    for target in shadow(forecast)["targets"]:
        labels = []
        gaps = []
        target_day = date.fromisoformat(target["target_day"])
        for evidence, frozen, release in history:
            source = SOURCES[target["station"]]
            receipt = next((r for r in frozen.receipts if r.source == source), None)
            audit = receipt.counts if receipt else None
            if audit is not None:
                # A subsequent full export may revise a target that is no longer the latest.
                if receipt.status != "ok" or audit.station != target["station"]:
                    continue
                if audit.state == "conflicting":
                    gaps.append(release)
                if audit.state != "checked" or not audit.days:
                    continue
                if target_day in audit.days:
                    count = audit.days[target_day]
                    if count is None:
                        gaps.append(release)
                    else:
                        labels.append({"release": release, "count": count})
                elif labels and min(audit.days) <= target_day <= max(audit.days):
                    gaps.append(release)
                continue
            for station in evidence.stations:
                observation = station.observation
                if (
                    (station.station_id, station.run_id) == (target["station"], target["run"])
                    and observation
                    and observation.day == target_day
                ):
                    labels.append({"release": release, "count": observation.daily_count})
        values = {label["count"] for label in labels}
        state = "unmatched" if not values else "matched" if len(values) == 1 else "revised"
        if gaps:
            state = "needs_review"
        error = abs(values.pop() - target["fish_per_day"]) if state == "matched" else None
        results.append(
            {**target, "labels": labels, "gaps": gaps, "state": state, "absolute_error": error}
        )
    return {"origin": origin_id, "mode": forecast.mode, "results": results}
