# 07 · Public access, parking, crowds and roads

## A1 · Public access finder

**Purpose** — Help a visitor find a place they can actually use without a guide. Help a resident choose a quieter time. Protect private property, sensitive habitat and unofficial fishing locations.

Build a reviewed directory with the existing ten facilities first. Inventory Izaak Walton, Morgan's Landing, Funny River, Gilman River Center, Soldotna Creek Park, the Soldotna Visitor Center boardwalk, Centennial Park, Big Eddy, The Pillars and Cunningham Park. Verify against each manager before promoting an amenity. Expand next to Kenai beach entrances, boat launch, Kasilof public access, Russian River Ferry and campground. Only then add Homer Spit, Seward waterfront, Exit Glacier and other tourism facilities.

### Field survey and editorial workflow

| Record | Collect and verify |
|---|---|
| Identity | Stable ID, official name, alternate names, manager, contact, authority page, permitted public use, seasonal dates and exception notices |
| Arrival | Public entrance and distinct destination coordinates, road type, drop-off, walking connection, parking area, public transit and RV or trailer limitations |
| Access route | Distance, surface, slope where measured, stairs, gates, obstacles, resting places, winter maintenance and date observed |
| Fishing | Bank, platform, boat launch, gear rental contact, wader considerations, beginner support, linked waters and limitations on what is verified |
| Amenities | Restrooms, accessible stalls, seating, potable water if documented, shelter, waste and fish-cleaning facilities, lighting and operating times |
| Costs | Vehicle, launch, day use, camping and additional fees, payment method, applicable passes, recurrence and last confirmed date |
| Reliability | For each fact store true, false or unknown, source type, evidence ID, reviewer, checked date, review-by date and seasonal validity |

Prepare an inventory from public manager pages. Ask managers to confirm unresolved facts through an approved outreach process. Field-check high-use sites, including the complete route between parking and the advertised facility. Record accessibility details as measured or manager-described. A paved parking stall alone cannot establish step-free fishing. A family-friendly tag must expand into the actual amenities supporting it.

The editor compares proposed changes to the prior version, flags manager conflicts, verifies public ownership and publishes with a dated source. Recheck before each season and after construction, flood, closure or credible correction. Unknown required attributes remove a site from guaranteed filter matches. A separate “call to confirm” list preserves potentially useful places.

### Map and list implementation

- Use geographic bounds, clusters and progressive detail for Peninsula scale. Show access entrances, fishing waters, counters and reference gauges with distinct symbols and a textual legend. Do not imply that a marker creates legal access.
- Synchronize the selected card, list, map, URL and keyboard focus. Allow filtering by distance, bank, boat, no-wader suitability, family amenities, maximum walk, restrooms, RV, accessibility, equipment rental, crowd, species and conditions. Explain why an item disappeared.
- Keep a sortable, fully usable list if tiles fail. Preserve map attribution and licensed geometry. The [OpenStreetMap tile policy](https://operations.osmfoundation.org/policies/tiles/) rules out bulk offline downloads from its standard tile service. Use a permitted local diagram or licensed offline provider after approval.
- Never route through private tracks or publish user-submitted coordinates. Directions hand off only to a reviewed entrance with the address and any vehicle limitations.

## A2 · Parking, launch and crowd engine

Treat these as four different outcomes. A beach can be busy when the launch is quiet. An open parking lot can be full.

| Target | Unit | Ground truth | Fallback |
|---|---|---|---|
| Parking | Available marked spaces or occupancy band | Manager counter or sampled manual count by vehicle class | Manager status or unknown |
| Launch | Estimated wait range | Timed queue observations with direction and operating lanes | Launch status only |
| Beach and platform | Site-specific density band | Staff rubric and independent counts for a defined public zone | Timestamped report or camera link |
| Corridor | Travel delay or official incident | Actual trips or verified traffic feed | Published incident plus typical drive range |

**P20 in the local planner** — The ten Kenai facility references link to park listings or contacts and [Alaska 511](https://511.alaska.gov/). The [City of Kenai status app](https://www.kenai.city/dipnet/page/dipnet-app) and [camera directory](https://www.kenai.city/dipnet/page/dipnet-cameras) are separate checks for the beaches and City Dock. The engine's [private field log](arrival.md) records manual observations and compares paired counts. No arrival records enter the planner, public reports or trip calculations. Source permissions and field validation remain prerequisites for live estimates.

**Collection ladder**

1. Begin with [City of Kenai facility and webcam links](https://www.kenai.city/dipnet/page/dipnet-app). Distinguish facility condition, availability and observation age. Linking a camera gives no right to process its images.
2. Obtain use terms for municipal updates, parking counters and partner summaries. Capture arrival and departure direction, capacity changes and temporary closures. Separate oversized and trailer spaces.
3. Pilot a manual observation protocol on weekdays, weekends, peak tides, poor weather and special events. Pair two observers on a subset. Resolve inconsistent “busy” definitions before training.
4. Add consented community categories with time buckets. Suppress sparse samples and mark potential duplicates. Compare observations against independent staff counts, including quiet periods.
5. Consider camera-derived counts only with explicit authorization, privacy review and demonstrated value. Restrict to aggregate counts in predefined zones. No identification, plates, face processing, cross-camera tracking or retained frames. Disable on darkness, fog, drift, blocked lens or unchanged stale images.
6. Fit typical hour and day patterns by season. Evaluate recent occupancy, holiday, tide, weather, fishing activity and event features as challengers. Estimate the arrival period, not just the current instant. Record range, observation age and the impact of uncertainty.

No guaranteed space or reservation. Alert users when coverage expires. Test the possibility that directing users to a quiet place creates a new crowd. Rotate genuinely equivalent options only via a disclosed policy, protect small sites and honor manager requests to reduce promotion.

## A3 · Drive and road engine

Create a small curated graph for relevant Seward, Sterling and connecting highway corridors, including origin gateways, junctions, towns, public entrances and detours verified for the selected mode. Annotate edges with typical time range, direction, validity, distance, vehicle limits, season and confidence. Record exact assumptions for user-entered travel time. Do not present a rough distance as turn-by-turn guidance.

Evaluate [Alaska 511 documentation](https://511.alaska.gov/developers/doc) for permissions, credentials, event geometry, closures, road conditions, rate limits and revision times. Match incidents to direction and intersecting segments. Reject impossible detours. A verified closure blocks the affected leg. An unresolved incident requires checking the official page. A missing incident feed means road status unknown.

Preserve weather, parking search, walking, ferry waiting and return buffers as separate terms. Do not add a delay twice if already included in a measured journey time. Test a northbound-only incident, route split, different vehicle restrictions, canceled ferry, no cell service, one-way return closure and an incident posted after a plan was saved.

## Resident tools

Let a local save a corridor and several public facilities independently of any fishing trip. Show changes since the last check, quieter alternate periods, official event closures, launch availability and nearby public alternatives. Make a compact printable or bookmarked view for recurring use. Research whether event calendars or campground availability improve this decision before promising retail inventory or parking vacancy.
