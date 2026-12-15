# P22 · Private quote review

The mobile [Homer directory](http://127.0.0.1:8766/#charters) links to the
three-quarter-day halibut descriptions from [Homer Ocean Charters](https://homerocean.com/alaska-fishing/halibut-fishing/)
and [Inlet Charters](https://halibutcharters.com/tours/halibut/). Vessel
capacity and shared angler limits describe different things. Neither confirms
seats. Inlet's private group terms need clarification. Keep them out of the
comparison. [Homer Fish Processing](https://www.homerfishprocessing.com/pages/pricing)
lists separate services for whole and filleted fish. Ask for a dated pickup
commitment and check the [typical turnaround](https://www.homerfishprocessing.com/pages/f-a-q).

## Check a quote privately

Run from the repository root in the engine environment. Supply one JSON
object of up to 64 KiB from outside the checkout. Use opaque lowercase IDs,
never customer information. Keep the original quote, contact, inclusion list,
terms, acceptance limits and invoice together in the private review file.

```sh
python -m kenai_engine.peninsula.quotes charters --as-of "$REVIEW_DATE" < "$CHARTER_FILE"
python -m kenai_engine.peninsula.quotes processing --as-of "$REVIEW_DATE" < "$PROCESSOR_FILE"
```

Use an ISO review date within the quote validity period. To see all field
names and types, print `CharterRequest.model_json_schema()` or
`Processing.model_json_schema()` from `kenai_engine.peninsula.quotes`.
The CLI returns IDs, issues, box counts where relevant and invoice matches.
True means arithmetic agreement only. False means a discrepancy. Null means
terms or evidence are incomplete or incompatible. No result authorizes a
price, credential, booking or availability claim.

- **Charters** — Match the exact date, port, fishing target, private or shared
  service, party size and inclusions. Use the full duration including check-in
  for the time limit. Check required access and capacity separately. Enter
  per-person or whole-boat rates in USD cents, the minimum base charge and all
  required extras including taxes. A credited deposit is part of the total.
  Compare each quote against an independently supplied invoice for that party.
- **Processing** — Enter finished product weight and the actual billing
  weight for a whole, dressed or fillet quote. Never substitute a guessed
  yield. Use pounds or kilograms throughout, up to three decimal places.
  Rates are cents per pound. Convert kilograms only at billing, round charges
  to cents, apply the processing minimum, then add packaging, incremental bag
  fees and all other required expenses. Enter zero only for known zero charges.
- **Bags and timing** — Supply each bag tier starting at bag one for a single
  passenger, including any explicitly free tiers. Skip existing bags. Each
  additional box consumes one tier. Give offset-aware drop-off, cutoff,
  processor-confirmed ready time including freezing, pickup and carrier
  deadline. Include ground travel in transfer minutes. An impossible schedule
  prevents an invoice match.

## Fictional processing rehearsal

Run with `--as-of 2026-07-17`. These are the plan's arithmetic test inputs.

```json
{
  "quote_id": "rehearsal", "quoted_on": "2026-07-01",
  "valid_through": "2026-07-18", "service_date": "2026-07-17",
  "unit": "lb", "finished": 40, "box_payload": 25, "gross_limit": 23,
  "box_tare": 2, "coolant": 1, "billing_basis": "finished",
  "cents_per_lb": 200, "minimum_cents": 0, "cents_per_box": 1200,
  "other_required_cents": 0, "existing_bags": 0,
  "bag_tiers_cents": [4000, 5000], "expected_total_cents": 19400,
  "handoff": {
    "dropoff": "2026-07-17T15:00:00-08:00", "cutoff": "2026-07-17T16:00:00-08:00",
    "ready": "2026-07-18T08:00:00-08:00", "pickup": "2026-07-18T09:00:00-08:00",
    "transfer_minutes": 60, "carrier_deadline": "2026-07-18T10:00:00-08:00"
  }
}
```

The expected result is two boxes and a matching invoice. At 41 pounds a third
bag tier is required. No default fee is assumed.

## Remaining evidence

Complete [R19 and R20](13-research.md) before pricing or booking guidance.
Obtain dated comparable quotes and independent invoices, confirm credentials,
operator terms and permission to use data, and agree on review intervals.
Other ports, processor hours and storage, yield ranges, shipping, bag pooling,
dimensions and carrier restrictions remain outside the initial calculation.
