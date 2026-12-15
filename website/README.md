# Kenai Scout · Kenai Peninsula Decision Engine

The browser planner shares this repository with the Python engine. The Phase 1
fishing pilot uses only the pinned engine-generated synthetic releases. This is a local
developer preview. No source data is fetched from external services.

The mobile layout follows the Pocket mockup. Tap Sample data to switch examples
or the time strip to edit the trip. The summer example uses the engine’s July 17
date and 8 PM return. Observed and History describe station passage. Forecast
stays unavailable. The backup and activity tiles offer ideas only.

## Local checks

Run `node --test` then `python3 -m http.server 8766 --bind 127.0.0.1` from
this folder. Open [the local preview](http://127.0.0.1:8766/). No account, install,
SDK or external feed is required. The fixture includes an intentional zero and two
observation dates. Use the scenario selector to check winter, failed-source and advisory states.
The notice link jumps directly to the example warnings. If verification fails,
the outlook clears its previous notices and readings and offers a retry above the activities.

## Engine and website

- [Master plan](../docs/design/peninsula-website/README.md)
- [Phase 0 evidence and remaining gates](../docs/design/peninsula-website/phase-0.md)
- [First build specification](../docs/design/peninsula-website/16-pilot.md)
- [Phase 1 integration and rollback](../docs/design/peninsula-website/website-handoff.md)

Run engine commands from the [repository root](../README.md). Run the browser
scripts below from `website/`. The reader pins the
engine's pilot index and four manifests. Each release requires evidence, context
and planning together. Only the verified synthetic handoff belongs in fixtures.
Never serve the repository root or copy the private archive into this directory.
The Python integration test compares the browser examples against a fresh build
without rewriting pins. Browser checks validate hashes over the original bytes.

## Local snapshot preview

From the repository root with the engine environment active, run
`python website/scripts/snapshot.py data/reports/peninsula/RELEASE_ID` with
a trusted research release from the [engine workflow](../docs/design/peninsula-website/contract.md).
Open [the snapshot](http://127.0.0.1:8767/) on the same computer. For a connected
test phone use USB reverse forwarding of port 8767. Stop the command to end access.

This separate page serves one in-memory rendering after full replay verification.
It shows conditions as recorded at issue time, including the release expiry.
Restart with a newer release to update. It has no shared saves, scripts, offline
cache or trip recommendations. Never expose the preview outside loopback.

## Fishing pilot

Start with the four-hour Soldotna example. Plan trip keeps the requested
dates fixed when switching scenarios. Multi-day trips, other dates and activities
outside sport bank fishing show reference information only. The engine owns all
station states and trends. Travel time, accessibility, permission and current
conditions remain unverified. There is no reservation service.

The default Soldotna example uses the engine's four-hour preset. Select two
or eight hours for other estimates. Changing the origin, activity, destination,
date or private assumptions removes the match. Custom arithmetic runs locally.
Explore dates compares five three-day windows using a fixed historical
threshold. Choose a window to see which years are complete and how many
days met the threshold at each counter. An exact date match opens first.
Exploring other windows leaves trip dates and saves untouched. The website does not
send private plan or vacation requests to an HTTP service.

The Observed tab flags mismatched dates. The comparison and saved brief
show the last day both counters measured passage, even when one recorded
zero. If the series have no shared day, the independent readings remain
visible. The reader checks these dates against the engine calendar.

Station details show daily history, gaps, reference gauges and monitoring
coverage. Winter includes pier predictions. Map markers are facility references
only. The station forecast week remains withheld. The printable zero-catch
practice log is fictional and independent of local saves.

The seven-day table starts at the requested date and never fills gaps. Open
`#station-40` or `#station-41` for station details. The directory maps locations
to named waters, without claiming a route or an entrance. Worth the drive uses
entered estimates only. It caps a same-day outing at the shorter of available
hours and the elapsed departure-to-return interval, then subtracts travel and buffer.
The browser uses Alaska time regardless of the device timezone. Skipped or
repeated local times require another choice. Overnight estimates are unsupported.

The URL and link preview carry the example, destination, dates, hours and activity.
Other form values stay in browser history for Back and reload. Local saves and
downloads include private inputs in plain text. Use synthetic inputs only.
Delete saved trips on shared devices and remove downloaded files separately.

## Offline and recovery

Save on device writes one dated snapshot per action. Reopen in planner
restores the trip inputs, location and exact water against a fresh check of
the selected example. Opening a summer trip under Advisory keeps the advisory
visible. The original brief stays unchanged, even if verification fails.
Browser history retains private settings and water choices for Back and reload.
Earlier text-only copies and unknown locations remain available for reading.

Enable offline reader on localhost to install the optional worker under
the site path. It handles only
failed navigations to the planner root and index.html, serving a self-contained
reader for local copies. It never caches feeds or serves a fallback comparison.
A downloaded text brief works independently of browser storage. Clearing site
data removes the reader and saved trips. Neither method verifies current rules.

Check for changes revalidates the full selected release. Save summer and switch
to advisory to see changed orders and weather with unchanged counts. Other
release combinations prompt a manual review alongside the reading differences. Different scenarios are examples, not an
incident history. On corrupt input, keep the old brief and withhold the comparison.
Restore the last verified bundle and matching pins together, rerun checks
and reload. Record the release reference for corrections without trip inputs.

## Moderated pilot checklist

- Ask a visitor to compare a fixed four-hour Soldotna outing. Have them explain
  why neither counter establishes catch odds or permission and identify the dates.
- Try a short deadline, a step-free requirement and two waters at one entrance.
  Confirm the visitor can identify missing checks and find the official sources.
- Switch to winter and outage. Distinguish unavailable counts from the summer zero.
- Save, enable offline reading, disconnect and reopen. Reconnect, switch to
  Advisory and reopen the saved trip. Check that the selected water and private
  inputs return, the warning remains visible and the old copy can be deleted.
- Repeat with keyboard, screen reader, zoom and constrained mobile connectivity.
  Stop release review on any mistaken permission, false access assurance or
  confusion between synthetic and current conditions. Retest after correction.
  No visitor data collection or connected feedback is enabled.

## Fixture verification

After staging and verifying the complete handoff using the integration guide,
copy its contents into fixtures, run `node scripts/pin.mjs` and review the
generated manifest fingerprints in src/pins.mjs. The reader rejects swapped
scenarios even if all files are internally consistent. Run `node --test`.
With the local server running and Playwright available to Node (optionally via
NODE_PATH), run `node scripts/browser.cjs` using installed Chrome. This optional
muted browser check requires no runtime dependency in the site.
