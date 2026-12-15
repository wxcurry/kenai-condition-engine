# 02 · What to keep and what must change

## Baseline and ownership

The reference is the fetched main snapshot `091b367`, including the source changes in `91c610d` and `cfa124c`. This describes code and generated examples, not a check of the live deployment. Refresh the comparison before implementation. Preserve the current Python package, Pydantic contracts, SQLite, static publication and existing consumers for the first proof.

The [architecture standards](../../../.codex/standards/engine-architecture-standards.md) put environmental interpretation in this engine and assign frontend rendering to Kenai Pulse. This repository already serves web readers. **Resolve ownership before building the new website.** The recommended boundary is a separately owned public website consuming engine artifacts, with the existing dashboard and reader maintained through transition. An alternative is an explicitly approved expansion of the existing static site here. Compare code ownership, hosting prefix, preview effort, rollback, UI sharing and Android coupling. Record the chosen boundary and update the standard before implementation. Neither choice requires users to install an app.

| Code line | Reusable work | Treatment |
|---|---|---|
| Main at `091b367` | Report builder, local weather and notices, reader, dashboard, flow normals, Kasilof context and Pages publication | Baseline for parity fixtures and implementation |
| `codex/repair-healthcheck-issues` at `17a3e69` | Different presentation, map work, delivery verification and schedule | Review small changes independently. Do not replace main's reader, context or cadence wholesale. Preserve uncommitted work |
| `codex/dashboard-trip-planning` at `368b82b` | Trip dashboard ancestry already present on main | Check ancestry and reuse main. Avoid a second integration |
| `codex/publish-recovery` at `f174a31` | Regenerate after publication races | Compare to current workflow, rerun conflict tests and port only needed behavior |
| `codex/migration-forecast` at `f48aa30` | Experimental passage, movement, effort, archive, verification and governance | Reproduce locally against pinned evidence. Adopt separable modules after review. Keep unavailable outputs null |

## Migration inventory

Paths below are relative to `src/kenai_engine/` unless marked otherwise. Proposed module names describe responsibilities. They do not require separate servers, SDKs or databases.

| Current source | Concrete change | Parity or acceptance test |
|---|---|---|
| `cli.py`, `config.py` | Split collection groups by cadence, scope and cost. Accept a frozen build time, config revision and input manifest for replay. Keep `run-daily` working | Identical inputs produce identical facts. A failing optional group cannot erase Kenai data |
| `sources/`, `storage/raw_snapshots.py`, `db.py` | Persist receipt time, source event time, response digest, revisions, parser version, units, use rights and attempts. Create a durable archive before depending on cross-run history | A revised count changes today's view without changing yesterday's issued forecast |
| `sources/usgs.py`, `report_context.py` | Preserve station-specific observations, signed changes and daily normals. Add dated station-to-reach relationships and independent health by parameter | A fresh temperature never refreshes stale stage. An upstream gauge stays labeled |
| `sources/adfg_fish_counts.py`, `seasonal_sources.py` | Version monitoring calendars and method changes by series. Add scoped seasonal readiness, historical distributions and gap checks | Outside a sampling window is distinct from closed, zero or failed |
| `peninsula_context.py`, `sources/kasilof.py` | Move fixed midpoint references to versioned, reproducible annual inputs. Generalize independent Kasilof receipts and monitoring with its own health, station and rules review | Kenai outages do not blank Kasilof. Kasilof has no inherited Kenai score |
| `sources/nws.py`, `sources/spot_weather.py` | Separate point alerts, observations, forecast periods and marine zones. Preserve spot attempts and unmatched regional hazards | A successful empty alert check differs from a failed request |
| `sources/noaa_tides.py` | Parameterize by validated station, event type, datum and authorized geographic use. Preserve existing pier context | A Homer request cannot silently return Kenai tides |
| `public_access.py`, `spatial.py`, `data/config/spatial_catalog.json`, `spot_rules.py` | Crosswalk multiple existing identifiers. Introduce dated public facilities, entrances, reachable waters and evidence for each amenity | The Pillars remains a launch. Izaak Walton offers distinct water choices |
| `baseline_regulations.py`, `sources/regional_orders.py`, `sources/adfg_emergency_orders.py` | Add annual review packages, coverage by fishery and region, changed-document queue and effective interval handling | Unknown orders block affected recommendations. A new year inherits no expired determination |
| `report_builder.py` and `scoring.py` | Preserve `build_condition_report` → `score_conditions` as production v1 behavior. Audit four reach score keys, five species, per-location bank and boat adjustments, input scope and regulatory overrides before reuse | Snapshot v1 values and reasons. Never transfer a generic score to an unsupported fishery |
| `prediction.py` and `fishing_conditions.py` | Inventory prototype and alternative scoring functions. The spot-window prototype can start at 55. Do not expose this as a forecast. Retain tested utilities only after comparing definitions | Trace every web output to one owner. Fail fixtures that substitute placeholder scores |
| `models.py`, `delivery.py`, `reader_report.py` | Add independent web projection models and strict non-mutating validation. Keep `v1/latest.json`, `v1/report.html` and `v1/run-history.json` | Old and current client fixtures render even with the new projection disabled |
| `run_history.py` | Keep its six-run comparison window. Add independent long-lived receipts for model testing and corrections | Duplicate observations never become multiple fresh samples |
| `data/public/index.html` and `assets/` under `data/public/` | Preserve list, map, local saved-run inspection, charts and water-specific reader. Inventory reusable patterns after ownership decision | Deep links, keyboard use, no tiles and historical files continue working |
| `.github/workflows/publish-live-report.yml` | Add artifact integrity, expected-revision check, bounded regeneration, public receipt check and independent rollback | Inject concurrent changes, stale cache, missing shard and partial upload |

## Current limits worth designing around

- The reference v1 example has 16 locations including ten facility entries. Six fishery coverage records include five monitored series and one context-only Kasilof series. This is a seeded directory, not complete Peninsula coverage.
- The workflow at this baseline schedules at minute 17 every third UTC hour. It runs `run-daily`, commits generated public data and deploys the Pages artifact. Branch-specific daily and receipt behavior must not be assumed present on main. This cadence cannot support minute-level parking or immediate warning promises.
- Existing v1 source limits include three hours for NWS and six for USGS observations. V1 `generated_at` is date-formatted. An exact issue time for new web products must come from the build itself. Do not infer it from midnight, a commit date or an expiry.
- `cli.validate` can regenerate a missing or invalid local report. Keep the convenience command distinct from a read-only publication gate that fails on damaged bytes.
- The current workflow commits selected outputs. A successful temporary runner with a SQLite file does not establish durable storage. Measure what survives across two cold executions and a recovery before accepting any longitudinal claim.
- Existing source coverage, seasonal windows and historical midpoint ranges describe observations. The last historical midpoint cannot predict a beach arrival, and a moon phase earns no points.

## Migration order and exit

1. Capture fixtures from a clean main checkout for winter, summer, an expired notice, a changed order, missing weather and a Kasilof-only outage. Pin build clock and branch revision. Use synthetic fixtures where archives lack evidence and label them.
2. Generate a parity report for current JSON, human reader, dashboard and existing client expectations. Resolve scope differences in an ownership decision. Keep app-side math out of the website.
3. Build a read-only adapter translating approved v1 values plus explicit unavailable reasons. Introduce richer engine fields from the same frozen build. Avoid reparsing HTML or generating independent scores in JavaScript.
4. Run both projections in parallel against identical sources. Diff every shared value and warning. Review and explain discrepancies before enabling a new consumer.
5. Migrate one journey at a time behind a switch. Keep a direct old-reader link and the previous compatible artifacts. Retire a legacy surface only after dependency inventory, approved notice period, traffic review and rollback rehearsal.

Follow the [schema standards](../../../.codex/standards/schema-contract-standards.md) and [delivery documentation](../production_delivery.md). For each approved change, update the owning documentation, example, parser fixtures, CLI help, consumer test and failure playbook in the same change.
