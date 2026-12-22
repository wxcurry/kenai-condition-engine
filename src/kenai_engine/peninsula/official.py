"""Bounded official reference checks for the private hosted planner."""

from datetime import date, datetime, timedelta
from typing import Annotated, Literal
from urllib.parse import urlsplit

import httpx
from pydantic import AwareDatetime, Field

from kenai_engine.config import Settings
from kenai_engine.peninsula.evidence import Contract
from kenai_engine.peninsula.regulatory_monitor import check_proposal
from kenai_engine.peninsula_context import ALASKA
from kenai_engine.sources.regional_orders import BASE, parse_listing
from kenai_engine.utils.http import SourceClient
from kenai_engine.utils.time import utc_now

NWS = "https://api.weather.gov"
POINT = "60.4870,-151.0580"
NWS_PAGE = "https://forecast.weather.gov/MapClick.php?lat=60.4870&lon=-151.0580"
ORDERS_PAGE = BASE + "index.cfm?ADFG=area.list&AreaID=5"
Temp = Annotated[int, Field(ge=-100, le=150)]
Text = Annotated[str, Field(min_length=1, max_length=160)]


class ForecastDay(Contract):
    day: date
    high_f: Temp | None = None
    low_f: Temp | None = None
    summary: Text


class Forecast(Contract):
    checked_at: AwareDatetime
    status: Literal["ok", "unavailable"]
    days: list[ForecastDay] = Field(max_length=5)


class OrderLink(Contract):
    title: Text
    url: Annotated[str, Field(max_length=500)]
    expires: date | None = None


class Orders(Contract):
    checked_at: AwareDatetime
    status: Literal["ok", "unavailable"]
    items: list[OrderLink] = Field(max_length=40)


class OfficialChecks(Contract):
    proposal: Literal["pending", "review", "unavailable"] | None = None
    weather: Forecast
    orders: Orders


def trusted_url(value: str, host: str, prefix: str) -> bool:
    try:
        url = urlsplit(value)
        return url.scheme == "https" and url.netloc == host and url.path.lower().startswith(prefix)
    except ValueError:
        return False


def project_weather(payload: dict, now: datetime) -> list[ForecastDay]:
    props = payload["properties"]
    updated = datetime.fromisoformat(props["updateTime"])
    if not timedelta(0) <= now - updated < timedelta(hours=18):
        raise ValueError("Stale NWS forecast")
    today = now.astimezone(ALASKA).date()
    days: dict[date, dict] = {}
    for p in props["periods"]:
        start = datetime.fromisoformat(p["startTime"])
        end = datetime.fromisoformat(p["endTime"])
        day = start.astimezone(ALASKA).date()
        if end <= now or not today <= day < today + timedelta(days=5):
            continue
        if p["temperatureUnit"] != "F" or not isinstance(p["isDaytime"], bool):
            raise ValueError("Unexpected NWS forecast period")
        fields = days.setdefault(day, {"high_f": None, "low_f": None})
        slot = "high_f" if p["isDaytime"] else "low_f"
        if fields[slot] is not None:
            raise ValueError("Duplicate NWS forecast period")
        fields[slot] = p["temperature"]
        if p["isDaytime"] or "summary" not in fields:
            fields["summary"] = p["shortForecast"]
    if not days:
        raise ValueError("No usable NWS forecast periods")
    return [ForecastDay(day=day, **fields) for day, fields in sorted(days.items())]


def fetch_official(settings: Settings) -> OfficialChecks:
    with SourceClient(
        timeout=min(12, settings.fetch_timeout_seconds),
        headers={"User-Agent": settings.user_agent, "Accept": "application/geo+json"},
        follow_redirects=False,
    ) as client:
        now = utc_now()
        try:
            point = client.get(f"{NWS}/points/{POINT}")
            point.raise_for_status()
            url = point.json()["properties"]["forecast"]
            if not trusted_url(url, "api.weather.gov", "/gridpoints/"):
                raise ValueError("Unexpected NWS endpoint")
            forecast = client.get(url)
            forecast.raise_for_status()
            now = utc_now()
            weather = Forecast(
                checked_at=now, status="ok", days=project_weather(forecast.json(), now)
            )
        except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError):
            weather = Forecast(checked_at=utc_now(), status="unavailable", days=[])
        today = utc_now().astimezone(ALASKA).date()
        try:
            items = {}
            for year in (today.year, today.year - 1):
                listing = client.get(f"{ORDERS_PAGE}&Year={year}", headers={"Accept": "text/html"})
                listing.raise_for_status()
                for row in parse_listing(listing.text, today):
                    url = row.source_url
                    if url is None or not trusted_url(url, "www.adfg.alaska.gov", "/sf/eonr/"):
                        raise ValueError("Unexpected ADF&G listing link")
                    items[url] = OrderLink(title=row.title[:160], url=url, expires=row.expires_date)
            orders = Orders(checked_at=utc_now(), status="ok", items=list(items.values()))
        except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError):
            orders = Orders(checked_at=utc_now(), status="unavailable", items=[])
        proposal = check_proposal(client)
    return OfficialChecks(weather=weather, orders=orders, proposal=proposal)
