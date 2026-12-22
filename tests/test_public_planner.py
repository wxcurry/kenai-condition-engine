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
    import publisher, {validatePair} from './website/cloudflare/publish.mjs'
    import {timingSafeEqual,randomBytes,createHash} from 'node:crypto'
    import {validateLive} from './website/src/contract.mjs'
    import {readFileSync} from 'node:fs'
    import assert from 'node:assert/strict'
    const pair = JSON.parse(readFileSync(0))
    const now = pair.issued*1000
    validatePair(pair,now)

    // Simulate the one serialized writer, with a late job and a corrupt predecessor.
    Date.now = ()=>now
    Object.defineProperty(crypto.subtle,"timingSafeEqual",{value:timingSafeEqual})
    const values = new Map()
    const env = {
      UPLOAD_URL:"https://publisher.invalid/current",
      PUBLISH_TOKEN:randomBytes(32).toString("hex"),
      RELEASES:{
        getWithMetadata:async key=>values.get(key) ?? {value:null,metadata:null},
        put:async (key,value,options)=>values.set(key,{value,...options})
      }
    }
    const upload = async ()=>{
      const body = JSON.stringify(pair)
      const request = new Request(env.UPLOAD_URL,{method:"PUT",body,
        headers:{"Authorization":"Bearer "+env.PUBLISH_TOKEN,
                 "Content-Length":String(Buffer.byteLength(body))}})
      return (await publisher.fetch(request,env)).status
    }
    assert.equal(await upload(),204)
    const accepted=values.get("current")
    assert.equal(accepted.expiration,Math.ceil(pair.deadline))
    assert.equal(await upload(),204)
    assert.equal(values.get("current"),accepted)
    values.set("current",{...accepted, value:"corrupt"})
    assert.equal(await upload(),409)
    values.set("current",{...accepted,metadata:{...accepted.metadata,sha256:"other",issued:pair.issued+1}})
    assert.equal(await upload(),409)
    const prior = JSON.stringify({...pair,issued:pair.issued-1,deadline:pair.deadline-1})
    const metadata = {issued:pair.issued-1, deadline:pair.deadline-1,
      sha256:createHash("sha256").update(prior).digest("hex")}
    values.set("current",{value:prior+" ",metadata})
    assert.equal(await upload(),204)
    assert.equal(values.has("previous"),false)
    values.set("current",{value:prior,metadata})
    assert.equal(await upload(),204)
    assert.equal(values.get("previous").expiration,accepted.expiration-1)
    assert.equal(values.get("previous").value,prior)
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


def test_release_confirmation_retries_reads_only(monkeypatch, tmp_path):
    import hashlib
    from pathlib import Path
    from runpy import run_path

    import httpx

    job = run_path(str(Path(__file__).resolve().parents[1] / ".github/scripts/publish-planner.py"))
    raw = b"one issue"
    methods = []
    statuses = iter((204, 503, 412, 204))

    def handle(request):
        methods.append(request.method)
        if request.method == "HEAD":
            assert request.headers["If-Match"] == '"' + hashlib.sha256(raw).hexdigest() + '"'
            assert not request.content
        else:
            assert request.content == raw
        return httpx.Response(next(statuses))

    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        job["publish"](client, raw, sleep=lambda _: None)
        assert methods == ["PUT", "HEAD", "HEAD", "HEAD"]
        for responses, message in (
            (iter([409]), "Publication failed"),
            (iter([204, 403]), "readback failed"),
            (iter([204] + [412] * 6), "readback failed"),
        ):
            statuses = responses
            methods.clear()
            with pytest.raises(RuntimeError, match=message):
                job["publish"](client, raw, sleep=lambda _: None)
            assert methods.count("PUT") == 1

    summary = tmp_path / "summary"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    issue = {
        "release": "a" * 64,
        "deadline": datetime.now(UTC).timestamp() + 120,
        "readings": {"context": {"sources": [{"source": "usgs", "status": "failed"}]}},
    }
    job["report"](issue)
    assert "| usgs | failed |" in summary.read_text()
    with pytest.raises(RuntimeError, match="expired"):
        job["report"]({**issue, "deadline": 0})


def test_publisher_detects_missing_schedule_after_refresh(capsys):
    from pathlib import Path
    from runpy import run_path

    job = run_path(str(Path(__file__).resolve().parents[1] / ".github/scripts/publish-planner.py"))
    current = {"id": 2, "run_started_at": "2026-12-15T11:49:00Z"}
    history = {"workflow_runs": [current]}
    job["check_schedule"](history, 2)
    assert "First scheduled" in capsys.readouterr().out
    with pytest.raises(RuntimeError, match="Cannot verify"):
        job["check_schedule"](history, 3)
    prior = {"id": 1, "run_started_at": "2026-12-15T10:49:00Z"}
    history["workflow_runs"].append(prior)
    job["check_schedule"](history, 2)
    assert "60.0 minutes" in capsys.readouterr().out
    prior["run_started_at"] = "2026-12-15T09:49:00Z"
    with pytest.raises(RuntimeError, match="hourly tolerance"):
        job["check_schedule"](history, 2)


def test_cloudflare_monitor_ignores_drills_manual_refreshes_and_failed_publications():
    from pathlib import Path
    from runpy import run_path

    job = run_path(str(Path(__file__).resolve().parents[1] / ".github/scripts/publish-planner.py"))
    now = datetime(2026, 12, 15, 12, 49, tzinfo=UTC)
    current = {
        "id": 4,
        "event": "workflow_dispatch",
        "display_title": "Kenai Scout hourly",
        "run_started_at": "2026-12-15T12:29:00Z",
        "conclusion": "success",
    }
    prior = dict(current, id=1, run_started_at="2026-12-15T11:29:00Z")
    history = {
        "workflow_runs": [
            dict(current, id=6, display_title="Planner notification drill"),
            dict(current, id=5, display_title="Publish planner readings"),
            current,
            dict(current, id=3, event="schedule"),
            dict(current, id=2, display_title="Publish planner readings"),
            prior,
        ]
    }
    job["check_schedule"](history, 4, cloudflare=True)
    job["check_cloudflare"](history, now)
    for conclusion in ("failure", "cancelled", "skipped", None):
        current["conclusion"] = conclusion
        with pytest.raises(RuntimeError, match="No successful"):
            job["check_cloudflare"](history, now)
    prior["run_started_at"] = "2026-12-15T10:29:00Z"
    with pytest.raises(RuntimeError, match="hourly tolerance"):
        job["check_schedule"](history, 4, cloudflare=True)


def test_optional_references_cannot_interrupt_the_next_refresh():
    from kenai_engine.models import PierTides, TidePrediction
    from kenai_engine.peninsula.local_conditions import LocalConditions, Stage
    from kenai_engine.peninsula.public import publication_conditions

    now = datetime(2026, 12, 15, 16, 29, tzinfo=UTC)
    expiry = now + timedelta(hours=6)
    high = TidePrediction(predicted_at=now + timedelta(minutes=55), height_ft=4, tide_type="H")
    low = TidePrediction(predicted_at=now + timedelta(hours=3), height_ft=1, tide_type="L")
    stage = Stage(
        station_id="40",
        gauge_id="15266300",
        source="usgs",
        state="observed",
        feet=5,
        observed_at=now,
        expires_at=now + timedelta(minutes=75),
    )
    original = LocalConditions(
        navigation={},
        stages=[stage],
        lower_kenai_pier=PierTides(next_high=high, next_low=low),
    )
    filtered, deadline = publication_conditions(original, now, expiry)
    assert deadline == low.predicted_at
    assert filtered.lower_kenai_pier.next_high is None
    assert filtered.lower_kenai_pier.next_low == low
    omitted = filtered.stages[0]
    assert omitted.state == "unverified"
    assert omitted.feet is omitted.observed_at is omitted.expires_at is None
    assert original.stages[0].feet == 5
    midnight = now + timedelta(minutes=31)
    intact, deadline = publication_conditions(original, now, midnight)
    assert intact == original and deadline == midnight


def test_monitor_checks_the_site_and_scheduler_independently(monkeypatch):
    import hashlib
    from pathlib import Path
    from runpy import run_path

    monitor = run_path(
        str(Path(__file__).resolve().parents[1] / ".github/scripts/monitor-planner.py")
    )
    now = datetime(2026, 12, 15, 16, tzinfo=UTC)
    run = dict(
        id=1,
        event="workflow_dispatch",
        display_title="Kenai Scout hourly",
        conclusion="success",
        run_started_at=now.isoformat(),
    )
    runs = [run]
    data = dict(issued_at=now.isoformat(), expires_at=(now + timedelta(hours=1)).isoformat())
    conditions = {"stages": [], "lower_kenai_pier": None}
    worksheet = 404

    def read(host, path):
        if host == "api.github.com":
            return 200, None, json.dumps({"workflow_runs": runs}).encode()
        if path == "/economics":
            return worksheet, None, b""
        if path == "/":
            return 200, None, homepage
        body = json.dumps({"data": data, "planning": {"conditions": conditions}}).encode()
        return 200, hashlib.sha256(body).hexdigest(), body

    homepage = b"./src/preview.mjs"
    problems = monitor["problems"]
    monkeypatch.setitem(problems.__globals__, "read", read)
    assert problems(now) == []
    homepage = b"unavailable"
    assert problems(now) == ["Check public access and reading freshness"]
    homepage = b"./src/preview.mjs"
    runs.insert(0, dict(run, id=2, conclusion="failure"))
    assert problems(now) == ["Check hourly publication on GitHub"]
    runs[0]["conclusion"] = None
    assert problems(now) == []
    runs.clear()
    assert problems(now) == ["Check hourly publication on GitHub"]
    data["issued_at"] = (now - timedelta(minutes=76)).isoformat()
    assert len(problems(now)) == 2
    runs.append(run)
    assert problems(now) == ["Check public access and reading freshness"]
    data["issued_at"] = now.isoformat()
    conditions["lower_kenai_pier"] = {"next_high": {"predicted_at": now.isoformat()}}
    assert problems(now) == ["Check public access and reading freshness"]
    conditions["lower_kenai_pier"] = None
    conditions["stages"] = [{"state": "observed", "expires_at": now.isoformat()}]
    assert problems(now) == ["Check public access and reading freshness"]
    conditions["stages"] = []
    assert problems(now) == []
    worksheet = 200
    assert problems(now) == ["Check public access and reading freshness"]


def test_public_monitor_requires_response_protections():
    from pathlib import Path
    from runpy import run_path

    script = Path(__file__).resolve().parents[1] / ".github/scripts/monitor-planner.py"
    check = run_path(str(script))["check_headers"]
    headers = {
        "Cache-Control": "private, no-store",
        "X-Robots-Tag": "noindex, nofollow",
        "Referrer-Policy": "no-referrer",
    }
    check(headers)
    for name in headers:
        with pytest.raises(RuntimeError):
            check({**headers, name: "public"})


def test_monitor_retries_failed_notifications_and_announces_recovery(tmp_path, monkeypatch):
    from pathlib import Path
    from runpy import run_path
    from unittest.mock import Mock

    script = Path(__file__).resolve().parents[1] / ".github/scripts/monitor-planner.py"
    notify = run_path(str(script))["notify"]
    send = Mock(side_effect=[OSError, None, None])
    monkeypatch.setattr("subprocess.run", send)
    state = tmp_path / "last-alert"
    notify("", state)
    with pytest.raises(OSError):
        notify("Service unavailable", state)
    assert not state.exists()
    notify("Service unavailable", state)
    notify("Service unavailable", state)
    notify("", state)
    notify("", state)
    assert send.call_count == 3
    assert send.call_args.args[0][-1] == "Kenai Scout check recovered"
    assert state.read_text() == ""


@pytest.mark.parametrize("failed", [False, True])
def test_public_water_check_requires_both_feeds_and_excludes_bodies(tmp_path, failed):
    from kenai_engine.models import RegionalOrderCheck, Regulation, SourceHealth
    from kenai_engine.peninsula.evidence import Receipt

    now = datetime(2026, 12, 17, 18, tzinfo=UTC)
    main = "adfg_emergency_orders"
    regional = "adfg_regional_order_check"
    health = SourceHealth(
        source=main,
        status="ok",
        last_checked_at=now,
        last_success_at=now,
        freshness_status="current",
        message="Fetched",
    )
    order = Regulation(
        title="Unpublished title",
        summary="Unpublished details",
        status="unknown",
        manual_review_required=True,
        source_url="https://www.adfg.alaska.gov/sf/EONR/",
    )
    report = build_condition_report(
        now,
        fish_counts=[],
        alerts=[],
        regulations=[],
        source_health=[health],
        regional_check=RegionalOrderCheck(
            attempted_at=now, checked_at=None if failed else now, notices=[] if failed else [order]
        ),
    )
    receipts = [
        Receipt(
            source=name,
            fetched_at=now,
            sha256="a" * 64,
            status="error" if failed and name == regional else "ok",
        )
        for name in (main, regional)
    ]
    path = archive(tmp_path, report, receipts, synthetic=False)
    raw = export(path)
    assert b"Unpublished" not in raw
    body = json.loads(raw)["readings"]
    context = body["context"]
    if failed:
        assert body["data"]["rule_check"] == "unavailable"
        assert context["unresolved_orders"] is None and context["waters"] == []
    else:
        assert body["data"]["rule_check"] == "review_required"
        assert len(context["waters"]) == sum(len(p["waters"]) for p in body["data"]["places"])
        assert all(
            w["unmatched"] == 1 and w["permission"] == "not_verified" for w in context["waters"]
        )
        assert context["unresolved_orders"][0]["source_url"] == order.source_url
