# Phase 1 website handoff

## Supported website integration

Keep the destination, dates, activity and starting town selector at the center
of the page. Follow with time, return deadline, travel estimates, cost and
access needs. Preserve the existing trip comparison, local saves, redacted
links and offline brief. The pilot covers Kenai and Kasilof sport bank fishing
for sockeye. Run [the loopback planner](../../../website/README.md#run-the-planner).
Only a verified, current `local_research` issue may supply the planner. The
[transport contract](contract.md#local-planner-transport) describes the three
local endpoints, replay and failure handling. Preserve the agency timestamps
and the earliest recheck deadline. Never serve a directory containing archives.

## 1 · Maintain the test fixtures

From the repository root, using the configured Python environment, create
and check a staging copy outside the checkout.

```sh
bundle=$(python -m kenai_engine.peninsula handoff)
stage=$(mktemp -d)
cp -R "$bundle/." "$stage/"
python -m kenai_engine.peninsula.inspect_handoff "$stage" "$(basename "$bundle")"
```

Run `pytest tests/test_website_integration.py` after import. It independently
builds a reference bundle and compares the test payloads after accounting
for producer-only release ID changes. It also validates the test-only practice
sample against the engine effort model. Node tests verify the committed pins.

Only the generated handoff goes into `website/fixtures/`. Preserve the entire
staged tree including root files. Review the diff before updating pins. Never
serve `data/reports`, the engine checkout, raw inputs, private releases or
benchmarks. Keep examples out of the runtime. The [contract](contract.md) explains
how to replay the engine and how to check a transferred copy independently.

## 2 · Test reader and shared checks

The remaining website paths and Node commands are relative to `website/`.

- Keep `advisory`, `summer`, `winter` and `outage` in `scripts/fixtures.mjs`
  for offline tests. Never select a scenario through the browser or a URL.
- In `scripts/pin.mjs`, keep each manifest pin over UTF-8
  `JSON.stringify(manifest)`. Also pin SHA-256 of the raw `pilot.json` bytes.
  The index lists exact byte counts and hashes for all other files, including
  `summer-to-advisory.json`. Only accept known filenames. Check all four
  scenarios and schemas before writing new pins.
- In `scripts/fixtures.mjs`, verify the index and manifest before accepting the
  three same-directory files below. Check hashes over raw bytes before decoding.
  Require version 1.0.0, mode `synthetic`, identical issue and expiry instants
  and matching companion release IDs. Compare instants allowing Z and +00:00.
  Keep the existing evidence policy, null ranking and null catch prediction.
- Treat one release as a unit. Never mix a cached file with a new issue. Drop
  late responses after a change of selection. On missing, malformed, expired
  or incompatible data, keep a dated copy for reference and offer a retry.
  Synthetic examples use a fixed issue clock for demonstrations. They can
  never be current guidance. Test expiry separately from the example clock.
- The root JSON Schemas describe each file or local query. Cross-file checks
  are also required. Match both station and run, then exact place and water
  IDs. Check notice totals, unresolved counts, stage expiry and matching
  preset identities. Treat source text as plain text. Restrict outbound links
  to reviewed HTTPS destinations.

| File | Bind to the website |
|---|---|
| `evidence.json` | Named sockeye stations, actual observation dates and gaps, monitoring states, place-to-water directory and source links |
| `context.json` | Priority notices, warning summaries, point checks, orders, unresolved scope, freshness and dated access references. Show urgent notices before results |
| `planning.json` | Facility navigation pins, reference gauges, lower Kenai pier events, historical coverage, calendar, trip presets and withheld model status |

## 3 · Fishing journey acceptance checks

1. **Today and Fish.** Show a station detail and independent condition cards.
   Link alerts to the official source. Show unknown authority coverage even
   with zero matched orders. Neither a counter nor a current source check can
   determine legal access or safety.
2. **Access.** Pair a keyboard-accessible list with a schematic map keyed by
   place ID. Only `conditions.navigation` supplies facility coordinates.
   Keep the ten pins separate from the six reach entries. Show the dated
   Soldotna Creek Park reference beside the mainstem water. Kasilof has
   no confirmed facility in this pilot. Preserve unknown step-free access.
3. **Worth the Drive.** Expose [two-, four- and eight-hour presets](trips.md).
   Keep travel, cost and return assumptions empty until entered. Compute
   custom time and budget arithmetic in the browser. Verify fictional preset
   outcomes in tests only. No option establishes permission for departure.
4. **Calendar.** Show [per-river ranges](calendar.md), years, gaps, sample sizes
   and historical overlap. Keep future observations empty. Match the selected
   date by month and day only for prior-year statistics. Submit the visitor's
   criteria to the local calendar, require the same release and request back,
   and preserve the original itinerary and fixed bookings.
5. **Save and reopen.** Save the checked issue, earliest expiry and selected water
   with the brief. Revalidate before restoring the plan. Show new notices first.
   Check both IDs in the [change list](changes.md). Use the test handoff to
   exercise changed warnings with unchanged counts. For unmatched pairs show
   the new notices and prompt review. Preserve the original copy.
6. **Methods and corrections.** Explain the withheld methods, missing inputs
   and source dates. Allow copying a release ID and affected place or station
   for a correction. Omit private trip details.
7. **Voluntary reports.** Keep the [practice schema](08-community.md#phase-1-local-rehearsal)
   in tests only. Leave off submission, public rates and outbound alerts.

## 4 · Acceptance and rollback

Run `node --test` and the muted browser suite against the loopback server.
Test narrow and desktop widths, keyboard use, Back, print, offline reopen,
calendar queries and saved inputs. Race two selections. Reject mixed releases,
expired issues, synthetic responses and changed bytes. Keep dated copies on
failure. If changing test fixtures, regenerate pins with `node scripts/pin.mjs`,
verify the complete set and keep them together on rollback. Restore the
previous compatible engine and reader together if live verification fails.

Before launch, run the [moderated journey](16-pilot.md) with consent and
record comprehension of uncertainty and backup actions. Separate decisions
remain for source rights, verified access and seasonal rules, hosting and
refresh, private reports, outbound alerts and forecast qualification.
