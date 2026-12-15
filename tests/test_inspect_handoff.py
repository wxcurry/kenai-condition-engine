import shutil

import pytest

from kenai_engine.peninsula.__main__ import SCENARIOS, handoff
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
