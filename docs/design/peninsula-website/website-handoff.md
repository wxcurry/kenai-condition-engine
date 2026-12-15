# Website handoff · Phase 0 to the fishing pilot

## First change in kenai-peninsula-website

Keep the existing trip selector, budgets, saved briefs and offline reader. Extend
the pinned synthetic reader to load one more file and exercise a fourth scenario.
All examples are informational, even if an agency link works. Never connect the
website directly to the private research archive.

1. From the engine checkout on `codex/peninsula-phase-0`, in the configured
   environment, run `python -m kenai_engine.peninsula handoff`. The printed
   directory contains only synthetic web examples and two JSON Schemas.
   Read [the contract](contract.md) before importing. Keep the existing pins and
   fixtures in Git until the replacement passes the complete test suite.
2. Copy each scenario directory into website `fixtures/`. Each has
   `manifest.json`, `evidence.json` and `context.json`. The two schema files at
   the root document the payloads. Copy no private input, benchmark or database.
3. In `scripts/pin.mjs` add `advisory`. Validate all four examples before writing
   pins. Preserve the existing manifest pin scheme. Verify both files against
   the same manifest, including bytes, SHA-256, synthetic mode, schema, exact
   file names and release identity. The context release ID must match the manifest.
   Compare timestamp instants, allowing Z and +00:00. Both payloads must share
   issue and expiry times. Never trust an unpinned manifest on the client.
4. In `src/contract.mjs` and the loading path, fetch the two files as one result.
   Reject missing, mixed, incompatible, stale-request or malformed responses.
   Validate the context counts against the evidence and the water IDs against
   each place. Do not silently fall back to the two-file reader on a failure.
   Preserve the prior saved brief as a dated copy, withhold the new comparison,
   and show an actionable error. Keep rejecting local_research.
5. Add the advisory choice to the selector, route allowlist and browser history.
   Apply the same behavior to keyboard, back, saved-trip and share flows. Run
   `node scripts/pin.mjs`, then `node --test` and the muted browser suite against
   localhost. Commit scripts, fixtures, pins, UI and tests together after review.

## What to display

| Engine evidence | Browser responsibility |
|---|---|
| Priority notices, alerts, source warnings and emergency orders | Put relevant cautions above the trip result. Preserve official links and effective times. Render plain text and allow only reviewed HTTPS destinations |
| Unresolved orders and reviewed regional notices | Separate unmatched scope from a water match. A count of zero is never permission |
| Water checks and point checks | Resolve exact place and water ID. Show failed, incomplete or absent checks, including any retained notices. Never transfer a facility's rules to another destination |
| Sources | Show transport status separately from report freshness and export audit. A null audit or missing timestamp conveys no verification |
| Access references | Attribute the dated Soldotna guide and map. Distinguish documented features from open facilities and step-free access |
| Comparisons and dates | Keep station counts at their actual dates. The same run code can appear on both rivers. Never convert counts into catch probability or a river winner |
| Offline and print | Repeat the example label, source dates, cautions and reconfirmation steps. Do not cache private research, infer freshness on reconnect or add personal data to share URLs |

## Acceptance cases

- Summer has two different observation dates and a measured zero on the Kasilof.
  Winter has two inactive series. Outage suppresses only the failed series.
- Advisory contains a weather warning, a pending order with unresolved boundaries
  and an incomplete Soldotna Creek Park point check. The comparison cannot
  override any of them. A changed notice with identical fish counts must still
  appear in the saved-trip difference view.
- Swap context files, remove a notice, change a release ID, fail a fetch or
  respond out of sequence. The damaged result never becomes current. Repeat in
  narrow and desktop layouts, with keyboard navigation, print and offline reopen.
- Record voluntary pilot results for the restricted four-hour Soldotna journey.
  Test whether participants can explain the main uncertainty and find a backup.
  No live source, personal reports, accounts, checkout or publication in this step.

## Later decisions

Agree on deployment ownership, refresh and rollback, data rights and storage
before live integration. Obtain current site evidence and reviewed rule coverage.
When travel times or forecast outputs become available, consume the engine's
dated outputs separately from user-entered estimates. Confirm time-zone and
overnight behavior before dropping the same-day restriction. No browser scoring.
