"""The hosted planner has a distinct projection. No test or private release is publishable."""

import json
from datetime import UTC, datetime, timedelta

import pytest

from kenai_engine.models import Report
from kenai_engine.peninsula.__main__ import fixture
from kenai_engine.peninsula.archive import archive, planning_inputs
from kenai_engine.peninsula.public import ALLOWED, encode, export, validate
from kenai_engine.report_builder import build_condition_report


def test_restricted_public_projection(tmp_path):
    sample = fixture(tmp_path, "winter")
    _, _, _, frozen = planning_inputs(sample)
    with pytest.raises(ValueError, match="real source"):
        export(sample)
    report = Report.model_validate(frozen.report)
    report.generated_at = frozen.issued_at
    extra = frozen.receipts[0].model_copy(update={"source": "unapproved"})
    mixed = archive(tmp_path, report, [*frozen.receipts, extra], synthetic=False)
    with pytest.raises(ValueError, match="approved sources"):
        export(mixed)


def test_public_partial_is_replay_bound_and_expiring(tmp_path):
    sample = fixture(tmp_path, "winter")
    _, _, _, frozen = planning_inputs(sample)
    now = frozen.issued_at
    report = build_condition_report(now, fish_counts=[], alerts=[], regulations=[])
    report.spot_rules = None
    approved = [x for x in frozen.receipts if x.source in ALLOWED and not x.counts]
    path = archive(tmp_path, report, approved, synthetic=False)
    raw = export(path)
    validate(path, raw, now)
    pair = json.loads(raw)
    readings = pair["readings"]
    assert readings["schema_version"] == "2.0.0" and readings["data"]["mode"] == "public"
    assert readings["context"]["unresolved_orders"] is None
    assert readings["context"]["point_checks"] and not any(
        readings["context"]["point_checks"].values()
    )
    assert set(pair["series"]) == {"40", "41"}
    assert all(row["observation"] is None for row in readings["data"]["stations"])
    for bad in (now - timedelta(seconds=1), datetime.fromtimestamp(pair["deadline"], UTC)):
        with pytest.raises(ValueError, match="validity interval"):
            validate(path, raw, bad)
    for altered in (
        dict(pair, archive="hidden"),
        dict(pair, release="0" * 64),
        dict(pair, series={}),
    ):
        with pytest.raises(ValueError, match="replay"):
            validate(path, encode(altered), now)


def test_ingress_matches_browser_and_refuses_other_contracts(tmp_path):
    import subprocess

    _, _, _, frozen = planning_inputs(fixture(tmp_path, "winter"))
    report = Report.model_validate(frozen.report)
    report.generated_at = frozen.issued_at
    path = archive(tmp_path, report, frozen.receipts, synthetic=False)
    raw = export(path)
    script = """
    import {validatePair} from './website/cloudflare/publish.mjs'
    import {validateLive} from './website/src/contract.mjs'
    import {readFileSync} from 'node:fs'
    import assert from 'node:assert/strict'
    const pair = JSON.parse(readFileSync(0))
    const now = pair.issued*1000
    validatePair(pair,now)
    assert.throws(()=>validateLive(pair.readings,now))
    assert.throws(()=>validatePair(pair,pair.deadline*1000))
    for (const change of [
      p=>p.readings.data.mode='local_research',
      p=>p.readings.schema_version='1.0.0',
      p=>p.readings.context.sources[0].source='other',
      p=>p.readings.context.archive='private',
      p=>p.readings.planning.presets[0].request.origin='user input',
      p=>p.series['40']['2026-12-17']=10,
      p=>p.release='0'.repeat(64),
      p=>p.deadline++
    ]) {
      const copy=structuredClone(pair)
      change(copy)
      assert.throws(()=>validatePair(copy,now))
    }
    """
    subprocess.run(["node", "--input-type=module", "-e", script], input=raw, check=True)
