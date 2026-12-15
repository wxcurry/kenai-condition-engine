"""Render one verified research capture in memory, separate from the example planner."""

import argparse
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from zoneinfo import ZoneInfo

from kenai_engine.peninsula.archive import planning_inputs


def stamp(value):
    return value.astimezone(ZoneInfo("America/Anchorage")).strftime("%b %d, %Y · %I:%M %p %Z")


def render(path: Path) -> bytes:
    data, context, plan, _ = planning_inputs(path)
    if any(item.mode != "local_research" for item in (data, context, plan)):
        raise ValueError("Choose a research snapshot, not a planner example")

    parts = [
        """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Kenai Scout · Local snapshot</title>
<style>
body{margin:auto;max-width:42rem;background:#fffcfa;color:#221b16;
font:16px/1.45 system-ui;padding:1rem;overflow-wrap:anywhere}
header{font:2.2rem Georgia}b,summary{color:#922e10}h1,h2{font:1.65rem Georgia;margin:.5rem 0}
section,aside,details{background:#f6efe9;padding:1rem;margin:1rem 0;border-radius:.8rem}
aside{border-left:4px solid #ac3712}p{margin:.55rem 0}summary{cursor:pointer}
</style><header>Kenai Scout</header><main>
<b>Local snapshot · Recorded conditions only</b>"""
    ]

    def line(text):
        parts.append(f"<p>{escape(text)}</p>")

    line(f"Issued {stamp(data.issued_at)}")
    line(f"Release expiry {stamp(data.expires_at)}. This page does not update.")
    parts.append("<aside><h1>Check before you go</h1>")
    line("Fishing permission, access and current weather are unverified. No trip recommendation.")
    for notice in context.priority_notices:
        line(f"{notice.label} · {notice.title}")
    for warning in context.warnings:
        line(f"{warning.source} · {warning.user_title}")
    for order in context.unresolved_orders or []:
        line(f"Unresolved notice · {order.title}")
    for order in context.emergency_orders:
        line(f"Order · Check applicable waters and dates · {order.title}")
    for alert in context.alerts:
        line(f"{alert.source} · {alert.title}")
    parts.append("""<a href="https://www.adfg.alaska.gov/sf/EONR/index.cfm?adfg=region.r2"
rel="noreferrer">Review regional emergency orders ↗</a></aside>""")

    conditions = plan.conditions
    stages = {stage.station_id: stage for stage in conditions.stages}
    for station in data.stations:
        parts.append(f"<section><h2>{escape(station.river)}</h2>")
        line(f"Sockeye · {station.reach} · Station {station.station_id}")
        obs = station.observation
        if obs:
            line(f"{obs.day} · {obs.daily_count:,} fish counted · Six-day trend {station.trend}")
        elif station.state == "off_season":
            line("Outside monitoring season · No count available")
        else:
            line("Count unavailable · " + station.state.replace("_", " "))
        stage = stages[station.station_id]
        line(f"USGS reference gauge {stage.gauge_id}")
        if stage.state == "observed":
            line(f"{stage.feet:g} ft · {stamp(stage.observed_at)}")
        else:
            line("Water level " + stage.state)
        parts.append("</section>")
    line(conditions.stage_limit)
    line("Station passage is not a catch forecast. Counts may cover different dates.")
    parts.append("<section><h2>Kenai City Pier</h2>")
    pier = conditions.lower_kenai_pier
    if pier and (pier.next_low or pier.next_high):
        for tide in sorted(
            filter(None, [pier.next_low, pier.next_high]), key=lambda t: t.predicted_at
        ):
            kind = "High" if tide.tide_type == "H" else "Low"
            line(f"{kind} · {stamp(tide.predicted_at)} · {tide.height_ft:g} ft {pier.datum}")
    else:
        line("Predictions unavailable")
    line(conditions.tide_limit)
    parts.append("</section><details><summary>Source checks at capture</summary>")
    for check in context.sources:
        states = [check.status, check.report_status, check.freshness]
        line(
            f"{check.source} · {' / '.join(dict.fromkeys(filter(None, states)))}"
            f" · {stamp(check.fetched_at)}"
        )
    line("Release " + context.release_id)
    parts.append("</details></main></html>")
    return "".join(parts).encode()


def handler(page):
    class Snapshot(BaseHTTPRequestHandler):
        def do_GET(self):
            if (
                self.path != "/"
                or self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}"
            ):
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'",
            )
            self.send_header("Content-Length", str(len(page)))
            self.end_headers()
            self.wfile.write(page)

    return Snapshot


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release", type=Path)
    args = parser.parse_args()
    try:
        page = render(args.release)
    except (ValueError, OSError):
        parser.error("Expected an intact local research release with planning data")
    with ThreadingHTTPServer(("127.0.0.1", 8767), handler(page)) as server:
        print("Kenai Scout local snapshot at http://127.0.0.1:8767/", flush=True)
        server.serve_forever()
