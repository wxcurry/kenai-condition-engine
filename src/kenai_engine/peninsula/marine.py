"""P23 private review of route timing and forecast coverage. No departure advice."""

import argparse
import json
import sys
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal, Self

from pydantic import AwareDatetime, Field, model_validator

from kenai_engine.peninsula.base import Contract

Id = Annotated[str, Field(pattern=r"^[a-zA-Z0-9_-]{1,64}$")]
Minutes = Annotated[int, Field(gt=0, le=1440)]
Reading = Annotated[float, Field(ge=0)]


class Leg(Contract):
    segment: Id
    zone: Id | None
    exposure: Literal["sheltered", "exposed", "unknown"]
    minimum_minutes: Minutes
    maximum_minutes: Minutes

    @model_validator(mode="after")
    def duration(self) -> Self:
        if self.minimum_minutes > self.maximum_minutes:
            raise ValueError("Inverted duration")
        return self


class Forecast(Contract):
    source_id: Id
    zone: Id
    issued: AwareDatetime
    expires: AwareDatetime
    start: AwareDatetime
    end: AwareDatetime
    wave_ft: Reading | None = None
    period_seconds: Annotated[float, Field(gt=0)] | None = None
    wind_kt: Reading | None = None
    gust_kt: Reading | None = None
    wind_from_degrees: Annotated[float, Field(ge=0, le=360)] | None = None
    visibility_nm: Reading | None = None
    swell_ft: Reading | None = None
    swell_seconds: Annotated[float, Field(gt=0)] | None = None

    @model_validator(mode="after")
    def interval(self) -> Self:
        if self.start >= self.end or self.issued >= self.expires:
            raise ValueError("Empty validity interval")
        return self


class Route(Contract):
    route_id: Id
    vessel: Id
    status: Literal["reviewed", "canceled", "rerouted", "unconfirmed"]
    earliest: AwareDatetime
    latest: AwareDatetime
    legs: list[Leg] = Field(max_length=32)

    @model_validator(mode="after")
    def timing(self) -> Self:
        if self.latest < self.earliest or (self.status == "reviewed" and not self.legs):
            raise ValueError("Invalid route")
        if len({leg.segment for leg in self.legs}) != len(self.legs):
            raise ValueError("Duplicate segment")
        return self


class Review(Contract):
    as_of: AwareDatetime
    routes: list[Route] = Field(min_length=1, max_length=20)
    forecasts: list[Forecast] = Field(max_length=256)

    @model_validator(mode="after")
    def unique(self) -> Self:
        if len({route.route_id for route in self.routes}) != len(self.routes):
            raise ValueError("Duplicate route")
        return self


def segment_review(leg: Leg, start: datetime, end: datetime, review: Review) -> dict:
    matches = sorted(
        (f for f in review.forecasts if f.zone == leg.zone and f.start < end and f.end > start),
        key=lambda f: f.start,
    )
    current = [f for f in matches if f.issued <= review.as_of < f.expires]
    fields = (
        "wave_ft",
        "period_seconds",
        "wind_kt",
        "gust_kt",
        "visibility_nm",
        "swell_ft",
        "swell_seconds",
    )
    fresh = [f for f in current if any(getattr(f, field) is not None for field in fields)]
    issues = []
    if not leg.zone:
        issues.append("unmatched_zone")
    if len(current) != len(fresh):
        issues.append("empty_period")
    if len(matches) != len(current):
        issues.append("outside_issue_validity")
    cursor = start
    gaps = []
    for f in fresh:
        if f.start > cursor:
            gaps.append([cursor, f.start])
        elif cursor > start and f.start < cursor:
            issues.append("overlapping_forecasts")
        cursor = max(cursor, f.end)
    if cursor < end:
        gaps.append([cursor, end])
    if gaps:
        issues.append("forecast_gap")
    ranges = {}
    for field in fields:
        values = [v for f in fresh if (v := getattr(f, field)) is not None]
        if len(values) < len(fresh):
            issues.append("missing_" + field)
        if values:
            ranges[field] = [min(values), max(values)]
    return {
        **leg.model_dump(),
        "start": start,
        "end": end,
        "gaps": gaps,
        "issues": sorted(set(issues)),
        "reported_ranges": ranges,
        "periods": [f.model_dump(mode="json") for f in fresh],
    }


def compare(review: Review) -> dict:
    results = []
    for route in review.routes:
        row = route.model_dump(exclude={"legs"})
        segments = []
        if route.status == "reviewed":
            row["duration_minutes"] = [
                sum(getattr(leg, attr) for leg in route.legs)
                for attr in ("minimum_minutes", "maximum_minutes")
            ]
            row["exposed_minutes"] = [
                sum(leg.minimum_minutes for leg in route.legs if leg.exposure == "exposed"),
                sum(leg.maximum_minutes for leg in route.legs if leg.exposure != "sheltered"),
            ]
            # Accumulate elapsed time in UTC even across a daylight saving boundary.
            start = route.earliest.astimezone(UTC)
            end = route.latest.astimezone(UTC)
            for leg in route.legs:
                end += timedelta(minutes=leg.maximum_minutes)
                segments.append(segment_review(leg, start, end, review))
                start += timedelta(minutes=leg.minimum_minutes)
        results.append({**row, "segments": segments})
    return {
        "as_of": review.as_of,
        "routes": results,
        "publication": "withheld",
        "advisories": "unverified",
        "comfort_rating": None,
        "departure_advice": None,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    raw = sys.stdin.buffer.read(65537)
    if len(raw) > 65536:
        parser.error("Request exceeds 64 KiB")
    try:
        result = compare(Review.model_validate_json(raw))
    except (ValueError, OverflowError):
        parser.error("Invalid route or forecast. Check identifiers, times, units and intervals.")
    print(json.dumps(result, default=datetime.isoformat, indent=2))


if __name__ == "__main__":
    main()
