import json
from datetime import date, timedelta

import httpx
import pytest

from kenai_engine.config import Settings
from kenai_engine.db import connect, initialize_database
from kenai_engine.models import Report
from kenai_engine.peninsula.__main__ import SCENARIOS, fixture, handoff
from kenai_engine.peninsula.archive import FrozenInput, archive, digest, reconcile, verify
from kenai_engine.peninsula.context import Context
from kenai_engine.peninsula.counts import audit_counts
from kenai_engine.peninsula.evidence import KASILOF, KENAI, receipts
from kenai_engine.sources.adfg_fish_counts import AdfgFishCountsAdapter, fish_count_export_url
from kenai_engine.storage.raw_snapshots import save_raw_snapshot
from kenai_engine.storage.source_health import save_source_health

DAY = date(2026, 7, 17)


def export(*rows):
    return json.dumps(
        {
            "COLUMNS": ["YEAR", "COUNTDATE", "FISHCOUNT", "SPECIESID", "COUNTLOCATIONID"],
            "DATA": rows,
        }
    )


def load_example(tmp_path, name="advisory"):
    path = fixture(tmp_path, name)
    frozen = FrozenInput.model_validate_json((path / "input.json").read_bytes())
    report = Report.model_validate(frozen.report)
    report.generated_at = frozen.issued_at
    return report, frozen.receipts


def test_audit_scopes_combined_exports_and_retains_zero_and_gap():
    def wrap(station, data):
        return f"<!-- source_url: {fish_count_export_url(station, 420, year=2026)} -->\n{data}"

    target = export(
        [2025, "07/17/2025", 3, 420, 40],
        [2026, "July, 16 2026 00:00:00", 0, 420, 40],
        [2026, "07/17/2026", "-", 420, 40],
    )
    combined = wrap(41, "{}") + "\n" + wrap(40, target)
    audit = audit_counts(combined, "40", DAY)
    assert audit.rows == 3 and audit.state == "checked"
    assert audit.days == {DAY - timedelta(days=1): 0, DAY: None}
    assert audit_counts(combined + "\n" + wrap(40, target), "40", DAY).state == "malformed"
    assert audit_counts(wrap(41, "{}"), "40", DAY).state == "missing"


@pytest.mark.parametrize(
    "row",
    [
        [2026, "07/17/2026", True, 420, 41],
        [2026, "07/17/2026", 0.7, 420, 41],
        [2026, "07/17/2026", -1, 420, 41],
        [2026, "07/17/2026", 1, 421, 41],
        [2026, "07/17/2026", 1, 420, 40],
        [2026, "07/18/2026", 1, 420, 41],
        [2025, "07/17/2026", 1, 420, 41],
        [2026, "07/17/2026", 1, 420],
    ],
)
def test_partial_bad_export_never_drops_a_row_silently(row):
    audit = audit_counts(export([2026, "07/16/2026", 0, 420, 41], row), "41", DAY)
    assert audit.state == "malformed" and audit.days == {}


def test_kasilof_receipt_corroboration_and_duplicate_conflict(tmp_path):
    report, _ = load_example(tmp_path)
    good = [2026, "07/16/2026", 0, 420, 41]
    for index, (rows, state) in enumerate(
        [
            ([good, good], "observed"),
            ([good, [*good[:2], 1, 420, 41]], "conflicting"),
            ([[*good[:2], 1, 420, 41]], "conflicting"),
            ([good, [2026, "07/17/2026", None, 420, 41]], "missing"),
            ([good, []], "unverified"),
        ]
    ):
        with connect(tmp_path / f"{index}.sqlite3") as db:
            initialize_database(db)
            stamp = report.generated_at.isoformat()
            save_raw_snapshot(db, KASILOF, export(*rows), stamp)
            save_source_health(db, KASILOF, stamp, "ok", "ok")
            release = archive(tmp_path, report, receipts(db), synthetic=False)
        station = verify(release).stations[1]
        assert station.state == state
        targets = json.loads((release / "shadow.json").read_bytes())["targets"]
        assert bool(targets) == (state == "observed")


def test_research_cannot_silently_use_an_unaudited_summary(tmp_path):
    report, attempts = load_example(tmp_path, "summer")
    with pytest.raises(ValueError, match="audited export"):
        archive(tmp_path, report, attempts, synthetic=False)


def test_followup_detects_revision_and_gap_after_counter_advances(tmp_path):
    origin = fixture(tmp_path, "summer")
    report, attempts = load_example(tmp_path)
    receipt = next(r for r in attempts if r.source == KASILOF)

    def followup(offset, rows):
        report.generated_at = receipt.fetched_at + timedelta(days=offset)
        report.expires_at = report.generated_at + timedelta(hours=6)
        audit = audit_counts(export(*rows), "41", report.generated_at.date())
        row = receipt.model_copy(update={"fetched_at": report.generated_at, "counts": audit})
        return archive(tmp_path, report, [row], synthetic=True)

    first = followup(2, [[2026, "07/18/2026", 0, 420, 41], [2026, "07/19/2026", 7, 420, 41]])
    revision = followup(3, [[2026, "07/18/2026", 8, 420, 41]])
    gap = followup(4, [[2026, "07/17/2026", 1, 420, 41], [2026, "07/21/2026", 3, 420, 41]])

    def result(*paths):
        return reconcile(origin, list(paths))["results"][1]

    assert result(first)["absolute_error"] == 0
    assert result(first, revision)["state"] == "revised"
    assert result(first, gap)["state"] == "needs_review"
    assert result(first, gap)["absolute_error"] is None
    assert result(first, gap)["gaps"] == [gap.name]


def test_context_preserves_scoped_cautions_and_expires_at_warning_boundary(tmp_path):
    release = fixture(tmp_path, "advisory")
    data = verify(release)
    context = Context.model_validate_json((release / "web/v1/context.json").read_bytes())
    assert data.expires_at == data.issued_at + timedelta(hours=2)
    assert context.release_id == release.name
    assert len(context.priority_notices) == data.notice_count > 0
    assert len(context.unresolved_orders) == data.unresolved_orders == 1
    assert context.unresolved_orders[0].manual_review_required
    assert context.point_checks["soldotna_creek_park"].notices
    assert all(w.permission == "not_verified" for w in context.waters)
    assert context.access_references[0].water_id == "soldotna_creek_park_kenai"
    assert len(context.waters) == 20
    assert {s.source for s in context.sources} == {KENAI, KASILOF}


def test_handoff_is_synthetic_repeatable_and_detects_tampering(tmp_path):
    folder = handoff(tmp_path)
    assert folder == handoff(tmp_path)
    for scenario in SCENARIOS:
        root = folder / scenario
        assert {p.name for p in root.iterdir()} == {
            "manifest.json",
            "context.json",
            "planning.json",
            "evidence.json",
        }
        manifest = json.loads((root / "manifest.json").read_bytes())
        assert manifest["mode"] == "synthetic"
        payload = (root / "context.json").read_bytes()
        assert manifest["context"]["sha256"] == digest(payload)
        assert manifest["context"]["bytes"] == len(payload)
        assert json.loads(payload)["release_id"] == manifest["release_id"]
    (folder / "outage/context.json").write_bytes(b"bad")
    with pytest.raises(ValueError, match="Damaged"):
        handoff(tmp_path)


def test_reject_mismatched_access_and_water(tmp_path):
    report, attempts = load_example(tmp_path)
    report.spot_rules.spots[0].waters[0].water_id = "other"
    with pytest.raises(ValueError, match="scope"):
        archive(tmp_path, report, attempts, synthetic=True)


def test_season_request_uses_requested_year_and_local_day():
    seen = []

    def get(request):
        seen.append(request.url.params)
        return httpx.Response(200, text="{}")

    with httpx.Client(transport=httpx.MockTransport(get)) as client:
        AdfgFishCountsAdapter(
            Settings.from_env(), active_on=date(2027, 6, 30), client=client
        ).fetch()
        assert all(query["countLocationID"] != "40" for query in seen)
        AdfgFishCountsAdapter(
            Settings.from_env(), active_on=date(2027, 7, 1), client=client
        ).fetch()
    assert any(query["countLocationID"] == "40" for query in seen)
    assert all(query["year"].startswith("2027,") for query in seen)


def test_default_adapter_switches_at_alaska_midnight(monkeypatch):
    from datetime import UTC, datetime

    from kenai_engine.sources import adfg_fish_counts

    seen = []

    def get(request):
        seen.append(request.url.params["countLocationID"])
        return httpx.Response(200, text="{}")

    with httpx.Client(transport=httpx.MockTransport(get)) as client:
        for hour, expected in [(7, False), (8, True)]:
            seen.clear()
            monkeypatch.setattr(
                adfg_fish_counts, "utc_now", lambda h=hour: datetime(2027, 7, 1, h, tzinfo=UTC)
            )
            AdfgFishCountsAdapter(Settings.from_env(), client=client).fetch()
            assert ("40" in seen) is expected
