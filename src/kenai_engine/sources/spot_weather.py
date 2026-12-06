"""Capture NWS point evidence independently of regional forecasts and scoring."""

import json
from datetime import datetime

import httpx

from kenai_engine.models import SpotWeatherCheck, SpotWeatherNotice
from kenai_engine.sources.nws import NWS_ALERTS_URL
from kenai_engine.sources.usgs import RawSnapshot
from kenai_engine.utils.http import build_http_client
from kenai_engine.utils.time import utc_now


def _stamp(value):
    try:
        stamp = datetime.fromisoformat(value)
        return stamp if stamp.tzinfo else None
    except (ValueError, TypeError):
        return None


def check_point(client, point):
    check = SpotWeatherCheck(checked_at=utc_now(), point=point, verified=False)
    try:
        response = client.get(NWS_ALERTS_URL, params={"point": point})
        response.raise_for_status()
        data = response.json()
        if (
            not isinstance(data, dict)
            or data.get("type") != "FeatureCollection"
            or not isinstance(data.get("features"), list)
        ):
            raise ValueError("Unexpected NWS response")
    except (httpx.HTTPError, ValueError):
        check.reason = "NWS point response unavailable or unreadable."
        return check
    now = check.checked_at
    for feature in data["features"]:
        raw = feature.get("properties") if isinstance(feature, dict) else None
        p = {k: v for k, v in (raw if isinstance(raw, dict) else {}).items() if isinstance(v, str)}
        start, end = _stamp(p.get("effective")), _stamp(p.get("expires"))
        onset, ends = (
            _stamp(p.get("onset", p.get("effective"))),
            _stamp(p.get("ends", p.get("expires"))),
        )
        if p.get("messageType") == "Cancel" or any(t and t <= now for t in (end, ends)):
            continue
        reasons = []
        if not (start and end and onset and ends and start <= now < end and onset <= now < ends):
            reasons.append("active time window not verified")
        if not p.get("areaDesc", "").strip():
            reasons.append("affected area missing")
        if p.get("status") != "Actual" or p.get("messageType") not in {"Alert", "Update"}:
            reasons.append("alert status not verified")
        check.notices.append(
            SpotWeatherNotice(
                title=p.get("event") or "Unnamed NWS notice",
                area=p.get("areaDesc"),
                effective=p.get("effective"),
                expires=p.get("expires"),
                status="needs_review" if reasons else "active",
                reason="; ".join(reasons),
            )
        )
    check.verified = True
    return check


class SpotWeatherAdapter:
    source_name = "nws_spot_checks"

    def __init__(self, settings, locations):
        self.settings = settings
        self.locations = locations

    def fetch(self):
        with build_http_client(self.settings) as client:
            checks = {
                row["id"]: check_point(client, f"{row['lat']:.4f},{row['lon']:.4f}").model_dump(
                    mode="json"
                )
                for row in self.locations
            }
        return RawSnapshot(
            source=self.source_name, fetched_at=utc_now().isoformat(), payload=json.dumps(checks)
        )
