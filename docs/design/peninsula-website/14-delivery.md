# 14 · Delivery sequence, gates and acceptance

The packages below are proposed work, not approved implementation tasks. Keep the five priorities visible throughout. Start collecting permitted evidence for slow-to-validate models early. Never make the release of a useful website depend on an unproven model.

## Decisions before implementation

| Decision | Recommended direction | Approval point |
|---|---|---|
| Product geography and identity | Peninsula destinations with external origins and logistics only. Test working name with locals | Before branding, domains or commitments |
| Website ownership | Dedicated website owner consuming engine contracts, preserving current clients and URLs | Resolve the existing architecture standard before UI development |
| First delivery method | Existing Python generation and static web files or a separately owned static consumer | Before framework, hosting or deployment changes |
| Durable storage | Keep SQLite for local replay. Choose explicitly managed durable persistence for shared history and private data after sizing | Before adding storage or a new service |
| Maps and offline | Licensed public diagrams first, evaluate route and tile providers by terms, cost and coverage | Before new provider, SDK or offline distribution |
| User data and communications | Local saves first. Approve consent, moderation, incident coverage and providers for connected features | Before collecting reports, accounts, email or push |
| Scoring and forecasting | Publish observed facts immediately after review, expose new rankings and predictions only by supported scope | Before changing any production score, decision policy or model |
| Revenue and launch | Test demand privately, separate sponsors, retain free core | Before accepting money, external distribution, remote push, merge or launch |

## Phase 0 · Establish the evidence and contract

| Package | Lead and dependencies | Work and exit evidence |
|---|---|---|
| P00 | Product, engineering · R01–R04 | Confirm ownership, host boundaries, personas, source permissions, existing consumers and baseline. Approve a prototype scope |
| P01 | Data · P00 | Pin approved fixtures, capture raw version receipts, normalize time and identity, verify two cold builds and restore a permitted archive |
| P02 | Fisheries and editor · P01, R05, R08–R09 | Crosswalk current places and waters. Verify selected facilities, rules and missing coverage. Test a new season |
| P03 | Engineering · P01–P02 | Create separate public projection, strict validator, release manifest and local preview. Compare v1 with web facts and deliberately corrupt a shard |
| P04 | Science · P01, R06–R07, R12 | Reproduce branch experiments, define targets and start prospective shadow archive. No public forecast dependency |

## Phase 1 · Make a fishing decision

| Package | Lead and dependencies | Work and exit evidence |
|---|---|---|
| P10 | Web · P03, R21–R22 | Today, Fish, series pages, comparison, access list and map, source drawer, rules and responsive navigation. Winter and outage flows pass |
| P11 | Decision team · P10, R10 | Worth the Drive presets, time budget, optional cost, explicit unknowns and alternate. A closed option never wins |
| P12 | Science and web · P10, P04 | Calendar, observed run trend, historical range, paired river context, empty seven-day states and public methods. Add each forecast only after M01–M05 approval |
| P13 | Web and operations · P10–P12 | Local saved trips, redacted links, offline brief, print, refresh differences, accessibility tests and correction path |
| P14 | Product and operations · P13, R25 | Conduct moderated pilot. Review reliability, comprehension, winter value, support coverage and rollback before any public release |
| P15 | Privacy and science · R12, R26, approved write service | Receive voluntary reports, validate effort, moderate, demonstrate withdrawal and start catch study. May begin as an approved separate pilot before P14 |
| P16 | Communications · P13, R23, R26 | In-page changes first. Add opt-in alerts after consent, delivery, duplicate and unsubscribe tests |
| P17 | Science · P04, P15 | Publish scorecards, issue-time evidence and qualified catch or reach outputs only where independent review passes. Retain simple alternatives |

## Phase 2 · Complete the fishing trip

| Package | Lead and dependencies | Work and exit evidence |
|---|---|---|
| P20 | Local partners · P02, R11 | Parking, crowd and launch evidence. Provide official status first, then approved M06 estimates after field checks |
| P21 | Decision team · P11–P13, P20 | Personalized trip requests, comparable crowd trade-offs and custom drive ranges. Test preference sensitivity and no hidden weights |
| P22 | Business editor · R19–R20 | Comparable charter catalog and processing calculator. Reproduce quotes with real providers before displaying prices |
| P23 | Marine lead · R13–R14 | Segment forecasts, official notices, port comparisons and tide pages. M09 remains independent of descriptive release |
| P24 | Web · P13, P21–P23 | Save complete booking-to-freezer itineraries and alternate plans. Test a missed cutoff and disrupted charter |
| P25 | Business and operations · R24, R26, P14 | Optional paid experiments and partner tools after separate authorization. Verify payment neutrality, refund and support |

## Phase 3 · Plan a Peninsula day

| Package | Lead and dependencies | Work and exit evidence |
|---|---|---|
| P30 | Local editors · P02, R17 | Governed town pages, events, weather alternatives, indoor options and verified year-round inventory |
| P31 | Logistics · P30, R15 | Seward transport and itinerary solver. Prove last-train, luggage, accessibility and no-car cases |
| P32 | Logistics · P31, R16 | Homer, Kachemak Bay and Seldovia transfer templates, water taxis, trails and multi-day pickup checks |
| P33 | Product · P23, P30–P32 | Today for residents and visitors, tide activities and “My trip was canceled.” Verify independent backups and immutable bookings |
| P34 | Conservation and science · R18, P30 | Broad wildlife and seasonal discovery. Add M10 and M11 only after separate approval against meaningful baselines |
| P35 | Operations · all enabled surfaces | Expand one hub at a time. Audit each location's owner, expiry, support, review cadence and community impact |

## First build sequence

After ownership approval, the first implementation change should be the smallest contract fixture set and a read-only validator. Follow with one complete vertical slice, from Kenai RM19 and Kasilof 41/420 evidence to an explained side-by-side browser page. Show an unknown comparison during winter. Then add one verified Soldotna facility and a saved alternative. Test real visitors before expanding the catalog. See the [pilot specification](16-pilot.md) for the engineering handoff.

**Initial effort envelope** — For planning only, assume one experienced engineer with part-time design, local editorial and fisheries review. Budget 1–2 engineer-weeks for discovery and fixtures, 2–4 for the first evidence bundle and comparison, 3–6 for the initial website and preset planner, and 2–4 for offline behavior and pilot hardening. That is 8–16 engineer-weeks for a limited read-only pilot. Exclude procurement, external reviews, live integrations, custom accounts and model qualification. Re-estimate from measured work after P03. Do not convert multi-season validation into a software deadline.

**Seasonal work** — In winter, use retrospective fixtures, next-season authority tracking and visitor booking questions. Before monitoring begins, verify annual rule coverage, facility contacts, source changes and on-call staffing. In season, preserve live issues, collect zero and unsuccessful outings, monitor drift and avoid unreviewed scoring changes. After the season, reconcile revisions, conduct error review and renew or retire providers.

## Acceptance for the five priority bets

| Bet | Demonstration | Reject the release if |
|---|---|---|
| Worth the Drive | A participant explains travel cost, usable time, one uncertainty and a fallback for a fixed return | A short or blocked trip is recommended |
| Kenai vs. Kasilof | A participant distinguishes same-date evidence, separate histories and missing catch data | Raw count volume alone determines a winner |
| Crowd forecast | An arrival estimate is checked against independent observations by facility and time | Stale camera evidence looks live or a space is promised |
| Actual catch prediction | A held-out effort study includes zeros, known units, uncertainty and visible baseline error | Results mix methods or mistake counter passage for catch |
| Vacation planner | A family can lock dates, compare historical overlap, preserve reservations and set a recheck | Historical ranges appear as guaranteed future openings or catches |

## Verification and launch checklist

- **Unit and fixture** — Parser drift, units, duplicate revisions, alias collisions, negative and missing counts, status transitions, date precision, hard stops, budget arithmetic, interval intersection, connectivity, model leakage and privacy suppression.
- **Contract** — Old v1 snapshots, known newer optional fields, absent evidence, unsupported major, corrupt hash, no dangling references, deterministic build, public allowlist and cross-page notice parity.
- **Browser** — Mobile and desktop, keyboard, screen reader, constrained network, JavaScript disabled for reference pages, printing, stale Back navigation, local save import, offline deletion, touch maps and saved-trip refresh. Keep audio muted.
- **Integration** — Simulate source and provider outages, daylight transitions, missing payment event, duplicate report, withdrawn consent, canceled transfer, changed rules, publication race and restore from backup.
- **CI** — Use the current project's `ruff check .`, `node --test` and `python -m pytest`, then future web tests. Run live collection only in isolated output paths with appropriate source privileges. Use a strict staged-artifact check independent of repair-capable validation.
- **Pilot** — Proposed initial gate is zero known critical errors in the supported scenario suite, every displayed recommendation traceable to current evidence, and at least 8 of 10 moderated users per critical journey able to name the limitation and next action. Document failures and repeat with new users. Small usability samples cannot certify scientific accuracy.
- **Release** — Review domain, HTTPS, redirects, canonical links, robots and sitemap, privacy and terms, source attribution, support contact, analytics consent, alert coverage, backups and prior release restoration. Obtain explicit release authorization. Check the deployed artifact and representative trips manually after publication.

## Measures and review cadence

Track anonymous counts of started requests, valid comparisons, unknown outcomes, saved trips, opened sources, successful alternatives, refreshed plans and optional trip feedback. Use eligible sessions as the denominator for each funnel step. Separate winter planning from summer fishing and residents from visitors only by voluntary coarse categories. Track unresolved critical claims, model exclusions, false crowd assurances and sponsor complaints alongside conversion.

During the pilot review defects after each session. In season review daily health and corrections, weekly failed journeys and monthly costs. After each season publish the methodology changes and largest misses. Stop expansion where editorial coverage, safety review or data quality cannot be maintained.
