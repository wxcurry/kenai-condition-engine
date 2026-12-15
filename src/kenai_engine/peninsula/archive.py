"""Local, content-addressed releases. Keep frozen research inputs outside website files."""

import hashlib
import json
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Annotated, Literal

from pydantic import AwareDatetime, Field

from kenai_engine.models import Report
from kenai_engine.peninsula.evidence import Contract, Evidence, Receipt, in_window, project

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
    data = project(report, frozen.receipts, synthetic=frozen.synthetic)
    raw = encode(frozen.model_dump(mode="json"))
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
    return {
        "input.json": raw,
        "shadow.json": encode(shadow(data)),
        "web/v1/manifest.json": encode(manifest),
        "web/v1/evidence.json": payload,
    }


def verify(path: Path) -> Evidence:
    if path.is_symlink() or any(item.is_symlink() for item in path.rglob("*")):
        raise ValueError("Linked release files are not allowed")
    raw = (path / "input.json").read_bytes()
    if path.name != digest(raw):
        raise ValueError("Input digest differs from release ID")
    expected = artifacts(FrozenInput.model_validate_json(raw))
    files = {str(entry.relative_to(path)) for entry in path.rglob("*") if entry.is_file()}
    if files != expected.keys():
        raise ValueError("Missing or unexpected release files")
    for name, content in expected.items():
        item = path / name
        if item.read_bytes() != content:
            raise ValueError(f"Release mismatch in {name}")
    return Evidence.model_validate_json(expected["web/v1/evidence.json"])


def archive(root: Path, report: Report, attempts: list[Receipt], *, synthetic: bool) -> Path:
    frozen = FrozenInput(
        producer=producer_digests(),
        issued_at=report.generated_at,
        synthetic=synthetic,
        engine_version=report.engine_version,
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
        ((verify(path), path.name) for path in set(followups)),
        key=lambda pair: (pair[0].issued_at, pair[1]),
    )
    for evidence, _ in history:
        if evidence.mode != forecast.mode or evidence.issued_at <= forecast.issued_at:
            raise ValueError("Expected later releases in the same mode")
    results = []
    for target in shadow(forecast)["targets"]:
        labels = []
        for evidence, release in history:
            for station in evidence.stations:
                observation = station.observation
                if (
                    (station.station_id, station.run_id) == (target["station"], target["run"])
                    and observation
                    and observation.day.isoformat() == target["target_day"]
                ):
                    labels.append({"release": release, "count": observation.daily_count})
        values = {label["count"] for label in labels}
        state = "unmatched" if not values else "matched" if len(values) == 1 else "revised"
        error = abs(values.pop() - target["fish_per_day"]) if state == "matched" else None
        results.append({**target, "labels": labels, "state": state, "absolute_error": error})
    return {"origin": origin.name, "mode": forecast.mode, "results": results}
