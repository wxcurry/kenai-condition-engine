"""Kasilof context feeds, isolated from Kenai scoring and regulation logic."""

import json
from datetime import datetime, timedelta
from math import isfinite

from kenai_engine.models import KasilofContext
from kenai_engine.peninsula_context import ALASKA
from kenai_engine.sources.adfg_fish_counts import AdfgFishCountsAdapter, fish_count_export_url
from kenai_engine.sources.usgs import UsgsModernAdapter, parse_usgs_payload


class KasilofGaugeAdapter(UsgsModernAdapter):
    source_name = "kasilof_usgs"

    def endpoint(self):
        url, _ = super().endpoint()
        return url, {"monitoring_location_id": "USGS-15242000", "parameter_code": "00065"}


class KasilofCountsAdapter(AdfgFishCountsAdapter):
    source_name = "kasilof_adfg_fish_counts"

    def __init__(self, settings, year):
        super().__init__(settings, source_url=fish_count_export_url(41, 420, years=(year,)))


def kasilof_context(
    now: datetime, gauge_payload: str | None, count_payload: str | None,
) -> KasilofContext:
    result = KasilofContext()
    if gauge_payload:
        try:
            gauge = max(
                (
                    r for r in parse_usgs_payload(gauge_payload)
                    if r.site_id == "15242000" and r.parameter_code == "00065"
                    and r.unit.lower() in {"ft", "feet"} and isfinite(r.value)
                    and r.value > -999 and r.observed_at.tzinfo
                    and timedelta() <= now - r.observed_at <= timedelta(hours=6)
                ),
                default=None, key=lambda row: row.observed_at,
            )
        except (ValueError, TypeError, KeyError, AttributeError):
            gauge = None
        if gauge:
            result.gage_height_ft = gauge.value
            result.stage_observed_at = gauge.observed_at
    day = now.astimezone(ALASKA).date()
    if count_payload and day.month in {6, 7, 8}:
        recent = {}
        try:
            export = json.loads(count_payload)
            columns = [str(c).lower() for c in export["COLUMNS"]]
            for raw in export["DATA"]:
                row = dict(zip(columns, raw, strict=True))
                if str(row["countlocationid"]) != "41" or str(row["speciesid"]) != "420":
                    continue
                date = datetime.strptime(row["countdate"], "%B, %d %Y %H:%M:%S").date()
                count = int(row["fishcount"])
                if count >= 0 and 0 <= (day - date).days <= 3:
                    recent.setdefault(date, set()).add(count)
        except (ValueError, KeyError, TypeError):
            recent = {}
        if recent:
            latest = max(recent)
            if len(recent[latest]) == 1:
                result.sockeye_observed_on = latest
                result.sockeye_daily_count = next(iter(recent[latest]))
    return result
