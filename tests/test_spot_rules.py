from datetime import UTC, date, datetime

from kenai_engine.models import RegionalOrderCheck, Regulation, SourceHealth
from kenai_engine.report_builder import build_condition_report
from kenai_engine.spot_rules import build_spot_rules


def test_only_reviewed_scope_matches_and_never_on_date_only_boundaries():
    now = datetime(2026, 7, 13, 16, tzinfo=UTC)
    order = Regulation(
        title="Example",
        summary="Test only",
        status="restricted",
        effective_date=date(2026, 7, 12),
        expires_date=date(2026, 7, 14),
        reviewed_water_ids=["area_b"],
        source_url="https://www.adfg.alaska.gov/",
    )
    health = SourceHealth(
        source="adfg_emergency_orders",
        status="ok",
        last_checked_at=now,
        freshness_status="current",
        message="OK",
    )

    def lookup(day, orders, health_rows):
        return build_spot_rules(
            day, [("russian_river_confluence", "Confluence")], orders, health_rows
        )

    result = lookup(now.date(), [order], [health])
    assert [w.water_id for w in result.spots[0].waters if w.matched_orders] == ["area_b"]
    assert "closes sport fishing" in result.spots[0].waters[1].baseline_excerpt
    for day, candidate, rows in [
        (order.expires_date, order, [health]),
        (now.date(), order, []),
        (now.date(), order.model_copy(update={"manual_review_required": True}), [health]),
        (now.date(), order.model_copy(update={"reviewed_water_ids": []}), [health]),
    ]:
        result = lookup(day, [candidate], rows)
        assert result.unresolved_orders == [candidate]
        assert not any(w.matched_orders for w in result.spots[0].waters)


def test_rulebook_year_uses_alaska_date_and_never_rolls_forward():
    december = build_condition_report(datetime(2027, 1, 1, 3, tzinfo=UTC)).spot_rules
    january = build_condition_report(datetime(2027, 1, 1, 12, tzinfo=UTC)).spot_rules
    assert len(december.spots) == 16
    assert all(w.baseline_excerpt for s in december.spots if not s.access_pin for w in s.waters)
    facilities = [s for s in december.spots if s.access_pin]
    assert len(facilities) == len({s.location_id for s in facilities}) == 10
    assert all(w.baseline_excerpt for s in facilities for w in s.waters)
    assert not any(w.order_review_note for s in facilities for w in s.waters)
    izaak = next(s for s in facilities if s.location_id == "izaak_walton")
    assert [w.water_id for w in izaak.waters] == ["izaak_walton_kenai", "izaak_walton_moose"]
    assert not any(w.baseline_excerpt for s in january.spots for w in s.waters)


def test_december_facility_review_keeps_waters_and_order_dates_separate():
    report = build_condition_report(datetime(2026, 12, 6, 20, tzinfo=UTC)).spot_rules
    waters = {w.water_id: w for s in report.spots if s.access_pin for w in s.waters}
    assert len(waters) == 11
    assert all(w.order_review_note and len(w.order_review_sources) == 2 for w in waters.values())
    assert "no king salmon fishing" in waters["izaak_walton_moose"].baseline_excerpt
    assert waters["izaak_walton_moose"].rulebook_url.endswith("#page=16")
    assert waters["izaak_walton_kenai"].rulebook_url.endswith("#page=5")
    assert all(not w.matched_orders for w in waters.values())


def test_king_decisions_require_same_day_sources_for_all_waters():
    now = datetime(2026, 12, 7, 20, tzinfo=UTC)
    fresh = RegionalOrderCheck(checked_at=now, attempted_at=now, king_book_verified=True)
    for check, expected in [
        (None, "not_verified"),
        (fresh, "no"),
        (fresh.model_copy(update={"king_book_verified": False}), "not_verified"),
    ]:
        rules = build_condition_report(now, regional_check=check).spot_rules
        waters = [w for s in rules.spots for w in s.waters]
        assert len(waters) == 20
        assert all(w.king_target == w.king_keep == expected for w in waters)
    unknown = Regulation(title="Unmatched order", summary="Needs review", status="unknown")
    r = build_condition_report(datetime(2026, 12, 6, 20, tzinfo=UTC), regulations=[unknown])
    assert all(w.king_target == "not_verified" for s in r.spot_rules.spots for w in s.waters)


def test_winter_archive_review_is_historical_and_lower_mainstem_only():
    for month in (1, 2, 3, 4):
        report = build_condition_report(datetime(2026, month, 15, 18, tzinfo=UTC))
        reviewed = [
            w
            for spot in report.spot_rules.spots
            for w in spot.waters
            if "Historical archive review" in w.king_decision_note
        ]
        assert len(reviewed) == 14
        assert all(w.king_target == w.king_keep == "not_verified" for w in reviewed)
        assert all(w.water_id != "izaak_walton_moose" for w in reviewed)


def test_summer_order_is_water_and_date_specific():
    from kenai_engine.sources.regional_orders import KING_CLOSURES

    url, (start, end, _, _) = next(iter(KING_CLOSURES.items()))
    order = Regulation(
        title="Reviewed closure",
        summary="Closure",
        status="restricted",
        source_url=url,
        effective_date=start,
        expires_date=end,
        manual_review_required=False,
        notice_kind="emergency_order",
    )
    for day, notices, expected in [
        (1, [order], "not_verified"),
        (2, [], "not_verified"),
        (2, [order], "no"),
    ]:
        now = datetime(2026, 5, day, 18, tzinfo=UTC)
        check = RegionalOrderCheck(
            attempted_at=now, checked_at=now, king_book_verified=True, notices=notices
        )
        report = build_condition_report(now, regional_check=check)
        waters = {w.water_id: w for s in report.spot_rules.spots for w in s.waters}
        assert waters["izaak_walton_kenai"].king_keep == expected
        for size in ("Under 20 inches", "20 inches or longer"):
            answer = expected.replace("_", " ")
            assert f"{size}: target: {answer}; keep: {answer}" in (
                waters["izaak_walton_kenai"].king_decision_note
            )
        assert waters["izaak_walton_moose"].king_target == "no"
