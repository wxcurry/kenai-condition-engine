# Phase 0 contract and local operations

## Generate, verify and transfer

Use the engine checkout with its configured Python environment and repository root
as the working directory. Commands return a local path or a read-only result.

```sh
python -m kenai_engine.peninsula handoff
python -m kenai_engine.peninsula fixture advisory
python -m kenai_engine.peninsula collect
python -m kenai_engine.peninsula verify data/reports/peninsula/RELEASE_ID
python -m kenai_engine.peninsula reconcile ORIGIN LATER [LATER ...]
```

Replace the release arguments with printed directories. The **handoff** command
generates and verifies summer, winter, outage and advisory examples from fixed
inputs. It stages only their web files and evidence/context JSON Schemas in a
content-addressed directory under `data/reports/peninsula/handoff/`. It checks
the final bytes and refuses damaged copies. Only this output may go into the
website checkout. Follow the [website integration checklist](website-handoff.md).

**Collect** runs the existing adapters, normalization and report build in an
isolated temporary database. The local research archive retains the normalized
report, exact issue clock, producer and config hashes, latest attempt receipts,
in-season daily count audit and private benchmark. Original payloads leave with
the temporary database. This permits projection replay, not full parser replay.
Never serve the archive or copy real research examples into the website.

## Compatibility

| Consumer | Change | Required action |
|---|---|---|
| Android and existing Pages v1 | No wire changes. Both counter fetches select the Alaska calendar and matching year | Retain existing URLs and date-only generated_at semantics |
| Existing pinned synthetic reader | Evidence schema 1.0.0 remains unchanged. New manifests add a context descriptor | Keep existing pins until the companion file is validated. Old pins cannot verify regenerated releases |
| Context-aware synthetic reader | Context schema 1.0.0 has its own byte hash and length in manifest.context | Require both files and matching release, mode and time interval. Render warnings first |
| Earlier private releases | Without a context version they retain the original file layout | Use the corresponding producer revision for historical replay. Never retrofit metadata or mix benchmark versions |

The public-facing projection has no approved live distribution path. Both
payloads carry information-only semantics. The manifest identifies an immutable
release by its input digest. SHA-256 detects damaged bytes, not an untrusted
publisher. Pin trusted manifests separately. Changes to producer code or config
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

## Recovery and audit

- Store private releases only in an access-controlled location outside public
  artifacts. Keep the directory name, original bytes and matching code revision.
  Before a restore, copy the entire release to an empty private staging root.
  Run verify there, compare the original ID and ensure no unexpected files or
  links exist. Never repair a damaged historical issue with newly downloaded data.
- Validate synthetic fixtures in a temporary consumer checkout, refresh pins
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
