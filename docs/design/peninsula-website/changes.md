# Saved brief refresh · P13 and P16

`compare_releases(before, before_context, after, after_context)` accepts two
complete [evidence and context pairs](contract.md) and returns a `ChangeSet`
version 1.0.0. Verify each release first. The evidence file has no release ID,
so timestamps alone cannot establish that the two files belong together.
The loopback planner compares consecutive verified research releases in memory.
After a restart or for older saves, show current notices and request manual review.

The output carries both release IDs, issue times and exclusive expiry times.
The previous pair may have expired. A later issue must be in the same mode.
Repeated reads of the same release return no events. Conflicting IDs at one
instant, reversed issues and inconsistent scopes raise an error. Keep the
dated copy on failure and reload a complete release before comparing again.

## Reading a change list

- Match both IDs against the saved and replacement manifests before rendering.
  Show the latest notices even if the change list is empty. Test expiry again
  against the reader's clock on reopen because the comparison uses issue time.
- Render the events in order. Each includes a reason code, a plain-language
  action and a deterministic event ID. Keep regional events visible. For scoped
  events match station and run together, place IDs, exact place and water
  pairs, or source IDs. Resolve details and official links from the checked
  releases. Events omit raw messages, URLs, coordinates and trip inputs.
- A revision changes the displayed daily value for the same station day.
  A new day can have the same count. An older day, a missing reading or a
  failed check needs separate review. No count event establishes catch odds.
- The comparison groups related changes and ignores repeated fetch times,
  reordered rows and duplicate notices. A changed order under an existing URL
  can still trigger review. A missing order never establishes a reopening.
  Deduplicate by event ID within the saved comparison, then start fresh when
  the reader accepts a new baseline. Never silently replace a reservation.

The local reader restores a versioned trip request and place/water pair.
It checks the saved fields against the form and the IDs against the verified
directory, then requests the latest readings. It never
restores advisory text as current evidence. If no water was chosen, retain
all water changes for that place. Earlier text-only copies keep the full
change list. Saving edits creates another dated copy.

Reopening a saved trip repeats the applicable change actions above the planner.
Station actions name the river, station and run. Water actions name the selected
location and affected waters. Source changes identify the feeds to inspect.
A duplicate event ID or mismatched station and run invalidates the incoming
live comparison. Unavailable or invalid expiry dates are treated as expired.

The CLI and exported refresh example also supply the two validated planning
companions via `plans=(before_plan, after_plan)`. This adds gauge readings
and coverage by source, pier tide changes by source and historical range
changes by station and run. New fetch times alone produce no event. A changed
percentile caused only by the latest daily reading stays a count event.
Keep a stage change at its gauge and tide changes at Kenai City Pier.

The comparison cannot detect a historical revision that leaves projected
summaries unchanged. Route closures, prices and changes to user preferences
require separate evidence. No events are sent or stored. No trip is edited.
