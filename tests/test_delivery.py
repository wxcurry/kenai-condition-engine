import json
from datetime import UTC, datetime

from kenai_engine.delivery import prepare_public_report
from kenai_engine.models import Alert, Regulation
from kenai_engine.report_builder import build_condition_report


def test_notices_precede_rating_and_preserve_uncertainty(tmp_path):
    order = Regulation(
        title="Test order",
        status="restricted",
        effective_date="2026-05-01",
        expires_date="2026-05-03",
        summary="Area: Lower Kenai; Species: sockeye",
        source_url="https://www.adfg.alaska.gov/sf/EONR/",
    )
    report = build_condition_report(
        datetime(2026, 5, 2, 12, tzinfo=UTC),
        regulations=[
            order,
            order.model_copy(update={"title": "Unread PDF", "manual_review_required": True}),
        ],
        alerts=[
            Alert(
                title="Flood watch",
                source="NWS",
                severity="watch",
                summary="Watch",
                area="Kenai Peninsula",
                expires="2026-05-03T00:00:00Z",
            )
        ],
    )
    first, second, hazard = report.priority_notices
    assert (first.label, first.area, first.species) == (
        "Restriction identified in order",
        "Lower Kenai",
        "sockeye",
    )
    assert second.label == "Order needs review"
    assert hazard.area == "Kenai Peninsula"
    path = prepare_public_report(report, tmp_path)
    html = path.with_name("report.html").read_text()
    assert html.index("Unread PDF") < html.index("Flood watch") < html.index("Fishing rating")
    assert "2026-05-01" in html and first.official_url in html


def test_prepare_public_report_writes_versioned_latest_json(tmp_path) -> None:
    report = build_condition_report(datetime(2026, 5, 2, 12, 0, tzinfo=UTC))

    path = prepare_public_report(report, tmp_path / "public")

    assert path == tmp_path / "public" / "v1" / "latest.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "1.0.0"
    assert payload["generated_by"] == "kenai-condition-engine"


def test_prepare_public_report_marks_pages_artifact_as_static_site(tmp_path) -> None:
    report = build_condition_report(datetime(2026, 5, 2, 12, 0, tzinfo=UTC))

    prepare_public_report(report, tmp_path / "public")

    assert (tmp_path / "public" / ".nojekyll").read_text(encoding="utf-8") == ""
