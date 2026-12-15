# P11 and P21 · Worth the Drive

`plan_trip(request, evidence, context)` in `kenai_engine.peninsula.trips` evaluates
a private, single-day schedule against one verified release. Its result echoes
the request. Keep inputs and results off public URLs, logs, analytics and shared
archives. The website may show an engine preset only when the assumptions match.
The three Soldotna presets span two, four and eight hours. Only synthetic
examples include fictional times, costs and buffers. They illustrate the form.

The browser keeps quick estimates separate from per-river estimates. In the
time strip choose **Estimate each river separately** to use independent time
and cost ranges, outbound minutes and traveler exclusions. The browser handles
these inputs locally and compares its arithmetic with engine presets in tests.
Only the private engine request supports unavailable intervals and subtotals.
Saved copies retain assumptions for the selected routes. A shared link omits them.

## Request example

```json
{
  "start": "2026-07-17",
  "destination": "both",
  "origin": "Soldotna",
  "activity": "bank",
  "departure": "12:00",
  "deadline": "16:00",
  "hours": 4,
  "minimum": 90,
  "budget_cents": 3000,
  "estimates": [
    {"station_id": "40", "travel_minutes": 60, "cost_cents": 2500},
    {"station_id": "41", "travel_minutes": 110, "cost_cents": 3400}
  ]
}
```

This fictional example leaves 180 minutes on the Kenai option. The Kasilof
estimate exceeds the party budget. Neither option has verified permission.
A missing estimate for one river stays missing even if the other has one.

## Input and display rules

- Require `start` as an Alaska date. Omit blank optional controls. Default
  choices are both rivers, sport bank fishing for sockeye and four hours.
  Other activities are unsupported. `access` requests a step-free route,
  short walk or toilets. No route or amenity has a verified match.
- Use same-day Alaska times in 24-hour HH:MM. Skip schedule arithmetic for
  multi-day requests. The earlier of the return deadline or departure plus
  available hours limits the outing. Elapsed minutes include clock changes.
  Repeated or nonexistent local times need a new choice.
- Enter one total round-trip `travel_minutes` per station, including both
  drives, parking, walks, setup, packing and delays. For a range, add
  `travel_max_minutes`. `usable_minutes` uses the longer trip and
  `possible_minutes` the shorter trip. These estimates never rank rivers.
- To show a clock window, supply fixed `before_fishing_minutes`, including
  outbound buffers. The rest of each total covers packing and return.
  `unavailable_at_water` accepts local `start` and `end` intervals. Exclude
  those times, then test the longest continuous window against `minimum`
  fishing minutes. An earlier window wins equal durations.
- Enter whole USD cents for all travelers combined. `cost_cents` is the
  estimated total unless `cost_max_cents` supplies an upper bound or
  `cost_incomplete` marks a known subtotal. A subtotal over budget blocks
  the trip. A range crossing the cap requires confirmation.
- `blocked_by` records a traveler exclusion for road, access, rules,
  weather or cancellation. No automated closure or routing service is
  connected. Generic and species-specific notices require scope review.
- Show blockers and priority notices first. Keep `planning_only`,
  `needs_verification`, `unavailable` and `blocked` distinct. Show
  `checks` and `fallback` even if one estimate fits. No confirmed alternate
  exists until access, rules and travel can be checked independently.
  Preserve the release expiry and suppress current guidance on stale copies.

## P21 · Personal comparisons

Run `python -m kenai_engine.peninsula personalize RELEASE` with one private
JSON request on stdin. This uses the same release checks as `plan`. Its distinct
request and decision models leave the archived P11 presets unchanged. The
browser performs the same range arithmetic locally for its supported fields.

| Optional field | Meaning |
|---|---|
| `priority` | Compare one of `travel`, `time`, `cost` or `quiet`. Omit for side-by-side estimates only. |
| `preferred_travel_minutes` | Desired round-trip total including overhead. A longer trip gets a note. |
| `max_travel_minutes` | Hard round-trip limit. Block if even the shortest estimate exceeds it. Verify if uncertain. Must cover any preferred total. |
| `quiet_extra_minutes` | Extra round-trip minutes acceptable for a quieter site. Only valid with `quiet`. Never increases the maximum or return deadline. |

For example, run the following private comparison with the summer fixture.

```json
{
  "start": "2026-07-17", "origin": "Soldotna", "hours": 4,
  "departure": "12:00", "deadline": "16:00", "minimum": 45,
  "priority": "quiet", "preferred_travel_minutes": 80,
  "max_travel_minutes": 160, "quiet_extra_minutes": 45,
  "estimates": [
    {"station_id": "40", "travel_minutes": 50, "travel_max_minutes": 70},
    {"station_id": "41", "travel_minutes": 100, "travel_max_minutes": 120}
  ]
}
```

The extra travel ranges from 30 to 70 minutes. The allowance of 45 minutes
falls inside this range, so `quiet_allowance` is `uncertain`. No evidence
identifies a quieter site. P20 field logs stay isolated.

- A comparison needs both routes, one origin, one date, a supported activity,
  no known blocker and both intervals for the requested measure. Keep unresolved
  limits, notices and verification checks visible. No automatic fallback to
  another priority and no weighted ranking.
- `gap_min` and `gap_max` bound the absolute difference in minutes or party
  cents. Touching or overlapping ranges include zero. A partial cost lacks a
  comparable upper bound. Fishing time uses continuous usable minutes.
- `lower_station_id` identifies the numerically lower interval only for
  disjoint ranges. More time fishing favors the higher interval. For `quiet`,
  the interval measures travel alone. Crowd evidence remains unavailable.
  No comparison establishes permission, access, catch odds or a trip verdict.
