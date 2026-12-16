"""Loopback entry point and shared read-only operations for the trial."""

import hashlib
import json
from datetime import UTC, date, datetime
from functools import lru_cache
from types import SimpleNamespace
from urllib.parse import urlsplit

from workers import Response, WorkerEntrypoint

from kenai_engine.peninsula.window_math import check_dates, compare

READ = "/api/v1/readings"
REFRESH = "/api/v1/refresh"
COMPARE = "/api/v1/vacation"


def reply(status, body=""):
    headers = {
        "Cache-Control": "no-store",
        "X-Robots-Tag": "noindex, nofollow",
        "Referrer-Policy": "no-referrer",
        "X-Content-Type-Options": "nosniff",
        "Cross-Origin-Resource-Policy": "same-origin",
    }
    if status == 200:
        headers["Content-Type"] = "application/json"
        headers["X-Kenai-SHA256"] = hashlib.sha256(body.encode()).hexdigest()
    return Response(body, status=status, headers=headers)


def parse_dates(body):
    """Enforce VacationRequest JSON without loading Pydantic at the edge."""
    data = json.loads(body)
    if type(data) is not dict:
        raise ValueError
    data.setdefault("minimum_days", 1)
    data.setdefault("unavailable", [])
    if set(data) != {"start", "end", "length_days", "minimum_days", "minimum_count", "unavailable"}:
        raise ValueError
    for key in ("length_days", "minimum_days", "minimum_count"):
        if type(data[key]) is not int or data[key] < 1:
            raise ValueError
    blocked = data["unavailable"]
    if data["length_days"] > 31 or type(blocked) is not list or len(blocked) > 62:
        raise ValueError

    def day(value):
        if (
            type(value) is not str
            or len(value) != 10
            or date.fromisoformat(value).isoformat() != value
        ):
            raise ValueError
        return date.fromisoformat(value)

    data.update(start=day(data["start"]), end=day(data["end"]), unavailable=list(map(day, blocked)))
    request = SimpleNamespace(**data)
    check_dates(request)
    return request


@lru_cache(maxsize=1)
def unpack(raw, expected, mode):
    """Reuse only identical verified bytes. Recheck storage and time on every request."""
    if not raw or hashlib.sha256(raw.encode()).hexdigest() != expected:
        raise ValueError("Missing or changed release")
    pair = json.loads(raw)
    if mode == "public":
        if set(pair["series"]) != {"40", "41"}:
            raise ValueError("Incomplete station history")
        readings = pair["readings"]
        if readings["schema_version"] != "2.0.0" or "mode" in pair:
            raise ValueError
        pair.update(
            mode=mode,
            alaska_date=readings["data"]["alaska_date"],
            readings=json.dumps(readings, separators=(",", ":")),
        )
    else:
        readings = json.loads(pair["readings"])
    if (
        readings["release"] != pair["release"]
        or readings["data"]["mode"] != pair["mode"]
        or readings["data"]["alaska_date"] != pair["alaska_date"]
    ):
        raise ValueError("Mixed release")
    pair["series"] = {
        key: {date.fromisoformat(day): n for day, n in rows.items()}
        for key, rows in pair["series"].items()
    }
    return pair


class Default(WorkerEntrypoint):
    async def fetch(self, request):
        url = urlsplit(request.url)
        headers = request.headers
        if (
            url.scheme != "http"
            or url.netloc not in ("127.0.0.1:8787", "localhost:8787")
            or headers.get("Sec-Fetch-Site") not in (None, "none", "same-origin")
        ):
            return reply(403)
        return await serve_api(request, self.env, "http://" + url.netloc, "local_research")


async def serve_api(request, env, origin, mode):
    url = urlsplit(request.url)
    headers = request.headers
    if url.query or url.path not in (READ, REFRESH, COMPARE):
        return reply(404)
    if request.method != ("GET" if url.path == READ else "POST"):
        return reply(405)
    if request.method == "POST":
        if headers.get("Origin") != origin:
            return reply(403)
        if headers.get("Transfer-Encoding"):
            return reply(400)
        size = headers.get("Content-Length", "0")
        if url.path == REFRESH and size != "0":
            return reply(400)
        if url.path == COMPARE:
            if headers.get("Content-Type", "").split(";")[0].lower() != "application/json":
                return reply(415)
            if not size.isdecimal() or len(size) > 4 or not 0 < int(size) <= 8192:
                return reply(413)
            try:
                criteria = parse_dates(await request.bytes())
            except (ValueError, RecursionError):
                return reply(400)

    # The private site follows signed-in publisher updates. Trials pin one issue.
    try:
        if mode == "public":
            current = await env.RELEASES.getWithMetadata("current")
            pair = unpack(current.value, current.metadata.sha256, mode)
        else:
            pair = unpack(await env.RELEASES.get("current"), env.PAIR_SHA256, mode)
    except Exception:
        return reply(503)
    issued, deadline = pair.get("issued"), pair.get("deadline")
    if (
        pair["mode"] != mode
        or type(issued) not in (int, float)
        or type(deadline) not in (int, float)
        or not issued <= datetime.now(UTC).timestamp() < deadline
        or (mode == "public" and deadline - issued > 21600)
    ):
        return reply(503)
    if url.path != COMPARE:
        return reply(200, pair["readings"])
    release = pair["release"]
    if headers.get("X-Kenai-Release") != release:
        return reply(409)
    try:
        result = compare(criteria, date.fromisoformat(pair["alaska_date"]), pair["series"])
    except ValueError:
        return reply(400)
    result.update(mode=mode, request=vars(criteria))
    return reply(200, json.dumps({"release": release, "vacation": result}, default=date.isoformat))
