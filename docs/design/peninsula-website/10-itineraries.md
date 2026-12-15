# 10 · A day on the Peninsula and a backup plan

## P24 · Charter handoff

The [local itinerary](../../../website/README.md#charter-itinerary) evaluates
entered constraints without making a booking. Elapsed minutes use Alaska
instants and reject skipped or ambiguous local times. Intake and pickup
windows include their endpoints. A missed handoff stops dependent estimates.
Arriving before intake requires a storage or timing check. Never assume
a processor can hold fish or a carrier will accept a package.

Use a new copy for a disruption. Verify that a delayed return missing
intake by ten minutes blocks pickup, cancellation leaves the original booking
intact, and an independent backup respects the earlier fixed commitment.
No itinerary field enters the hourly publication, public links or engine queries.

## I1 · Activity catalog

Organize activities around departure hubs and verified travel connections. An activity is a dated opportunity with time, suitability and access constraints. A place may host several activities with different opening hours, costs and rules.

| Hub | Candidate inventory for review | Distinct planning problem |
|---|---|---|
| Kenai, Soldotna and Sterling | River walks, public fishing facilities, indoor stops, history, shops and community events | Peak fishing traffic, parking and short mixed-interest outings |
| Cooper Landing, Moose Pass and Hope | Public trails, river viewing, guided activities, scenic stops and seasonal services | Highway disruption, closures and limited alternatives |
| Seward and Exit Glacier | Harbor, marine tours, visitor facilities, Alaska SeaLife Center, waterfront and trails | Short port visits, luggage, transfers and rain |
| Kasilof, Ninilchik and Anchor Point | Public access, community events, coastal views and charter services | Time between bookings, tides and limited transport |
| Homer, Kachemak Bay and Seldovia | Spit, galleries, food, birding, beaches, water taxis, hikes and overnight outings | Last return, weather, seasonal schedules and remote pickup |

For each activity record canonical ID, operator or manager, verified public location, allowed start intervals, typical and minimum duration, seasonal closures, reservation requirement, check-in lead, cancellation policy, cost by party, weather exposure, toilets, shelter, accessibility, equipment, pets, age restrictions, transit stop, parking, contact, source and next editorial check. Tag food, free, paid, family, low walking, indoor, scenic and local events only when supported. Events have an end time, recurrence exceptions and automatic retirement.

Investigate winter offerings with local managers. When fisheries are inactive, prioritize verified year-round facilities, daylight, road status and indoor experiences. A summer description must not imply winter operation.

### P30 · Activity database build plan

Local research pilot under the [delivery sequence](14-delivery.md), dependent on P02 and
[R17](13-research.md). Start with the [Soldotna pilot](16-pilot.md). If a four-hour
fishing outing falls through, can the planner explain one alternative that fits,
or identify exactly what prevents it from confirming one?

#### Running the pilot

From the merged Git root in the engine environment, use

```sh
export PYTHONPATH=src
python -m kenai_engine.peninsula.activity_catalog review
python -m kenai_engine.peninsula.activity_catalog build
python -m kenai_engine.peninsula.activity_catalog verify
```

The authoritative private inventory in `data/config/activities/` is excluded
from public Git. Use an authorized local copy for review, integration testing
and private deployment. Keep the original research checkout private, including
its Git history. The directory combines
`soldotna.json` and `peninsula.json`. Validate both independently and together.
The optional `day_visits.json` adds dated local driving scenarios to that inventory.
Each source names its local editor in the private inventory. Research review permits directory listing
when explicitly enabled. It does not sign off on a trip or license media.
New records need their own review. Disputes, public reuse and trip approval are
separate decisions. Named operators and access points can still be missing
from regional leads. General destination guides do not establish either.
Guide estimates, routine hours, addresses and general admission notes do not
establish visit minima, dated service, entrances or party costs. Local user
testing is deferred and remains a gate for expanding live recommendations.
The queue flags unresolved place managers separately from missing source
editors. Cite the responsible organization under the place’s `manager` field
when its source differs from the main listing. A park operator’s role covers
its facilities only. The queue uses recorded source status, dates and checks. Editors inspect links
manually and flag changes or failures. Never advance dates after a failed check.
The review report counts distinct activities that pass the Soldotna noon–16:00
fishing fallback test, overall and by service month. Months without windows
have no coverage. Expired facts count populated record fields backed by overdue
sources, including field-specific citations. Approval alone never proves a match.

The `by_hub` report groups distinct activity IDs by Alaska service month.
An absent month has no dated coverage. Current routes require fresh evidence
through return and exclude recorded closures and outstanding checks. An ID
needs only one qualifying route to appear. The indoor, confirmed step-free
and known party total lists are subsets of current routes. A private drive
always needs a traveler cost. Route coverage alone cannot certify a trip.
Review approved IDs without a current route before extending dates.

A named event may be staged with a known meeting interval and unknown last
start. These listings cannot match until the last start is confirmed. Meeting
length is not a minimum visit. A canceled event retires only that occurrence.
A canceled ordinary service window suppresses the activity for the entire day.
Check delayed openings and other manager notices before approving any window.
Record reviewed restrictions in `closures` with inclusive Alaska dates, a source,
scope and subject. The default reason is `closure`. Use `weather` for a
documented restriction affecting a place, entrance or activity. Use
`fishing_order` only for the affected fishing activity. Check both travel
dates. These holds override confirmations through their end date. An absent
hold provides no clearance. Regional notices still require scope review.

For each promotion, cite the record source and any field overrides in
`fact_sources`. Record a reviewer, permitted public facts, effective dates,
a dated window and two compatible travel legs. Resolve outstanding checks and
record closures before approving the joined review. The pilot supports free visits, paid
visits and existing reservations with explicit arrival requirements. Wildlife visits require explicit review.

Inspect the versioned JSON diff and build report of added, changed and removed
IDs. Build writes an atomic local snapshot in `data/reports/activities.sqlite3`.
Verify requires a single snapshot and compares both records and relationships
with the reviewed inventory independently of the stored digest. For a restore
drill, export the prior inventory and day-visit files to a temporary directory.
Run build and verify with
`--catalog DIRECTORY --database SCRATCH`. Restore approved edits in version control
and rebuild the default database together. A missing, mismatched or synthetic
snapshot yields no confirmed alternative. Trips are never stored in this database.

#### Estimated day visits

Each approved day-visit entry expands to ordinary dated windows, two travel legs
per origin and explicit reviews. Approval covers only the stated local scenario.
The site and fee links support the destination and terms. The times are Kenai
Scout estimates, never attributed to the venue. Check both files and the
website activity selector together when changing coverage. Display each
visit’s scope before confirmation and clear consent when the choice changes.
Restrict dated entries to consecutive operating days. A winter museum schedule
may differ from the library in the same building. Use the activity’s hours.
For visits that require equipment, allow setup and turnaround within the
visit estimate and exclude rentals or purchases.

Use road approaches from town centers, allow extra time on local roads and
budget five additional minutes on return. Reserve 15 minutes for parking
and at least 30 more for delays. Use 40–45 minutes for a viewpoint, 60 for
a picnic or short walk and 75–90 for a longer walk. The default 11:00–15:00 Alaska
interval limits the winter visit. Set narrower bounds or use documented
service hours for indoor and seasonal visits. Check daylight on both drives. Last start is the end less the
visit. Keep a longer documented minimum if one exists.

Only departure-day checks with fresh confirmation of both drives, weather, public
access, parking and all entry requirements may match. A small party brings
its own supplies in one car. The legs have no separate transit fare. Require
a private round-trip cost including fuel and town parking, then add the
state day parking fee where applicable. Never infer a zero private cost.
Exclude closed facilities, launches and beach descents. Shelter visits require
a confirmed reservation within the allowed time block.
Affirmation cannot override a closure, stale source or access requirement.
Reopening does not carry confirmation forward. The review report separates
conditional scenarios with a $20 driving input from unconditional coverage.
The same-day noon pilot separately tests confirmed hikes, a $45 party quote
and an existing 13:00–14:30 booking with 20 minutes of check-in time and that
same quote. These are sample inputs only. They establish neither availability
nor actual prices. A paid hike also requires trail confirmation and counts
only in its admission group. Fishing and overnight stays are excluded.

#### Admissions and seasonal review

- `included` adds no separate admission. `quote` requires a confirmed party
  total including tax and fees. The catalog minimum is a lower bound only.
  A zero quote is valid only for a visit explicitly allowing it.
- `reserved` also requires an existing booking for the selected date, party
  and venue, the fixed start, finish and check-in lead. Confirm restrictions
  and cancellation terms. Use the longer of booked and planned duration,
  plus the larger of the operator lead and the catalog allowance. Never move
  a booking to fit a deadline. Kenai Scout makes no purchase or reservation.
- The May 17–23, 2027 sample week covers spring shorebirds. June 14–20, 2027
  stages summer routes. Keep these plans
  unapproved until dates, terms, named entrances, fees and exceptions are
  reviewed for that season. Clear resolved checks, update source permissions
  and freshness, and add the matching selector entry before release. A staged
  schedule does not establish availability or count as a recommendation.

#### Overnight, wildlife and marine checks

- A camp window specifies the arrival interval and time for setup. Use a
  secured site, confirmed fees, next-day checkout between 08:00 and 11:00
  within site rules and a total trip of at most 24 hours. The return leg,
  closures and source validity cover the second date. An open campground
  does not establish vacancy. Require direct confirmation for both dates.
- Wildlife review covers named public facilities, broad viewing areas and
  operator outings only. Suppress sensitive sites, individual observations
  and claims of sightings. Keep separate conservation review for predictions.
- Boat excursions require confirmed times back to the departure harbor.
  Shore transfers and booked Seldovia flights need a confirmed arrival, return departure and at least
  30 minutes or the operator minimum for return check-in, whichever is longer.
  Hold seasonal records until both legs, access and tide exceptions are verified.
  Confirm a backup and keep operator instructions offline for all marine and
  overnight travel and flights. Include local rides in transfer time and cost. Clear the confirmations on each selection and recheck.

#### Trails and fishing outings

- Winter hikes cover a specified out-and-back segment. Allow less than half
  the visit for the outward leg. Show the turnaround limit before departure.
  Require a fresh check of posted access, footing, equipment, daylight and
  avalanche conditions. Do not assume that a lake or summit can be reached.
- Fishing is a separate same-day request at `/api/v1/fishing`. The selected
  location must match the reviewed water, species and method. Require both
  dated regulations and emergency-order sources plus current confirmation of
  licenses and rules. The reviewed fishery ID ends in the method. Require
  dry legal access and open water for `_bank`. For `_ice` require a same-day
  professional assessment of the exact route and a separate party safety plan.
  No local assessment means no recommendation. For `_guided` and `_offshore`
  require a licensed guide and a reserved boat with exact round-trip duration,
  check-in, full quote, confirmed return and offline plan. Offshore also requires
  marine, permit and federal checks. Include gear, stamps and license costs.
  Never substitute fishing for a disrupted activity. A schedule match
  offers no assurance of legal permission, fish presence or safe conditions.
- A named drop-in visit preserves its event ID and covers one date. Use a
  conservative latest arrival that leaves the full visit before closing.
  Confirm capacity, changes and party fees for that occurrence.
  For a fixed class, use the full event interval as its visit length so the
  only eligible start is the published start. Allow a separate drive to the
  same entrance when daytime exhibits and an evening class have different hours.

#### Directory levels

- **Listed** requires an explicit listing flag and reviewed activity and place
  sources without active disputes. Only names, general area, category, a
  source link and optional visitor-facing caveat can appear at this level.
- **Verified** adds one original, cited detail backed by a current agency,
  operator, chamber or destination listing. Require a recorded reviewer on
  the detail and any separately cited caveat. Show the publisher and check date.
  A source problem or missed review removes the detail and its badge.
  No general opening, price, accessibility or fishing permission is implied.
- **Recommended** is a successful private backup or fishing check for one trip. A listing
  cannot earn this label from directory evidence alone. Keep the reviewed
  travel, public facts, restrictions, closure and time checks in force.

Rebuild and verify the database after edits. Never expose review notes,
private inputs or precise wildlife locations through the directory.

#### 1. Establish ownership and sources

- Local editor inventories candidate activities by hub.
  Record the manager, official listing, permitted uses, review owner, intended
  refresh method and open questions. Check the [source register](15-sources.md)
  before copying data. Keep text and image permissions separate.
- Start with municipal parks, refuge managers and indoor venues. Reconcile names,
  addresses, public entrances and aliases against the existing facility and spatial
  catalogs. Reuse the Soldotna Creek Park ID. Never turn a water ID into an entrance.
- Exit when each pilot source has a review owner, reuse decision and dated evidence
  plan. Keep unresolved leads out of the public feed.

#### 2. Model and validate the smallest useful dataset

The engine team should prototype reviewed, version-controlled catalog records and a
rebuildable SQLite read model using existing tooling. Keep reviewed records authoritative.
Use the [data contract](03-data.md) for public projections. No hosted database is
needed for the pilot.

| Record | Identity and relationships | Invariant |
|---|---|---|
| Place and alias | Stable place ID, hub, manager, former names and external IDs | A rename preserves saved links |
| Entrance | Entrance ID linked to place, public point, transport modes and amenity evidence | A step-free entrance does not certify the whole route |
| Activity | Activity ID linked to place and eligible entrances, category and I1 attributes | Multiple activities can share one place |
| Availability | Activity ID, local service windows, exceptions, last start, price basis and event end | Closures override routine hours within scope |
| Evidence | Fact, subject ID, source, captured and effective dates, reviewer, next review, rights | Unknown, disputed, expired and confirmed false remain distinct |
| Travel link | Origin, entrance, direction, mode, time range, cost and evidence | A verified outbound journey does not imply a return |

Use Alaska local time for schedules and unambiguous instants for receipts. Keep
weather, orders and closures as dated inputs joined at evaluation time. Keep private
trip inputs outside the shared catalog.

Build synthetic fixtures first. Include two activities at one park, a separate indoor
venue, a closed entrance, a holiday exception and a canceled event. Test foreign keys,
duplicate aliases, reversed intervals, zero versus unknown cost, daylight-saving
boundaries and missing citations. Reimporting identical input must leave identical
IDs and facts. A failed migration or import must leave the previous snapshot usable.

#### 3. Populate and maintain the pilot

1. Stage records with source identifiers and capture dates. Normalize units, hours,
   fees and category names. Flag likely duplicates for review before merging.
2. Verify minimum visit, entrance, return route, seasonal exceptions, price and
   restrictions with the responsible manager or dated official material. Record
   evidence per claim. Route conflicting claims back to the editor.
3. Promote reviewed records in a transaction. Validate the public field allowlist,
   compare changes with the previous release and rehearse restore and replay.
   A failed refresh must not extend an old fact's validity.
4. Generate a review queue for expiring claims, changed sources, broken links,
   missing owners and seasonal reopenings. Retire past events automatically.
   Process closures before routine edits. Automate individual imports only after
   checking reuse terms, request limits and failure handling.

Aim for 25 reviewed activities around Soldotna before expanding toward 150 across
Soldotna, Kenai, Sterling and Kasilof. Treat counts as research targets. Track
distinct places, reviewed activities, usable alternatives, expired facts and gaps
by hub, season, indoor availability, cost and accessibility separately.

#### 4. Prove the backup decision

Use a bounded fixture with reviewed travel links before the full P31 solver.
Apply hard constraints first. A missing required fact yields a specific check,
never a positive match. A backup must avoid the original disruption. A fishing
restriction and a park-wide closure have different scopes.

Synthetic test with a noon start and 16:00 return deadline. Allow 25 minutes out,
10 for parking, 60 for a visit, 30 back and 15 contingency. Latest departure
from the starting town is 13:40. Test 13:40 and 13:41, including a venue that
closes early. Reject a missing return link, an inaccessible mandatory segment,
a party fee above budget and a backup relying on the same closed entrance.
When nothing qualifies, explain the gap and preserve the deadline.

The [synthetic public examples](../../../tests/fixtures/p30_backup_v1.json)
show the same trip before and after an entrance closure. Python replays
both snapshots and checks the exported bytes. The website tests consume the
same examples and verify the displayed cost, deadline, unknowns and closure.
Keep these examples outside the live site and its fallback paths.

#### 5. Connect the website and expand

- Engine exports a versioned, replay-tested public example with place, entrance,
  applicable dates, reason, time budget, price range, unknowns, sources and next
  check. Suppress private details and sensitive wildlife coordinates. Preserve
  existing fishing, Android and Pages contracts.
- Website renders the supplied alternative, checks and save action. Verify mobile
  layout, keyboard navigation, offline age, reopening a saved plan after closure
  and the no-match state. Test with local users before expanding live recommendations.
- Use the I1 hub list to expand one area at a time. Require an editor, verified
  seasonal coverage and an expiry drill for each hub. Follow P31–P32 for transport,
  P33 for disruption recovery and P34 for wildlife review. Defer hosted editing,
  personal reports and predictive ranking to separate decisions.

## I2 · Scheduling and transport engine

Use a time-dependent graph. Nodes represent places, departures, pickups, luggage storage and fixed commitments. Edges are verified walk, drive, shuttle, train, ferry or water-taxi legs with duration ranges, accessible modes, cost, booking state, source and service calendar. Keep transfer buffers and check-in time explicit.

1. Insert immovable commitments first. Work backward from departure check-ins to compute latest feasible arrivals, then forward from the user's current available time. Include hotel checkout, parking, lunch, gear collection and luggage.
2. Resolve each service's date, weekday, exceptions, seasonal schedule and boarding point. A published time is not confirmed inventory. Do not treat a frequency-only shuttle as an exact departure. Use a conservative wait range approved for that service.
3. Build a bounded search of reachable activities in remaining gaps. Discard paths that violate hard constraints, exceed spend or cannot return. Keep alternatives that improve time, cost or user preferences without losing feasibility.
4. For a small day plan enumerate a limited number of stops, pruning when the conservative return exceeds the deadline. Cache only public travel calculations by dated schedule version. If search limits are reached say “more options may exist.”
5. Rank feasible routes with the declared priorities. Show planned and latest departure, walk, service name, confirmation needed, spare time, cost, source and fallback at each leg. Flag fragile connections and verify both directions independently.
6. Allow drag or accessible Move earlier/later controls, lock, replace, shorten where permitted, undo and recalculate. A changed start must propagate to all descendants. Never shrink a published tour or ignore check-in to make a route fit.

### Seward without a rental car

Import or curate reviewed city shuttle stops, operator-specific Exit Glacier service, cruise disembarkation estimates, harbor check-in, walking routes, luggage locations, rail schedules and taxi contact options. Validate current seasons with the [city visitor directory](https://www.cityofseward.us/community/visitors), [railroad](https://www.alaskarailroad.com/ride-a-train/schedules), actual operators and [Kenai Fjords conditions](https://www.nps.gov/kefj/planyourvisit/conditions.htm).

The private P31 worksheet compares all nonempty subsets of up to four entered
round trips in the chosen order. Each starts and finishes at one transfer point.
It keeps required stops, uses the latest finish, subtracts both travel and wait
allowances, and checks bag collection against storage closing and rail check-in.
Spare time is the smallest gap including the initial departure. Under 15 minutes
is a display warning only. Use Move earlier or Move later to change the order.
Editing clears the result and relevant confirmations. All entries stay in the tab.

R15 remains open. Verify [port baggage handling](https://www.seward.com/cruise-guest-info/),
[depot rules](https://alaskarailroad.com/travel-planning/when-traveling),
[city service](https://sewardcitytours.com/free-shuttle/) and
[glacier transfers](https://www.exitglaciershuttle.com/) for the trip date.
Walk the routes with different access needs and record boarding locations,
exceptions, carrier cutoffs, observed delays and fallback contacts before
automating service selection. No route, seat or accessibility is certified.

Example fixture. A train leaves at 18:00 with an assumed 45-minute check-in. Allow 20 minutes for luggage and 25 for the final transfer. The preceding outing must end by 16:30 before any additional contingency. A return window of 16:10–16:45 fails. Offer town activities or an earlier verified return. Never display these illustrative times as a timetable.

### Homer water taxis and Kachemak Bay

Represent drop-off and pickup as separate booked or unconfirmed legs. Distinguish trailheads from similarly named beaches, route variants and hand-tram dependencies. Compare operator descriptions against the [state trail report](https://dnr.alaska.gov/parks/asp/kbayreport.pdf). Record the date printed inside the document. A successful download of an old report does not refresh it.

For Grewingk Glacier Lake, Saddle, Emerald Lake and other proposed routes verify official names, intersections, status, length, elevation, seasonal hazards, permitted camping, tide considerations, daylight and pickup contacts. A disputed trail connection blocks end-to-end routing. A phone signal or a future boat must never be assumed. Overnight plans retain both dates, confirmed return details, operator contingency instructions and an offline copy.

The P32 private worksheet checks traveler-entered timing for Kachemak Bay
water taxis, Seldovia water taxis and the [Seldovia Bay Ferry](https://seldoviabayferry.com/).
Record both bookings and the separate Homer check-in. Work back from the
earliest pickup using the greater of the operator lead and 30 minutes, plus
the user's buffer and maximum transfer. Compare latest arrival with the hard
return. A pickup window spanning another shore date requires overnight details.
Delays and cancellations require reconfirmation. A downloaded hold remains a
draft. Keep only the most recent copy before losing connectivity.

**R16 remains open.** The state report reviewed above is stamped April 24,
2026 at 10:16 AM. It flags impassable Emerald Lake sections and distinguishes
the tram spur from the crossing. [Water taxi descriptions](https://inletadventures.com/)
use Glacier Spit and Saddle as transport references. Neither proves an exact
landing, an open connecting trail or a confirmed pickup. Compare the
[operator's check-in instructions](https://www.kachemakbayadventures.com/faq/)
with the booking. Require current manager and operator agreement before
using an entered trail time. Hold Emerald Lake, disputed links and tram
dependencies until separately reviewed. No automated through route is issued.

## I3 · My trip was canceled

A traveler can start with just current town, time remaining, next fixed commitment, transportation and party needs. Allow a canceled item to be marked by the user or supplied by a confirmed provider. Weather alone cannot cancel a reservation.

- Lock remaining bookings, mark sunk and potentially refundable costs separately and remove the canceled service and dependent transfers.
- Exclude options affected by the same closure or weather exposure. Re-run access, transportation, schedule, mobility, cost and daylight checks with current evidence.
- Offer up to three meaningfully different feasible plans, prioritizing the user's interests, independent backup, time cushion and transparent additional spend.
- If none fit, give the reason, the closest verified service desk or contact and one controllable constraint. Never arrange transport, book or cancel on someone's behalf without a separately approved transaction flow.
- Preserve the original itinerary, a before-and-after summary, pending refund reminders and a manual undo. Rebuild the printable plan and retire superseded reminders.

### Private P33 coverage

The Today worksheet evaluates one gap for one party at a time. The next
commitment includes any check-in allowance. Later bookings remain untouched.
The traveler identifies the cancellation and dependent transfers. Weather
alone never cancels an item. Exclude the affected venue and require indoor
alternatives for a weather disruption, plus explicit confirmation that both
travel legs and the activity are independent. Directory details alone cannot
establish a fit. Compare verified opening windows, full visit duration, maximum
travel times, cost, access and party confirmations. Reject expired evidence
through the return date. Rank distinct places by preferred activity, return
cushion and extra cost. Potential refunds never increase available funds.

This tab holds the original and printable revisions. Undo discards the revision.
Imported calendar alerts need manual removal. No automatic provider updates,
nearest-desk routing or linked split-party plans are available. Use separate
checks per party. Shore references follow [T2](09-coast.md#t2--tide-dependent-outings).
Site-specific windows require independently reviewed applicability and access.

**Proof cases** — Rain and no car, an unconfirmed pickup, a canceled last departure, inaccessible transfer, delayed ship, no budget left, family climbing restrictions, a seasonal venue ending yesterday, party splitting into two groups and a trip crossing midnight. Treat unsupported split-party logistics as separate linked drafts until each has its own verified return.
