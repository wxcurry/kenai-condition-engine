# 09 · Marine comfort, tides and wildlife

## T1 · Marine comfort by excursion

A harbor forecast cannot describe every stretch of a long tour. A passenger wants to know which portions may feel exposed, how long they last and which alternative better fits the party. Keep the captain, operator and official marine authorities responsible for departure and navigation.

### P23 private coverage review

Run `python -m kenai_engine.peninsula.marine < review.json` with a private
request up to 64 KiB. See [synthetic examples](../../../tests/test_peninsula_marine.py)
and the [strict input contract](../../../src/kenai_engine/peninsula/marine.py).
Supply an offset-aware review time, operator-reviewed route windows and
dated zone forecasts. Use opaque identifiers. Keep contact details and
coordinates out of requests. Review status is supplied by the editor.

The review uses the earliest possible entry and latest possible exit of
each leg. Periods ending exactly at entry or starting at exit do not count.
Reported ranges cover supplied values only. Inspect gaps, overlapping periods
and missing fields before comparing routes. The output preserves individual
periods and leaves conflicting sources unresolved.

This local tool does not retrieve live forecasts, validate operators, assess
advisories or authorize publication. R13 route review, official notices,
R14 site review and the separate M09 decision remain open.

### Official port references

Run `python -m kenai_engine.peninsula.coast --tide-date 2027-07-01` locally.
Only the station prediction day changes. The NWS bulletin and alert feed
describe the current issue. Keep output private. Never substitute a port
reference for an operator-confirmed route or use it to determine departure.

| Port | [Anchorage forecast zone](https://www.weather.gov/marine/afcmz) | [NOAA prediction station](https://api.tidesandcurrents.noaa.gov/mdapi/prod/webapi/stations.json?type=tidepredictions) |
|---|---|---|
| Seward | PKZ714 Resurrection Bay | 9455090 Seward |
| Homer | PKZ741 Kachemak Bay | 9455558 Coal Point |
| Kenai | PKZ740 Cook Inlet north of Kalgin Island | 9455742 Kenai City Pier |

Keep the [zone bulletin](https://tgftp.nws.noaa.gov/data/raw/fz/fzak51.pafc.cwf.aer.txt)
in its original wording. The review excludes expired and canceled alert
records and reports the count. It rejects incomplete or stale feeds.
An empty result cannot verify the absence of warnings. Check official pages
and Coast Guard notices directly. NOAA high and low events use GMT input,
local Alaska dates, feet and MLLW. These are predictions, not observations.
Site restrictions, daylight, access, buoy applicability and operator review
remain separate. No route-specific safety window is calculated.

Route duration bounds sum segment durations. Unknown exposure contributes
only to the upper bound. Preserve wind direction per period. Do not average
directions across north. Verify period alignment manually before using
structured inputs. No official bulletin is converted into invented times.

### Build the route catalog

| Area | Route families to research | Required confirmation |
|---|---|---|
| Seward | Resurrection Bay outings, Kenai Fjords tours and offshore fishing | Actual route variants, exposed segments, turnaround options and vessel class |
| Homer | Kachemak Bay sightseeing, water taxis and halibut charters | Embarkation point, destination, crossings and forecast zone fit |
| Cook Inlet | Peninsula charter departures including appropriate Ninilchik and Anchor Point services | Operator departure method, tide dependencies and route uncertainty |

For each operator-approved public route template store service date span, approximate segment order, forecast zones, shelter classification with source, typical duration range, departure variability, vessel category and confirmation contact. Keep commercial fishing coordinates and private routes out of public storage. Use a broad-area view when routes vary.

1. Inventory [NWS Anchorage coastal forecast zones](https://www.weather.gov/marine/afcmz), relevant warnings and [buoy observations](https://www.ndbc.noaa.gov/). Verify coverage, issue cadence, valid intervals, units, station exposure and whether each field is actually available. A distant buoy is a reference only.
2. Map the earliest and latest time on each segment to all overlapping official periods. Preserve wave height, period, wind direction, speed, gusts, swell components, visibility and uncertainty when provided. Never fill a missing offshore field with airport conditions.
3. Show the largest relevant reported values and likely exposure duration alongside the full range. Avoid averaging away the most exposed leg. Separate observed sea conditions from forecast conditions and display the current advisory source prominently.
4. Begin with a descriptive comparison of route length and exposure. Gather voluntary ordinal passenger reports with vessel class and resulting route changes. Measure missing canceled trips and selection bias. Introduce comfort bands only after M09 review.
5. Allow a preference for shorter or less exposed trips without collecting medical histories. Offer alternate tour questions, operator contacts and a shore-based fallback. Do not diagnose motion sickness, prescribe medication, classify a crossing as safe or infer a cancellation.
6. If a zone is stale, official warnings are unresolved, a segment is unmatched or the route changed, withhold a combined comfort recommendation. Keep supported segment details, missing reasons and official links.

Test calm harbor with a different offshore forecast, mixed departure windows, canceled or rerouted trip, missing wave period, conflicting forecasts, stale buoy, uncomfortable report and a service with no traceable route.

## T2 · Tide-dependent outings

The same tide event can matter differently to a beach visitor, charter operator and angler. Build a station-event service once, then use reviewed activity-specific interpretation.

- Inventory NOAA station metadata, applicable subordinate corrections, available time range, datum, units and coverage rights through [NOAA CO-OPS](https://api.tidesandcurrents.noaa.gov/api/prod/). Select a station only with reviewed applicability to the location.
- Fetch high and low events and, where supported, prediction curves extending beyond both ends of the local day. Keep official prediction time, reference frame and observation status. Avoid double-applying local offsets. Represent heights below datum correctly.
- Combine site opening times, manager guidance, available daylight and the requested activity. Show event times and reason for relevance. A tide height cannot determine whether a beach route is passable or when a person can safely cross.
- First candidate pages are Homer beachcombing, [Bishop's Beach](https://www.cityofhomer-ak.gov/parks-trails/bishops-beach-park), approved tide-pooling sites, Kachemak Bay and Cook Inlet photography, sunsets, scenic shoreline stops and public wildlife viewing.
- Obtain site-specific rules on access, collecting, dogs, vehicles, habitat and closures. Provide a manager link and a non-tidal alternative. Never infer legal collection rights from public access.
- If location-specific evidence is missing, return the named reference station only. Never produce a precise “safe until” time or transfer a Kenai prediction to Homer.

Test changing daylight, midnight events, unavailable stations, different datums, duplicate times, daylight-saving transitions and an official closure during an attractive tide.

## T3 · Wildlife and seasonal discovery

Start with reviewed broad-season descriptions for marine wildlife, birds, salmon viewing and established public observation facilities. Attribute local information to park managers or consenting nonprofits and operators. A seasonal guide has value even without a prediction.

For M11 record outing duration, route family, observer effort, visibility, date bucket, observation or non-detection and sampling method. Exclude accidental duplicates, compare like outings and evaluate whether effort explains apparent patterns. A non-detection is not proof of absence. Separate sightings from the probability of encountering an animal.

Do not accept precise den, nest or sensitive animal locations. Delay and aggregate reports, consult resource managers, allow suppression by area and provide official viewing guidance. Avoid directing crowds to active encounters. On a manager closure remove the recommendation even if reports are frequent.

Keep the reviewed editorial cards separate from historical records. A dated catalog closure with scope `wildlife_hubs` targets an existing hub ID. It removes wildlife listings for that hub and overlapping regional cards through the final Alaska day. Use one record per affected hub. Venue and entrance closures also withhold affected listings. Rebuild, verify and redeploy the private catalog for new notices. This is not a live closure feed.

Phase 5 adds seasonal records from 2015–2024 to Scout and the itinerary.
One provider supplies each species. Only broad area and season labels reach
the browser. Ten reports per area, species and season is a display threshold.
Reports can repeat an animal or outing and have uneven observer effort.
A region can link only to verified Wildlife directory entries on its reviewed
list. A matching area hold suppresses the entire regional group. Dates
select a season and never certify a future opening. See the
[refresh procedure](../../../website/README.md#wildlife-history).

Manager consultation, observation coverage and baseline validation remain open before any encounter modeling.

## T4 · Shared coastal card

Display port, activity, date and local time first. Put notices and operator confirmation next, followed by relevant route segments or station events, their source and age, comfort or observation limitations, travel time, alternatives and save action. Show a simple sentence explaining what a missing field changes. Distinguish “operator confirmed,” “user-entered reservation,” “published schedule” and “unknown.” Never turn a booking link into an availability claim.
