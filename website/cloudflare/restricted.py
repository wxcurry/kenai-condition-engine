"""Enforce the packaged access policy before routing assets or data."""

import base64
import hmac
from time import time
from urllib.parse import urlsplit

import api
from api import reply, serve_api
from workers import Response, WorkerEntrypoint


class Default(WorkerEntrypoint):
    async def fetch(self, request):
        site = getattr(self.env, "PLANNER_ORIGIN", None)
        origin = site or self.env.TEST_ORIGIN
        url = urlsplit(request.url)
        # A shared trip may open from another site. Only a top-level navigation
        # can land there. Subresources and API calls stay same-origin.
        landing = (
            site
            and url.path in ("/", "/activities.html", "/itinerary.html")
            and request.method == "GET"
            and request.headers.get("Sec-Fetch-Mode") == "navigate"
            and request.headers.get("Sec-Fetch-Dest") == "document"
        )
        if (
            f"{url.scheme}://{url.netloc}" != origin
            or (
                not landing
                and request.headers.get("Sec-Fetch-Site") not in (None, "none", "same-origin")
            )
            or (url.query and not (site and url.path == "/"))
        ):
            return reply(403)
        public = (
            site == "https://kenai-scout.wxcurry.workers.dev"
            and getattr(api, "PUBLIC_ACCESS", False) is True
        )
        if not public:
            token = getattr(self.env, "PREVIEW_PASSWORD", None)
            minimum_length = 8 if site else 32
            if (
                not token
                or len(token) < minimum_length
                or (not site and time() >= int(self.env.TEST_UNTIL))
            ):
                return reply(503)
            expected = b"Basic " + base64.b64encode(("scout:" + token).encode())
            if not hmac.compare_digest(request.headers.get("Authorization", "").encode(), expected):
                return Response(
                    "",
                    status=401,
                    headers={
                        "WWW-Authenticate": 'Basic realm="Kenai Scout"',
                        "Cache-Control": "no-store",
                        "X-Robots-Tag": "noindex, nofollow",
                        "Referrer-Policy": "no-referrer",
                    },
                )
        if site:
            if url.path in api.SITE_ROUTES:
                if request.method != "GET":
                    return reply(405)
                return await self.env.ASSETS.fetch(origin + url.path)
            if url.path not in api.SITE_APIS:
                return reply(404)
            if request.method == "GET" and url.path == "/api/v1/activities":
                now = time()
                current = max((t for t in api.DIRECTORY if t <= now), default=None)
                return reply(503) if current is None else reply(200, api.DIRECTORY[current])
            return await serve_api(request, self.env, origin, "public")
        if request.method == "GET" and url.path in (
            "/",
            "/check.mjs",
            "/sample.mjs",
            "/contract.mjs",
        ):
            # Fetch by URL only, so the browser's Authorization header stops here.
            return await self.env.ASSETS.fetch(request.url)
        return await serve_api(request, self.env, origin, "synthetic")
