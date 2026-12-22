# Kenai Scout · Kenai Peninsula Decision Engine

The mobile-first fishing planner uses the engine's current, replay-verified
research releases. The Python engine owns collection, station identity, coverage,
notices, trend classification and historical comparisons. The local server
and the public hosted planner use separate contracts. Ranking and catch forecasts remain unavailable.

## Browse Peninsula activities
The main **Explore** navigation and **Browse all Peninsula activities** link
open a dedicated page with photo categories, search and evidence filters.
Both pages read the same reviewed activity catalog. Photos illustrate
categories, not current conditions, and the dedicated page is available without login.

## Multi-day itinerary

Open **My itinerary** from the planner, Explore, or Saved trips. The first visit
shows an editable four-day example. Start a new itinerary with the planner dates
or use **Add to itinerary** on a directory card. The activity ID or dates travel
in a URL fragment that is cleared on arrival. **My trips & compare** lists saved itineraries on this browser and origin, separately
from fishing briefs. Use **Duplicate** before changing a plan, **Edit trip** to
rename, or **New trip** for a blank schedule. **Archive** hides a trip until
restored. The library compares each plan with the open trip using its own
estimated prices and driving times. Missing routes, first departure or overnight
stays prevent a complete cost total.

The original single-trip record remains untouched. The first successful write
copies it into the new library. A later edit to a stale version creates a separate
copy. Trips do not sync between devices. Clearing site data removes them.
Print a copy to keep outside the browser. Reopening the planner needs a connection.

### Wildlife history

Open Wildlife in Scout or Birding & marine wildlife in the itinerary. The
selected day sets the season using March–May, June–August, September–November
and December–February. Region and interest narrow the historical records.
Activities use the normal stop editor, road estimates and local trip library.

Run `PYTHONPATH=src python website/scripts/check_wildlife.py` to compare
the reviewed 2015–2024 snapshot against seven regional aggregate queries.
Inspect changed totals, attribution, license filters and closures before
editing `HISTORY` in `peninsula/wildlife.py`. Keep raw encounters, observers
and exact locations out of Scout. Review historical data alongside the agency
guide before its Alaska review deadline. Rebuild dated directory projections
after review. Refresh is manual.

- Mallards and western sandpipers use Imani et al., Cornell Lab of Ornithology,
  [eBird Observation Dataset via GBIF](https://doi.org/10.15468/aomfnb),
  [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Human observation
  facets were grouped into seasons and thresholded.
- Horned puffins and glaucous-winged gulls use [iNaturalist](https://www.inaturalist.org/)
  research-grade, openly georeferenced CC0 histogram bins.
- Humpbacks use the CC0 subset of [Happywhale v1.5.0 via OBIS-SEAMAP](https://doi.org/10.82144/4991ec34).

Each species has one provider. No cross-source totals, species rankings or
encounter probabilities are calculated. Only region and season summaries
meeting the ten-report minimum appear. Confirm closures and access separately.

### Snow stations and road projects

Scout and the itinerary use the same dated regional snapshot. The itinerary
sorts the ten NRCS stations by approximate straight-line distance to the
selected day's mapped stops and stays. It checks whether any mapped point
or road vertex is within two miles of either DOT project endpoint. This
can miss intervening road sections. Keep the regional notice visible even
without a match. No routing, avalanche, access or travel-time decisions use
these references. Current reports require the external agency links.

To rebuild the display archive, save these JSON exports outside Git. Use
the study window `-151.95,59.57,-149.30,60.95` in WGS84.

- `snow` contains the in-window rows from NRCS AWDB REST v1
  `stations?stationTriplets=*:AK:SNTL`.
- `depth` comes from the same service at
  `https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/data` with the ten
  comma-separated station triplets, elements=SNWD, duration=DAILY and
  inclusive beginDate and endDate for the previous seven completed days.
- `roads` contains the ArcGIS JSON intersecting envelope query for
  `https://services.arcgis.com/r4A0V7UzH9fcLVvv/ArcGIS/rest/services/TRAFFIC_IMPACT_EVENTS_ALASKA_511/FeatureServer/0/query`
  using all fields, where=1=1, inSR=4326 and outSR=4326.

From the repository root run
`PYTHONPATH=src python -m kenai_engine.peninsula.winter "$EXPORT_DIR" 2026-12-22`
with the capture date. Review changed project text, publication flags,
dates, station coverage and reuse permissions before distributing updates.
The snapshot does not refresh automatically.

### Fishing waters

Open the fishing link from Scout, Activities or the itinerary. Search by water,
identifier or management unit and filter by type, salmon species or counter.
The generalized December 22, 2026 snapshot covers 654 stream records, 125 catalog
lakes and four surveyed lakes in the study window. Habitat stages describe
documented use. Survey contours omit depth values because units were unclear.
Boundary overlaps are computed before display simplification. Verify exact
reach, access, regulations and emergency orders separately.

The reviewed water IDs in `peninsula/fishing_geography.py` associate ten counter
references and nine stream gauges. Two conflicting counter positions have no pin.
Only Kenai 40 and Kasilof 41 use Scout's expiring sockeye and stage readings.
Other stations provide agency links. No predictions change. Road timing uses
a separate meeting point and stays incomplete when one is missing. Forecast
links use the road point and tide links identify the reference port.

Keep raw exports outside Git and review redistribution rights before release.
For refresh, save intersecting WGS84 GeoJSON for bbox
`-151.95,59.57,-149.30,60.95` with all fields and six decimal places from
`https://gis.adfg.alaska.gov/ags/rest/services/sf_public/` using these filenames.

| File | Map service and layer |
| --- | --- |
| habitat | AWC_2026/MapServer/10 |
| lakes | AWC_2026/MapServer/7 |
| counts | ADF_G_Fish_Counters/MapServer/0 |
| rules | SF_Reg_Boundaries/MapServer/0 |
| survey | Lake_Bathymetry/MapServer/0 |
| depth | Lake_Bathymetry/MapServer/1 |

Save `usgs` from `https://api.waterdata.usgs.gov/ogcapi/v1/collections/monitoring-locations/items`
with the same bbox, limit 10000 and f=json. Check for truncation and review
station IDs, survey IDs and road matches before replacing the snapshot.
From the repository root with Shapely 2.2 in the offline preparation environment,
run the following with EXPORT_DIR pointing at the exports.

```sh
PYTHONPATH=src python - "$EXPORT_DIR" <<'PYTHON'
import sys
from pathlib import Path
from kenai_engine.peninsula.fishing_geography import build
Path("website/itinerary/fishing-data.mjs").write_text(build(Path(sys.argv[1])))
PYTHON
```

### State parks, trails and cabins

Open **State parks, trails & cabins** on the itinerary or follow the park link
from Explore. Filter by area and feature type or search by name. Adding a
feature shows its approximate geometry on the trip map. Green outlines are
park boundaries, dashed lines are trail or access-road segments and gold points
are cabins. The numbered pins show where driving ends. The map is for planning
only. Check current access, trail conditions and reservations with
[Alaska State Parks](https://dnr.alaska.gov/parks/aspunits/kenai/kenaiindex.htm).

The December 2026 [DNR recreation layer snapshot](https://arcgis.dnr.alaska.gov/arcgis/rest/services/OpenData/Recreational_ParkBoundary/MapServer)
covers the peninsula and Resurrection Bay. It includes 31 areas, 11 cabins,
48 distinct trails or trail segments and 95 road segments grouped into 57
facility entries. The wider query used a WGS84 rectangle from (−152.5, 59.1)
to (−148.3, 61.05), excluding Chugach State Park and centroids east of 149°W.
The two identical Johnson Lake campground trail geometries share one entry.
Trail distances are DNR segment lengths. Keep DNR GlobalID save keys stable
and retain grouped road keys when refreshing names or geometry.

The planner connects 51 road groups to nearby road nodes within 0.1 mile.
Six Johnson Lake groups use the park access point. Check the selected
meeting point in the stop editor. Unassigned access leaves route totals
incomplete. For remote destinations the planner requires an explicit visit
length including transfers. Kachemak Bay uses Homer harbor, Caines Head uses
Lowell Point and marine sites near Seward use the harbor as planning points.
Cabins do not replace overnight lodging or reserve a stay. Review data reuse
and attribution before distribution.

### Roadside stops

Use **Roadside stops & amenities** in Explore or the itinerary to filter by road,
amenity or proximity to the selected day's drive. The optional ¼-mile filter
measures straight-line proximity to mapped road segments, including the return
to lodging. It suggests a position on the first matching leg. Choose another
position or day in the editor. A break defaults to 15 minutes. The drive,
fuel, day budget and printed plan include added stops.

The separate [Alaska DOT&PF Official Waysides inventory](https://services.arcgis.com/r4A0V7UzH9fcLVvv/ArcGIS/rest/services/Official_Waysides/FeatureServer/0)
snapshot from December 22, 2026 contains 149 Kenai Peninsula Borough points.
Keep GlobalID-based save IDs stable. Only positive amenity flags are listed.
The Sterling 152 record has a conflicting title, so its milepost needs checking.
The editor links to the original DOT coordinates. Each map pin uses the nearest
connected road node in the planner network (within 0.075 mile). Two pairs share
road nodes. Roadside facilities, access and seasonal openings need confirmation
before travel. Review reuse and attribution before distribution.

### Activities and routing

The live activity directory controls which activity ideas can be added. The display catalog
in `src/activities.mjs` provides photos, credits and routing references. Keep its
IDs synchronized with the directory. Source links and image terms appear in the
stop editor. No booking service, live rates or availability requests are enabled.

The model adapts storage, date generation and time ordering from
[Dobidop/easyItinerary](https://github.com/Dobidop/easyItinerary/tree/aa452cc73e291f0e47d793cb68134d301e0b7b4b)
under the [MIT license](itinerary/LICENSE.txt).

Drag an outing by the grip to another row to reuse that time slot, or onto a day
to retain its time. The editor also supports day and time changes. Select a pin
or route entry to jump to a day. Drag the map to pan and use the fit control to reset.

The offline map uses generalized [Census county boundaries](https://www2.census.gov/geo/tiger/GENZ2024/shp/cb_2024_us_county_500k.zip)
and [Kenai Peninsula TIGER roads](https://www2.census.gov/geo/tiger/TIGER2024/ROADS/tl_2024_02122_roads.zip).
Those layers provide geographic context only. Street detail and the directed
road network in `itinerary/access.mjs` derive from [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)
via [Geofabrik Alaska](https://download.geofabrik.de/north-america/us/alaska.html).
The derived data is licensed under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/).
Site sources beginning with n or w identify OSM nodes or ways. Other references
are [Poolside Avenue near the pool](https://dnr.alaska.gov/welts/Log/27707),
[Scenic Bluff Overlook](https://www.alaskahandbook.com/places/scenic-bluff-overlook/)
and [Morgan’s Landing](https://www.alaska.org/detail/morgans-landing-campground1).

The offline graph retains simplified fastest paths between selected road points.
Estimated speeds range from 8 to 48 mph by road class, capped for gravel and
recognized mph tags. Estimates exclude traffic, parking, boat legs and travel
outside the selected endpoints. No turn restrictions or closures
are checked. Pins show road access, not guaranteed entrances or parking.
Use a numbered plus pin to zoom in. Edit a stop to change its meeting point.

Each day defaults to 08:00–18:00 Alaska wall time and visits default to 60 minutes.
Choose **Leave from** and **Stay tonight** to count both lodging drives. The
overnight stop is shared with the next morning. The whole-trip action sets
every night and the first departure. Without lodging, the previous outing
supplies the origin. Lodging options use OSM node or way IDs and are examples
only. The estimate editor does not check availability. Available activity
time subtracts driving. Unscheduled time also subtracts visits. Both are aggregate
budgets, so fixed-time conflicts and late finishes are flagged separately.
Missing legs suppress both estimates. The schedule does not model DST transitions.

**Compare stay costs & driving time** uses editable sample prices stored with
the local trip. Enter the full party's nightly USD rate per property including
fees and taxes. Each day incurs one night including the final day. The initial
departure adds no charge. Daily fuel is mapped road miles divided by US mpg
times USD per US gallon, rounded to cents. No other costs are included.

Cost ranking compares single bases with the cheapest plan that changes lodging
between paid nights, even when changing costs more. Each candidate starts at
its first night's property. Driving-time ranking can vary the first departure
and shows a faster combination when one exists. Both preserve activity order,
count open-day transfers and prefer fewer lodging changes on equal scores.
Time conflicts are shown separately. Comparisons require mapped activity access.
The default reference is the complete current plan or the top ranked option
when lodging is incomplete. Applying a choice replaces lodging after confirmation.

## P25 · Operator worksheet

In local or private builds only, open `/economics` directly for a temporary peak and winter cost comparison.
Use the [business plan and readiness drills](../docs/design/peninsula-website/11-business.md#p25--private-readiness-checks).
Payments, signups and partner access remain disabled.

## Public hosted planner

[Kenai Scout](https://kenai-scout.wxcurry.workers.dev/) opens without a login. It reads the latest approved export. Refresh checks
that release again without initiating a collection. Weather, rules and
access need independent checks. Local saves stay with the original browser
and origin. The planner groups fishing orders separately from weather and river
warnings. Source details show the last successful check in Alaska time. When the
current release has no successful timestamp, the browser can show an earlier
success it saw on this origin. A failed attempt never updates that timestamp.
Transient source GET failures get up to two retries during collection.

The hosted Fishing Outlook defaults to sockeye advisories for Sockeye from shore
and all species for other activities. The advisory selector changes only the
species notices and the current brief, leaving passage data and trip dates alone.
Regional restrictions and unresolved notices stay visible. A reviewed item
has no identified change for the monitored Kenai waters. Always check the
official rule for the exact place, date and method.
Keep using the local server for earlier local briefs.

Open [Compare ports](https://kenai-scout.wxcurry.workers.dev/#coastal) for official
Seward, Homer and Kenai marine and tide links. The [private source review](../docs/design/peninsula-website/09-coast.md#official-port-references)
runs separately from the website and hourly publisher.

Hosted API requests time out after 15 seconds. When the publisher has no
current release, the planner hides comparisons and retries in five minutes.
Official links and previously saved briefs remain available. A trip edit
cancels the retry. Select Plan trip when the new inputs are ready. Check
that the release reference and exact water are correct before copying a
correction. The copy action sends nothing.

See [deployment and recovery](../docs/design/peninsula-website/public-deployment.md).
Run the muted browser suite with the exact HTTPS URL as its argument.
No credentials are needed. The public build excludes the operator worksheet.


## P33 · Today and cancellations

Open `#today`, choose Resident, Visitor or My trip was canceled, then lock the
gap before the next commitment. Add local directory ideas and verify each
visit and its return independently. The comparison uses Alaska time. Recheck
after edits or a clock change. Print a revision or undo to recover the original
inputs. Nothing is submitted, booked, canceled or added to a calendar.

The Kenai City Pier tide reference uses the existing verified readings only.
See [cancellation limits](../docs/design/peninsula-website/10-itineraries.md#i3--my-trip-was-canceled).

## P32 · Homer and bay pickups

Open `#bay` or choose Homer & bay pickups. Enter Alaska dates, both operators,
exact landings, shore transfer time, pickup range and the latest return to Homer.
Check pickup uses the earlier pickup boundary and a minimum 30-minute lead.
Download the text plan again after changes. Confirm that the file opens offline.
Entries stay in this tab and the downloaded copy remains on the device.
See [route and evidence limits](../docs/design/peninsula-website/10-itineraries.md#homer-water-taxis-and-kachemak-bay).

## P31 · Seward train connections

Open `#seward` or choose Seward train connections. Use one Alaska travel day
and a common transfer point. Enter separately confirmed travel and wait limits
for each leg. The browser compares up to four outings without saving or
transmitting the entries. See [scope and field checks](../docs/design/peninsula-website/10-itineraries.md#seward-without-a-rental-car).

## Run the planner

From the repository root, activate the [engine environment](../README.md) and run

```sh
PYTHONPATH=src python -m kenai_engine.peninsula.activity_catalog build
PYTHONPATH=src python -m kenai_engine.peninsula.activity_catalog verify
PYTHONPATH=src python website/scripts/live.py
```

Open [Kenai Scout](http://127.0.0.1:8766/). The first visit runs an isolated
collection. Allow time for the official services to respond. For a USB-connected
test phone use reverse forwarding of port 8766. Stop the server to end access.
The old static server cannot supply readings. Keep the listener on loopback.

- To start with a trusted, unexpired capture, add
  `--release data/reports/peninsula/RELEASE_ID`. The server replays all files
  before serving the projection and rejects examples, damaged or expired issues.
- Visible pages recheck after 15 minutes. **Refresh readings** and **Check for
  changes** request a new collection after two minutes. Concurrent checks share
  one collection. An earlier gauge, tide or report deadline takes precedence.
- A failed collection clears the comparison. Retry after 30 seconds. Check the
  device clock, connectivity and local process. A verified partial release can
  still show an independent gauge alongside missing counts or unavailable orders.
- The engine stores captures under ignored `data/reports/peninsula/`. Monitor disk
  usage during prolonged sessions. Keep archives outside the website. The server
  serves only listed assets and versioned projections. It leaves Pages and Android
  output untouched. See the [local contract](../docs/design/peninsula-website/contract.md).

## Fishing-only rehearsal

Use a current local release directory collected with the engine's approved
`public.ALLOWED` providers. Run from the root with the existing Playwright
environment, Chrome and Wrangler available. Choose a new receipt filename.

```sh
PYTHONPATH=src python website/scripts/rehearse_fishing.py --release "$RELEASE" --receipt data/reports/fishing-scope.json
```

The runner verifies replay, seeds disposable local storage, starts the restricted
Worker on 127.0.0.1 port 18796 and tests the [fishing scope](../docs/design/peninsula-website/public-deployment.md#pl03--build-scope)
in muted Chromium. It checks old saves, direct requests, the four-hour budget
scenario, refresh, invalid digest and connection loss. It removes temporary
storage after the run. The receipt records the issue and build without login
material. Keep it out of the website and source control.

## Fishing pilot

Start with the destination, dates and activity selector. The default date is
today in Alaska. Choose the origin, available hours, departure and hard return
time as needed. Only sport bank fishing for sockeye has decision coverage.

- **Observed** shows Kenai and Kasilof reference gauges with observation times
  and station-specific ADF&G counts when available. Winter monitoring gaps
  remain unknown. A measured zero stays zero. Check the last shared date before
  comparing counters. Pier predictions are specific to Kenai City Pier.
- **History** shows prior passage on the trip start's month and day. Select a
  river for a seven-day chart of observed counts and historical medians.
  Each chart has its own scale. Text labels give counts, sample years and gaps.
  Only matching dates have observations, including measured zeros. The
  seven-day table shows only exact dated observations. Forecasts stay withheld.
- **Explore fishing dates** compares 1–31 day trips within up to 62 days in one
  calendar year, this year or next. Protected dates survive temporary range
  edits within the same itinerary. Changing the trip dates resets the search. Enter the minimum daily count, required
  days and fixed bookings. Inspect the matching and complete years for each
  station. Only the comparison dates, excluded days and thresholds go to the
  engine. Changing the comparison leaves the original itinerary intact.
- **Worth the drive** uses your estimates. Open the time strip for a quick
  estimate or choose **Estimate each river separately**. Enter each round trip,
  optional total with delays, outbound minutes, party cost and optional upper
  cost. Exclude a route for a known constraint. Only the selected rivers enter
  the comparison. Blank estimates stay unknown. An estimated window needs
  outbound time and enough minutes with delays. Blocked options show no window.
  Route inputs stay in the browser and any private briefs you save. The shorter of available hours
  and the elapsed Alaska time to return limits the outing. Deduct round-trip
  travel and buffer. Overnight, skipped or repeated clock times need another choice.
- **Your priorities** appears under **Estimate each river separately**.
  Select a starting town and both rivers. Compare round-trip minutes, usable
  fishing time or party cost. A preferred round trip is a soft target. A hard
  maximum blocks trips that exceed it even without delays. **Quieter spot**
  compares the travel difference against your extra-minute allowance. Crowd
  levels stay unknown. [Comparison rules](../docs/design/peninsula-website/trips.md)
  use no weights. Preferences stay in the browser and saved briefs. Earlier
  briefs reopen with no priority selected.
- **Bank access** maps facility references to named waters. Review notices,
  exact waters, current rules, entrances, weather and travel before departure.
  The selected location’s weather notices also appear above the time budget.
  A gauge or source check cannot verify safety, permission or a step-free path.
  The Kasilof has no verified access point in this pilot.
- **Arrival checks** under **Access** follow the selected Kenai facility. Open
  its listing or contact page and Alaska 511, then allow for delays in your
  own travel estimate. A river reach has no facility listing. Saved briefs
  retain the checklist and links. Opening a link requires a connection.
  The separate Kenai beaches and City Dock links work without engine readings.
  The planner does not fetch camera images or estimate availability or waits.

## Charters and packing

Choose **Charters & packing** or open [Homer charters and fish packing](http://127.0.0.1:8766/#charters).
The operator links are research leads. Confirm details directly. The box
estimator uses finished weight and the smaller of rated payload and gross
limit less box and coolant. Enter all five weights in the same unit, including
explicit zeros. Changing units clears them. Weights are attached to a charter copy only
when explicitly selected. They stay out of fishing briefs, URLs and engine requests. The [private quote review](../docs/design/peninsula-website/quotes.md)
is separate. No public prices, seat inventory or booking are enabled.

## Charter itinerary

Choose **Charter itinerary** or open [Charter to freezer](http://127.0.0.1:8766/#itinerary).
Enter dated Alaska times for the booking, processor windows, frozen pickup
and carrier acceptance. Include unloading, transport and buffer minutes.
A delayed or rerouted charter needs its own revised return. Canceled trips
skip the catch handoff. Enter an independent backup and return buffer.
The earlier carrier deadline or fixed commitment limits the backup.

The form works without fishing readings. All times and reservations are
user estimates. Confirm cutoffs, storage, rules and transport directly.
Attach the packing estimate only if needed. Saving adds a browser-local
copy under Saved trips. Editing never changes an earlier copy. Print
and download include the private entries. Delete downloads separately.
Enable the offline reader before disconnecting to view or delete copies.

**Explore** searches the [Peninsula activity directory](../docs/design/peninsula-website/10-itineraries.md#directory-levels).
The Wildlife tile and `#wildlife` open a seasonal guide with agency sources.
Review the copy and links in `peninsula/wildlife.py` before its review deadline.
Expired cards disappear at Alaska midnight. For manager holds follow
[T3](../docs/design/peninsula-website/09-coast.md#t3--wildlife-and-seasonal-discovery)
and rebuild the hosted deployment. Do not enter encounter locations.

The catalog is independent of fishing readings. Verified covers the displayed
source detail. A recommendation requires a successful private trip check.
Open `#explore/Homer` for a town view. Filter by indoor setting or Event
and confirm hours, closures and reservations with the linked source.
The authenticated Worker includes only dated directory fields. Alaska
review dates retire details and indoor labels even between deployments.
Personalized backup and fishing checks remain unavailable on the hosted planner.

Follow the [inventory setup](../docs/design/peninsula-website/10-itineraries.md#running-the-pilot)
before local directory use or hosted deployment. The private research files
are excluded from Git. A fresh checkout runs the fixture suite without them.
Rebuild and verify the catalog after editing, then rebuild the hosted package.
The hourly fishing publication does not update directory content.
Use the [private catalog maintenance procedure](../docs/design/peninsula-website/public-deployment.md#catalog-maintenance)
to inspect upcoming deadlines, closures, event checks and directory changes.

**Check a fishing outing** compares a same-day itinerary with trip times, origin,
access needs and budget. Choose a reviewed method and confirm current rules,
licenses and orders. Include gear and stamps. A route exclusion blocks this check.
Bank trips require open water and dry access. Ice trips require a professional
check of the exact route that day and a separate safety plan. Guided river and
offshore trips require a booked round trip, party quote, return and offline plan.
Offshore trips also require marine and federal checks. Only approved dates qualify.
The result checks scheduling and costs only. It stays out of saved backups.

**Find a backup activity** checks a single day against the local engine.
Choosing **Check backup** or reopening a saved alternative posts dates, destination,
activity, origin, hours, departure, deadline, access needs and budget to loopback.
For estimated drives choose a specific activity, enter the party’s round-trip
driving cost and confirm current access and conditions. The check sends that
activity ID and cost only when confirmed. Winter hikes require a new trail and turnaround confirmation. Paid outings also send the verified
party total. Existing bookings require confirmation, start and finish times,
and minutes needed before entry. Never enter a booking reference or payment
credentials. The saved brief includes the displayed total and timing.
Reopening sends the saved activity ID for a targeted closure check and requires
fresh confirmation and cost entry for a drive. Editing any backup input clears
the prior result from the working brief. Check on the departure day. For camping use the next
day as the end date, a secured site, a confirmed checkout time and at most
24 hours total. Boat trips need confirmed outbound and return arrangements.
For Seldovia flights enter the Homer departure and return, then the Seldovia
arrival and departure. Include both local rides in the confirmed party price.
Allow at least 30 minutes for return check-in or more if the operator requires it.
For all three, confirm the offline contingency plan and save the dated brief.
Wildlife visits use public facilities or operator tours without sighting guarantees. Private river estimates stay in the browser.
Road, access, weather and cancellation
exclusions need an independent route check. A missing match preserves the return
deadline and explains what remains unknown. Save the result with the trip brief.
Offline copies are dated references. Reopen online to check closures again.

## Saved trips and recovery

The link preview carries destination, dates, hours and activity only. Other
planner fields stay in browser history for Back and reload. Saved briefs and
downloads contain personal inputs in plain text. Delete copies on shared devices
and remove downloads separately. Earlier example saves remain isolated.

Reopen a saved plan to restore inputs against the latest verified issue.
The original remains available even if a check fails. The server compares
consecutive releases while running. Other pairs prompt a manual review.
Enable the offline reader to reopen dated local briefs after navigation fails.
It never caches the live feed. A text download works without browser storage.
Clearing site data removes the reader and saves.

In **Trip brief**, choose **Set a recheck reminder** to download a calendar
event for a future Alaska time. On the start date it must precede any
departure or return time you entered. Import it and check your calendar’s alert
settings. The calendar controls delivery and sync. The file omits the
itinerary, saved inputs and source readings. Change imported events manually
after trip edits. The planner never sends an outbound alert.

## Local snapshot preview

For an issue-time inspection, run
`PYTHONPATH=src python website/scripts/snapshot.py data/reports/peninsula/RELEASE_ID`.
The separate [snapshot](http://127.0.0.1:8767/) shows one verified capture.
It has no shared saves, refresh, scripts or offline cache.

## Local Cloudflare trial

With the activated engine environment, Node/npm available, run

```sh
PYTHONPATH=src python -m kenai_engine.peninsula collect
PYTHONPATH=src python website/scripts/cloudflare_trial.py --release data/reports/peninsula/RELEASE_ID
```

Use the directory printed by the first command as the second command's
`--release` argument. An existing verified, current capture works too.
Startup downloads the pinned Wrangler runtime. Open the
[loopback trial](http://127.0.0.1:8787/) or run
`node website/scripts/browser.cjs http://127.0.0.1:8787/` with the browser
prerequisites below. This origin has separate browser saves from port 8766.

Wrangler serves the allowlisted UI and Python Worker with local KV. Refresh
checks the same issue until its original deadline. To change issues, stop
with Ctrl-C and relaunch with a newer capture. The temporary directory is
removed on normal shutdown. No account, remote KV or publisher is used.
Never upload the staged files. See the [deployment plan](../docs/design/peninsula-website/public-deployment.md)
for the separate hosted build.

## Restricted hosting test

`PYTHONPATH=src python website/scripts/cloudflare_preview.py NEW_TEMP_DIRECTORY`
builds a separate synthetic API check. The directory must not exist. The
default config targets local Wrangler on port 8788. The builder does not
start a server or deploy. The test uses no planner photos or real readings.
The three endpoints and the test page require a private password, even
locally. See the [restricted test procedure](../docs/design/peninsula-website/public-deployment.md#restricted-cloudflare-test)
before preparing a hosted package. Keep local captures on loopback.

Run `PYTHONPATH=src python website/scripts/check_cloudflare.py` on macOS or
Linux with port 8788 available. It generates its own short-lived credentials,
checks the Worker against temporary local KV, replaces the value with a
damaged copy, verifies withdrawal and restores the original. The
[Actions rehearsal](../.github/workflows/check-planner-worker.yml) runs on relevant
pull requests or manual dispatch with read-only repository access. It
requires no Cloudflare credentials and cannot update the hosted namespace.

## Verification and pilot review

Run `ruff check .`, `python -m pytest -q` and `node --test` from the repository
root. The [fixture procedure](../docs/design/peninsula-website/website-handoff.md)
retains four deterministic scenarios for tests only. Run
`node website/scripts/browser.cjs` against the running planner with Playwright
available to Node and Chrome installed. The muted suite uses isolated profiles.
Its 320px check covers keyboard skips, date dismissal, long selections,
denied storage, touch selection through the map and list, print layout and
reflow with 200% text and increased spacing.

For PL04, repeat the pilot on iPhone Safari with VoiceOver and Android Chrome
with TalkBack. With enlarged text, select dates and an entrance using only
the list, submit, save and reopen. Confirm the selected value, results and
failure notices are announced, focus stays clear of the bottom bar and the
page fits in portrait and landscape. Record device, browser and any missed
or confusing steps separately from automated checks.

Before public use, follow the [pilot specification](../docs/design/peninsula-website/16-pilot.md).
Observe a four-hour Soldotna comparison, short deadline, step-free request,
multi-water entrance, offline reopen and changed notice. Check comprehension
of dates, uncertainty and alternatives with keyboard, screen reader, zoom and
constrained connectivity. Resolve the [remaining gates](../docs/design/peninsula-website/phase-0.md)
before relying on access, model results or external distribution.

## Hosted source references

The hosted planner release optionally includes a five-day NWS point forecast
for Soldotna and ADF&G Northern Kenai notice links. The hourly builder checks
each source independently and binds its bounded projection to the release.
An unavailable or old check does not suppress other verified readings. The
order list is not a clearance or an exhaustive water-specific check; follow
the official region listing for your water, species, method and date.
The publisher validator must accept both old and extended issues before the
hourly exporter is promoted. No public or fishing-rehearsal scope changes.
