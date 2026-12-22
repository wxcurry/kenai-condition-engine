"""HTTP client helper."""

from __future__ import annotations

import logging
import time
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime

import httpx

from kenai_engine.config import Settings

_LOG = logging.getLogger(__name__)
_BACKOFF = (1, 2)
_TRANSIENT = (408, 429, 500, 502, 503, 504)


def _retry_after(value: str) -> float:
    try:
        return float(int(value))
    except (ValueError, OverflowError):
        try:
            return (parsedate_to_datetime(value) - datetime.now(UTC)).total_seconds()
        except (ValueError, OverflowError, TypeError):
            return 0


class SourceClient(httpx.Client):
    """Retry individual source GETs without replaying successful requests."""

    def get(self, url, **kwargs) -> httpx.Response:
        attempt = 0
        while True:
            wait = 0.0
            try:
                response = super().get(url, **kwargs)
            except (httpx.TimeoutException, httpx.NetworkError, httpx.RemoteProtocolError) as exc:
                reason = type(exc).__name__
                if attempt == len(_BACKOFF):
                    self._log_failure(url, reason, attempt)
                    raise
            else:
                if response.status_code not in _TRANSIENT:
                    return response
                reason = str(response.status_code)
                wait = _retry_after(response.headers.get("retry-after", "0"))
                # Leave long server-requested delays to the next scheduled collection.
                if attempt == len(_BACKOFF) or wait > 10:
                    self._log_failure(url, reason, attempt)
                    return response
                response.close()

            self._log_failure(url, reason, attempt)
            time.sleep(max(_BACKOFF[attempt], wait))
            attempt += 1

    @staticmethod
    def _log_failure(url, reason: str, retries: int) -> None:
        _LOG.warning(
            "Source GET host=%s failure=%s retries=%d at=%s",
            httpx.URL(url).host,
            reason,
            retries,
            datetime.now(UTC).isoformat(),
        )


def build_http_client(settings: Settings) -> httpx.Client:
    """Build a configured HTTP client for source adapters."""

    return SourceClient(
        headers={"User-Agent": settings.user_agent},
        timeout=settings.fetch_timeout_seconds,
        follow_redirects=True,
    )
