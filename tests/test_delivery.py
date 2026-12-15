import json
from datetime import UTC, datetime

from bs4 import BeautifulSoup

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
    dom = BeautifulSoup(html, "html.parser")
    assert html.index("Flood watch") < html.index('id="spot-picker"')
    assert first.official_url in html
    assert "May 1, 2026" in html
    assert "Unread PDF" in dom.select_one("#regional-notices").get_text()
    assert "Unread PDF" not in dom.select_one(".spot-panel").get_text()
    assert "Rules not fully verified for this water" in dom.select_one(".spot-panel").get_text()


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



def test_reader_disambiguates_waters_and_launches_without_implying_permission(tmp_path):
    report = build_condition_report(datetime(2026, 12, 10, 15, tzinfo=UTC))
    path = prepare_public_report(report, tmp_path)
    dom = BeautifulSoup(path.with_name("report.html").read_text(), "html.parser")
    picker = dom.select_one("[data-spot-picker]")
    assert picker.select_one("option[selected]")["value"] == "panel-soldotna-soldotna_main"
    a = dom.select_one("#panel-russian_river_confluence-area_a")
    b = dom.select_one("#panel-russian_river_confluence-area_b")
    assert a is not None and b is not None and a["id"] != b["id"]
    assert "No separate scored estimate" in b.get_text()
    launch = dom.select_one("#panel-pillars_launch-pillars_launch_kenai")
    assert "not a fishing boundary" in launch.get_text()
    assert "No separate scored estimate" in launch.get_text()
    assert "Outside the monitored run windows" in dom.get_text()
    assert "Not used in the score" in dom.get_text()
    assert "AKST" in dom.select_one("#snapshot-freshness").get_text()
    assert all(not p.has_attr("hidden") for p in dom.select(".spot-panel"))
