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

The URL carries the example, destination, dates, hours and activity. Starting town,
return deadline and access needs stay in browser history state for Back and reload.
Opening the URL in a new tab omits these fields. Use example inputs only.
Offline briefs, route maps, live data and verified access remain future work.

## Fixture verification

After copying all verified pairs, run `node scripts/pin.mjs` and review the
generated manifest fingerprints in src/pins.mjs. The reader rejects swapped
scenarios even if both files are internally consistent. Run `node --test`.
With the local server running and Playwright available to Node (optionally via
NODE_PATH), run `node scripts/browser.cjs` using installed Chrome. This optional
muted browser check requires no runtime dependency in the site.
