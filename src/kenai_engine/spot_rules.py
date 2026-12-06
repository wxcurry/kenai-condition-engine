"""Partial, dated sport-fishing rulebook coverage; never infer an order's footprint."""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from kenai_engine.models import (
    AccessPin,
    RegionalOrderCheck,
    Regulation,
    SourceHealth,
    SpotRules,
    SpotRulesReport,
    WaterRules,
)
from kenai_engine.public_access import FACILITIES
from kenai_engine.sources.regional_orders import KENAI_BOOK, KING_CLOSURES

GUIDES = "https://www.adfg.alaska.gov/index.cfm?adfg=fishingSportFishingInfo.scregs"
PDF = KENAI_BOOK
ORDERS = "https://www.adfg.alaska.gov/sf/EONR/"
NORTHERN_LIST = ORDERS + "index.cfm?ADFG=area.list&AreaID=5&Year=2026"
COHO_NOTICE = ORDERS + "index.cfm?ADFG=region.NR&NRID=4111&Year=2026"
KING_UPDATE = ORDERS + "index.cfm?ADFG=region.NR&Year=2026&NRID=4044"
KING_PROPOSAL = "https://aws.state.ak.us/OnlinePublicNotices/Notices/View.aspx?id=225842"
# Explicit coverage: newly registered facilities do not inherit this review.
DECEMBER_MAINSTEM = {
    "izaak_walton_kenai",
    "morgans_landing_kenai",
    "funny_river_srs_kenai",
    "gilman_river_center_kenai",
    "soldotna_creek_park_kenai",
    "visitor_center_boardwalk_kenai",
    "centennial_park_kenai",
    "big_eddy_kenai",
    "pillars_launch_kenai",
    "cunningham_park_kenai",
}
# Keys identify fishing waters, not access points or gauge catchments.
WATERS = {
    "cooper_landing_upper_kenai": [
        ("cooper_main", "Kenai mainstem below Kenai Lake outlet markers", 10)
    ],
    "russian_river_confluence": [
        ("area_a", "Area A: Kenai mainstem between the powerline and lower ferry markers", 11),
        ("area_b", "Area B: marked sanctuary, including the lowest Russian River", 11),
        ("outside_ab", "Kenai mainstem outside marked Areas A and B (see map)", 11),
        (
            "russian_above",
            "Russian River above the sanctuary marker to the marker below the falls",
            12,
        ),
    ],
    "middle_kenai_skilak_outlet": [
        ("skilak_below", "Kenai mainstem below the Skilak outlet markers (not the lake)", 5)
    ],
    "soldotna": [("soldotna_main", "Soldotna mainstem, not tributaries or special areas", 5)],
    "lower_kenai_tidewater": [
        ("tidewater_main", "Tidewater mainstem below Moose River, outside special areas", 5)
    ],
    "kenai_river_mouth": [
        ("mouth_river", "River side of the mouth (not Cook Inlet or personal-use dipnetting)", 5)
    ],
}


WATERS.update(
    {
        key: [
            (
                water_id,
                label,
                16
                if water_id == "izaak_walton_moose"
                else 5
                if water_id in DECEMBER_MAINSTEM
                else None,
            )
            for water_id, label in facility.waters.items()
        ]
        for key, facility in FACILITIES.items()
    }
)


def _excerpt(key: str, day: date) -> str | None:
    if day.year != 2026:
        return None
    md = day.month, day.day
    single = "Sport-fishing tackle: one artificial lure or fly, single hook, no bait."
    if day.month == 12 and key in DECEMBER_MAINSTEM:
        scope = {
            "izaak_walton_kenai": "Kenai side only; the marked confluence has seasonal exceptions.",
            "morgans_landing_kenai": "This pin does not establish the Morgan's Hole boundary.",
            "funny_river_srs_kenai": "Not the Funny River tributary.",
            "soldotna_creek_park_kenai": "Boardwalk facing the Kenai, not Soldotna Creek.",
            "pillars_launch_kenai": "A launch does not establish the boat's fishing destination.",
        }.get(
            key, "Applies to the named mainstem water, not adjacent creeks or the facility itself."
        )
        return f"December mainstem baseline: {single} {scope} Check species and marked-area rules."
    if day.month == 12 and key == "izaak_walton_moose":
        return (
            "Moose River only, from its mouth to the upstream edge of the Sterling Highway "
            "Bridge: no king salmon fishing. The booklet provides a year-round season for "
            "other species here; that is not a harvest limit. Use one artificial lure or fly "
            "without bait, one hook, maximum 3/8-inch gap. Do not extend this rule upstream."
        )
    if key in {"cooper_main", "outside_ab"}:
        return single + " Maximum hook gap: 3/8 inch."
    if key == "skilak_below":
        return single
    if key in {"soldotna_main", "tidewater_main", "mouth_river"}:
        return (
            single
            if md <= (8, 15) or md >= (12, 1)
            else (
                "The general tackle provision permits bait and multiple hooks; special areas "
                "and emergency orders may be more restrictive."
            )
        )
    if key == "area_b":
        if (5, 1) <= md <= (7, 14):
            return "The printed sanctuary rule closes sport fishing for all species."
        if (7, 15) <= md <= (8, 20):
            return "Artificial flies only; see the map for fly specifications and species limits."
        return "Sockeye fishing is closed under the printed rule." + (
            " Coho fishing is also closed." if md >= (11, 1) or md < (5, 1) else ""
        )
    if key not in {"area_a", "russian_above"}:
        return None
    if (5, 1) <= md <= (6, 10):
        return "The printed rule closes sport fishing for all species."
    if (6, 11) <= md <= (8, 20):
        return "Artificial flies only; see the official fly specifications."
    if key == "area_a":
        return "The printed rule closes fishing for sockeye."
    return "Outside the printed sockeye season (June 11 to August 20). See species-specific rules."


def build_spot_rules(
    day: date,
    locations: list[tuple[str, str]],
    orders: list[Regulation],
    health: list[SourceHealth],
    *,
    regional_check: RegionalOrderCheck | None = None,
    report_time: datetime | None = None,
) -> SpotRulesReport:
    current = any(
        h.source == "adfg_emergency_orders" and h.status == "ok" and h.freshness_status == "current"
        for h in health
    )
    ids = {key for choices in WATERS.values() for key, _, _ in choices}

    def resolved(order: Regulation) -> bool:
        return bool(
            current
            and order.reviewed_water_ids
            and set(order.reviewed_water_ids) <= ids
            and not order.manual_review_required
            and order.status != "unknown"
            and order.source_url
            and order.effective_date
            and order.expires_date
            and order.effective_date < day < order.expires_date
        )

    status = "not_checked"
    if regional_check:
        if regional_check.checked_at != regional_check.attempted_at:
            status = "failed"
        elif report_time and timedelta(0) <= report_time - regional_check.checked_at <= timedelta(
            days=1
        ):
            status = "current"
        else:
            status = "stale"
    unresolved = [o for o in orders if not resolved(o)]
    known = {o.source_url for o in orders}
    reviewed = []
    if regional_check:
        reviewed = [
            o
            for o in regional_check.notices
            if o.notice_kind and (not o.expires_date or o.expires_date >= day)
        ]
        unresolved.extend(
            o
            for o in regional_check.notices
            if o.manual_review_required
            and o.source_url not in known
            and (not o.expires_date or o.expires_date >= day)
        )
    spots = []
    for location_id, name in locations:
        waters = [
            WaterRules(
                water_id=key,
                water=label,
                orders_last_attempt_at=regional_check.attempted_at if regional_check else None,
                orders_last_checked_at=regional_check.checked_at if regional_check else None,
                orders_check_status=status,
                unmatched_notice_count=len(unresolved),
                order_review_note=(
                    "December 6, 2026 review: no active sport-fishing order for this named "
                    "water was identified on the Northern Kenai listing. Drainage coho order "
                    "2-SS-1-49-26 ended November 30; it is not a current limit. "
                    "Not a determination that fishing or retention is allowed."
                    if not regional_check
                    and day == date(2026, 12, 6)
                    and key in DECEMBER_MAINSTEM | {"izaak_walton_moose"}
                    else None
                ),
                baseline_excerpt=_excerpt(key, day),
                rulebook_url=(f"{PDF}#page={page}" if page else PDF)
                if day.year == 2026
                else GUIDES,
                matched_orders=[o for o in orders if resolved(o) and key in o.reviewed_water_ids],
            )
            for key, label, page in WATERS[location_id]
        ]
        for water in waters:
            lower = DECEMBER_MAINSTEM | {
                "skilak_below",
                "soldotna_main",
                "tidewater_main",
                "mouth_river",
            }
            upper = {"cooper_main", "outside_ab", "area_a", "area_b", "russian_above"}
            if day.year == 2026 and water.water_id in lower | upper | {"izaak_walton_moose"}:
                page = (
                    16
                    if water.water_id == "izaak_walton_moose"
                    else 15
                    if water.water_id == "russian_above"
                    else 11
                    if water.water_id in {"area_a", "area_b"}
                    else 10
                    if water.water_id in upper
                    else 1
                )
                water.king_decision_sources = [
                    f"{PDF}#page={page}",
                    NORTHERN_LIST,
                    "https://www.law.cornell.edu/regulations/alaska/5-AAC-57.120",
                ]
                if not (
                    regional_check
                    and regional_check.king_book_verified
                    and status == "current"
                    and regional_check.checked_at
                    and regional_check.checked_at.astimezone(ZoneInfo("America/Anchorage")).date()
                    == day
                ):
                    water.king_decision_note = (
                        "No verified rulebook and order check for this Alaska date."
                    )
                elif water.matched_orders or any(
                    o.notice_kind != "press_release" for o in unresolved
                ):
                    water.king_decision_note = (
                        "Order coverage needs review; do not assume an opening."
                    )
                elif water.water_id in lower and (day.month, day.day) <= (8, 15):
                    water.king_decision_note = (
                        "Seasonal lower-river order dates, size limits and reach need review; "
                        "targeting and retention are not verified."
                    )
                    if day.month < 5:
                        water.king_decision_note = (
                            "No opening verified for this reach. Standing limits, only if open: "
                            "under 20 inches, 10 bag and possession; 20 to under 34 inches, "
                            "one bag and possession; 34 inches or longer, no retention. "
                            "The 2026 booklet describes a closure, but the reviewed early-run "
                            "order starts May 1."
                        )
                    for notice in reviewed:
                        closure = KING_CLOSURES.get(notice.source_url)
                        if (
                            closure
                            and notice.notice_kind == "emergency_order"
                            and not notice.manual_review_required
                            and closure[0] < day < closure[1]
                        ):
                            water.king_target = water.king_keep = "no"
                            water.king_decision_sources.append(closure[2])
                            water.king_decision_note = (
                                "ADF&G closes this mainstem reach to directed king fishing, "
                                "including catch-and-release, and retention of kings of any size."
                            )
                else:
                    water.king_target = water.king_keep = "no"
                    water.king_decision_note = (
                        f"{day.isoformat()} Alaska-date review: no king season on this named "
                        "freshwater reach, including for kings under 20 inches. "
                        "No directed catch-and-release or retention. Not a ban on all fishing."
                    )
                    if water.water_id == "pillars_launch_kenai":
                        water.king_decision_note += " Actual boat destination: not verified."
                    if water.water_id == "mouth_river":
                        water.king_decision_note += " Cook Inlet side: not assessed."
            if water.water_id in lower:
                if day.year == 2026 and day.month <= 4:
                    water.king_decision_note += (
                        " Historical archive review: the February 9 Kenai early-run order "
                        "took effect May 1. Northern Kenai's first dated 2026 fishing report "
                        "was May 22. Neither establishes a January-April decision here."
                    )
                    water.king_decision_sources.extend(
                        [
                            ORDERS + "index.cfm?ADFG=area.list&AreaID=5&Year=2025",
                            ORDERS + "index.cfm?ADFG=region.NR&Year=2026&NRID=3979",
                            "https://www.adfg.alaska.gov/sf/FishingReports/index.cfm?"
                            "ADFG=R2.archive&Area_key=5&Year=2026",
                        ]
                    )
                target = water.king_target.replace("_", " ")
                keep = water.king_keep.replace("_", " ")
                water.king_decision_note += (
                    f" Under 20 inches: target: {target}; keep: {keep}."
                    f" 20 inches or longer: target: {target}; keep: {keep}."
                )
            if day >= date(2026, 12, 6) and any(
                o.source_url == KING_UPDATE and o.notice_kind == "press_release" for o in reviewed
            ):
                water.king_salmon_guidance = (
                    "Statewide evidence rules concern possession of a lawfully retained king, "
                    "not whether you may fish for one. As of Dec. 6, 2026, no effective date "
                    "was verified for the proposed new species/length evidence requirement. "
                )
                page = 1
                if water.water_id == "izaak_walton_moose":
                    page = 16
                    water.king_salmon_guidance += (
                        "The 2026 booklet closes the Moose River from its mouth to the upstream "
                        "edge of the Sterling Highway bridge to king fishing year-round."
                    )
                elif water.water_id in {"cooper_main", "outside_ab"}:
                    page = 10
                    water.king_salmon_guidance += (
                        "The 2026 mainstem booklet closes king fishing here."
                    )
                else:
                    page = (
                        11
                        if water.water_id in {"area_a", "area_b"}
                        else (15 if water.water_id == "russian_above" else 1)
                    )
                    water.king_salmon_guidance += (
                        "This statewide notice does not determine the local fishing season."
                    )
                water.king_salmon_sources = [KING_UPDATE, KING_PROPOSAL, f"{PDF}#page={page}"]
            if water.order_review_note:
                water.order_review_sources = [NORTHERN_LIST, COHO_NOTICE]
        facility = FACILITIES.get(location_id)
        pin = AccessPin(lat=facility.lat, lon=facility.lon) if facility else None
        spots.append(SpotRules(location_id=location_id, name=name, waters=waters, access_pin=pin))
    return SpotRulesReport(
        alaska_date=day,
        orders_url=ORDERS,
        spots=spots,
        orders_check=(
            "Listing checked; exact coverage is not assured."
            if current
            else "Emergency-order source not verified as current."
        ),
        unresolved_orders=unresolved,
        reviewed_regional_notices=reviewed,
    )
