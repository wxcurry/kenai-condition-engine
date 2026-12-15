import io
import json
import sys
from datetime import date

import pytest
from pydantic import ValidationError

from kenai_engine.peninsula.__main__ import changes, fixture, handoff, main
from kenai_engine.peninsula.archive import FrozenInput, artifacts, digest, planning_inputs, verify
from kenai_engine.peninsula.changes import ChangeSet, compare_releases
from kenai_engine.peninsula.history import HistoricalExport
from kenai_engine.peninsula.planning import Planning


def load_plan(path):
    manifest = json.loads((path / "manifest.json").read_bytes())
    raw = (path / "planning.json").read_bytes()
    plan = Planning.model_validate_json(raw)
    assert manifest["planning"] == {
        "file": "planning.json",
        "sha256": digest(raw),
        "bytes": len(raw),
        "schema_version": plan.schema_version,
    }
    assert plan.release_id == manifest["release_id"]
    assert all(method.accuracy is None and method.forecast == "withheld" for method in plan.methods)
    return plan


def test_planning_integration_across_complete_examples(tmp_path):
    bundle = handoff(tmp_path)
    index = json.loads((bundle / "pilot.json").read_bytes())
    assert index["mode"] == "synthetic"
    assert not {"input.json", "shadow.json"} & {p.name for p in bundle.rglob("*")}
    summer = load_plan(bundle / "summer")
    assert [p.request.hours for p in summer.presets] == [2, 4, 8]
    assert [x.usable_minutes for x in summer.presets[1].options] == [190, 150]
    assert summer.presets[0].options[1].state == "blocked"
    assert summer.calendar.latest_observations == "different_dates"
    assert summer.calendar.latest_shared_day == date(2026, 7, 16)
    kenai, kasilof = summer.calendar.stations
    assert kenai.observed_trend.direction == "rising"
    day = next(d for d in kasilof.days if d.day == date(2026, 7, 16))
    assert day.history.sample_size == 3 and day.daily_count == 0
    assert {w.complete_years for w in summer.vacation_example.windows} == {3, 4}
    assert all(d.predicted_count is None for d in kenai.forecast)
    winter = load_plan(bundle / "winter")
    assert all(s.observed_at and s.expires_at < winter.expires_at for s in winter.conditions.stages)
    assert winter.conditions.lower_kenai_pier.station_id == "9455742"
    assert all(d.state == "off_season" for s in winter.calendar.stations for d in s.forecast)
    outage = load_plan(bundle / "outage")
    assert all(d.daily_count is None for d in outage.calendar.stations[1].days)
    advisory = load_plan(bundle / "advisory")
    diff = ChangeSet.model_validate_json((bundle / "summer-to-advisory.json").read_bytes())
    assert diff.previous_release_id == summer.release_id and diff.release_id == advisory.release_id
    assert {"notices_changed", "orders_changed", "weather_changed"} <= {
        e.reason for e in diff.events
    }
    assert not any(e.reason.startswith("count_") for e in diff.events)


def test_legacy_layout_and_unavailable_history_replay(tmp_path):
    release = fixture(tmp_path, "summer")
    data, _, _, frozen = planning_inputs(release)
    legacy = frozen.model_copy(update={"planning_version": None, "history": None})
    files = artifacts(legacy)
    assert "web/v1/planning.json" not in files
    root = tmp_path / digest(files["input.json"])
    for name, body in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
    assert verify(root) == data
    with pytest.raises(ValueError, match="predates"):
        planning_inputs(root)
    failed = HistoricalExport(station="41", mode="synthetic", as_of=data.issued_at)
    broken = frozen.model_copy(update={"history": [failed]})
    files = artifacts(broken)
    assert FrozenInput.model_validate_json(files["input.json"]) == broken
    plan = Planning.model_validate_json(files["web/v1/planning.json"])
    assert [c.state for c in plan.history_checks] == ["unavailable", "failed"]
    assert plan.calendar.latest_observations == "different_dates"
    assert all(w.historical_fraction is None for w in plan.vacation_example.windows)


def test_mixed_nested_trip_never_accepted(tmp_path):
    root = handoff(tmp_path)
    plan = load_plan(root / "summer").model_dump(mode="json")
    plan["presets"][0]["release_id"] = "0" * 64
    with pytest.raises(ValidationError, match="different issue"):
        Planning.model_validate_json(json.dumps(plan))


def test_cli_private_requests_are_not_saved_or_echoed_on_error(tmp_path, monkeypatch, capsys):
    root = fixture(tmp_path, "summer")
    prior = {f: f.read_bytes() for f in tmp_path.rglob("*") if f.is_file()}

    def invoke(command, payload):
        monkeypatch.setattr(sys, "argv", ["peninsula", command, str(root)])
        monkeypatch.setattr(
            sys, "stdin", io.TextIOWrapper(io.BytesIO(json.dumps(payload).encode()))
        )
        main()
        return json.loads(capsys.readouterr().out)

    trip = invoke("plan", {"start": "2026-07-17", "origin": "Soldotna"})
    assert trip["release_id"] == root.name and trip["ranking"] is None
    vacation = invoke(
        "vacation",
        {"start": "2027-07-14", "end": "2027-07-16", "length_days": 3, "minimum_count": 100},
    )
    assert len(vacation["windows"]) == 2 and vacation["windows"][0]["complete_years"] == 3
    with pytest.raises(SystemExit):
        invoke("plan", {"origin": "private-entry"})
    assert "private-entry" not in capsys.readouterr().err
    assert prior == {f: f.read_bytes() for f in tmp_path.rglob("*") if f.is_file()}


def test_refresh_covers_gauge_tides_and_history_without_count_alerts(tmp_path):
    a, ac, pa, _ = planning_inputs(fixture(tmp_path, "summer"))
    b, bc, pb, _ = planning_inputs(fixture(tmp_path, "advisory"))
    winter = load_plan(fixture(tmp_path, "winter") / "web/v1")
    with pytest.raises(ValueError, match="Mixed planning"):
        compare_releases(a, ac, b, bc, plans=(pa, winter))
    original = compare_releases(a, ac, b, bc, plans=(pa, pb))
    assert not {"stage_changed", "history_changed", "pier_tides_changed"} & {
        event.reason for event in original.events
    }
    station = pb.calendar.stations[0]
    day = next(d for d in station.days if d.history and d.daily_count)
    index = station.days.index(day)
    station.days[index] = day.model_copy(
        update={"history": day.history.model_copy(update={"percentile": 0.25})}
    )
    assert compare_releases(a, ac, b, bc, plans=(pa, pb)) == original
    station.days[index] = day.model_copy(update={"history": None})
    delta = compare_releases(a, ac, b, bc, plans=(pa, pb))
    event = delta.events[-1]
    assert (event.reason, event.station_id, event.run_id) == ("history_changed", "40", "420")
    events = changes(fixture(tmp_path, "summer"), fixture(tmp_path, "winter")).events
    physical = {
        e.reason: e.sources for e in events if e.reason in {"stage_changed", "pier_tides_changed"}
    }
    assert physical == {
        "stage_changed": ["kasilof_usgs", "usgs"],
        "pier_tides_changed": ["noaa_tides"],
    }
