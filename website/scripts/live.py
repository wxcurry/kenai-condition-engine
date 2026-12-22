"""Serve Kenai Scout and replay-verified fishing readings on loopback only."""

import argparse
import logging
import mimetypes
import re
from datetime import timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
from urllib.parse import urlsplit

from kenai_engine.peninsula.__main__ import ROOT, collect
from kenai_engine.peninsula.activity_catalog import backup_for_trip, live_directory
from kenai_engine.peninsula.archive import digest, encode, planning_inputs
from kenai_engine.peninsula.backup import BackupRequest, FishingRequest
from kenai_engine.peninsula.calendar import VacationRequest, compare_dates
from kenai_engine.peninsula.changes import compare_releases
from kenai_engine.peninsula.history import station_series
from kenai_engine.utils.time import utc_now

SITE = Path(__file__).resolve().parents[1]
# Only photos referenced by the reviewed display catalog may ship.
ITINERARY_FILES = {
    "itinerary.html",
    "src/activities.mjs",
    "src/images/panorama.webp",
    *(
        "itinerary/" + name
        for name in (
            "LICENSE.txt",
            "planner.css",
            "planner.mjs",
            "route.mjs",
            "waysides.mjs",
            "parks.mjs",
            "park-data.mjs",
            "fishing-data.mjs",
            "winter-data.mjs",
            "winter.mjs",
            "waters.mjs",
            "water-view.mjs",
            "access.mjs",
            "map.mjs",
            "model.mjs",
            "region.mjs",
        )
    ),
    *(
        f"src/images/activities/{name}.webp"
        for name in re.findall(r'"photo":"([a-z0-9-]+)"', (SITE / "src/activities.mjs").read_text())
    ),
}
ASSETS = {
    **{"/" + path: path for path in ITINERARY_FILES},
    "/": "index.html",
    "/index.html": "index.html",
    "/activities.html": "activities.html",
    "/economics": "economics.html",
    "/offline.js": "offline.js",
    **{
        "/src/" + path: "src/" + path
        for path in (
            "site.css",
            "icons.svg",
            "images/sockeye.webp",
            "images/outdoors.webp",
            "activity-browser.css",
            "images/activity-fishing.webp",
            "images/activity-exit-trail.webp",
            "images/activity-bear.webp",
            "images/activity-kayak.webp",
            "images/activity-tent.webp",
            "images/activity-aquarium.webp",
            "preview.mjs",
            "scout.mjs",
            "pilot.mjs",
            "brief.mjs",
            "contract.mjs",
            "library.mjs",
            "itinerary.mjs",
            "seward.mjs",
            "transfer-fields.mjs",
            "bay.mjs",
            "today.mjs",
            "day-plan.mjs",
            "economics.mjs",
            "trip.mjs",
            "backup.mjs",
            "directory.mjs",
            "wildlife.mjs",
        )
    },
}


class Feed:
    """A single verified issue shared by concurrent readers. No requests are persisted."""

    def __init__(self, root=ROOT, *, release=None, clock=utc_now, fetch=collect):
        self.root = root
        self.clock = clock
        self.fetch = fetch
        self.lock = Lock()
        self.issue = None
        self.payload = None
        self.retry_at = None
        if release:
            self.install(release)

    def install(self, path: Path):
        new = planning_inputs(path)
        data, context, plan, frozen = new
        if frozen.synthetic or any(x.mode != "local_research" for x in new[:3]):
            raise ValueError("A real collection is required")
        if not self.current(new, self.clock()):
            raise ValueError("Collection is outside its validity interval")
        delta = None
        if self.issue:
            before, prior, old_plan, _ = self.issue
            if data.issued_at <= before.issued_at:
                raise ValueError("Collection did not advance")
            delta = compare_releases(
                before, prior, data, context, plans=(old_plan, plan)
            ).model_dump(mode="json")
        # Send only typed projections. Never expose archive paths or the private frozen report.
        self.payload = encode(
            {
                "schema_version": "1.0.0",
                "release": context.release_id,
                "data": data.model_dump(mode="json"),
                "context": context.model_dump(mode="json"),
                "planning": plan.model_dump(mode="json"),
                "delta": delta,
            }
        )
        self.issue = new

    @staticmethod
    def deadline(issue):
        data, _, plan, _ = issue
        pier = plan.conditions.lower_kenai_pier
        ends = [data.expires_at]
        ends.extend(g.expires_at for g in plan.conditions.stages if g.expires_at)
        if pier:
            ends.extend(t.predicted_at for t in (pier.next_low, pier.next_high) if t)
        return min(ends)

    @staticmethod
    def current(issue, now):
        return issue[0].issued_at <= now < Feed.deadline(issue)

    def readings(self, *, refresh=False) -> bytes:
        with self.lock:
            now = self.clock()
            if self.retry_at and now < self.retry_at:
                raise RuntimeError("Collection unavailable")
            if self.issue and not self.retry_at:
                data = self.issue[0]
                limit = timedelta(minutes=2 if refresh else 15)
                if self.current(self.issue, now) and now < data.issued_at + limit:
                    return self.payload
            try:
                self.install(self.fetch(self.root))
                self.retry_at = None
            except Exception:
                self.retry_at = self.clock() + timedelta(seconds=30)
                raise
            return self.payload

    def verified_issue(self, release, now):
        if not self.issue or self.retry_at:
            raise ValueError("No verified collection")
        if release != self.issue[1].release_id or not self.current(self.issue, now):
            raise ValueError("Refresh the collection")
        return self.issue

    def fishing(self, release: str, raw: bytes) -> bytes:
        return self.outing(release, FishingRequest.model_validate_json(raw), "fishing")

    def backup(self, release: str, raw: bytes) -> bytes:
        return self.outing(release, BackupRequest.model_validate_json(raw), "backup")

    def outing(self, release: str, request: BackupRequest, key: str) -> bytes:
        with self.lock:
            now = self.clock()
            self.verified_issue(release, now)
            return encode({"release": release, key: backup_for_trip(request, now)})

    def vacation(self, release: str, raw: bytes) -> bytes:
        request = VacationRequest.model_validate_json(raw)
        with self.lock:
            data, _, _, frozen = self.verified_issue(release, self.clock())
            series = station_series(data, frozen.receipts, frozen.history or [])
            result = compare_dates(request, data, series)
            return encode({"release": release, "vacation": result.model_dump(mode="json")})


class PlannerServer(ThreadingHTTPServer):
    # A cold page load requests more modules than the default five pending connections.
    request_queue_size = 64


def handler(feed: Feed):
    class Planner(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        timeout = 30

        def log_message(self, *args):
            # Request URLs may contain trip dates.
            pass

        def allowed(self) -> bool:
            host = self.headers.get("Host")
            if host not in {f"{h}:{self.server.server_port}" for h in ("127.0.0.1", "localhost")}:
                return False
            if self.headers.get("Sec-Fetch-Site") in (None, "none", "same-origin"):
                return True
            # Android opens external links as cross-site top-level navigations.
            return (
                self.command == "GET"
                and urlsplit(self.path).path
                in ("/", "/index.html", "/activities.html", "/itinerary.html")
                and self.headers.get("Sec-Fetch-Mode") == "navigate"
                and self.headers.get("Sec-Fetch-Dest") == "document"
            )

        def send(self, body: bytes, mime="application/json"):
            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Cross-Origin-Resource-Policy", "same-origin")
            if mime == "application/json":
                self.send_header("X-Kenai-SHA256", digest(body))
            if mime.startswith("text/html"):
                self.send_header(
                    "Content-Security-Policy",
                    "default-src 'self'; style-src 'self' 'unsafe-inline'; "
                    "object-src 'none'; base-uri 'none'; frame-ancestors 'none'; "
                    "form-action 'self'",
                )
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def readings(self, refresh=False):
            try:
                body = feed.readings(refresh=refresh)
            except Exception as error:
                logging.warning("Reading update unavailable (%s)", type(error).__name__)
                self.send_error(503, "Collection unavailable")
                return
            self.send(body)

        def do_GET(self):
            if not self.allowed():
                return self.send_error(403)
            if self.path == "/api/v1/activities":
                try:
                    body = encode(live_directory(feed.clock()))
                except Exception as error:
                    logging.warning("Directory unavailable (%s)", type(error).__name__)
                    return self.send_error(503, "Directory unavailable")
                return self.send(body)
            if self.path == "/api/v1/readings":
                return self.readings()
            asset = ASSETS.get(urlsplit(self.path).path)
            if not asset:
                return self.send_error(404)
            file = SITE / asset
            if not file.is_file() or not file.resolve().is_relative_to(SITE):
                return self.send_error(404)
            mime = mimetypes.guess_type(asset)[0] or "application/octet-stream"
            self.send(file.read_bytes(), mime)

        def do_POST(self):
            if not self.allowed() or self.headers.get("Origin") != "http://" + self.headers["Host"]:
                return self.send_error(403)
            if (
                self.headers.get("Transfer-Encoding")
                or len(self.headers.get_all("Content-Length", [])) > 1
            ):
                return self.send_error(400)
            if self.path == "/api/v1/refresh":
                if self.headers.get("Content-Length", "0") != "0":
                    return self.send_error(400)
                return self.readings(refresh=True)
            if self.path not in ("/api/v1/vacation", "/api/v1/backup", "/api/v1/fishing"):
                return self.send_error(404)
            if self.headers.get_content_type() != "application/json":
                return self.send_error(415)
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 8192:
                    return self.send_error(413)
                project = {
                    "/api/v1/backup": feed.backup,
                    "/api/v1/fishing": feed.fishing,
                    "/api/v1/vacation": feed.vacation,
                }[self.path]
                body = project(self.headers.get("X-Kenai-Release", ""), self.rfile.read(size))
            except ValueError:
                return self.send_error(400, "Check dates and refresh the collection")
            self.send(body)

    return Planner


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", type=Path, help="Start with a current verified collection")
    parser.add_argument("--port", type=int, default=8766)
    args = parser.parse_args()
    with PlannerServer(("127.0.0.1", args.port), handler(Feed(release=args.release))) as app:
        print(f"Kenai Scout at http://127.0.0.1:{app.server_port}/", flush=True)
        app.serve_forever()
