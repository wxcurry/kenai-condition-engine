"""Verify a staged website copy against the trusted engine handoff ID, read-only."""

import argparse
import json
from datetime import datetime
from pathlib import Path

from kenai_engine.peninsula.archive import digest, encode
from kenai_engine.peninsula.changes import _validate_pair, compare_releases
from kenai_engine.peninsula.context import Context
from kenai_engine.peninsula.evidence import Evidence
from kenai_engine.peninsula.planning import Planning


def inspect_handoff(root: Path, trusted_id: str) -> dict:
    """Check the complete tree before parsing any file or following a descriptor."""
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Expected an ordinary handoff directory")
    files = {}
    directories = set()
    for entry in root.rglob("*"):
        name = entry.relative_to(root).as_posix()
        if entry.is_symlink():
            raise ValueError("Linked handoff entry")
        if entry.is_dir():
            directories.add(name)
        elif entry.is_file():
            files[name] = entry.read_bytes()
        else:
            raise ValueError("Unexpected handoff entry")
    if directories != {str(p) for name in files for p in Path(name).parents if p != Path(".")}:
        raise ValueError("Empty handoff directory")
    identity = digest(encode({name: digest(raw) for name, raw in files.items()}))
    if identity != trusted_id:
        raise ValueError("Staged files differ from trusted handoff")

    releases = {}
    pairs = {}
    for path in sorted(files):
        if not path.endswith("/manifest.json"):
            continue
        scenario = path.removesuffix("/manifest.json")
        manifest = json.loads(files[path])
        if manifest.get("mode") != "synthetic" or manifest.get("file") != "evidence.json":
            raise ValueError("Unsupported handoff manifest")
        for descriptor in [
            manifest,
            *(v for v in manifest.values() if isinstance(v, dict) and "file" in v),
        ]:
            filename = descriptor["file"]
            if Path(filename).name != filename:
                raise ValueError("Unexpected shard path")
            payload = files.get(f"{scenario}/{filename}")
            if (
                payload is None
                or len(payload) != descriptor["bytes"]
                or digest(payload) != descriptor["sha256"]
            ):
                raise ValueError("Mismatched handoff payload")
        data = Evidence.model_validate_json(files[f"{scenario}/evidence.json"])
        context = Context.model_validate_json(files[f"{scenario}/context.json"])
        if (
            context.mode != "synthetic"
            or data.mode != "synthetic"
            or context.release_id != manifest["release_id"]
            or manifest["context"]["file"] != "context.json"
            or manifest["context"]["schema_version"] != context.schema_version
            or manifest["schema_version"] != data.schema_version
            or datetime.fromisoformat(manifest["issued_at"]) != data.issued_at
            or datetime.fromisoformat(manifest["expires_at"]) != data.expires_at
            or context.issued_at != data.issued_at
            or context.expires_at != data.expires_at
            or len(context.priority_notices) != data.notice_count
        ):
            raise ValueError("Mixed release")
        _validate_pair(data, context)
        if "planning" in manifest:
            plan = Planning.model_validate_json(files[f"{scenario}/planning.json"])
            if (
                manifest["planning"]["file"] != "planning.json"
                or manifest["planning"]["schema_version"] != plan.schema_version
                or plan.mode != data.mode
                or plan.release_id != context.release_id
                or plan.issued_at != data.issued_at
                or plan.expires_at != data.expires_at
                or plan.alaska_date != data.alaska_date
                or {(s.station_id, s.run_id) for s in plan.calendar.stations}
                != {(s.station_id, s.run_id) for s in data.stations}
                or not plan.conditions.navigation.keys()
                <= {p.id for p in data.places if p.kind == "navigation_only"}
            ):
                raise ValueError("Mixed planning release")
        pairs[scenario] = data, context
        releases[scenario] = context.release_id
    if "pilot.json" in files:
        expected = {
            name: {"sha256": digest(raw), "bytes": len(raw)}
            for name, raw in files.items()
            if name != "pilot.json"
        }
        if json.loads(files["pilot.json"]) != {
            "mode": "synthetic",
            "schema_version": "1.0.0",
            "files": expected,
        }:
            raise ValueError("Mismatched pilot index")
        delta = compare_releases(*pairs["summer"], *pairs["advisory"])
        if files.get("summer-to-advisory.json") != encode(delta.model_dump(mode="json")):
            raise ValueError("Mismatched advisory comparison")
    if not releases:
        raise ValueError("No synthetic manifests")
    return {
        "bundle": identity,
        "files": len(files),
        "bytes": sum(map(len, files.values())),
        "releases": releases,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("trusted_id")
    args = parser.parse_args()
    print(json.dumps(inspect_handoff(args.directory, args.trusted_id), indent=2))
