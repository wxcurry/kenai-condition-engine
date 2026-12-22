# Peninsula pilot contract and local operations

For P20 manual observations, use the [private arrival field log](arrival.md). Its database is separate from the release archive and excluded from all handoffs.

## Generate, verify and transfer

Use the engine checkout with its configured Python environment and repository root
as the working directory. Commands return a local path or a read-only result.

```sh
python -m kenai_engine.peninsula handoff
python -m kenai_engine.peninsula fixture advisory
python -m kenai_engine.peninsula collect
python -m kenai_engine.peninsula verify data/reports/peninsula/RELEASE_ID
python -m kenai_engine.peninsula reconcile ORIGIN LATER [LATER ...]
python -m kenai_engine.peninsula changes BEFORE AFTER
python -m kenai_engine.peninsula plan RELEASE < trip.json
python -m kenai_engine.peninsula personalize RELEASE < preferences.json
python -m kenai_engine.peninsula vacation RELEASE < vacation.json
python -m kenai_engine.peninsula.inspect_handoff STAGING TRUSTED_ID
```

Replace the release arguments with printed directories. The **handoff** command
generates and verifies summer, winter, outage and advisory examples from fixed
inputs. It stages their web files, a refresh example, schemas and pilot index in a
content-addressed directory under `data/reports/peninsula/handoff/`. It checks
the final bytes and refuses damaged copies. Only this output may go into the
`website/fixtures/` directory. Follow the [website integration checklist](website-handoff.md).

**Collect** runs the existing adapters, normalization and report build in an
isolated temporary database. The local research archive retains the normalized
report, exact issue clock, producer and config hashes, latest attempt receipts,
in-season daily count audit, prior-year samples and private benchmark. Original payloads leave with
the temporary database. This permits projection replay, not full parser replay.
Never serve the archive or copy real research examples into the website.

For a local inspection of one trusted capture, use the
[loopback snapshot preview](../../../website/README.md#local-snapshot-preview).
It replays a complete research release before rendering selected observations
in memory. Only the rendered page is served on the snapshot port.

## Local planner transport

The [planner server](../../../website/README.md#run-the-planner) runs on
loopback. It verifies the complete archive with `planning_inputs` before
installing one issue in memory. Responses use `Cache-Control: no-store`
and `X-Kenai-SHA256` over the original JSON bytes. The trusted local engine
and replay establish provenance. The response digest checks transport integrity.

| Same-origin endpoint | Behavior |
|---|---|
| GET `/api/v1/activities` | Directory 1.0.0. Return closure-filtered `items` (optional ISO `event_end` for a single verified dated event, never a booking guarantee), `wildlife` (reviewed agency cards) and optional `wildlife_history` (regional species, provider, seasons, current activity IDs and review deadline, empty when expired or withheld) from the replayed loopback catalog or hosted dated projection with [directory levels](10-itineraries.md#directory-levels). Accept no trip criteria. Return 503 on missing or mismatched snapshots |
| GET `/api/v1/readings` | Collect if needed. Envelope 1.0.0 carries `release`, `data`, `context`, `planning` and a nullable `delta` against the previous verified issue |
| POST `/api/v1/refresh` | Empty request. Recheck the same envelope, with a two-minute minimum between successful collections unless a dependency expires |
| POST `/api/v1/backup` | Local only. Same origin, size limit and release header as vacation. Accept a single-day trip request. Return `release` and a versioned `backup` decision with checks, deadline and nullable alternative from the [replayed pilot](10-itineraries.md#running-the-pilot). Recheck on reopen. Never cache private requests |
| POST `/api/v1/vacation` | Up to 8 KiB of [date criteria](calendar.md) and `X-Kenai-Release`. Return `release` and `vacation` for that exact active issue. Reject invalid or superseded requests |

No browser request is archived. Reject foreign hosts and cross-site API calls.
Accept top-level navigation to the planner from an external link. An unavailable
collection yields HTTP 503. Clear current results and retry after 30 seconds.
Restrict examples, manifests, benchmarks and frozen inputs to local tools.

## Compatibility

| Consumer | Change | Required action |
|---|---|---|
| Android and existing Pages v1 | No wire changes. Both counter fetches select the Alaska calendar and matching year | Retain existing URLs and date-only generated_at semantics |
| Existing pinned synthetic reader | Evidence schema 1.0.0 remains unchanged. Additional manifest descriptors identify context and planning | Keep existing pins until all companion files are validated. Old pins cannot verify regenerated releases |
| Context-aware synthetic reader | Context schema 1.0.0 has its own byte hash and length in manifest.context | Require both files and matching release, mode and time interval. Render warnings first |
| Phase 1 reader | Planning schema 1.0.0 adds conditions, calendar, trip presets and method status alongside context | Require the entire release. Reject mismatched identity, interval, mode or file digests |
| Earlier private releases | Missing companion versions preserve their original layout | Use the corresponding producer revision for historical replay. Never retrofit metadata or mix benchmark versions |

The local research projection stays on loopback. Only the separate hosted
export below may reach the private planner. All
payloads carry information-only semantics. The manifest identifies an immutable
release by its input digest. SHA-256 checks integrity.
It cannot establish publisher identity. Pin trusted manifests separately. Changes to producer code or config
may change IDs even if the comparison is identical.

Context contains dated access references, attempted and successful checks where
available, scoped matched orders, unresolved notices, weather evidence, observed
parser coverage and source failures. It deliberately excludes raw payloads,
internal error logs, private benchmark values and personal records. Source state
`ok` describes the adapter result. A skipped winter counter can have an empty
payload and no count audit. Use the series state for actual availability.
The check at a navigation pin is distinct from conditions on a fishing water.

Expire evidence by the earliest current dependency deadline, Alaska midnight,
report expiry or known upcoming alert transition. Preserve ambiguous times as
text for review. Never infer permission, access, safe travel or predictive skill.

## Local planning queries

Use private release directories from `fixture` or `collect` for RELEASE, BEFORE
and AFTER. The archive validator replays the original issue before every query.
A previous release without a planning version can still be verified with its
producer. It cannot supply Phase 1 queries. Do not rewrite older archives.

- **plan** reads the [trip request](trips.md) as JSON from standard input.
  **personalize** adds a single priority and optional round-trip limits.
  **vacation** accepts the [historical window request](calendar.md). The examples
  in those documents can be piped directly to the commands. These commands echo
  the request with the result. Use synthetic inputs and keep outputs private.
  They have a 64 KiB input limit and write no files.
- **changes** returns [saved-trip refresh events](changes.md) in issue order.
  For a reproducible example use the summer and advisory release directories.
  The advisory issue is one hour later, with unchanged station observations.
- **verify** checks the entire tree and prints only the original evidence shape.
  The checked companions are under `web/v1/`. The manifest retains the
  `peninsula-phase0-v1` evidence policy. The new files have independent versions.
- The [private scorecard](05-forecasts.md#private-m03-persistence-review) runs
  separately. The website receives method limits and no accuracy claims.
  Historical date comparisons use published series IDs provisionally. A
  qualified year in a three-day sample can still have incomplete seasonal data.

## Recovery and audit

- Store private releases only in an access-controlled location outside public
  artifacts. Keep the directory name, original bytes and matching code revision.
  Before a restore, copy the entire release to an empty private staging root.
  Run verify there, compare the original ID and ensure no unexpected files or
  links exist. Never repair a damaged historical issue with newly downloaded data.
- Validate synthetic fixtures in a temporary copy of `website/`, refresh pins
  there and compare with the prior known-good evidence. Roll back all files and
  matching reader pins together on failure. Keep the live workflow unchanged.
- Direct observation, retention rights, backup provider and scheduling remain
  independent decisions. No upload, notification or active collector is implied.

## Private benchmark review

One eligible station observation supplies the next complete in-season Alaska
day's persistence benchmark. Reconcile uses only verified later releases of the
same mode. Include all relevant subsequent captures. It looks up the exact
station, run and target date even after the station advances. Older examples
without audit data can compare only the displayed observation.

Repeated equal labels yield a single absolute error, including measured zero.
Different values mark a revision. A conflicting export, explicit gap or a
previously observed date disappearing inside a later series requires review.
No error is awarded for revised, missing or disputed labels. Omission alone
cannot prove a withdrawal. A total feed outage provides no new evidence.
No eligible target produces an empty result. Synthetic errors cannot promote a
model. Keep all benchmark outputs private.

## Phase 1 reference data

Historical station requests are separate from current-season audits. Each request
selects run 420 at one counter and the four prior Alaska calendar years. Hold
the entire affected sample on an unexpected year, conflicting duplicate, invalid
row or wrong series. A failure at one counter leaves the other available. Store
the fetch instant, payload digest and normalized days privately. A matching
series ID alone cannot establish year-to-year method consistency.

The navigation layer accepts only the ten registered facility pins. A pin has
no meaning for entrance routing, current access, regulatory boundaries or the
availability of parking. Soldotna and Kasilof stage readings carry a gauge ID,
observation time and separate expiry capped at six hours after observation.
Hide expired values even if the rest of the release is still current. Use the
dated high and low predictions only at Kenai City Pier, relative to MLLW.
A null pier block means no checked prediction is available. Do not transfer
the timing to Kasilof or upriver, or use either layer to infer safe passage.

## Hosted planner export 2.0.0

The HTTPS planner accepts only the hosted `public` envelope. Loopback retains
the 1.0.0 `local_research` envelope. Pages and Android v1 have no migration.
These formats coexist. Do not convert archived responses between modes.

`python -m kenai_engine.peninsula.public OUTPUT` uses the [approved source
subset](phase-0.md#r04--hosted-planner-publication-scope) in a disposable
workspace. It verifies the archive twice and builds a field-limited release.
The single KV value contains browser readings, issue and deadline timestamps
in epoch seconds, and server-only historical counts indexed by station and
date. The browser receives the readings alone. A null order check means
unavailable. A current emergency-order receipt and a successful Northern Kenai
regional review are both required for water checks. Expose the reviewed water IDs,
timestamps, unresolved counts and agency links. Keep fishing permission unverified.
NWS alerts and USGS historical discharge are collected for checks. The export
includes source health and alert references without bulletin bodies, regulation
text or historical discharge values. A missing day stays missing. No private saved inputs enter
the publication job. Omit optional pier events and remove gauge values when
they would shorten coverage within 75 minutes of issue. Keep later events
and the original report deadline. The first included gauge, pier, report or Alaska midnight
deadline withdraws the comparison.

The hosted `reviewed_notices` collection carries references classified as
`active`, `unresolved`, `pending`, `information` or `reviewed`. Older issues can
omit the classification list. Only pending advisories support species filtering.
The hourly collector checks the reviewed ADF&G release, state proposal,
draft regulation, adoption meeting materials and Kenai rulebook. A changed
or unavailable reference, a new unreviewed order, or the January 19, 2027
meeting deadline requires review. Verify the filed text, effective date and
scope before revising fingerprints or dispositions. An expired listing does
not establish adoption. Android and private research retain their original
conservative review state.

The hourly publisher runs on main with read-only repository permission
and one dedicated upload credential. Set the repository variable
`KENAI_PLANNER_ENABLED` to `false` to pause. The separate upload Worker
validates the pair before writing one current value. The job then sends
authenticated HEAD requests to the same URL with the quoted SHA-256 of
the uploaded bytes in `If-Match`. A 204 confirms a current matching digest.
A 412 means a different value. A 503 means missing, expired or damaged data.
The check returns no readings. Retry reads for up to 100 seconds of backoff,
never write again to repair a delayed read. KV propagation can
temporarily expose an earlier valid pair. Every comparison must specify its
own release ID. Reject mismatches and refresh. Keep the previous pair for
operator review only until its original deadline. Never reinstate a stale
pair or roll back a known restriction. To restore service after a failure,
rerun the workflow with a new verified issue.
