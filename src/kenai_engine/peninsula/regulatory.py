"""Classify Northern Kenai references without using headline keywords as evidence."""

from datetime import date
from urllib.parse import parse_qs, urlsplit

from kenai_engine.models import Regulation
from kenai_engine.peninsula.context import Context
from kenai_engine.peninsula.official import OfficialChecks
from kenai_engine.sources.regional_orders import KING_CLOSURES, REVIEWED
from kenai_engine.spot_rules import KING_UPDATE

AFFECTED = ["king", "lingcod", "rockfish"]
# Verified provisions in the fingerprinted agency releases, not listing dates.
REGIONAL_ACTIONS = {"4058": date(2026, 6, 26), "4036": date(2026, 5, 28)}
INFORMATION = {"4117", "4035", "3989", "3955", "3869", "3786"}


def classification(row: Regulation | None, day: date) -> str:
    if not row or row.manual_review_required:
        return "unresolved"
    url = row.source_url or ""
    closure = KING_CLOSURES.get(url)
    if closure and row.notice_kind == "emergency_order":
        start, end = closure[:2]
        # A date alone cannot resolve a partial opening or closing day.
        return "active" if start < day < end else "unresolved"
    if row.status in {"closed", "restricted"}:
        if row.effective_date and row.expires_date and row.effective_date < day < row.expires_date:
            return "active"
        return "unresolved"
    nrid = parse_qs(urlsplit(url).query).get("NRID", [""])[0]
    if nrid not in REVIEWED or row.summary != REVIEWED[nrid][1] or nrid == "4044":
        return "unresolved"
    if nrid in REGIONAL_ACTIONS:
        end = date(2026, 12, 31)
        if row.expires_date == end and REGIONAL_ACTIONS[nrid] < day < end:
            return "active"
        return "unresolved"
    if nrid in INFORMATION:
        return "information"
    # Scope is the monitored Kenai waters, not the Kasilof or coastal fisheries.
    return "reviewed" if nrid in {"3872", "3834", "4003"} else "unresolved"


def classify_notices(context: Context, official: OfficialChecks, day: date, current: bool):
    reviewed = {o.source_url: o for o in context.reviewed_notices or []}
    for order in context.emergency_orders:
        if order.source_url:
            reviewed[order.source_url] = order
    unresolved = list(context.unresolved_orders or [])
    rows = []
    seen = set()
    for item in official.orders.items:
        url = item.url
        seen.add(url)
        row = reviewed.get(url)
        kind = classification(row, day)
        if not row or row.title[:160] != item.title or row.expires_date != item.expires:
            kind = "unresolved"
        elif (
            url == KING_UPDATE
            and official.proposal == "pending"
            and row.notice_kind == "press_release"
            and row.summary == REVIEWED["4044"][1]
        ):
            kind = "pending"
            unresolved = [o for o in unresolved if o != row]
        if any(o.source_url == url for o in unresolved):
            kind = "unresolved"
        rows.append(
            dict(
                title=item.title,
                source_url=url,
                classification=kind,
                species=AFFECTED if kind == "pending" else [],
            )
        )
    # The listing can expire before the state has filed a final rule.
    if KING_UPDATE not in seen:
        kind = (
            "pending"
            if official.proposal == "pending" and KING_UPDATE not in reviewed
            else "unresolved"
        )
        rows.append(
            dict(
                title="Statewide fish identification and length rules",
                source_url=KING_UPDATE,
                classification=kind,
                species=AFFECTED if kind == "pending" else [],
            )
        )
    if current:
        for item in rows:
            if item["classification"] == "unresolved" and not any(
                o.source_url == item["source_url"] for o in unresolved
            ):
                unresolved.append(
                    Regulation(
                        title=item["title"],
                        source_url=item["source_url"],
                        summary="",
                        status="unknown",
                        manual_review_required=True,
                    )
                )
    return rows, unresolved
