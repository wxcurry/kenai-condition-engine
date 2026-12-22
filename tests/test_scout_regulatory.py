from datetime import date
from types import SimpleNamespace

import pytest

from kenai_engine.models import Regulation
from kenai_engine.peninsula.regulatory import classification, classify_notices
from kenai_engine.sources.regional_orders import REVIEWED
from kenai_engine.spot_rules import KING_UPDATE

DAY = date(2026, 12, 22)


def notice(number):
    return Regulation(
        title="Agency notice",
        status="unknown",
        source_url=KING_UPDATE.replace("4044", number),
        expires_date=date(2026, 12, 31),
        summary=REVIEWED[number][1],
        manual_review_required=number == "4044",
        notice_kind="press_release",
    )


@pytest.mark.parametrize(
    ("number", "expected"),
    [
        ("4036", "active"),
        ("4058", "active"),
        ("4117", "information"),
        ("3834", "reviewed"),
    ],
)
def test_reviewed_release_and_changed_body(number, expected):
    row = notice(number)
    assert classification(row, DAY) == expected
    row.summary = "Changed release"
    assert classification(row, DAY) == "unresolved"


@pytest.mark.parametrize("status", ["review", "pending", "unavailable"])
def test_only_confirmed_proposal_leaves_unmatched_water_count(status):
    proposal = notice("4044")
    other = notice("4058").model_copy(update={"manual_review_required": True})
    context = SimpleNamespace(
        reviewed_notices=[proposal], unresolved_orders=[proposal, other], emergency_orders=[]
    )
    item = SimpleNamespace(url=KING_UPDATE, title=proposal.title, expires=proposal.expires_date)
    official = SimpleNamespace(proposal=status, orders=SimpleNamespace(items=[item]))
    rows, unmatched = classify_notices(context, official, DAY, True)
    if status == "pending":
        assert unmatched == [other]
        assert rows[0]["classification"] == "pending"
        assert rows[0]["species"] == ["king", "lingcod", "rockfish"]
    else:
        assert unmatched == [proposal, other]
        assert rows[0]["classification"] == "unresolved"
    item.title = "Unexpected update"
    assert classify_notices(context, official, DAY, True)[1] == [proposal, other]
    assert context.unresolved_orders == [proposal, other]


def test_listing_expiration_is_not_an_effective_date():
    context = SimpleNamespace(reviewed_notices=[], unresolved_orders=[], emergency_orders=[])
    official = SimpleNamespace(proposal="pending", orders=SimpleNamespace(items=[]))
    rows, unmatched = classify_notices(context, official, date(2027, 1, 1), True)
    assert rows[0]["classification"] == "pending" and unmatched == []
    official.proposal = "review"
    assert (
        classify_notices(context, official, date(2027, 1, 19), True)[1][0].source_url == KING_UPDATE
    )
