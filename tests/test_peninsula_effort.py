from datetime import UTC, datetime, timedelta

import pytest

from kenai_engine.peninsula.effort import PracticeLog, PracticeRevision, practice_summary

ISSUE = datetime(2026, 7, 18, 12, tzinfo=UTC)
COMMON = dict(mode="synthetic", area="kenai", target="sockeye", method="sport_bank")


def log(**overrides):
    record = dict(
        **COMMON,
        outcome="fished",
        start=ISSUE - timedelta(hours=4),
        end=ISSUE - timedelta(hours=1),
        active_minutes=[90, 30],
        landed=0,
    )
    return PracticeLog(**(record | overrides))


def revision(slot, record, *, state="approved", consent=True, offset=0):
    return PracticeRevision(
        slot=slot,
        log=record,
        state=state,
        research_consent=consent,
        available_at=ISSUE + timedelta(minutes=offset),
    )


def rate(rows, *, method="sport_bank", offset=0):
    return practice_summary(
        rows, area="kenai", method=method, as_of=ISSUE + timedelta(minutes=offset)
    )


def test_pooled_denominators_preserve_zeros_and_independent_net_effort():
    a = revision(1, log())
    b = revision(2, log(active_minutes=[180, 60], landed=6, kept=2))
    c = revision(3, log(method="personal_use_net", active_minutes=[120], landed=3))
    canceled = revision(4, PracticeLog(**COMMON, outcome="canceled"))
    rows = [
        a,
        a,
        b,
        c,
        canceled,
        revision(5, log(), state="pending"),
        revision(6, log(), consent=False),
    ]
    bank = rate(rows)
    assert bank["zero_catch_trips"] == 1 and bank["trips"] == 2 and bank["unit"] == "angler_hour"
    assert bank["active_minutes"] == 360 and bank["landed_per_unit"] == 1
    assert bank["exclusions"] == {"canceled": 1, "pending": 1, "no_consent": 1, "other_study": 1}
    net = rate(rows, method="personal_use_net")
    assert net["unit"] == "net_hour" and net["landed_per_unit"] == 1.5
    assert net["publication"] == bank["publication"] == "withheld"


def test_corrections_and_withdrawal_recompute_at_issue():
    row = revision(1, log(landed=6))
    corrected = revision(1, log(landed=2), offset=1)
    gone = revision(1, None, state="withdrawn", consent=False, offset=2)
    rows = [gone, row, corrected]
    assert rate(rows)["landed_per_unit"] == 3
    assert rate(rows, offset=1)["landed_per_unit"] == 1
    assert rate(rows, offset=2)["landed_per_unit"] is None
    with pytest.raises(ValueError, match="withdrawn"):
        rate([*rows, revision(1, log(), offset=3)], offset=3)
    with pytest.raises(ValueError, match="Conflicting"):
        rate([row, revision(1, log())])


@pytest.mark.parametrize(
    "values",
    [
        {"mode": "live"},
        {"address": "private"},
        {"landed": False},
        {"landed": None},
        {"kept": 2},
        {"active_minutes": [181]},
        {"active_minutes": []},
        {"active_minutes": [0]},
        {"outcome": "canceled"},
        {"end": ISSUE + timedelta(minutes=1)},
        {"end": ISSUE - timedelta(hours=5)},
    ],
)
def test_invalid_logs_never_enter_rehearsal(values):
    with pytest.raises(ValueError):
        revision(1, log(**values))


def test_repeated_hour_in_alaska_counts_elapsed_minutes():
    from zoneinfo import ZoneInfo

    zone = ZoneInfo("America/Anchorage")
    start = datetime(2026, 11, 1, 1, 30, tzinfo=zone)
    end = start.replace(fold=1)
    trip = log(start=start, end=end, active_minutes=[60])
    with pytest.raises(ValueError, match="completed"):
        PracticeRevision(slot=1, available_at=start, state="approved", log=trip)
    submitted = PracticeRevision(
        slot=1, available_at=end, state="approved", research_consent=True, log=trip
    )
    assert (
        practice_summary([submitted], area="kenai", method="sport_bank", as_of=start)["trips"] == 0
    )
    assert practice_summary([submitted], area="kenai", method="sport_bank", as_of=end)["trips"] == 1


def test_restored_rehearsal_replays_exclusions_and_withdrawals_before_recounting():
    original = revision(1, log(landed=4))
    backup = [original, revision(2, log()), revision(3, log(landed=2))]
    removed = revision(1, None, state="withdrawn", consent=False, offset=1)
    excluded = revision(3, log(landed=2), state="excluded", offset=2)
    restored = [removed, excluded, *backup, original, removed]
    result = rate(restored, offset=2)
    assert result["publication"] == "withheld"
    assert result["exclusions"] == {"withdrawn": 1, "excluded": 1}
    assert result["trips"] == result["zero_catch_trips"] == 1
    assert result["landed_per_unit"] == 0
    assert result == rate([*backup, removed, excluded], offset=2)
