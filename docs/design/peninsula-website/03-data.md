# 03 · Data architecture and contracts

## Build the smallest system that can answer the question

Start with functions in the existing package and public, cacheable files. A sub-engine is a tested function group with declared inputs, outputs, owner and failure states. Add a running service only where a request depends on private data, live transactions, custom computation or delivery to an individual. Approve that boundary before choosing a provider.

| Layer | Responsibility | Allowed handoff |
|---|---|---|
| Collection | Agency, municipal and partner adapters with per-source budgets | Original response, capture evidence and failure receipt |
| Normalization | Validate identifiers, units, times, completeness and quality | Versioned facts and quarantined exceptions |
| Catalog | Maintain places, station roles, coverage, legal scope and services | Reviewed relationships effective on the requested date |
| Analysis | Derive observed trends, weather context, access, forecast distributions and model evidence | Facts with lineage, scope, validity and uncertainty |
| Decision | Resolve constraints, exclusions, ranking, explanations and backups | Signed-off policy version and reproducible decision record |
| Public projection | Build static pages, manifests, small JSON files and methodology summaries | Public fields only, validated as one release |
| Optional private service | Save across devices, evaluate custom trips, accept reports, handle consent, alerts and purchases | Redacted aggregates through a review boundary |
| Website | Collect choices, navigate, select supplied variants, display evidence, print and save | No independent fish scores, legal inference or environmental interpretation |

For the static pilot precompute a small set of supported town origins, dates, methods and priority presets. The browser can filter and sort explicitly comparable published fields. Do not build every possible party, origin and schedule combination. If a request falls outside that grid, present component facts, explicit gaps and a printable checklist. The later custom planner calls the same decision functions with validated request data.

## Engine directory and dependencies

Read each row from left to right. Reuse the same output everywhere the decision recurs. The last column describes what remains available if a dependency fails. Chapters 04–11 specify the logic, while M01–M11 in [the model register](05-forecasts.md) are optional research components inside these engines.

| Engine or tool | Depends on | Supplies | Reduced service |
|---|---|---|---|
| Source health and evidence | Provider registry, capture log, parser receipts | Scope, freshness, lineage and expiry for every consumer | Last valid observation with age |
| F1 · Water resolver | Reviewed geography, activity, method and date | Exact water or explicit selection request | Public map and unresolved choices |
| F2 · Run intelligence | F1, count revisions and seasonal calendars | Trends, historical overlap and qualified M01–M05 results | Dated counter and agency link |
| F3 · Conditions | F1, gauges, forecast periods and station roles | Environment by reach, method and time | Independent observations |
| F4–F5 · Rules and hazards | F1, authority coverage and review records | Action exclusions, priority notices and unknowns | Official checks with affirmative recommendations suppressed |
| C1 · Effort and catch | Consent, moderated trips, F1 and separate monitoring data | Anonymous measured rates, eventual M07–M08 outputs | Local log or no aggregate |
| A1 · Access | Manager inventory, entrances and F1 | Facilities that meet physical and method constraints | Known details and contact |
| A2–A3 · Crowds and roads | A1, verified capacity, travel graph and incidents | Arrival uncertainty, M06, round-trip time and cost | Typical duration or direct status check |
| D1–D3 · Trip decision | F1–F5, A1–A3, supported effort and user constraints | Worth the Drive, comparison, reasons and missing checks | Unranked evidence with explicit limits |
| D4 · Vacation timing | F2, locked dates and service calendars | Historical range comparisons and recheck dates | Seasonal context |
| T1–T2 · Marine and tide | Route templates, marine zones, stations and F5 | Excursion exposure, M09 and location-specific events | Operator and official forecasts |
| T3–T4 · Wildlife and coastal cards | Public viewing areas, manager approvals and T1–T2 | Seasonal guide, possible M11 and coastal activity context | General interpretation without locations |
| B1 · Charter match | Party needs, operator terms, F4 and T1 | Compatible services with comparable totals | Directory and contact questions |
| B2 · Catch to Home | Weight basis, rate cards, transport and cutoff terms | Packing, deadlines, incremental costs and alternatives | Itemized incomplete estimate |
| I1–I2 · Day planner | Verified activities, transfers, conditions and time constraints | Feasible legs, slack, eventual M10 preference order | Editable draft with missing legs |
| D5 and I3 · Alternatives | Eligibility, shared dependency failures and locked commitments | Independent backups and revised itineraries | Explanation and recheck time |
| C2–C3 · Saved trips and watches | Published decisions, expiry, consent and delivery receipts | Changes, offline brief and opt-in events | Local file or in-page change list |
| C4 and B3 · Administration and commercial tools | Approved private service, role and consent records | Reviewed content and separate entitlements | Public features remain accessible |

### Avoid circular dependencies

Generate independent activity and service facts before solving an itinerary. Pass the proposed charter return time to the processing calculator, then reject any incompatible pairing in the planner. Never have the calculator call the planner recursively. The alternative finder calls the same feasibility functions with an exclusion set and a bounded search depth. A watch is evaluated only after publication. Reports arriving after a decision can enter a later build and cannot change the original receipt. No partner entitlement is an input to scoring.

## Canonical records

Use durable opaque or namespaced IDs. Slugs and display names can change. Keep previous IDs as aliases with a migration table. Store an effective interval and the time a revision first became known for any record capable of altering a past answer.

| Record and key | Required data and relationships |
|---|---|
| Source and endpoint | Authority, canonical URL, scope, rights, attribution, budget, expected cadence, parser version, fallback, owner, seasonal enablement |
| Capture and attempt | Endpoint, sanitized request parameters, status, start/finish UTC, digest, first seen, size, response location, failure class, last successful capture |
| Observation revision | Series, station or area, parameter, value or null reason, source units, normalized units, method, observed interval, published time if supplied, capture, supersedes, quality |
| Place graph | Community, reach, water, zone, entrance, facility, route segment, operator, verified connection, geometry source, validity and uncertainty |
| Fishery | Species, run, method, use class, station series, monitoring season, geography and distinct activities such as targeting and retention |
| Rule evidence and notice | Document version, excerpt reference, authority, effective dates, boundary, applicability predicates, review state, reviewer, body digest, supersession |
| Time window | Local date, timezone, start and exclusive end UTC where known, precision, service day, forecast issuance and lead |
| Feature | Scope, unit, transformation version, dependencies, evidence tier, valid range and withheld reason |
| Forecast and outcome | Issue ID, target, horizon, model and baseline versions, training cutoff, samples or intervals, snapshot IDs, revision-aware observed label and evaluation |
| Decision | Request fingerprint without personal identifiers, policy revision, alternatives, eligible set, constraints, factors, source refs, explanation, recheck and expiry |
| Operator and schedule | Service version, dated stop sequence, exceptions, check-in lead, capacity status, prices, terms, book/contact URL and review date |
| Private records | Separate consent, identity, submission, receipt, moderation, subscription, payment reference, deletion and audit records. Never include in static artifacts |

Enforce uniqueness on series, observation time, method and revision digest. Index retrieval by scope and available time, forecast by target and issue, rules by water and effective interval, and schedule by stop and service date. Retain conflicting same-time revisions for review. Use a transaction for each import and one consistent read snapshot for a build. Reprocessing identical bytes must be idempotent and must not refresh the observation.

## Time and quality policy

Store instants in UTC and convert for display with `America/Anchorage`. Preserve date-only records as dates. A daylight-saving day need not have 24 hours. Reject ambiguous entered times until clarified. Carry local departure, service date and arrival day through midnight. Date-only boundaries with unknown effective hours cannot support hour-level decisions.

At issue time include only records first available by that time. Separate observed, published, collected, last successfully checked, generated, valid through and next expected update. Enforce both source-check age and underlying measurement validity. Expire a conclusion at the earliest required dependency boundary, even if a cached page is newer.

| State | Meaning and treatment |
|---|---|
| Current | Within source and observation policy, matched scope, recognized method |
| Delayed or stale | Show dated history and source link. Suppress affected current conclusions |
| Missing or failed | Explain absent coverage versus an unsuccessful check. Keep unaffected places |
| Conflicting or under review | Preserve competing evidence. Assign a review item and suppress dependent claims |
| Off season or unsupported | Offer historical calendar or supported nearby options. No synthetic zero |
| Withdrawn | Invalidate derived artifacts, refresh users and retain revision history where permitted |

## Proposed public artifacts

Keep v1 unchanged. Give the web projection its own version. Under a proposed `web/v1/` prefix publish a short-lived `manifest.json` referencing immutable release paths. Include schema version, release ID, engine revision, issue timestamp, expiry, policy versions, coverage, hashes, byte sizes, relative URLs and minimum reader version. Place the following groups under the release ID.

- `catalog/` holds communities, facilities, geometry references, aliases and supported filters.
- `today/` holds notices, issue summary, immediate actions and supported presets by area.
- `waters/` and `series/` hold scoped evidence, trends, history, rules and qualified predictions.
- `plans/` holds precomputed comparisons, historical date ranges and alternate choices.
- `services/` holds operator and schedule records with reuse permission.
- `methods/` holds model status, exclusions, score explanations, accuracy and source metadata.

Preload only the initial area's essential notices and decision. Fetch charts, alternate regions and maps on demand. Validate requested paths against the manifest. Pin a session to one release until a consistent newer bundle passes checks. An invalidation notice takes precedence over a saved recommendation.

### Example projection fragment

Synthetic input for a contract test, with an unsupported result deliberately visible.

```json
{
  "schema_version": "1.0.0",
  "release_id": "fixture-01",
  "issued_at": "2027-07-16T17:00:00Z",
  "expires_at": "2027-07-16T18:00:00Z",
  "scope": {
    "area_id": "kenai_river_mouth",
    "activity": "personal_use_dipnet",
    "species": "sockeye",
    "local_date": "2027-07-17"
  },
  "decision": {
    "state": "needs_verification",
    "fit_score": null,
    "rank": null,
    "reasons": ["RULE_SCOPE_UNRESOLVED", "NO_BEACH_EFFORT_DATA"],
    "summary": "Check the current personal-use order. Beach productivity is unknown.",
    "evidence_ids": ["fixture-order", "fixture-counter"],
    "alternative_ids": [],
    "next_action": "review_official_source"
  }
}
```

Require every referenced ID to resolve in the bundle. Include human wording and stable reason codes. Validate that unsupported results have no score or rank. A newer minor version can add ignorable fields. An unknown critical state or major version falls back to dated official links and a clear reload message.

## Candidate dynamic interfaces after approval

| Request | Return and failure behavior |
|---|---|
| `POST /api/v1/decisions` | Validate requested bounds and supported enums. Return decision plus release ID, unsupported fields and a replay handle. Keep private requests out of shared caches |
| `POST /api/v1/itineraries/solve` | Return timed legs, assumptions, unsatisfied constraints and alternatives. A timeout returns a partial draft, never a verified connection |
| `POST /api/v1/reports` | Require consent version and client idempotency token. Return private receipt and pending state. Reject impossible combinations |
| `PATCH` or `DELETE /api/v1/reports/{id}` | Verify ownership, record correction or withdrawal and queue affected aggregates for rebuild |
| `PUT` or `DELETE /api/v1/watches/{id}` | Confirm recipient, scope and cadence. Return verification or disabled state. Unsubscribe must work without purchase |
| `POST /api/v1/listing-changes` | Verify business representative and create a proposal for review. Never edit rankings directly |
| `POST /api/v1/checkout` and payment events | Create provider session from server-side price table. Verify event authenticity and apply once. No access based solely on redirect |

Return a request ID, public error code, field errors, retry eligibility and last available public evidence link. Distinguish invalid input, unauthorized operation, stale revision conflict, throttling and source outage. Bound query range and result size, cancel obsolete requests, retry only safe operations and avoid logging raw payloads.
