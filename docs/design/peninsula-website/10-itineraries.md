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

Example fixture. A train leaves at 18:00 with an assumed 45-minute check-in. Allow 20 minutes for luggage and 25 for the final transfer. The preceding outing must end by 16:30 before any additional contingency. A return window of 16:10–16:45 fails. Offer town activities or an earlier verified return. Never display these illustrative times as a timetable.

### Homer water taxis and Kachemak Bay

Represent drop-off and pickup as separate booked or unconfirmed legs. Distinguish trailheads from similarly named beaches, route variants and hand-tram dependencies. Compare operator descriptions against the [state trail report](https://dnr.alaska.gov/parks/asp/kbayreport.pdf). Record the date printed inside the document. A successful download of an old report does not refresh it.

For Grewingk Glacier Lake, Saddle, Emerald Lake and other proposed routes verify official names, intersections, status, length, elevation, seasonal hazards, permitted camping, tide considerations, daylight and pickup contacts. A disputed trail connection blocks end-to-end routing. A phone signal or a future boat must never be assumed. Overnight plans retain both dates, confirmed return details, operator contingency instructions and an offline copy.

## I3 · My trip was canceled

A traveler can start with just current town, time remaining, next fixed commitment, transportation and party needs. Allow a canceled item to be marked by the user or supplied by a confirmed provider. Weather alone cannot cancel a reservation.

- Lock remaining bookings, mark sunk and potentially refundable costs separately and remove the canceled service and dependent transfers.
- Exclude options affected by the same closure or weather exposure. Re-run access, transportation, schedule, mobility, cost and daylight checks with current evidence.
- Offer up to three meaningfully different feasible plans, prioritizing the user's interests, independent backup, time cushion and transparent additional spend.
- If none fit, give the reason, the closest verified service desk or contact and one controllable constraint. Never arrange transport, book or cancel on someone's behalf without a separately approved transaction flow.
- Preserve the original itinerary, a before-and-after summary, pending refund reminders and a manual undo. Rebuild the printable plan and retire superseded reminders.

**Proof cases** — Rain and no car, an unconfirmed pickup, a canceled last departure, inaccessible transfer, delayed ship, no budget left, family climbing restrictions, a seasonal venue ending yesterday, party splitting into two groups and a trip crossing midnight. Treat unsupported split-party logistics as separate linked drafts until each has its own verified return.
