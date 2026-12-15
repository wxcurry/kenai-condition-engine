import json
import shutil

import pytest

from kenai_engine.peninsula.__main__ import SCENARIOS, handoff
from kenai_engine.peninsula.archive import digest, encode
from kenai_engine.peninsula.inspect_handoff import inspect_handoff


def test_read_only_restore_checks_every_byte(tmp_path):
    original = handoff(tmp_path)
    copy = shutil.copytree(original, tmp_path / "restore")
    result = inspect_handoff(copy, original.name)
    assert set(result["releases"]) == set(SCENARIOS)
    assert result["bytes"] > 0
    with pytest.raises(ValueError, match="trusted"):
        inspect_handoff(copy, "0" * 64)
    linked = copy / "extra"
    linked.symlink_to(original)
    with pytest.raises(ValueError, match="Linked"):
        inspect_handoff(copy, original.name)
    linked.unlink()
    broken = copy / "summer/context.json"
    broken.write_bytes((copy / "winter/context.json").read_bytes())
    with pytest.raises(ValueError, match="trusted"):
        inspect_handoff(copy, original.name)
    assert broken.read_bytes() == (original / "winter/context.json").read_bytes()


def test_mixed_plan_rejected_even_when_checksums_are_recomputed(tmp_path):
    root = handoff(tmp_path)
    payload = (root / "winter/planning.json").read_bytes()
    (root / "summer/planning.json").write_bytes(payload)
    manifest = root / "summer/manifest.json"
    metadata = json.loads(manifest.read_bytes())
    metadata["planning"].update(sha256=digest(payload), bytes=len(payload))
    manifest.write_bytes(encode(metadata))
    new_id = digest(
        encode(
            {
                p.relative_to(root).as_posix(): digest(p.read_bytes())
                for p in root.rglob("*")
                if p.is_file()
            }
        )
    )
    with pytest.raises(ValueError, match="Mixed planning"):
        inspect_handoff(root, new_id)
