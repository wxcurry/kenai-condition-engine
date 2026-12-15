# Phase 1 website handoff

## Supported website integration

Keep the destination, dates, activity and starting town selector at the center
of the page. Follow with time, return deadline, travel estimates, cost and
access needs. Preserve the existing trip comparison, local saves, redacted
links and offline brief. Use the new synthetic contract to add evidence to
those flows. This is a local pilot for Kenai and Kasilof sport bank fishing
for sockeye. Show the example label even when a real agency link is available.

## 1 · Import a verified package

From the repository root, using the configured Python environment, create
and check a staging copy outside the checkout.

```sh
bundle=$(python -m kenai_engine.peninsula handoff)
stage=$(mktemp -d)
cp -R "$bundle/." "$stage/"
python -m kenai_engine.peninsula.inspect_handoff "$stage" "$(basename "$bundle")"
```

Run `pytest tests/test_website_integration.py` after import. It independently
builds a reference bundle and compares the browser payloads after accounting
for producer-only release ID changes. It also validates the printable practice
sample against the engine effort model. Node tests verify the committed pins.

Only the generated handoff goes into `website/fixtures/`. Preserve the entire
staged tree including root files. Review the diff before updating pins. Never
serve `data/reports`, the engine checkout, raw inputs, private releases or
benchmarks. Do not substitute a live URL. The [contract](contract.md) explains
how to replay the engine and how to check a transferred copy independently.

## 2 · Reader and pinning requirements

The remaining website paths and Node commands are relative to `website/`.

- Keep `advisory` in the scenario allowlist, selector, routing, browser history
  and tests alongside `summer`, `winter` and `outage`.
- In `scripts/pin.mjs`, keep each manifest pin over UTF-8
  `JSON.stringify(manifest)`. Also pin SHA-256 of the raw `pilot.json` bytes.
  The index lists exact byte counts and hashes for all other files, including
  `summer-to-advisory.json`. Only accept known filenames. Check all four
  scenarios and schemas before writing new pins.
- In `src/contract.mjs`, verify the index and manifest before accepting the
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
| `planning.json` | Facility navigation pins, reference gauges, lower Kenai pier events, historical coverage, calendar, trip presets, vacation example and withheld model status |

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
3. **Worth the Drive.** Show the assumptions beside the [two-, four- and
   eight-hour presets](trips.md). The four-hour demo has 190 and 150 minutes
   after estimated travel. Neither alternative is cleared for departure.
   The two-hour Kasilof option misses the minimum. A change to any preset
   assumption cancels that match. For custom inputs retain the website's
   clearly labeled arithmetic and checklist. No private HTTP service exists.
4. **Calendar.** Show the [per-river daily ranges](calendar.md), complete
   years, gaps, sample sizes and historical overlap. Keep the week after
   issue empty with the engine's reasons. Show the example's date threshold.
   Avoid relabeling it for other dates or converting station passage into odds.
5. **Save and reopen.** Keep private edits local. Save the selected release
   ID and dated evidence with the brief. On summer → advisory, validate both
   IDs in the [change list](changes.md). The same counts now have a new
   warning, unresolved order and incomplete point check. Show those first.
   For pairs without a precomputed list, show the new notices and prompt
   review. Never claim that nothing changed or replace a plan automatically.
6. **Methods and corrections.** Explain the withheld methods, missing inputs
   and source dates. Provide a way to copy the public scenario, release ID
   and affected place or station for a correction. Omit private trip details.
7. **Optional practice log.** Use the [synthetic example schema](08-community.md#phase-1-local-rehearsal)
   for a printable exercise only. Keep it separate from saved trips and share
   links. Leave off submission, public rates and notification controls.

## 4 · Acceptance and rollback

Run `node scripts/pin.mjs`, `node --test` and the muted browser suite against
localhost. Test narrow and desktop widths, keyboard use, Back, print and
offline reopen. Check measured zero versus missing, winter stage timestamps,
the single-counter outage and the advisory with unchanged fish counts.
Swap a companion, remove a notice, corrupt the index and race two selections.
The prior verified dated copy must survive every failure. Commit the fixtures,
pins, reader, UI and tests together. Roll back that set together on failure.

Before launch, run the [moderated journey](16-pilot.md) with consent and
record comprehension of uncertainty and backup actions. Separate decisions
remain for source rights, verified access and seasonal rules, hosting and
refresh, private reports, outbound alerts and forecast qualification.
