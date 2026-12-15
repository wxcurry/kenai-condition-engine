# Saved brief refresh · P13 and P16

`compare_releases(before, before_context, after, after_context)` accepts two
complete [evidence and context pairs](contract.md) and returns a `ChangeSet`
version 1.0.0. Verify each release first. The evidence file has no release ID,
so timestamps alone cannot establish that the two files belong together.
Use only synthetic pairs in the website pilot.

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

This compares projected evidence, including the latest station readings.
Historical revisions outside those readings, route closures, prices and
changes to user preferences require separate evidence. The function has
no storage, notification channel, delivery promise or automatic trip edits.
