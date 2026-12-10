"""Static app-delivery helpers."""

from __future__ import annotations

import json
from html import escape
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from kenai_engine.models import Report
from kenai_engine.run_history import record_run, summarize_run


def prepare_public_report(report: Report, public_dir: Path) -> Path:
    """Write the versioned static JSON consumed by Android/dev clients."""

    output_dir = public_dir / "v1"
    output_dir.mkdir(parents=True, exist_ok=True)
    (public_dir / ".nojekyll").write_text("", encoding="utf-8")
    output_path = output_dir / "latest.json"
    payload = report.model_dump(mode="json")
    record_run(output_dir / "run-history.json", summarize_run(payload, report.generated_at))
    output_path.write_text(
        json.dumps(payload, indent=2) + "\n",
        encoding="utf-8",
    )
    (output_dir / "report.html").write_text(_reader_report(report), encoding="utf-8")
    return output_path


def _reader_report(report: Report) -> str:
    sections = []
    for notice in report.priority_notices:
        url = urlsplit(notice.official_url)
        link = ""
        if (
            url.scheme == "https"
            and url.hostname
            and (
                url.hostname.endswith((".alaska.gov", ".weather.gov"))
                or url.hostname in {"alaska.gov", "weather.gov"}
            )
        ):
            link = f'<a href="{escape(notice.official_url)}">Official agency notice or listing</a>'
        unknown = "Not specified; check the official notice"
        fields = (
            ("Affected area", notice.area),
            ("Species", notice.species),
            ("From", notice.starts),
            ("Through", notice.ends),
        )
        details = "".join(
            f"<dt>{key}</dt><dd>{escape(value or unknown)}</dd>" for key, value in fields
        )
        sections.append(
            f"<article><strong>{escape(notice.label)}</strong><h3>{escape(notice.title)}</h3>"
            f"<p>{escape(notice.details)}</p><dl>{details}</dl>{link}</article>"
        )
    notices = "".join(sections) or (
        "<p>No priority notice was listed in this snapshot. This is not an all-clear. "
        '<a href="https://www.adfg.alaska.gov/sf/EONR/">Check ADF&amp;G orders</a> and '
        '<a href="https://alerts.weather.gov/">weather alerts</a>.</p>'
    )
    return (
        '<!doctype html><html lang="en"><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        "<title>Kenai River condition report</title>"
        "<style>body{font:1rem/1.5 system-ui;margin:auto;max-width:48rem;padding:1rem}"
        "article{border-left:4px solid #995100;padding:0 1rem;margin:1.5rem 0}"
        "dt{font-weight:bold}dd{margin:0 0 .5rem}p,dd{overflow-wrap:anywhere}</style>"
        f"<main><h1>Kenai River conditions</h1><p>Report date: {report.report_date}. "
        f"Snapshot expires: {report.expires_at.isoformat()}.</p>"
        f"{_spot_rules_html(report)}<h2>Restrictions and hazards</h2>{notices}"
        "<h2>Fishing rating</h2>"
        f"<p>{report.overall_score}/100 &middot; {escape(report.overall_status)}</p>"
        f"{_local_context_html(report)}</main></html>"
    )


def _spot_rules_html(report: Report) -> str:
    rules = report.spot_rules
    if rules is None:
        return "<h2>Rules for this spot</h2><p>Current rules not verified.</p>"
    parts = [
        "<h2>Rules for this spot</h2>",
        f"<p>Sport fishing as of {rules.alaska_date} (Alaska). "
        "<strong>Current rules not fully verified.</strong> Printed excerpts are partial; "
        "emergency orders can change them. Confirm the marked water before fishing.</p>",
        f'<p>{escape(rules.orders_check)} <a href="{escape(rules.orders_url)}">'
        "Official emergency-order listing</a></p>",
    ]

    def order_html(order):
        url = urlsplit(order.source_url or "")
        link = ""
        if url.scheme == "https" and url.hostname in {"www.adfg.alaska.gov", "adfg.alaska.gov"}:
            link = f' <a href="{escape(order.source_url)}">Official ADF&amp;G notice</a>'
        return (
            f"<p><strong>{escape(order.title)}</strong>: {escape(order.summary)} "
            f"({order.effective_date or 'start unknown'} to "
            f"{order.expires_date or 'end unknown'}).{link}</p>"
        )

    if rules.reviewed_regional_notices:
        parts.append("<details><summary>Reviewed regional notices</summary>")
        for kind, label in (
            ("emergency_order", "Emergency orders"),
            ("press_release", "Press releases"),
        ):
            parts.append(f"<h3>{label}</h3>")
            parts.extend(
                order_html(o) for o in rules.reviewed_regional_notices if o.notice_kind == kind
            )
        parts.append("</details>")
    if rules.unresolved_orders:
        parts.append("<h3>Orders not verified for a specific water</h3>")
        parts.extend(order_html(o) for o in rules.unresolved_orders)
    for spot in rules.spots:
        parts.append(f"<details><summary>{escape(spot.name)}</summary>")
        if spot.access_pin:
            coords = f"{spot.access_pin.lat:.5f},{spot.access_pin.lon:.5f}"
            parts.append(
                f'<p><a href="https://www.google.com/maps/search/?api=1&amp;query={coords}">'
                f"Facility access pin: {coords}</a> (not a fishing boundary).</p>"
            )
        if len(spot.waters) > 1:
            parts.append(
                "<p>Which water are you fishing? Use the posted markers and official map.</p>"
            )
        for water in spot.waters:
            excerpt = water.baseline_excerpt or "Current rules not verified for this water."
            def answer(value):
                return "No" if value == "no" else "Not verified"

            king = (f"Target kings: {answer(water.king_target)}. "
                    f"Keep kings: {answer(water.king_keep)}.")
            parts.append(
                f"<h4>{escape(water.water)}</h4><p>"
                f"<strong>{king}</strong> {escape(water.king_decision_note)}</p><p>"
                f"{escape(excerpt)} "
                f'<a href="{escape(water.rulebook_url)}">Official rules and map</a></p>'
            )
            parts.extend(
                f'<a href="{escape(url)}">{label}</a> ' for url, label in zip(
                    water.king_decision_sources, ("King rules", "Regional orders", "Season code"),
                    strict=False)
            )
            if water.king_salmon_guidance:
                parts.append(
                    f"<p><strong>King salmon:</strong> {escape(water.king_salmon_guidance)}</p>"
                )
                parts.extend(
                    f'<a href="{escape(url)}">{label}</a> '
                    for url, label in zip(
                        water.king_salmon_sources,
                        ("Statewide correction", "Rulemaking status", "Water rules"),
                        strict=False,
                    )
                )
            if water.matched_orders:
                parts.append("<strong>Emergency orders matched to this water</strong>")
                parts.extend(order_html(o) for o in water.matched_orders)

            def local_time(value):
                return (
                    value.astimezone(ZoneInfo("America/Anchorage")).strftime(
                        "%b %d, %Y at %H:%M %Z"
                    )
                    if value
                    else "not recorded"
                )

            parts.append(
                f"<p>Regional order check: {water.orders_check_status}. "
                f"Last successful check: {local_time(water.orders_last_checked_at)}. "
                f"Last attempt: {local_time(water.orders_last_attempt_at)}.</p>"
            )
            if water.unmatched_notice_count:
                parts.append(
                    f"<p>{water.unmatched_notice_count} regional notices need review; "
                    "see the unresolved list above. Applicability here is unknown.</p>"
                )
            elif water.order_review_note:
                parts.append(f"<p>{escape(water.order_review_note)}</p>")
                parts.extend(
                    f'<a href="{escape(url)}">{label}</a> '
                    for url, label in zip(
                        water.order_review_sources,
                        ("Regional order listing", "Expired coho order"),
                        strict=False,
                    )
                )
            else:
                parts.append(
                    "<p>No emergency order verified for this water. This is not clearance.</p>"
                )
        parts.append("</details>")
    return "".join(parts)


def _local_context_html(report: Report) -> str:
    parts = []
    if report.moon_phase:
        moon = report.moon_phase
        label = moon.phase or "Unavailable"
        parts.append(
            f"<h2>Moon phase</h2><p>{escape(label)} for {moon.alaska_date} (Alaska). "
            'Does not affect the rating. <a href="https://aa.usno.navy.mil/data/MoonPhases">'
            "U.S. Naval Observatory</a>.</p>"
        )
    if report.lower_kenai_tides:
        tides = report.lower_kenai_tides
        parts.append("<h2>Lower Kenai tide predictions</h2><p>Kenai City Pier (NOAA 9455742).")
        for label, event in (("Next high", tides.next_high), ("Next low", tides.next_low)):
            if event:
                time = event.predicted_at.astimezone(ZoneInfo("America/Anchorage"))
                parts.append(f" {label}: {time:%b %d, %I:%M %p %Z} ({event.height_ft:g} ft MLLW).")
        parts.append(" Predictions at the pier, not measured currents at a fishing spot.</p>")
    if report.run_passage:
        run = report.run_passage
        parts.append(
            f"<h2>{escape(run.run)} passage</h2><p>"
            "River mile 19 sonar. Passage is not catch odds. "
        )
        if run.trend != "unavailable":
            parts.append(f"Recent passage: {run.trend} as of {run.observed_on}. ")
        else:
            parts.append("Recent trend unavailable. ")
        if run.historical_midpoint_start and run.historical_midpoint_end:
            parts.append(
                f"Historical midpoint dates: {run.historical_midpoint_start:%b %d} to "
                f"{run.historical_midpoint_end:%b %d} "
                f"({len(run.historical_years)} completed seasons). Not a forecast."
            )
        parts.append("</p>")
    if report.kasilof_context:
        river = report.kasilof_context
        parts.append("<h2>Kasilof River observations</h2><p>Separate from the Kenai rating. ")
        if river.gage_height_ft is not None and river.stage_observed_at:
            t = river.stage_observed_at.astimezone(ZoneInfo("America/Anchorage"))
            parts.append(
                f"Gauge height: {river.gage_height_ft:g} ft (USGS {river.gauge_id}, "
                f"{t:%b %d, %I:%M %p %Z}). Not local depth. "
            )
        else:
            parts.append("Recent gauge height unavailable. ")
        if river.sockeye_daily_count is None:
            parts.append("No recent sockeye count in this snapshot.")
        else:
            parts.append(
                f"Sockeye passage: {river.sockeye_daily_count:,} at the RM 8 counter "
                f"on {river.sockeye_observed_on}."
            )
        parts.append("</p>")
    parts.append("<h2>Gauge readings by location</h2>")
    for location in report.locations:
        gauge = location.gauge_context
        if gauge is None:
            continue
        parts.append(
            f"<h3>{escape(location.name)}</h3><p>{escape(gauge.relationship)} "
            f"(USGS {escape(gauge.station_id)}).</p><ul>"
        )
        percentile = location.water.get("flow_percentile")
        if isinstance(percentile, int | float):
            parts.append(f"<li>Flow percentile: {percentile:g} for this date</li>")
        elif location.water.get("flow_percentile_status") == "unavailable":
            parts.append("<li>Flow percentile unavailable</li>")
        for change in gauge.stage_changes:
            if change.inches is None:
                label = "Not enough recent readings"
            elif change.inches == 0:
                label = "No measured change"
            else:
                verb = "Rose" if change.inches > 0 else "Fell"
                label = f"{verb} {abs(change.inches):g} inches"
            when = f" (ending {change.end.isoformat()})" if change.end else ""
            parts.append(f"<li>{change.hours} hours: {label}{when}</li>")
        parts.append("</ul>")
    parts.append("<h2>Fish counts compared with prior runs</h2>")
    if not report.run_comparisons:
        parts.append("<p>No active run comparison in this report.</p>")
    for comparison in report.run_comparisons:
        parts.append(f"<h3>{escape(comparison.run)}</h3>")
        if comparison.daily_count is None:
            parts.append("<p>No recent comparable daily count.</p>")
            continue
        parts.append(f"<p>{comparison.daily_count:,} fish on {comparison.observed_on}. ")
        if comparison.historical_median is None:
            parts.append("Too few comparable years to establish a typical count.</p>")
        else:
            diff = comparison.daily_count - comparison.historical_median
            years = ", ".join(map(str, comparison.comparison_years))
            parts.append(
                f"Typical for this date: {comparison.historical_median:,g} "
                f"(median for {years}); difference: {diff:+,g} fish.</p>"
            )
    return "".join(parts)
