"""Separate, prior-year station samples for the local Peninsula planning calendar."""

import hashlib
from datetime import date, datetime
from typing import Literal

import httpx
from pydantic import AwareDatetime, Field

from kenai_engine.config import Settings
from kenai_engine.peninsula.counts import CountAudit, audit_counts
from kenai_engine.peninsula.evidence import SOURCES, Contract, Evidence, Receipt
from kenai_engine.peninsula.monitoring import prior_years as prior_years
from kenai_engine.peninsula_context import ALASKA
from kenai_engine.sources.adfg_fish_counts import AdfgFishCountsAdapter, fish_count_export_url
from kenai_engine.utils.time import utc_now


class HistoricalExport(Contract):
    mode: Literal["synthetic", "local_research"]
    as_of: AwareDatetime
    station: Literal["40", "41"]
    sha256: str | None = Field(default=None, pattern="^[a-f0-9]{64}$")
    audit: CountAudit | None = None


def collect_history(
    settings: Settings, *, client: httpx.Client | None = None
) -> list[HistoricalExport]:
    """Independent requests also work outside current-season monitoring windows."""
    today = utc_now().astimezone(ALASKA).date()
    years = prior_years(today.year)
    exports = []
    for station in SOURCES:
        url = fish_count_export_url(int(station), 420, years=years)
        try:
            snapshot = AdfgFishCountsAdapter(settings, source_url=url, client=client).fetch()
        except httpx.HTTPError:
            item = HistoricalExport(
                mode="local_research", as_of=utc_now(), station=station, sha256=None, audit=None
            )
        else:
            item = HistoricalExport(
                mode="local_research",
                as_of=datetime.fromisoformat(snapshot.fetched_at),
                station=station,
                sha256=hashlib.sha256(snapshot.payload.encode()).hexdigest(),
                audit=audit_counts(snapshot.payload, station, today, years=years),
            )
        exports.append(item)
    return exports


def station_series(
    data: Evidence, attempts: list[Receipt], history: list[HistoricalExport]
) -> dict[str, dict[date, int | None]]:
    """A historical sample can never restore an unavailable current series."""
    result = {key: {} for key in SOURCES}
    years = prior_years(data.alaska_date.year)
    if len({h.station for h in history}) != len(history):
        raise ValueError("Duplicate historical station")
    for h in history:
        if h.as_of > data.issued_at or h.mode != data.mode:
            raise ValueError("Mismatched historical issue")
        if h.mode == "local_research" and (h.sha256 is None) != (h.audit is None):
            raise ValueError("Missing historical receipt")
        if h.audit is None:
            continue
        if h.audit.station != h.station or any(day.year not in years for day in h.audit.days):
            raise ValueError("Historical export outside its station or year range")
        if h.audit.state == "checked":
            result[h.station].update(h.audit.days)

    receipts = {row.source: row for row in attempts}
    for station in data.stations:
        key = station.station_id
        obs = station.observation
        if station.state != "observed" or obs is None:
            continue
        receipt = receipts[SOURCES[key]]
        if receipt.counts is not None:
            result[key].update(receipt.counts.days)
        else:
            # Older synthetic examples carry only a single verified observation.
            result[key][obs.day] = obs.daily_count
    return result
