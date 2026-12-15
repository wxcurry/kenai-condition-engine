"""P22 private quote reconciliation. No inventory, bookings or published prices."""

import argparse
import json
import sys
from datetime import UTC, date, timedelta
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal
from typing import Annotated, Literal, Self

from pydantic import AwareDatetime, Field, model_validator

from kenai_engine.peninsula.evidence import Contract
from kenai_engine.peninsula.trips import Cents, Minutes
from kenai_engine.peninsula_context import ALASKA

Party = Annotated[int, Field(gt=0, le=500)]
Identifier = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_-]{0,63}$")]
Weight = Annotated[Decimal, Field(gt=0, max_digits=9, decimal_places=3)]
Tare = Annotated[Decimal, Field(ge=0, max_digits=9, decimal_places=3)]
KG_PER_LB = Decimal("0.45359237")


class Quote(Contract):
    quote_id: Identifier
    quoted_on: date
    valid_through: date
    service_date: date
    expected_total_cents: Cents | None = None

    @model_validator(mode="after")
    def dates(self) -> Self:
        if self.quoted_on > self.valid_through:
            raise ValueError("Invalid quote validity period")
        return self

    def validity(self, as_of: date, target: date) -> list[str]:
        if not self.quoted_on <= as_of <= self.valid_through:
            return ["Quote outside review period"]
        if self.service_date != target:
            return ["Different service date"]
        return []


class Charter(Quote):
    operator_id: Identifier
    quoted_party: Party
    port: Identifier
    target: Identifier
    charter_type: Literal["shared", "private"]
    duration_minutes: Minutes = Field(gt=0)
    capacity: Party | None
    accessible: bool | None
    inclusions: tuple[Identifier, ...]
    basis: Literal["person", "boat"]
    rate_cents: Cents | None
    minimum_charge_cents: Cents | None
    required_extras_cents: Cents | None
    credited_deposit_cents: Cents | None = None

    def party_total(self, party: int) -> int | None:
        if (
            self.rate_cents is None
            or self.minimum_charge_cents is None
            or self.required_extras_cents is None
        ):
            return None
        base = self.rate_cents * (party if self.basis == "person" else 1)
        # A credited deposit is part of the total, never a surcharge.
        return max(base, self.minimum_charge_cents) + self.required_extras_cents


class CharterRequest(Contract):
    service_date: date
    port: Identifier
    target: Identifier
    charter_type: Literal["shared", "private"]
    party: Party
    available_minutes: Minutes = Field(gt=0)
    needs_access: bool = False
    inclusions: tuple[Identifier, ...]
    quotes: tuple[Charter, ...] = Field(min_length=1, max_length=50)

    @model_validator(mode="after")
    def unique_quotes(self) -> Self:
        if len({q.quote_id for q in self.quotes}) != len(self.quotes):
            raise ValueError("Duplicate quote")
        return self


def _review(quote: Quote, total: int | None, issues: list[str]) -> dict:
    matched = None
    if quote.expected_total_cents is None:
        issues.append("Missing independent invoice total")
    if not issues and total is not None and quote.expected_total_cents is not None:
        matched = total == quote.expected_total_cents
    return {"quote_id": quote.quote_id, "issues": issues, "invoice_matches": matched}


def compare_charters(request: CharterRequest, as_of: date) -> list[dict]:
    results = []
    for offer in request.quotes:
        issues = offer.validity(as_of, request.service_date)
        if (request.port, request.target, request.charter_type) != (
            offer.port,
            offer.target,
            offer.charter_type,
        ):
            issues.append("Different departure, target or charter type")
        if offer.quoted_party != request.party:
            issues.append("Quote covers a different party size")
        if offer.duration_minutes > request.available_minutes:
            issues.append("Insufficient time")
        if offer.capacity is None:
            issues.append("Confirm party capacity")
        elif request.party > offer.capacity:
            issues.append("Party exceeds capacity")
        if request.needs_access and offer.accessible is not True:
            issues.append("Required access unconfirmed or unavailable")
        if set(offer.inclusions) != set(request.inclusions):
            issues.append("Different inclusions")
        total = offer.party_total(request.party)
        if total is None:
            issues.append("Incomplete charter price")
        elif (offer.credited_deposit_cents or 0) > total:
            issues.append("Credited deposit exceeds total")
        results.append({**_review(offer, total, issues), "availability": "unconfirmed"})
    return results


class Handoff(Contract):
    dropoff: AwareDatetime
    cutoff: AwareDatetime
    ready: AwareDatetime
    pickup: AwareDatetime
    transfer_minutes: Minutes
    carrier_deadline: AwareDatetime

    def issues(self) -> list[str]:
        issues = []
        if self.dropoff > self.cutoff:
            issues.append("Missed processor cutoff")
        if not self.dropoff <= self.ready <= self.pickup:
            issues.append("Order cannot be ready for pickup")
        arrival = self.pickup.astimezone(UTC) + timedelta(minutes=self.transfer_minutes)
        if arrival > self.carrier_deadline:
            issues.append("Missed carrier deadline")
        return issues


class Processing(Quote):
    unit: Literal["lb", "kg"]
    finished: Weight
    box_payload: Weight
    gross_limit: Weight
    box_tare: Tare
    coolant: Tare
    billing_basis: Literal["whole", "dressed", "fillet", "finished"]
    billing_weight: Weight | None = None
    cents_per_lb: Cents | None
    minimum_cents: Cents | None
    cents_per_box: Cents | None
    other_required_cents: Cents | None
    existing_bags: int = Field(ge=0, le=100)
    bag_tiers_cents: tuple[Cents | None, ...] = Field(max_length=100)
    handoff: Handoff | None = None

    @model_validator(mode="after")
    def check_basis(self) -> Self:
        if self.billing_basis == "finished" and self.billing_weight is not None:
            raise ValueError("Finished weight is already supplied")
        if self.gross_limit <= self.box_tare + self.coolant:
            raise ValueError("No payload remains")
        return self

    @property
    def boxes(self) -> int:
        usable = min(self.box_payload, self.gross_limit - self.box_tare - self.coolant)
        return int((self.finished / usable).to_integral_value(rounding=ROUND_CEILING))

    def pounds(self, weight: Decimal) -> Decimal:
        return weight if self.unit == "lb" else weight / KG_PER_LB

    def invoice(self) -> dict:
        count = self.boxes
        fees = self.bag_tiers_cents[self.existing_bags : self.existing_bags + count]
        weight = self.finished if self.billing_basis == "finished" else self.billing_weight
        processing = None
        if weight is not None and self.cents_per_lb is not None and self.minimum_cents is not None:
            cost = (self.pounds(weight) * self.cents_per_lb).quantize(Decimal(1), ROUND_HALF_UP)
            processing = max(int(cost), self.minimum_cents)
        lines = {
            "processing": processing,
            "packaging": count * self.cents_per_box if self.cents_per_box is not None else None,
            "baggage": sum(fees) if len(fees) == count and None not in fees else None,
            "other": self.other_required_cents,
        }
        total = sum(lines.values()) if None not in lines.values() else None
        unit_cost = (
            None
            if total is None
            else int((total / self.pounds(self.finished)).quantize(Decimal(1), ROUND_HALF_UP))
        )
        return {
            "boxes": count,
            "items_cents": lines,
            "total_cents": total,
            "cents_per_finished_lb": unit_cost,
        }


def check_processing(quote: Processing, as_of: date) -> dict:
    target = (
        quote.handoff.dropoff.astimezone(ALASKA).date() if quote.handoff else quote.service_date
    )
    issues = quote.validity(as_of, target)
    if quote.handoff:
        issues.extend(quote.handoff.issues())
    else:
        issues.append("Confirm processing and transfer times")
    invoice = quote.invoice()
    for name, price in invoice["items_cents"].items():
        if price is None:
            issues.append("Missing " + name + " terms")
    return {**_review(quote, invoice["total_cents"], issues), "boxes": invoice["boxes"]}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=["charters", "processing"])
    parser.add_argument("--as-of", type=date.fromisoformat, required=True)
    args = parser.parse_args()
    raw = sys.stdin.buffer.read(65537)
    if len(raw) > 65536:
        parser.error("Request exceeds 64 KiB")
    try:
        if args.kind == "charters":
            reviews = compare_charters(CharterRequest.model_validate_json(raw), args.as_of)
        else:
            reviews = [check_processing(Processing.model_validate_json(raw), args.as_of)]
    except (ValueError, OverflowError):
        parser.error("Invalid quote data. Check dates, amounts, units and identifiers.")
    print(json.dumps({"publication": "withheld", "reviews": reviews}, indent=2))


if __name__ == "__main__":
    main()
