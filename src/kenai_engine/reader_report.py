"""Fast, static field guide. Display scope is narrower than the input data."""

from collections import defaultdict
from datetime import date, datetime
from html import escape
from math import isfinite
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from kenai_engine.models import LocationCondition, Regulation, Report, SpotRules, WaterRules
from kenai_engine.seasonal_sources import active_fish_count_runs

AK = ZoneInfo("America/Anchorage")
ADF = "https://www.adfg.alaska.gov/sf/EONR/"
NWS = "https://alerts.weather.gov/"
SPORT = "https://www.adfg.alaska.gov/index.cfm?adfg=fishingSportFishingInfo.scregs"
GROUPS = {
    "soldotna": "Soldotna",
    "upper": "Upper Kenai & Russian River",
    "middle": "Middle Kenai",
    "lower": "Lower Kenai & river mouth",
    "kasilof": "Kasilof River",
}
REFERENCE_WATERS = {"area_b", "russian_above", "izaak_walton_moose", "pillars_launch_kenai"}


def _link(url: str | None, label: str) -> str:
    if not url:
        return ""
    p = urlsplit(url)
    host = p.hostname or ""
    if (
        p.scheme != "https"
        or p.username
        or p.password
        or not (
            host.endswith((".alaska.gov", ".state.ak.us", ".weather.gov", ".noaa.gov", ".usgs.gov"))
            or host in {"alaska.gov", "weather.gov", "aa.usno.navy.mil", "www.google.com"}
        )
    ):
        return ""
    return f'<a href="{escape(url)}">{escape(label)}</a>'


def _date_text(value: date) -> str:
    return f"{value:%b} {value.day}, {value.year}"


def _ak_time(value: datetime | None) -> str:
    if value is None or value.tzinfo is None:
        return "Not recorded"
    t = value.astimezone(AK)
    return f"{_date_text(t.date())} at {t.strftime('%I:%M %p %Z').lstrip('0')}"


def _timestamp(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        t = datetime.fromisoformat(value)
        return t if t.tzinfo is not None else None
    except ValueError:
        return None


def _published_time(value: str | None) -> str:
    if not value:
        return "Not specified"
    dt = _timestamp(value)
    if dt:
        return _ak_time(dt)
    try:
        return _date_text(date.fromisoformat(value))
    except ValueError:
        return escape(value)


def _order(order: Regulation) -> str:
    start = _date_text(order.effective_date) if order.effective_date else "start not verified"
    end = _date_text(order.expires_date) if order.expires_date else "end not verified"
    return (
        f"<p><strong>{escape(order.title)}</strong> ({start} to {end}). "
        f"{escape(order.summary)} {_link(order.source_url, 'Official ADF&G notice')}</p>"
    )


def _priority(report: Report) -> str:
    cards = []
    for notice in report.priority_notices:
        # Unresolved proposals or unmapped orders are not applied to a selected water.
        if notice.label == "Order needs review":
            continue
        impact = "notice--critical" if notice.label.startswith("Closure") else "notice--warning"
        details = [
            ("Area", escape(notice.area or "Scope not verified; check the official notice")),
            ("Species", escape(notice.species or "Not specified")),
            ("From", _published_time(notice.starts)),
            ("Through", _published_time(notice.ends)),
        ]
        metadata = " · ".join(f"{name}: {value}" for name, value in details)
        cards.append(
            f'<aside class="notice {impact}"><strong>{escape(notice.label)}: '
            f'{escape(notice.title)}</strong><p class="muted">{metadata}</p>'
            f"<details><summary>Notice details</summary><p>{escape(notice.details)}</p>"
            f"{_link(notice.official_url, 'Official agency notice')}</details></aside>"
        )
    return "".join(cards)


def _unresolved(report: Report) -> str:
    rules = report.spot_rules
    unmapped = rules.unresolved_orders if rules else []
    review = [n for n in report.priority_notices if n.label == "Order needs review"]
    shown = {(o.source_url or "", o.title) for o in unmapped}
    items = [_order(o) for o in unmapped]
    items.extend(
        f"<p><strong>{escape(n.title)}</strong> {escape(n.details)} "
        f"{_link(n.official_url, 'Official agency notice')}</p>"
        for n in review
        if (n.official_url, n.title) not in shown
    )
    reviewed = []
    if rules:
        for kind, label in (
            ("emergency_order", "Reviewed emergency orders"),
            ("press_release", "Reviewed press releases"),
        ):
            rows = [o for o in rules.reviewed_regional_notices if o.notice_kind == kind]
            if rows:
                reviewed.append(
                    f"<details><summary>{label}</summary>"
                    f"{''.join(_order(row) for row in rows)}</details>"
                )
    if not items and not reviewed:
        return ""
    count = f" ({len(items)} need review)" if items else ""
    needs_review = (
        "<h3>Not verified for a specific water</h3>"
        "<p>These notices are not assigned to the selected water.</p>" + "".join(items)
        if items
        else ""
    )
    return (
        f'<section class="card"><details><summary>Regional notices{count}</summary>'
        f"{needs_review}{''.join(reviewed)}</details></section>"
    )


def _rules(water: WaterRules, location: LocationCondition | None) -> tuple[str, str]:
    orders = "".join(
        f"<p><strong>{'Closure' if order.status == 'closed' else 'Restriction'} "
        f"verified in a reviewed order for this water.</strong></p>{_order(order)}"
        for order in water.matched_orders
    )
    check = location.nws_check if location else None
    if check and check.notices:
        hazards = "".join(
            f"<p><strong>{escape(n.title)}</strong>"
            f"{' (needs review)' if n.status == 'needs_review' else ''}. "
            f"{escape(n.reason)}</p>"
            for n in check.notices
        )
    elif not check or not check.verified:
        hazards = "<p>Weather alerts not verified for this access point.</p>"
    else:
        hazards = "<p>No active weather notice listed here. Not an all-clear.</p>"
    archival = ""
    if water.baseline_excerpt:
        archival += f"<p>{escape(water.baseline_excerpt)}</p>"
    archival += f"<p>{escape(water.king_decision_note)}</p>"
    if water.king_salmon_guidance:
        archival += f"<p>{escape(water.king_salmon_guidance)}</p>"
    archival += f"<p>Last regional order check: {_ak_time(water.orders_last_checked_at)}.</p>"
    if water.order_review_note:
        archival += f"<p>{escape(water.order_review_note)}</p>"
    cited = dict.fromkeys(
        water.king_decision_sources + water.king_salmon_sources + water.order_review_sources
    )
    archival += '<p class="link-row">' + "".join(_link(u, "Source record") for u in cited) + "</p>"
    status = (
        "<p><strong>King salmon:</strong> Target: "
        f"{'No (at report time)' if water.king_target == 'no' else 'Not verified'}; "
        f"keep: {'No (at report time)' if water.king_keep == 'no' else 'Not verified'}.</p>"
    )
    if water.unmatched_notice_count:
        archival += '<p><a href="#regional-notices">Regional notices need review</a>.</p>'
    return (
        '<aside class="notice notice--warning"><h3>Rules &amp; safety</h3>'
        "<strong>Rules not fully verified for this water.</strong>"
        f'{orders}{status}{hazards}<div class="link-row">'
        f"{_link(water.rulebook_url, 'Official rules')}"
        f"{_link(ADF, 'Orders')}{_link(NWS, 'Weather alerts')}</div></aside>",
        f"<details><summary>Rule details and source checks</summary>{archival}</details>",
    )


def _num(value: object) -> float | int | None:
    return (
        value
        if isinstance(value, int | float) and not isinstance(value, bool) and isfinite(value)
        else None
    )


def _metric(label: str, value: str) -> str:
    return f'<div class="metric"><dt>{escape(label)}</dt><dd>{escape(value)}</dd></div>'


def _gauge(location: LocationCondition | None, water_id: str) -> str:
    if not location or not location.gauge_context:
        return '<div class="card"><h3>Water readings</h3><p>No verified gauge assigned.</p></div>'
    gauge = location.gauge_context
    ref = water_id in REFERENCE_WATERS or (
        gauge.station_id == "15266300" and location.id != "soldotna"
    )
    station = f"USGS {gauge.station_id}"
    gauge_url = f"https://waterdata.usgs.gov/monitoring-location/USGS-{gauge.station_id}/"
    relationship = (
        "Upstream reference at Soldotna; not measured at this spot."
        if gauge.station_id == "15266300" and location.segment in {"lower", "mouth"}
        else "Kenai mainstem reference gauge; not measured in this selected water."
        if ref
        else gauge.relationship
    )
    level = _num(location.water.get("gage_height_ft"))
    flow = _num(location.water.get("discharge_cfs"))
    temp = _num(location.water.get("water_temp_f"))
    percentile = _num(location.water.get("flow_percentile"))
    observed = _timestamp(str(location.water.get("stage_observed_at") or ""))
    changes = []
    for change in gauge.stage_changes:
        if change.inches is None:
            label = "Unavailable"
        elif change.inches == 0:
            label = "Steady"
        else:
            verb = "Rising" if change.inches > 0 else "Falling"
            label = f"{verb} {abs(change.inches):g} in"
        changes.append(_metric(f"{change.hours} hr gauge trend", label))
    metrics = (
        _metric("Gauge height", f"{level:g} ft" if level is not None else "Unavailable")
        + _metric("River flow", f"{flow:,.0f} cfs" if flow is not None else "Unavailable")
        + _metric("Water temperature", f"{temp:.1f} °F" if temp is not None else "Unavailable")
        + "".join(changes)
        + _metric("Flow percentile", f"{percentile:g}" if percentile is not None else "Unavailable")
    )
    return (
        f'<div class="card"><h3>Water readings</h3><p>{escape(relationship)} '
        "Gauge height is not local water depth.</p>"
        f'<p class="muted">Gauge height observed: {_ak_time(observed)}.</p>'
        f'<dl class="metric-grid">{metrics}</dl>'
        f"{_link(gauge_url, station)}"
        "</div>"
    )


def _rating(location: LocationCondition | None, water_id: str) -> str:
    if not location or water_id in REFERENCE_WATERS:
        return (
            '<div class="card"><h3>Conditions score</h3>'
            "<p>No separate scored estimate for this exact water or launch destination.</p></div>"
        )
    if location.status in {"closed", "restricted", "unknown"}:
        return (
            f'<div class="card"><h3>Conditions score</h3><p>Reach status in this snapshot: '
            f"{escape(location.status)}. Check the rules and safety panel above.</p></div>"
        )
    reasons = list(dict.fromkeys(location.limiting_factors[:1] + location.contributing_factors[:1]))
    reasons = [
        reason
        for reason in reasons
        if not any(w in reason.lower() for w in ("regulation", "legal", "order", "closed"))
    ]
    reason_html = (
        "<ul>" + "".join(f"<li>{escape(x)}</li>" for x in reasons) + "</ul>" if reasons else ""
    )
    temperature = _num(location.water.get("water_temp_f"))
    stage = _num(location.water.get("gage_height_ft"))
    reading = ""
    if stage is not None:
        if (
            location.gauge_context
            and location.gauge_context.station_id == "15266300"
            and location.id != "soldotna"
        ):
            reading = f" · Reference gauge: {stage:g} ft"
        else:
            reading = f" · Gauge height: {stage:g} ft"
    if location.gauge_context:
        recent = next((c for c in location.gauge_context.stage_changes if c.hours == 3), None)
        if recent and recent.inches is not None:
            reading += (
                " · Gauge steady"
                if recent.inches == 0
                else f" · Gauge {'rising' if recent.inches > 0 else 'falling'} "
                f"{abs(recent.inches):g} in / 3 hr"
            )
    if temperature is not None:
        reading += f" · Water: {temperature:.1f} °F"
    return (
        '<div class="card"><h3>Fishing rating</h3>'
        f"<p><strong>Conditions score: {location.condition_score}/100</strong>{reading}</p>"
        f'{reason_html}<p class="muted">Reach estimate, not catch odds or permission to fish.</p>'
        "</div>"
    )


def _tides(report: Report) -> str:
    tides = report.lower_kenai_tides
    if not tides:
        return "<p>Kenai City Pier tide predictions unavailable in this report.</p>"
    rows = []
    for title, event in (("Next high", tides.next_high), ("Next low", tides.next_low)):
        if event:
            rows.append(
                f"<li>{title}: {_ak_time(event.predicted_at)} · {event.height_ft:g} ft</li>"
            )
    return (
        f"<p>NOAA predictions at Kenai City Pier, not measured current at this spot.</p>"
        f"<ul>{''.join(rows)}</ul>"
        f"{_link(tides.official_url, 'Latest NOAA tide predictions')}"
    )


def _spot_panel(
    report: Report, spot: SpotRules, water: WaterRules, location: LocationCondition | None
) -> str:
    ident = escape(f"panel-{spot.location_id}-{water.water_id}")
    pin = ""
    if spot.access_pin:
        coords = f"{spot.access_pin.lat:.5f},{spot.access_pin.lon:.5f}"
        url = f"https://www.google.com/maps/search/?api=1&query={coords}"
        pin = f"<p>{_link(url, 'Map to access pin')} (not a fishing boundary).</p>"
    tide = (
        f"<details><summary>Lower river tides</summary>{_tides(report)}</details>"
        if location
        and location.segment in {"lower", "mouth"}
        and water.water_id not in REFERENCE_WATERS
        else ""
    )
    brief, detail = _rules(water, location)
    return (
        f'<section class="spot-panel" id="{ident}" aria-labelledby="{ident}-title">'
        f'<p class="eyebrow">{escape(spot.name)}</p>'
        f'<h2 id="{ident}-title" tabindex="-1">{escape(water.water)}</h2>'
        f"{brief}{_rating(location, water.water_id)}{detail}"
        f"{_gauge(location, water.water_id)}{tide}{pin}</section>"
    )


def _kasilof(report: Report) -> str:
    k = report.kasilof_context
    if not k:
        return ""
    stage = f"{k.gage_height_ft:g} ft" if k.gage_height_ft is not None else "Unavailable"
    return (
        '<section class="spot-panel" id="panel-kasilof" aria-labelledby="panel-kasilof-title">'
        '<p class="eyebrow">Kenai Peninsula · separate fishery</p>'
        '<h2 id="panel-kasilof-title" tabindex="-1">Kasilof River</h2>'
        '<aside class="notice notice--warning"><h3>Rules &amp; safety</h3>'
        "<p>Rules and location-specific hazards are not verified here. "
        "Check the official sources before fishing.</p>"
        f'<div class="link-row">{_link(ADF, "ADF&G emergency orders")}'
        f"{_link(SPORT, 'Sport fishing rules')}"
        f"{_link(NWS, 'Weather alerts')}</div></aside>"
        '<div class="card"><h3>Water readings</h3>'
        f"<p>Gauge height: {stage}. "
        f"{_ak_time(k.stage_observed_at)}. Not local water depth.</p>"
        f"<p>Sockeye passage at the RM 8 counter: {_kasilof_count(report)}.</p>"
        '<p class="muted">No condition score assigned. '
        "These observations are separate from the Kenai.</p>"
        "</div></section>"
    )


def _kasilof_count(report: Report) -> str:
    k = report.kasilof_context
    if k and k.sockeye_daily_count is not None and k.sockeye_observed_on:
        return f"{k.sockeye_daily_count:,} on {_date_text(k.sockeye_observed_on)}"
    return (
        "Outside the seasonal count window"
        if report.generated_at.astimezone(AK).month not in {6, 7, 8}
        else "No recent count in this snapshot"
    )


def _fish(report: Report) -> str:
    day = report.generated_at.astimezone(AK).date()
    failure = next((s for s in report.source_health if s.source == "adfg_fish_counts"), None)
    parts = [
        '<section class="card"><h2>Fish passage</h2>'
        "<p>Fish counted at a station, not catch odds or fish at a specific bank.</p>"
    ]
    if not active_fish_count_runs(day):
        parts.append("<p><strong>Outside the monitored run windows.</strong></p>")
    elif failure and (failure.status != "ok" or failure.freshness_status == "stale"):
        parts.append(
            "<p><strong>Counts unavailable or stale.</strong> Check ADF&amp;G for updates.</p>"
        )
    elif not report.run_comparisons:
        parts.append("<p><strong>No recent comparable count.</strong></p>")
    for record in report.run_comparisons:
        parts.append(f"<h3>{escape(record.run)}</h3>")
        if record.daily_count is None or record.observed_on is None:
            parts.append("<p>No fresh daily count in this snapshot.</p>")
        else:
            parts.append(
                f"<p><strong>{record.daily_count:,}</strong> on {_date_text(record.observed_on)}."
            )
            if record.historical_median is not None:
                difference = record.daily_count - record.historical_median
                parts.append(
                    f" Typical for this date: {record.historical_median:,.0f} "
                    f"({difference:+,.0f} fish vs. typical)."
                )
            parts.append("</p>")
    if report.run_passage:
        p = report.run_passage
        parts.append(f"<p>RM 19 passage trend: {escape(p.trend)}. ")
        if p.historical_midpoint_start and p.historical_midpoint_end:
            parts.append(
                f"Past runs reached their midpoint between {p.historical_midpoint_start:%b %d} "
                f"and {p.historical_midpoint_end:%b %d}. Historical range, not a forecast."
            )
        parts.append("</p>")
    parts.append(
        _link("https://www.adfg.alaska.gov/sf/FishCounts/", "Official ADF&G fish counts")
        + "</section>"
    )
    return "".join(parts)


def _additional(report: Report) -> str:
    if not report.moon_phase:
        return ""
    moon = report.moon_phase
    phase = escape(moon.phase or "Unavailable")
    return (
        '<section class="card"><details><summary>More details</summary>'
        "<h3>Moon phase</h3>"
        f"<p>{phase} on {_date_text(moon.alaska_date)} (Alaska). Not used in the score.</p>"
        f"{_link(moon.source_url, 'U.S. Naval Observatory')}</details></section>"
    )


def reader_report(report: Report) -> str:
    locations = {location.id: location for location in report.locations}
    sections = defaultdict(list)
    for spot in report.spot_rules.spots if report.spot_rules else []:
        location = locations.get(spot.location_id)
        segment = location.segment if location else "middle"
        if segment == "mouth":
            segment = "lower"
        for water in spot.waters:
            ident = escape(f"panel-{spot.location_id}-{water.water_id}")
            name = spot.name if len(spot.waters) == 1 else f"{spot.name}: {water.water}"
            sections[segment].append(
                (ident, escape(name), _spot_panel(report, spot, water, location))
            )
    if report.kasilof_context:
        sections["kasilof"].append(("panel-kasilof", "Kasilof River", _kasilof(report)))
    groups, panels = [], []
    for segment, title in GROUPS.items():
        if not sections[segment]:
            continue
        groups.append(f'<optgroup label="{title}">')
        for ident, label, panel in sections[segment]:
            selected = " selected" if ident == "panel-soldotna-soldotna_main" else ""
            groups.append(f'<option value="{ident}"{selected}>{label}</option>')
            panels.append(panel)
        groups.append("</optgroup>")
    controls = (
        '<div data-picker-wrap hidden><label for="spot-picker">Fishing water</label>'
        f'<select id="spot-picker" data-spot-picker>{"".join(groups)}</select>'
        '<p class="muted">Choose the water, not just the launch.</p></div>'
        if groups
        else '<p class="notice notice--warning">No water-specific report is available.</p>'
    )
    priority = _priority(report)
    if not panels:
        panels.append(
            '<div class="card"><h2>Restrictions and hazards</h2>'
            "<p>Water-specific rules are not verified.</p>"
            f'<div class="link-row">{_link(ADF, "ADF&G emergency orders")}'
            f"{_link(NWS, 'Weather alerts')}</div></div>"
        )
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        '<meta name="description" content="Kenai Peninsula river conditions and official notices.">'
        "<title>Kenai Peninsula fishing conditions</title>"
        '<link rel="stylesheet" href="../assets/reader-report.css">'
        '<script defer src="../assets/reader-report.js"></script></head><body>'
        '<a class="skip-link" href="#main-content">Skip to conditions</a>'
        '<header class="site-header"><div class="shell">'
        '<p class="eyebrow">KENAI PENINSULA, ALASKA</p>'
        '<h1>Fishing conditions</h1></div></header><main id="main-content" class="shell">'
        f'<div id="snapshot-freshness" data-expires-at="{escape(report.expires_at.isoformat())}" '
        'aria-live="polite"><p>'
        f"<strong>Updated:</strong> {_ak_time(report.generated_at)}. "
        f'<span class="muted">Expires {_ak_time(report.expires_at)}.</span></p>'
        '<p class="freshness-status" hidden></p></div>'
        f"{priority}{controls}{''.join(panels)}{_fish(report)}"
        f'<div id="regional-notices">{_unresolved(report)}</div>{_additional(report)}'
        '<footer><p class="link-row"><a href="../index.html">Explore the map and charts</a> '
        '<a href="latest.json">Raw engine data</a></p></footer></main></body></html>'
    )
