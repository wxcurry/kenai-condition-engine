"""In-memory rehearsal of effort accounting. No submission, persistence or public rates."""

from collections import Counter
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal, Self

from pydantic import AwareDatetime, Field, model_validator

from kenai_engine.peninsula.evidence import Contract

Area = Literal["kenai", "kasilof"]
Method = Literal["sport_bank", "personal_use_net"]
Catch = Annotated[int, Field(ge=0)]
Duration = Annotated[int, Field(gt=0)]


class PracticeLog(Contract):
    mode: Literal["synthetic"]
    schema_version: Literal["1.0.0"] = "1.0.0"
    area: Area
    method: Method
    target: Literal["sockeye"]
    outcome: Literal["fished", "canceled"]
    start: AwareDatetime | None = None
    end: AwareDatetime | None = None
    active_minutes: list[Duration] = Field(
        default_factory=list,
        description="One duration per angler or active net, after breaks.",
    )
    landed: Catch | None = None
    kept: Catch | None = None

    @model_validator(mode="after")
    def check_effort(self) -> Self:
        if self.outcome == "canceled":
            if self.active_minutes or any(
                val is not None for val in (self.start, self.end, self.landed, self.kept)
            ):
                raise ValueError("A cancellation has no catch or fishing effort")
            return self
        if self.landed is None or not self.active_minutes or not self.start or not self.end:
            raise ValueError("Include catch, even zero, and each active duration")
        elapsed = self.end.astimezone(UTC) - self.start.astimezone(UTC)
        if elapsed // timedelta(minutes=1) < max(self.active_minutes):
            raise ValueError("Active effort exceeds elapsed trip time")
        if self.kept is not None and self.kept > self.landed:
            raise ValueError("Retained catch exceeds landed catch")
        return self


class PracticeRevision(Contract):
    slot: int = Field(gt=0)
    available_at: AwareDatetime
    state: Literal["pending", "approved", "excluded", "withdrawn"]
    research_consent: bool = False
    log: PracticeLog | None = None

    @model_validator(mode="after")
    def check_revision(self) -> Self:
        if self.state == "withdrawn":
            if self.log is not None or self.research_consent:
                raise ValueError("A withdrawal contains no log or consent")
        elif not self.log or (
            self.log.end and self.log.end.astimezone(UTC) > self.available_at.astimezone(UTC)
        ):
            raise ValueError("Expected an already completed example")
        return self


def practice_summary(
    revisions: list[PracticeRevision], *, as_of: datetime, area: Area, method: Method
) -> dict:
    """Use the latest available revision of each example and a single effort unit."""
    if (
        as_of.utcoffset() is None
        or area not in ("kenai", "kasilof")
        or method not in ("sport_bank", "personal_use_net")
    ):
        raise ValueError("Expected an aware issue time and a supported study")
    seen = {}
    latest = {}
    for entry in sorted(revisions, key=lambda row: row.available_at.astimezone(UTC)):
        if entry.available_at.astimezone(UTC) > as_of.astimezone(UTC):
            continue
        key = entry.slot, entry.available_at.astimezone(UTC)
        if key in seen:
            if seen[key] != entry:
                raise ValueError("Conflicting revisions")
            continue
        seen[key] = entry
        if entry.slot in latest and latest[entry.slot].state == "withdrawn":
            raise ValueError("A withdrawn example cannot be restored")
        latest[entry.slot] = entry

    exclusions = Counter()
    minutes = landed = zero = trips = 0
    for entry in latest.values():
        log = entry.log
        if entry.state != "approved" or not log:
            exclusions[entry.state] += 1
        elif not entry.research_consent:
            exclusions["no_consent"] += 1
        elif (log.area, log.method) != (area, method):
            exclusions["other_study"] += 1
        elif log.outcome == "canceled":
            exclusions["canceled"] += 1
        else:
            assert log.landed is not None  # Validated for every fished example.
            trips += 1
            zero += int(log.landed == 0)
            minutes += sum(log.active_minutes)
            landed += log.landed
    return {
        "mode": "synthetic",
        "publication": "withheld",
        "area": area,
        "method": method,
        "unit": "angler_hour" if method == "sport_bank" else "net_hour",
        "trips": trips,
        "zero_catch_trips": zero,
        "active_minutes": minutes,
        "landed": landed,
        "landed_per_unit": landed * 60 / minutes if minutes else None,
        "exclusions": dict(exclusions),
    }
