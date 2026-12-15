"""Private, synthetic API check. No local research archives or planner UI are mounted."""

import base64
import hmac
from time import time
from urllib.parse import urlsplit

from api import reply, serve_api
from workers import Response, WorkerEntrypoint


class Default(WorkerEntrypoint):
    async def fetch(self, request):
        origin = self.env.TEST_ORIGIN
        url = urlsplit(request.url)
        if (
            f"{url.scheme}://{url.netloc}" != origin
            or request.headers.get("Sec-Fetch-Site") not in (None, "none", "same-origin")
            or url.query
        ):
            return reply(403)
        token = getattr(self.env, "PREVIEW_PASSWORD", None)
        if not token or len(token) < 32 or time() >= int(self.env.TEST_UNTIL):
            return reply(503)
        expected = b"Basic " + base64.b64encode(("scout:" + token).encode())
        if not hmac.compare_digest(request.headers.get("Authorization", "").encode(), expected):
            return Response(
                "",
                status=401,
                headers={
                    "WWW-Authenticate": 'Basic realm="Kenai Scout testing"',
                    "Cache-Control": "no-store",
                    "Referrer-Policy": "no-referrer",
                },
            )
        if request.method == "GET" and url.path in (
            "/",
            "/check.mjs",
            "/sample.mjs",
            "/contract.mjs",
        ):
            # Fetch by URL only, so the browser's Authorization header stops here.
            return await self.env.ASSETS.fetch(request.url)
        return await serve_api(request, self.env, origin, "synthetic")
