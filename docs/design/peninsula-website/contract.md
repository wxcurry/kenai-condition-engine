# Phase 0 contract and local operations

From a configured engine checkout, run the following locally.

```sh
python -m kenai_engine.peninsula fixture summer
python -m kenai_engine.peninsula fixture outage
python -m kenai_engine.peninsula fixture winter
python -m kenai_engine.peninsula collect
python -m kenai_engine.peninsula verify data/reports/peninsula/RELEASE_ID
```

Each build prints its release directory. Use that path in place of the example.
Fixtures have frozen clocks and synthetic receipts. Collection runs current sources
with a fresh temporary database and private output directories. No Pages changes
or scheduler edits are required. Archive only the normalized v1 snapshot, producer
and source hashes, attempt states and exact issue instant. Raw payloads leave with
the temporary database. This enables projection replay, not original parser replay.

- Keep input.json and shadow.json private. Never serve an archive directory.
- Only the three synthetic web/v1 pairs can be copied into website fixtures.
  Verify the release first. Use node --test in the website checkout.
- A manifest references exactly evidence.json. Verify length and SHA-256 over bytes.
  Release ID is the canonical private input digest. Schema and policy are independent
  of Android's existing v1. Hashes detect damaged files, not untrusted publishers.
- The verifier is read-only. It reconstructs output from the pinned issue time and
  frozen report using the checked-out implementation. Preserve the associated code
  revision for restores. Test by copying the entire release directory with its name
  intact and verifying it in a separate location.
- Local research includes dated observations only. It cannot authorize fishing,
  rank rivers, represent all official alerts, infer catches or establish safe access.
  The website currently rejects local research mode. Do not deploy.
- A stale or missing observation never becomes a zero. The consumer may show a
  synthetic expired fixture only with a persistent example label. Any live reader
  will require full notice handling, source rights, version and expiry enforcement.
- Existing Android consumption of v1/latest.json and the engine Pages reader stay
  unchanged. The CLI returns its in-memory report to preserve the precise timestamp.
  The new archive must stay outside the public artifact.
