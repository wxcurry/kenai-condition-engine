from datetime import timedelta

import pytest

from kenai_engine.peninsula.__main__ import fixture
from kenai_engine.peninsula.archive import verify
from kenai_engine.peninsula.changes import ChangeSet, compare_releases
from kenai_engine.peninsula.context import Context
from kenai_engine.peninsula.evidence import KASILOF, Observation


def release(tmp_path, name="summer"):
    path = fixture(tmp_path, name)
    return verify(path), Context.model_validate_json((path / "web/v1/context.json").read_bytes())


def later(pair, minutes=10):
    data, context = pair
    times = {"issued_at": data.issued_at + timedelta(minutes=minutes)}
    return data.model_copy(update=times, deep=True), context.model_copy(
        update={**times, "release_id": "a" * 64}, deep=True
    )


def test_unchanged_renewal_and_feed_reordering_are_quiet(tmp_path):
    first = release(tmp_path, "advisory")
    assert compare_releases(*first, *first).events == []
    data, context = later(first)
    data.stations.reverse()
    data.places.reverse()
    context.waters.reverse()
    context.priority_notices.reverse()
    context.alerts.extend(context.alerts[::-1])
    context.sources[0] = context.sources[0].model_copy(update={"fetched_at": data.issued_at})
    assert compare_releases(*first, data, context).events == []


def test_advisory_before_counts_redacts_text_and_deduplicates_shared_unmatched(tmp_path):
    first = release(tmp_path)
    second = later(release(tmp_path, "advisory"))
    changes = compare_releases(*first, *second)
    assert changes.previous_release_id == first[1].release_id
    assert changes.issued_at == second[0].issued_at
    assert [e.reason for e in changes.events if e.reason != "source_checks_changed"] == [
        "orders_changed",
        "notices_changed",
        "weather_changed",
        "earlier_expiry",
    ]
    assert changes.events[2].places == ["soldotna_creek_park"]
    assert len(set(e.event_id for e in changes.events)) == len(changes.events)
    payload = changes.model_dump_json()
    assert (
        "https" not in payload
        and "Example" not in payload
        and second[1].point_checks["soldotna_creek_park"].point not in payload
    )
    assert ChangeSet.model_validate_json(payload) == changes
    assert changes == compare_releases(*first, *second)


def test_order_edits_with_same_url_and_coverage_loss(tmp_path):
    first = release(tmp_path, "advisory")
    second = later(first)
    context = second[1]
    context.unresolved_orders[0].summary = "New boundary"
    context.waters[0] = context.waters[0].model_copy(update={"orders_check_status": "failed"})
    context.access_references.clear()
    changes = compare_releases(*first, *second)
    assert [e.reason for e in changes.events] == [
        "orders_changed",
        "water_checks_changed",
        "places_changed",
    ]
    assert [w.water_id for w in changes.events[1].waters] == [context.waters[0].water_id]
    assert changes.events[2].places == ["soldotna_creek_park"]
    second[1].unresolved_orders[0].summary = "Other boundary"
    assert changes.events[0].event_id != compare_releases(*first, *second).events[0].event_id


@pytest.mark.parametrize(
    "offset,count,reason",
    [
        (0, 1, "count_revised"),
        (1, 0, "count_advanced"),
        (-1, 1, "count_regressed"),
    ],
)
def test_kasilof_zero_revision_or_new_date_never_changes_kenai(tmp_path, offset, count, reason):
    first = release(tmp_path)
    second = later(first)
    station = second[0].stations[1]
    value = Observation(day=station.observation.day + timedelta(days=offset), daily_count=count)
    second[0].stations[1] = station.model_copy(update={"observation": value})
    (event,) = compare_releases(*first, *second).events
    assert (event.reason, event.station_id, event.run_id) == (reason, "41", "420")


def test_failed_check_is_not_a_count_revision(tmp_path):
    first = release(tmp_path)
    source, station = compare_releases(*first, *later(release(tmp_path, "outage"))).events
    assert source.reason == "source_checks_changed" and source.sources == [KASILOF]
    assert station.reason == "station_coverage_changed" and station.station_id == "41"


def test_expired_at_boundary_and_off_season_are_distinct(tmp_path):
    first = release(tmp_path)
    second = later(first)
    interval = {"expires_at": second[0].issued_at}
    boundary = tuple(x.model_copy(update=interval) for x in first)
    assert [e.reason for e in compare_releases(*boundary, *second).events] == ["previous_expired"]
    result = compare_releases(*first, *release(tmp_path, "winter"))
    assert [event.reason for event in result.events] == [
        "previous_expired",
        "source_checks_changed",
        "station_coverage_changed",
        "station_coverage_changed",
    ]


def test_incomplete_or_incompatible_pairs_are_rejected(tmp_path):
    first = release(tmp_path)
    second = later(first)
    outage = release(tmp_path, "outage")
    research = tuple(x.model_copy(update={"mode": "local_research"}) for x in second)
    for invalid in [
        (*first, *outage),  # Same issue, different release.
        (*second, *first),
        (*first, *research),
        (first[0], outage[1], *second),
        (*first, second[0], first[1]),
        (*first, second[0], second[1].model_copy(update={"release_id": first[1].release_id})),
        (*first, second[0], second[1].model_copy(update={"waters": []})),
        (*first, second[0].model_copy(update={"stations": first[0].stations * 2}), second[1]),
    ]:
        with pytest.raises(ValueError):
            compare_releases(*invalid)
