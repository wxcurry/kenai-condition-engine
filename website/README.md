# Kenai Peninsula Decision Engine

The standalone browser project for the Kenai Peninsula trip planner. The Phase 1
fishing pilot uses only the pinned Phase 0 synthetic records. This is a local
developer preview. No source data is fetched from external services.

## Local checks

Run `node --test` then `python3 -m http.server 8766 --bind 127.0.0.1` from
this folder. Open [the local preview](http://127.0.0.1:8766/). No account, install,
SDK or external feed is required. The fixture includes an intentional zero and two
observation dates. Use the scenario selector to check winter and failed-source states.

## Project handoff

- [Master plan](../../../.codex/worktrees/peninsula-plan/kenai-condition-engine/docs/design/peninsula-website/README.md)
- [Phase 0 evidence and remaining gates](../../../.codex/worktrees/peninsula-plan/kenai-condition-engine/docs/design/peninsula-website/phase-0.md)
- [First build specification](../../../.codex/worktrees/peninsula-plan/kenai-condition-engine/docs/design/peninsula-website/16-pilot.md)

These local links assume the sibling engine worktree on this Mac. Its branch is
`codex/peninsula-phase-0`. The portable plan path in the engine repo is
`docs/design/peninsula-website/`. Keep that as the single master copy.

For each of `summer`, `winter` and `outage`, run
`python -m kenai_engine.peninsula fixture summer` (substitute the scenario) in the
engine environment. Verify the printed directory with `python -m kenai_engine.peninsula
verify RELEASE`. Copy only its synthetic `web/v1/manifest.json` and
`web/v1/evidence.json` to `fixtures/SCENARIO/`. Run the tests before consuming.
The digest detects accidental mismatch, it does not establish publisher identity.

## Fishing pilot

Start with the four-hour Soldotna example. Compare trips keeps the requested
dates fixed when switching scenarios. Multi-day trips, other dates and activities
outside sport bank fishing show reference information only. The engine owns all
station states and trends. Travel time, accessibility, permission and current
conditions remain unverified. There is no reservation service.

The seven-day table starts at the requested date and never fills gaps. Open
`#station-40` or `#station-41` for station details. The directory maps locations
to named waters, without claiming a route or an entrance. Worth the drive uses
entered estimates only. It caps a same-day outing at the shorter of available
hours and the departure-to-return interval, then subtracts travel and buffer.
These are wall-clock estimates. Avoid overnight and clock-change trips.

The URL and link preview carry the example, destination, dates, hours and activity.
Other form values stay in browser history for Back and reload. Local saves and
downloads include private inputs in plain text. Use synthetic inputs only.
Delete saved trips on shared devices and remove downloaded files separately.

## Offline and recovery

Save on device writes one dated snapshot per action. Enable offline reader on
localhost to install the optional worker under the site path. It handles only
failed navigations to the planner root and index.html, serving a self-contained
reader for local copies. It never caches feeds or serves a fallback comparison.
A downloaded text brief works independently of browser storage. Clearing site
data removes the reader and saved trips. Neither method verifies current rules.

Check for changes revalidates the selected pair. Saved copies show differences
against the open station readings. Different scenarios are examples, not an
incident history. On corrupt input, keep the old brief and withhold the comparison.
Restore the last verified fixture pairs and matching pins together, rerun checks
and reload. Record the release reference for corrections without trip inputs.

## Moderated pilot checklist

- Ask a visitor to compare a fixed four-hour Soldotna outing. Have them explain
  why neither counter establishes catch odds or permission and identify the dates.
- Try a short deadline, a step-free requirement and two waters at one entrance.
  Confirm the visitor can identify missing checks and find the official sources.
- Switch to winter and outage. Distinguish unavailable counts from the summer zero.
- Save, enable offline reading, disconnect and reopen. Reconnect and compare a
  changed example. Confirm the visitor can identify the old copy and delete it.
- Repeat with keyboard, screen reader, zoom and constrained mobile connectivity.
  Stop release review on any mistaken permission, false access assurance or
  confusion between synthetic and current conditions. Retest after correction.
  No visitor data collection or connected feedback is enabled.

## Fixture verification

After copying all verified pairs, run `node scripts/pin.mjs` and review the
generated manifest fingerprints in src/pins.mjs. The reader rejects swapped
scenarios even if both files are internally consistent. Run `node --test`.
With the local server running and Playwright available to Node (optionally via
NODE_PATH), run `node scripts/browser.cjs` using installed Chrome. This optional
muted browser check requires no runtime dependency in the site.
