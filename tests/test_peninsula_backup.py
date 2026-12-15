from datetime import UTC, date, datetime

import pytest

from kenai_engine.peninsula.backup import BackupDecision, Candidate, decide_backup
from kenai_engine.peninsula.trips import TripRequest

DAY = date(2026, 7, 17)
NOW = datetime(2026, 7, 17, 18, tzinfo=UTC)


def activity(**changes):
    return Candidate(
        **{
            "activity_id": "visit",
            "activity": "Visit",
            "place_id": "park",
            "place": "Park",
            "entrance_id": "main",
            "entrance": "Main",
            "origin": "Soldotna",
            "category": "walk",
            "day": DAY,
            "next_check": date(2026, 7, 18),
            "sources": ["https://example.org/park"],
            "opens": "10:00",
            "closes": "17:00",
            "outbound_minutes": 25,
            "parking_minutes": 10,
            "visit_minutes": 60,
            "return_minutes": 30,
            "cost_cents": 0,
            "step_free": True,
            **changes,
        }
    )


def plan(*options, disruption="fishing", affected_id=None, **changes):
    request = TripRequest(
        **{
            "start": DAY,
            "departure": "12:00",
            "deadline": "16:00",
            "origin": "Soldotna",
            "access": "Step-free route",
            "budget_cents": 500,
            **changes,
        }
    )
    return decide_backup(
        request, list(options), issued_at=NOW, disruption=disruption, affected_id=affected_id
    )


def test_cutoff_and_public_replay():
    c = activity(unknowns=["Check café hours."])
    decision = plan(c)
    assert decision.state == "match"
    assert decision.alternative.latest_departure == "13:40"
    assert decision.alternative.cost_max_cents == 0
    assert decision.alternative.unknowns == c.unknowns
    assert plan(c, departure="13:40").state == "match"
    assert plan(c, departure="13:41").state == "no_match"
    payload = decision.model_dump_json()
    assert BackupDecision.model_validate_json(payload) == plan(c)
    for private in ("Soldotna", "budget_cents", "Step-free route", "12:00", "estimates"):
        assert private not in payload


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"opens": "14:16"}, "available time"),
        ({"closes": "13:34"}, "closing"),
        ({"last_start": "12:34"}, "last start"),
        ({"return_minutes": None}, "return route"),
        ({"outbound_minutes": None}, "outbound"),
        ({"step_free": False}, "does not meet"),
        ({"step_free": None}, "Verify"),
        ({"cost_cents": None}, "total party"),
        ({"cost_max_cents": 501}, "budget"),
        ({"next_check": DAY}, "evidence"),
        ({"sources": []}, "evidence"),
        ({"closed": True}, "closed"),
        ({"category": "Bank fishing"}, "fishing"),
        ({"checks": ["Confirm shuttle."]}, "shuttle"),
    ],
)
def test_gap_preserves_deadline(changes, reason):
    result = plan(activity(**changes))
    assert result.state == "no_match" and result.alternative is None
    assert result.deadline == "16:00" and reason in result.checks[0]


def test_disruption_scope():
    front, back = activity(), activity(entrance_id="back")
    assert plan(front).state == "match"
    assert plan(front, back, disruption="place", affected_id="park").state == "no_match"
    assert plan(front, disruption="entrance", affected_id="main").state == "no_match"
    result = plan(front, back, disruption="entrance", affected_id="main")
    assert result.alternative.entrance_id == "back" and not result.checks


def test_hours_and_last_start_limit_departure():
    assert plan(activity(closes="14:00")).alternative.latest_departure == "12:25"
    assert plan(activity(last_start="13:30")).alternative.latest_departure == "12:55"
    assert plan(activity(), hours=2).state == "no_match"
    assert plan(activity(opens="14:15", cost_max_cents=500)).state == "match"


def test_missing_service_and_ambiguous_time():
    assert "round-trip" in plan().checks[0]
    assert "departure" in plan(activity(), departure=None).checks[0]
    result = plan(activity(), start=date(2026, 11, 1), departure="01:30")
    assert result.state == "no_match" and "clock change" in result.checks[0]
