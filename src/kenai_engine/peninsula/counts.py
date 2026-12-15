"""Audit the exact sockeye export before trusting the summarized v1 reading."""

import json
import re
from datetime import date
from typing import Annotated, Literal
from urllib.parse import parse_qs, urlsplit

from pydantic import BaseModel, ConfigDict, Field

from kenai_engine.sources.adfg_fish_counts import count_date


class CountAudit(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    station: Literal["40", "41"]
    state: Literal["checked", "missing", "malformed", "conflicting"]
    rows: int = Field(ge=0)
    # Null is an explicit gap, never a zero or a proven withdrawal.
    days: dict[date, Annotated[int, Field(ge=0)] | None]


def _export(payload: str, station: str) -> dict | None:
    """Select a single adapter page without salvaging JSON from damaged responses."""
    parts = re.split(r"<!-- source_url: (.*?) -->\n", payload)
    if len(parts) == 1:
        return json.loads(payload)
    if parts[0].strip():
        raise ValueError("Unexpected export prefix")
    matches = []
    for header, page in zip(parts[1::2], parts[2::2], strict=True):
        query = parse_qs(urlsplit(header).query)
        if query.get("countLocationID") == [station] and query.get("speciesID") == ["420"]:
            matches.append(page)
    if len(matches) > 1:
        raise ValueError("Duplicate count export")
    return json.loads(matches[0]) if matches else None


def audit_counts(
    payload: str, station: str, day: date, *, years: range | None = None
) -> CountAudit:
    rows = 0
    days = {}
    try:
        export = _export(payload, station)
        if export is None:
            return CountAudit(station=station, state="missing", rows=0, days={})
        columns = [key.lower() for key in export["COLUMNS"]]
        required = {"countdate", "countlocationid", "speciesid", "fishcount", "year"}
        if len(set(columns)) != len(columns) or not required.issubset(columns):
            raise ValueError("Invalid export columns")
        values = export["DATA"]
        if not isinstance(values, list):
            raise ValueError("Invalid export rows")
        rows = len(values)
        for raw in values:
            if not isinstance(raw, list):
                raise ValueError("Invalid row")
            row = dict(zip(columns, raw, strict=True))
            if str(row["countlocationid"]) != station or str(row["speciesid"]) != "420":
                raise ValueError("Cross-station export")
            observed = date.fromisoformat(count_date(row["countdate"]))
            if str(observed.year) != str(row["year"]) or observed > day:
                raise ValueError("Invalid observation date")
            if years is not None and observed.year not in years:
                raise ValueError("Unexpected export year")
            if years is None and observed.year != day.year:
                continue
            value = row["fishcount"]
            if value in (None, "-", ""):
                count = None
            elif re.fullmatch(r"[0-9]+", str(value)):
                count = int(value)
            else:
                raise ValueError("Expected a whole nonnegative count")
            if observed in days and days[observed] != count:
                return CountAudit(station=station, state="conflicting", rows=rows, days={})
            days[observed] = count
    except (ValueError, KeyError, TypeError, AttributeError):
        return CountAudit(station=station, state="malformed", rows=rows, days={})
    return CountAudit(station=station, state="checked" if days else "missing", rows=rows, days=days)
