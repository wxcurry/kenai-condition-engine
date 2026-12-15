"""Cross-check the planner's offline test cases against the engine without rewriting pins."""

import json
from pathlib import Path

from kenai_engine.peninsula.__main__ import SCENARIOS, handoff
from kenai_engine.peninsula.archive import digest, encode
from kenai_engine.peninsula.effort import PracticeLog
from kenai_engine.peninsula.inspect_handoff import inspect_handoff

WEBSITE = Path(__file__).resolve().parents[1] / "website"


def test_planner_matches_engine_examples(tmp_path):
    expected = handoff(tmp_path)
    actual = WEBSITE / "fixtures"
    tree = {
        file.relative_to(actual).as_posix(): digest(file.read_bytes())
        for file in actual.rglob("*")
        if file.is_file() and not file.is_symlink()
    }
    assert set(tree) == {
        p.relative_to(expected).as_posix() for p in expected.rglob("*") if p.is_file()
    }
    # Browser pins establish identity. Check internal consistency independently here.
    deployed = inspect_handoff(actual, digest(encode(tree)))
    generated = inspect_handoff(expected, expected.name)
    for scenario in SCENARIOS:
        for name in ("evidence.json", "context.json", "planning.json"):
            path = Path(scenario) / name
            # Producer hashes also change after unrelated Python edits.
            old = (
                (actual / path)
                .read_text()
                .replace(deployed["releases"][scenario], generated["releases"][scenario])
            )
            assert json.loads(old) == json.loads((expected / path).read_bytes()), path


def test_printable_practice_exercise_matches_effort_contract():
    sample = PracticeLog.model_validate_json((WEBSITE / "src/practice.json").read_bytes())
    assert sample.outcome == "fished" and sample.landed == 0
