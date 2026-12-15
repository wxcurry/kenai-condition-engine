# P12 · Historical sockeye calendar

Read the calendar alongside the same release of [station evidence](contract.md).
Join by `station_id` and `run_id`. Preserve the issue date, source, expiry,
synthetic or local research label, and method limitation. The pilot groups
agency observations by station and run. Cross-year method consistency still
needs independent review before public use.

## Reading the calendar

- `latest_observations` compares dates. `latest_shared_day` can be earlier
  or null. A shared date offers no evidence of relative catch rates.
- Each station has one row per Alaska day in its configured monitoring window.
  Keep the source state visible for unavailable observations. Gaps, future
  dates and unavailable readings carry null counts. A measured zero is valid.
  Cumulative passage starts at the first monitored day and stops at the first gap.
- `observed_trend` needs six consecutive daily counts ending on that station's
  last observation. Kenai uses the producer's trend relative to the preceding
  three-day total. Above 120% is rising, below 80% is fading, otherwise steady.
  A zero base or missing classification withholds direction. Kasilof shows
  measured totals only.
- `history` samples the same month and day in the four years before issue.
  Null history means no samples. One or two samples yield coverage details
  only. Three or four support minimum, median and maximum. For a current
  count, the percentile is `100 × (lower + 0.5 × tied) / sample_size`,
  rounded to one decimal place.
- Whole-season totals, first 10%, 50% and 90% crossing dates and first peak
  require every monitored day in a prior year and a positive total. Inspect
  `excluded_seasons` for incomplete or zero-total years.
- Keep the seven full Alaska days after issue empty. `off_season` describes
  monitoring, and `unapproved` means there is no approved forecast. Always
  check access, weather and rules separately.

## Comparing vacation dates

For a fixed trip set the length equal to the inclusive date range. A wider
range tests every contiguous start one day apart. The request accepts up to
62 days in the issue year or next year within one calendar year, trips of
1–31 days and unique unavailable dates inside that range.

```json
{
  "start": "2027-07-13",
  "end": "2027-07-19",
  "length_days": 3,
  "minimum_count": 100,
  "minimum_days": 2,
  "unavailable": ["2027-07-14"]
}
```

In this example a historical match requires at least two available days with
at least 100 fish per station day. July 14 stays reserved. A candidate with
too few available days is unavailable. Any required day outside monitoring
makes the window off season. Keep stations separate.

A prior year contributes only when every required day in that window has a
count. This narrower test measures window coverage independently of annual
milestones. A null year is excluded. Zero means a measured failure to meet
the daily threshold. Display matched and complete years together. The
fraction stays null under three complete years. Check which years contributed
before comparing shifts. Keep this historical frequency separate from future
passage, catch odds, and any recommendation to book.
