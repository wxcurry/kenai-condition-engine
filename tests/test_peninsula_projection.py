import json
import shutil
from datetime import UTC, datetime, timedelta

import pytest

from kenai_engine.db import connect, initialize_database
from kenai_engine.models import Report, SpotWeatherCheck
from kenai_engine.peninsula.__main__ import fixture
from kenai_engine.peninsula.archive import FrozenInput, archive, reconcile, verify
from kenai_engine.peninsula.evidence import project, receipts
from kenai_engine.report_builder import build_condition_report
from kenai_engine.storage.raw_snapshots import save_raw_snapshot
from kenai_engine.storage.source_health import save_source_health


@pytest.fixture
def summer(tmp_path):
    path = fixture(tmp_path, "summer")
    data = FrozenInput.model_validate_json((path / "input.json").read_bytes())
    report = Report.model_validate(data.report)
    report.generated_at = data.issued_at
    return report, data.receipts


def test_summer_projects_without_changing_v1(summer):
    report, checks = summer
    original = report.model_dump_json()
    data = project(report, checks, synthetic=True)
    assert data.issued_at.hour == 18
    assert data.stations[0].trend == "rising"
    assert data.stations[1].observation.daily_count == 0
    assert data.ranking is data.catch_prediction is None
    assert data.places[0].fishing_permission == "not_verified"
    assert len(data.places) == 16
    places = {p.id: p for p in data.places}
    assert set(places["izaak_walton"].waters) == {"izaak_walton_kenai", "izaak_walton_moose"}
    assert len(places["russian_river_confluence"].waters) == 4
    assert places["pillars_launch"].kind == "navigation_only"
    assert set(places["soldotna_creek_park"].waters) == {"soldotna_creek_park_kenai"}
    assert report.model_dump_json() == original


def test_old_reports_do_not_inherit_new_coverage(summer):
    report, checks = summer
    report.fishery_coverage = []
    report.spot_rules = None
    data = project(report, checks, synthetic=True)
    assert all(s.state == "unsupported" for s in data.stations)
    assert data.rule_check == "unavailable" and data.unresolved_orders is None


def test_dates_and_source_failures_are_independent(summer):
    report, checks = summer
    report.kasilof_context.sockeye_observed_on = report.generated_at.date() + timedelta(days=1)
    assert project(report, checks, synthetic=True).stations[1].state == "conflicting"
    report.kasilof_context.sockeye_observed_on -= timedelta(days=5)
    assert project(report, checks, synthetic=True).stations[1].state == "stale"
    assert project(report, [], synthetic=True).stations[0].state == "unverified"
    # A capture from 36 hours ago cannot contain today's illustrative export.
    old = checks[0].model_copy(
        update={"fetched_at": report.generated_at - timedelta(hours=36), "counts": None}
    )
    assert project(report, [old], synthetic=True).stations[0].state == "stale"
    with pytest.raises(ValueError, match="Duplicate"):
        project(report, checks * 2, synthetic=True)
    with pytest.raises(ValueError, match="future"):
        project(report, [old.model_copy(update={"fetched_at": report.expires_at})], synthetic=True)


def test_anchorage_midnight_and_weather_deadlines():
    now = datetime(2026, 7, 1, 7, 30, tzinfo=UTC)
    report = build_condition_report(now, fish_counts=[], regulations=[], alerts=[])
    data = project(report, [], synthetic=True)
    assert data.alaska_date.isoformat() == "2026-06-30"
    assert data.stations[0].state == "off_season"
    assert data.expires_at == now + timedelta(minutes=30)
    report.locations[0].nws_check = SpotWeatherCheck(
        point="site", verified=True, checked_at=now - timedelta(minutes=175)
    )
    assert project(report, [], synthetic=True).expires_at == now + timedelta(minutes=5)


def test_cold_rebuild_restore_and_shadow(tmp_path):
    first = fixture(tmp_path / "one", "summer")
    second = fixture(tmp_path / "two", "summer")
    assert first.name == second.name
    restored = shutil.copytree(first, tmp_path / "restore" / first.name)
    assert verify(first) == verify(second) == verify(restored)
    assert len(json.loads((first / "shadow.json").read_bytes())["targets"]) == 2
    winter = fixture(tmp_path, "winter")
    assert not json.loads((winter / "shadow.json").read_bytes())["targets"]
    kenai, kasilof = verify(fixture(tmp_path, "outage")).stations
    assert kenai.state == "observed" and kasilof.state == "failed"
    assert kasilof.observation is None


@pytest.mark.parametrize(
    "name",
    [
        "input.json",
        "web/v1/evidence.json",
        "web/v1/manifest.json",
        "web/v1/planning.json",
        "shadow.json",
        "web/private",
    ],
)
def test_validator_rejects_damage_without_repair(tmp_path, name):
    path = fixture(tmp_path, "summer")
    item = path / name
    item.write_bytes(b"corrupt")
    with pytest.raises(ValueError):
        verify(path)
    assert item.read_bytes() == b"corrupt"


def test_receipts_bind_health_to_the_latest_capture(tmp_path):
    with connect(tmp_path / "test.sqlite3") as connection:
        initialize_database(connection)
        for hour in (15, 16):
            at = datetime(2026, 7, 9, hour, tzinfo=UTC).isoformat()
            save_raw_snapshot(connection, "test", "opaque", at)
            if hour == 15:
                save_source_health(connection, "test", at, "ok", "ok")
        assert receipts(connection)[0].status == "unverified"
        save_source_health(connection, "test", at, "error", "failed")
        assert receipts(connection)[0].status == "error"


@pytest.mark.parametrize("flag", ["manual_review_required", "parser_degraded", "daily_count"])
def test_flagged_or_conflicting_input_does_not_seed_shadow(summer, tmp_path, flag):
    report, checks = summer
    setattr(report.fish_counts[0], flag, 151 if flag == "daily_count" else True)
    release = archive(tmp_path, report, checks, synthetic=True)
    kenai, kasilof = verify(release).stations
    assert kenai.state == ("conflicting" if flag == "daily_count" else "unverified")
    assert kenai.observation is None and kasilof.observation.daily_count == 0
    assert [
        t["station"] for t in json.loads((release / "shadow.json").read_bytes())["targets"]
    ] == ["41"]


def test_shadow_matches_exact_day_and_excludes_revisions(summer, tmp_path):
    report, checks = summer
    origin = fixture(tmp_path, "summer")
    report.generated_at += timedelta(days=1)
    report.expires_at += timedelta(days=1)
    checks = [r.model_copy(update={"fetched_at": report.generated_at}) for r in checks]
    report.kasilof_context.sockeye_observed_on = report.generated_at.date()
    first = archive(tmp_path, report, checks, synthetic=True)
    kenai, kasilof = reconcile(origin, [first, first])["results"]
    assert kenai["state"] == "unmatched" and kenai["absolute_error"] is None
    assert kasilof["absolute_error"] == 0 and len(kasilof["labels"]) == 1
    report.kasilof_context.sockeye_daily_count = 9
    second = archive(tmp_path, report, checks, synthetic=True)
    assert reconcile(origin, [second])["results"][1]["absolute_error"] == 9
    revised = reconcile(origin, [first, second])["results"][1]
    assert revised["state"] == "revised" and revised["absolute_error"] is None
    private = archive(tmp_path, report, [], synthetic=False)
    for invalid in (origin, private):
        with pytest.raises(ValueError, match="later releases"):
            reconcile(origin, [invalid])


def test_next_season_crosswalk_and_monitoring_boundary():
    for hour, expected in [(7, "off_season"), (8, "unverified")]:
        now = datetime(2027, 7, 1, hour, tzinfo=UTC)
        report = build_condition_report(now, fish_counts=[], regulations=[], alerts=[])
        data = project(report, [], synthetic=True)
        assert data.stations[0].state == expected
        assert all(p.fishing_permission == "not_verified" for p in data.places)
        assert {p.id: set(p.waters) for p in data.places} == {
            spot.location_id: {water.water_id for water in spot.waters}
            for spot in report.spot_rules.spots
        }


def test_linked_archive_is_rejected(tmp_path):
    path = fixture(tmp_path, "winter")
    (path / "extra").symlink_to(tmp_path / "missing")
    with pytest.raises(ValueError, match="Linked"):
        verify(path)
