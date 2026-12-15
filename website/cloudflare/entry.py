"""Local-only Cloudflare rehearsal. No collectors, credentials or archive access."""

import hashlib
import json
from datetime import UTC, date, datetime
from functools import lru_cache
from urllib.parse import urlsplit

from workers import Response, WorkerEntrypoint

from kenai_engine.peninsula.windows import VacationRequest, compare_windows

READ = "/api/v1/readings"
REFRESH = "/api/v1/refresh"
COMPARE = "/api/v1/vacation"


def reply(status, body=""):
    headers = {
        "Cache-Control": "no-store",
        "Referrer-Policy": "no-referrer",
        "X-Content-Type-Options": "nosniff",
        "Cross-Origin-Resource-Policy": "same-origin",
    }
    if status == 200:
        headers["Content-Type"] = "application/json"
        headers["X-Kenai-SHA256"] = hashlib.sha256(body.encode()).hexdigest()
    return Response(body, status=status, headers=headers)


@lru_cache(maxsize=1)
def unpack(raw, expected):
    """Reuse only identical verified bytes. Recheck storage and time on every request."""
    if not raw or hashlib.sha256(raw.encode()).hexdigest() != expected:
        raise ValueError("Missing or changed release")
    pair = json.loads(raw)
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
        if url.query or url.path not in (READ, REFRESH, COMPARE):
            return reply(404)
        if request.method != ("GET" if url.path == READ else "POST"):
            return reply(405)
        if request.method == "POST":
            if headers.get("Origin") != "http://" + url.netloc:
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
                    criteria = VacationRequest.model_validate_json(await request.bytes())
                except ValueError:
                    return reply(400)

        # The local launcher pins the entire replayed pair, including its original deadlines.
        try:
            raw = await self.env.RELEASES.get("current")
            pair = unpack(raw, self.env.PAIR_SHA256)
        except Exception:
            return reply(503)
        now = datetime.now(UTC).timestamp()
        if not pair["issued"] <= now < pair["deadline"]:
            return reply(503)
        if url.path != COMPARE:
            return reply(200, pair["readings"])
        release = pair["release"]
        if headers.get("X-Kenai-Release") != release:
            return reply(409)
        try:
            result = compare_windows(
                criteria, "local_research", date.fromisoformat(pair["alaska_date"]), pair["series"]
            )
        except ValueError:
            return reply(400)
        return reply(
            200, json.dumps({"release": release, "vacation": result.model_dump(mode="json")})
        )
