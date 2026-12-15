import json
from datetime import date

import pytest
from pydantic import ValidationError

from kenai_engine.peninsula.quotes import (
    CharterRequest,
    Processing,
    check_processing,
    compare_charters,
)

DAY = date(2026, 7, 17)
DATES = dict(quoted_on="2026-07-01", valid_through="2026-07-18", service_date="2026-07-17")
CHARTER = dict(
    **DATES,
    quote_id="offer_one",
    operator_id="service",
    port="homer",
    target="halibut",
    quoted_party=3,
    charter_type="shared",
    duration_minutes=300,
    capacity=6,
    accessible=True,
    inclusions=["gear", "bait"],
    basis="person",
    rate_cents=5000,
    minimum_charge_cents=18000,
    required_extras_cents=2000,
    credited_deposit_cents=5000,
    expected_total_cents=20000,
)


def request(*quotes, **updates):
    data = dict(
        port="homer",
        target="halibut",
        charter_type="shared",
        party=3,
        service_date="2026-07-17",
        available_minutes=300,
        needs_access=True,
        inclusions=["bait", "gear"],
        quotes=quotes,
    )
    return CharterRequest.model_validate_json(json.dumps(data | updates))


def test_party_and_boat_prices_use_the_minimum_and_credit_deposits():
    boat = CHARTER | dict(
        quote_id="offer_two", basis="boat", rate_cents=22000, expected_total_cents=24000
    )
    result = compare_charters(request(CHARTER, boat), DAY)
    assert all(item["invoice_matches"] and item["availability"] == "unconfirmed" for item in result)
    assert all("cents" not in json.dumps(item) for item in result)
    bad = request(CHARTER | dict(expected_total_cents=25000))
    assert compare_charters(bad, DAY)[0]["invoice_matches"] is False
    with pytest.raises(ValidationError):
        request(CHARTER, CHARTER)


@pytest.mark.parametrize(
    "patch",
    [
        dict(port="seward"),
        dict(expected_total_cents=None),
        dict(service_date="2026-07-18"),
        dict(target="salmon"),
        dict(inclusions=["gear"]),
        dict(capacity=None),
        dict(capacity=2),
        dict(quoted_party=4),
        dict(credited_deposit_cents=20001),
        dict(duration_minutes=301),
        dict(accessible=None),
        dict(required_extras_cents=None),
        dict(valid_through="2026-07-16"),
        dict(charter_type="private"),
    ],
)
def test_no_matching_invoice_for_incompatible_or_incomplete_charters(patch):
    (result,) = compare_charters(request(CHARTER | patch), DAY)
    assert result["issues"] and result["invoice_matches"] is None


TIMES = dict(
    dropoff="2026-07-17T15:00:00-08:00",
    cutoff="2026-07-17T15:00:00-08:00",
    ready="2026-07-18T08:00:00-08:00",
    pickup="2026-07-18T09:00:00-08:00",
    transfer_minutes=60,
    carrier_deadline="2026-07-18T18:00:00Z",
)


def processing(**changes):
    data = dict(
        **DATES,
        quote_id="order",
        unit="lb",
        finished=40,
        box_payload=25,
        gross_limit=23,
        box_tare=2,
        coolant=1,
        billing_basis="finished",
        cents_per_lb=200,
        minimum_cents=0,
        cents_per_box=1200,
        existing_bags=1,
        bag_tiers_cents=[2500, 4000, 5000],
        other_required_cents=0,
        expected_total_cents=19400,
        handoff=TIMES,
    )
    return Processing.model_validate_json(json.dumps(data | changes))


def test_plan_fixture_and_next_box_trigger_new_bag_tier():
    order = processing()
    assert order.invoice() == dict(
        boxes=2,
        items_cents=dict(processing=8000, packaging=2400, baggage=9000, other=0),
        total_cents=19400,
        cents_per_finished_lb=485,
    )
    assert check_processing(order, DAY) == dict(
        quote_id="order", boxes=2, issues=[], invoice_matches=True
    )
    next_box = processing(finished=41)
    assert next_box.boxes == 3
    assert next_box.invoice()["total_cents"] is None
    assert check_processing(next_box, DAY)["issues"] == ["Missing baggage terms"]
    assert (
        processing(finished=41, bag_tiers_cents=[0, 4000, 5000, 6000]).invoice()["total_cents"]
        == 26800
    )


def test_weight_bases_units_minimum_and_missing_charges():
    assert processing(billing_basis="whole").invoice()["total_cents"] is None
    assert processing(billing_basis="whole", billing_weight=60).invoice()["total_cents"] == 23400
    assert processing(minimum_cents=9000).invoice()["total_cents"] == 20400
    assert processing(other_required_cents=None).invoice()["total_cents"] is None
    assert (
        processing(unit="kg", finished="18.144", box_payload="9.072").invoice()["total_cents"]
        == 19400
    )
    assert processing(finished="40.001").boxes == 3
    for bad in [dict(box_tare=22), dict(finished=0), dict(billing_weight=50), dict(coolant=-1)]:
        with pytest.raises(ValidationError):
            processing(**bad)


@pytest.mark.parametrize(
    "changes",
    [
        dict(handoff=None),
        dict(service_date="2026-07-16"),
        dict(valid_through="2026-07-16"),
        dict(handoff=TIMES | dict(transfer_minutes=61)),
        dict(handoff=TIMES | dict(ready="2026-07-18T09:01:00-08:00")),
        dict(handoff=TIMES | dict(cutoff="2026-07-17T14:59:00-08:00")),
    ],
)
def test_unconfirmed_or_impossible_handoff_withholds_match(changes):
    result = check_processing(processing(**changes), DAY)
    assert result["issues"] and result["invoice_matches"] is None


def test_editor_command_withholds_prices_and_private_inputs(monkeypatch, capsys):
    import io
    import sys

    from kenai_engine.peninsula.quotes import main

    for kind, packet in [("processing", processing()), ("charters", request(CHARTER))]:
        monkeypatch.setattr(sys, "argv", ["quotes", kind, "--as-of", DAY.isoformat()])
        monkeypatch.setattr(
            sys, "stdin", io.TextIOWrapper(io.BytesIO(packet.model_dump_json().encode()))
        )
        main()
        text = capsys.readouterr().out
        assert "cents" not in text and "2026" not in text
        result = json.loads(text)
        assert result["publication"] == "withheld"
        assert result["reviews"][0]["invoice_matches"] is True
