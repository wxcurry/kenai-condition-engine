# Kenai Condition Engine

This repository contains the Python [condition engine](src/kenai_engine/), the
[Kenai Peninsula trip planner](website/README.md) and the existing river dashboard.
The engine fetches official data, stores snapshots, normalizes observations,
scores conditions and writes versioned reports. The local planner reads verified
research releases. The Android app and public dashboard continue to use `data/public/`.

With the engine environment active, preview the planner from the repository root
with `PYTHONPATH=src python website/scripts/live.py`. Open
[Kenai Scout](http://127.0.0.1:8766/) to collect current readings. Keep the
listener on loopback and the private archives outside the website.

See the [Kenai Peninsula Decision Engine website plan](docs/design/peninsula-website/README.md) for the web product, research and migration sequence.
Use the [website handoff](docs/design/peninsula-website/website-handoff.md) for integration and [local operations](docs/design/peninsula-website/contract.md) for the private archive.

## What It Does

Each fetch records an NWS active-alert check at each monitored spot pin. Saved reports and
the six-run dashboard history retain the check time, active notices, and verification failures;
older reports without this evidence are not backfilled.

- Runs local CLI commands for fetch, normalize, report generation, validation, and a daily pipeline.
- Reports king salmon targeting and retention separately from the fishing score for each named
  water. A decision requires an Alaska-same-day regional order check and a matching reviewed
  ADF&G booklet. Changed documents, unresolved orders, new seasons without reviewed coverage,
  and uncertain opening or closing dates are not treated as permission to fish.
- Produces `data/reports/latest.json` and `data/public/v1/latest.json` with stable
  fields the app can consume.
- Fetches production source data from USGS, Alaska Department of Fish and Game emergency orders, ADF&G fish counts, National Weather Service, and NOAA tides.
- Applies deterministic production scoring, including regulation overrides for active closures and restrictions.

## Operational Boundaries

- It does not require API keys for the configured official/free sources.
- It keeps source-health, freshness, and manual-review warnings visible in the report contract.
- It is not a legal authority and should always point users back to official USGS, ADF&G, NWS, NOAA, and emergency-management sources for final decisions.

## Install

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

Copy `.env.example` to `.env` if you want to override defaults. The engine also runs with built-in production defaults.

## Run Commands

```bash
python -m kenai_engine.cli fetch
python -m kenai_engine.cli normalize
python -m kenai_engine.cli build-report
python -m kenai_engine.cli run-daily
python -m kenai_engine.cli validate
python -m kenai_engine.cli serve
```

An installed console entry point is also available:

```bash
kenai-engine run-daily
```

## Android App Consumption

The Android app should treat `data/public/v1/latest.json` as the static delivery
contract for app testing and hosting. `data/reports/latest.json` remains the
canonical local report artifact.

The same generation step writes a human-readable `v1/report.html` alongside
the JSON. It shows restrictions, orders needing interpretation, and weather
hazards before the rating. App consumers should render `priority_notices`
above the score; an empty list is not confirmation of legal or safe conditions.

`spot_rules` adds dated sport-fishing rulebook excerpts above the rating for
sixteen named locations, with excerpts only where reviewed. The ten facility
entries store a navigation-only access pin separately from fishing-water IDs.
Izaak Walton separates the Kenai mainstem from the Moose River; The Pillars is
a boat launch, not a verified destination. A facility pin never assigns a rule.
The Russian confluence separates Area A, sanctuary Area B,
the mainstem outside both, and the Russian above the sanctuary. These are
partial 2026 booklet references, not a determination of legality. No booklet
excerpt carries into the following year. Orders without reviewed water IDs,
current source health, a source link, and an unambiguous effective interval are
shown separately, not attached to the nearest spot. On start/end dates the
engine cannot resolve time-of-day from date-only order records.

The daily pipeline also screens the official Northern Kenai listings for the
current and previous Alaska calendar years. This report-only check is shared
across all named waters. Each water records the last attempt, last successful
listing check, freshness, and number of notices with unresolved coverage.
Regional releases without a clear end date stay visible for review; neither
a successful check nor an empty matched list establishes permission to fish.

Reviewed regional notices are grouped as emergency orders or press releases.
A disposition is reused only when the fetched notice body matches the reviewed
version. Unknown or changed notices remain unresolved; a press release with
uncertain regulatory implications can appear in both lists.

Both report formats include context that does not affect the rating. Each
location identifies its assigned gauge and whether it represents the stretch
or is an upstream reference. Three- and six-hour stage changes are signed
inches at that gauge, not local depth estimates. A change requires a reading
no more than an hour old and a same-station sample within 15 minutes of the
target time. Missing pairs are unavailable, not zero. For active ADF&G runs,
the latest daily count (up to three days old) is compared with the median for
the same station, run, method and calendar date in at least three of the four
previous years. A typical count describes passage at the counter, not catch
odds or fish abundance at an access point.

The report contains:

- `schema_version` currently `1.0.0`
- `generated_by`
- `report_date`
- `generated_at` as `MM-DD-YYYY`
- `river`
- `overall_score`
- `overall_status`
- `confidence`
- `summary`
- `locations`
- `baseline_regulations`
- `emergency_orders`
- `regulations` for backward compatibility with emergency orders
- `fish_counts`
- `alerts`, including advisory explanation and fishing impact fields
- `warnings`
- `source_health`

For local Android testing:

```bash
python -m kenai_engine.cli run-daily
python -m kenai_engine.cli serve
```

Then point the app at `http://127.0.0.1:8765/v1/latest.json` from the host
machine, or the Android emulator equivalent host address.

In production, Kenai Pulse should consume the GitHub Pages endpoint published by
this repository:

```text
https://wxcurry.github.io/kenai-condition-engine/v1/latest.json
```

The `Publish Live Report` GitHub Actions workflow refreshes that endpoint every
three hours by running `kenai-engine run-daily`, committing the generated
`data/public/v1/latest.json` back to `main`, and deploying `data/public`.
Treat `data/public/v1/latest.json` as a generated artifact: update it by running
the pipeline or letting the scheduled workflow commit it, not by hand-editing the
JSON.
GitHub Pages must be configured to use GitHub Actions as its deployment source.
See `docs/design/production_delivery.md`.

## Add A Source Adapter

1. Create a module under `src/kenai_engine/sources/`.
2. Add a small adapter class with `fetch()` and, when needed, parser helpers.
3. Return Pydantic models or plain dictionaries that can be validated by `models.py`.
4. Store raw responses through `storage/raw_snapshots.py`.
5. Add focused parser tests with small HTML or JSON fixtures.
6. Wire the adapter into `cli.py` after its behavior is tested.

## Production Notes

- Baseline regulation records are structured production context, but records marked `manual-review` must be reviewed against current ADF&G regulations before being presented as authoritative.
- PDF-only ADF&G emergency orders are detected and marked for manual review so the app can warn users when automated classification is incomplete.
- Scoring is deterministic and source-backed; source freshness and parser health directly affect confidence and warnings.
- GitHub Actions is the production scheduler for the Kenai Pulse live source.

## Quality Checks

```bash
ruff check .
pytest
node --test
```

The Node suite covers the dashboard and planner. Run the following engine commands
separately when refreshing local reports. They can write generated files.

```bash
python -m kenai_engine.cli validate
python -m kenai_engine.cli run-daily
```

## River dashboard

Run `kenai-engine serve` from the checkout and open
[the local dashboard](http://127.0.0.1:8765/). It reads the latest public JSON
on page load. Reload after an engine run, or choose **Open saved run** to inspect
a previously saved v1 report locally. The public dashboard keeps the last six
generated runs in `v1/run-history.json`. Tap a spot for dated gauge heights and
fishing ratings. New reports store the gauge-height timestamp in `water.stage_observed_at`. Older snapshots
may have only the latest timestamp across all station measurements.
Two line graphs show successive runs from oldest to newest,
with exact values and times in the table below. Tap a plotted point or focus it
and press Enter or Space for its Alaska timestamp, reading, and change from
the immediately preceding run. Missing readings break the line. Gauge changes require
two current readings from the same station. Saved files show their own snapshot
without attaching the live archive.

Choose a species and bank or boat access above the map to compare spots. The table
shows the two ratings separately, plus confidence, and opens the selected spot.
Each spot starts with overall, bank, and boat ratings, confidence, and a limiting
condition or forecast. Gauge details identify the assigned station, its relationship
to the spot, and the observation time when available. The change summary compares
the immediately preceding run and distinguishes repeated observations from new readings.
Water-specific rules include official sources. Regional notices and weather hazards
with uncertain coverage remain separate from orders matched to a named water.

Tap a numbered point or its location button to zoom to that reach and display its
bank, boat, and species ratings beneath the map. Missing scores are labeled unavailable.
Use + and − to zoom, drag to pan, or select **Whole river** to restore the overview. The
charts compare scores and confidence across reaches, species ratings, and the
freshness of source inputs, plus daily fish passage against historical medians. Scores are model ratings, not catch probabilities.
The bold blue line follows the named Kenai River waterway from OpenStreetMap
contributors (ODbL), extracted from the OpenFreeMap zoom-9 waterway layer
for the fixed map extent. The trace is bundled locally. OpenStreetMap supplies
the background tiles over the network. The markers,
location controls, and charts remain usable without those tiles.

### Peninsula-only context for web readers

The v1 report adds optional fields without removing any existing fields:

- `moon_phase`: Alaska date and named phase from bundled US Naval Observatory
  primary phase times (2024–2033 UTC). Outside the supported interval the phase
  is unavailable. It is informational and does not add points.
- `lower_kenai_tides`: next NOAA predicted high and low at Kenai City Pier
  (9455742), when available. Heights are in feet relative to MLLW, not depth or
  a current reading at an access point.
- `run_passage`: the Kenai late-run sockeye RM 19 counter's recent trend
  (two consecutive three-day totals, 20% change threshold) and the range of
  midpoint dates from comparable completed seasons. The latter is historical
  context, not a projected date range or a catch forecast.
- `fishery_coverage` and `kasilof_context`: fishery-specific source IDs and
  separately sourced observations for Kasilof gauge 15242000 and sockeye
  counter 41. Kasilof has no derived Kenai score or inferred legal status.
- `locations[].water.flow_percentile` and `flow_percentile_status`: use
  approved daily-mean discharge normals from the new USGS Statistics API for
  the assigned gauge and Alaska date. Missing or invalid normals stay
  unavailable; no borrowing across stations or from an older snapshot.

The historical midpoint is the first reported date at or above half the
season's final published cumulative count. We checked daily totals against
those final counts for 2014–2026 for ADF&G location 40/run 420. A pilot
comparison of a recent-daily-shape analog against a rolling historical
midpoint on 2020–2026 did not consistently improve timing across forecast
dates, so the adaptive model is not exposed. Moon phase is also not a proxy
for passage or catch probability. Neither field changes regulations, safety
notices, or scoring.
