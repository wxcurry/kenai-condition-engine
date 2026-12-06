from datetime import UTC, date, datetime, timedelta

import pytest

from kenai_engine.models import RegionalOrderCheck, Regulation
from kenai_engine.report_builder import build_condition_report
from kenai_engine.sources.regional_orders import parse_listing
from kenai_engine.spot_rules import KING_UPDATE


def test_statewide_proposal_explains_possession_without_opening_any_water():
    now = datetime(2026, 12, 6, 18, tzinfo=UTC)
    notice = Regulation(
        title="Statewide correction",
        source_url=KING_UPDATE,
        summary="Deferred",
        status="unknown",
        notice_kind="press_release",
        manual_review_required=True,
    )
    check = RegionalOrderCheck(attempted_at=now, checked_at=now, notices=[notice])
    rules = build_condition_report(now, regional_check=check).spot_rules
    waters = [w for s in rules.spots for w in s.waters]
    assert len(rules.spots) == 16 and all(w.king_salmon_guidance for w in waters)
    assert rules.unresolved_orders == [notice] and not any(w.matched_orders for w in waters)
    moose = next(w for w in waters if w.water_id == "izaak_walton_moose")
    assert "year-round" in moose.king_salmon_guidance and len(moose.king_salmon_sources) == 3
    assert not any(
        w.king_salmon_guidance
        for s in build_condition_report(now).spot_rules.spots
        for w in s.waters
    )


def test_regional_notices_flagged_for_every_water_without_changing_scores():
    now = datetime(2026, 12, 7, 12, tzinfo=UTC)
    html = """<h1>Emergency orders - Northern Kenai</h1><table>
      <tr><th>Date</th><th>Area</th><th>Summary</th><th>Action</th></tr>
      <tr><td>Expires 12/07/26</td><td>Statewide</td>
      <td><a href="/sf/EONR/?nrid=99">Gear update</a></td><td>Restriction</td></tr></table>"""
    records = parse_listing(html, now.date())
    assert len(records) == 1 and not parse_listing(html, date(2026, 12, 8))
    for status, checked, attempted in [
        ("current", now, now),
        ("stale", now - timedelta(days=2), now - timedelta(days=2)),
        ("failed", now - timedelta(days=1), now),
        ("failed", None, now),
    ]:
        check = RegionalOrderCheck(attempted_at=attempted, checked_at=checked, notices=records)
        report = build_condition_report(now, regional_check=check)
        assert report.overall_score == build_condition_report(now).overall_score
        assert len(report.spot_rules.spots) == 16
        for spot in report.spot_rules.spots:
            for water in spot.waters:
                assert water.orders_last_checked_at == checked
                assert water.orders_check_status == status
                assert water.unmatched_notice_count == 1 and not water.matched_orders
    with pytest.raises(ValueError):
        parse_listing("<html>Temporarily unavailable</html>", now.date())
