# 08 · Voluntary reports, saved trips and alerts

## C1 · Build evidence for actual catch rates

Official counters cannot tell us what happened to two people fishing a particular beach for two hours. Capture comparable effort without revealing a fishing hole. A static site can show an example form and a printable trip log. Accept submissions only after an approved private write path, consent, moderation coverage and deletion process exist.

### Phase 1 local rehearsal

The handoff includes `practice-log.schema.json` for an example or printable log.
Use fictional records only. Require `mode=synthetic`, broad river, sockeye and
one method. A cancellation has no durations or catch totals. A fished example
includes offset-aware start and end times, one active duration in whole minutes
per angler or net, and fish landed including zero. Kept fish are optional.
Check elapsed time and retained counts as well as the structural schema.

The private `kenai_engine.peninsula.effort` rehearsal applies corrections in
availability order, counts a retry once, excludes unapproved or nonconsenting
examples and removes withdrawn entries from subsequent calculations. It pools
landed fish over active hours within the same river and method. Tests cover
clock changes, cancellations, explicit zeros, separate net-hours and withdrawal.
No log, receipt, review decision or rate is bundled. There is no submission
route or persistent deletion service. The following flow requires approval.

### Submission flow

1. Offer “How did it go?” from the saved trip or a blank form. Explain what contributes to community summaries and separate optional research use, follow-up and notification consent. A person can decline without losing saved plans.
2. Select an approved broad reach or beach, activity, target species, Alaska date and approximate start and end, method, active participants or nets and effort. Allow “didn't fish” and a cancellation reason. A canceled trip contributes no zero-catch effort.
3. Ask for catch including an explicit zero, optional retained quantity, crowd category, conditions, experience rating and whether the plan helped. Define the counted outcome for each study. Avoid free text, identifying images and exact coordinates in the pilot.
4. Review the totals, privacy treatment, consent selections and correction process. Validate end after start, nonnegative integer counts, retained no greater than caught, effort units, breaks, overnight dates and impossible future values. Unusual values require review.
5. Persist a single submission with idempotency key. Return a receipt and protected edit or withdrawal mechanism. A failed request remains visibly unsent. Offline retry needs explicit consent, bounded lifetime and a visible delete action.

| Example | Correct denominator |
|---|---|
| Two anglers, one fishes 90 minutes and one 30 minutes | Two angler-hours |
| One net active 120 minutes, shared by two people | Two net-hours for that defined study |
| A party with six catches over three angler-hours plus a verified zero over three hours | Six catches divided by six hours, or one per angler-hour |
| Unknown duration, duplicate report or canceled trip | Exclude from effort modeling and count the exclusion reason |

Keep active fishing time separate from travel, waiting and processing. Record whether a limit ended effort early when voluntarily supplied. A trip-level average is different from a pooled rate. Publish the denominator and a plain-language explanation.

### Quality and privacy workflow

- State transitions are received, pending checks, needs review, approved for specified uses, excluded, corrected or withdrawn. Store who acted, why, when and which aggregate is affected. Never give submissions power to change regulations or official alerts.
- Check retries, approximate duplicate party submissions, incompatible units, implausible values, sudden submissions from one source and promotional manipulation. Use minimal privacy-reviewed anti-abuse signals. No covert location collection. Allow appeal.
- Separate unverified community reports, moderator-checked records, manager observations and independent survey evidence. A reviewed form still has sampling bias. Compare self-reports with consented structured sampling across quiet days, unsuccessful sessions, methods and skill groups.
- Publish delayed broad aggregates only after a privacy review. Test an initial minimum of ten distinct contributing parties across at least three dates, a publication delay and no dominant contributor. These are proposal values. If independence cannot be established or differencing could reveal a person, suppress or enlarge the cell.
- Use fixed release buckets, suppress complementary totals that reveal sparse cells and exclude sensitive locations. A public crowd pulse needs its own policy and cannot expose recent catches.
- Define an approved retention schedule for raw, contact, aggregate, audit and backup data before collecting. Test withdrawal propagation through derived features, training eligibility, queued alerts and recoveries. State what de-identified published analyses can no longer be linked back to a report.

## C2 · Saved trips and changes

Use local browser storage first. Show “saved on this device,” storage availability and export options. Keep a versioned reference to public evidence and user edits. Never assume storage persists in private browsing. Resolve renamed IDs, retired places, deleted schedules and migrated preferences on reopen.

On refresh compare affected rules, forecasts, facilities, times, prices and missing evidence with the last saved version. Show a compact change list with the original and new timestamps. Preserve manually locked reservations. Invalid legs stay visible with a repair action. Require confirmation before replacing the plan. Optional cross-device accounts need a separate approval and data export/delete path.

## C3 · Watches and meaningful alerts

Begin with in-page changes and user-created calendar reminders. Add opt-in email or web notifications only after provider, platform, costs, consent and delivery limitations are reviewed. A website must remain useful without notification permission.

| Watch | Trigger and suppression |
|---|---|
| Run activity | A compatible series enters a newly sustained state. Suppress repeated publications of the same count |
| River comparison | A supported alternative clearly overtakes the current trip under the saved profile. Ignore ties and unstable reversals |
| Vacation gap | Updated evidence changes the overlap with saved dates. Keep historical uncertainty visible |
| Official change | New relevant order, changed body, rescission or unresolved applicability. Link directly to official evidence |
| Facility or road | Closure, confirmed reopening, material delay or verification loss on a saved route |
| Marine outlook | Material change for the actual route and period. A forecast cannot announce operator cancellation |
| Trip checkpoint | Booking, approaching trip, day-of and before a hard deadline. Cancel automatically after trip expiry |

At each new release resolve watch scope against geography, trip date, timezone and consent. Compare the previous event key and evidence revision. Apply a configurable material-change threshold, persistence, cooldown, quiet hours and digest preference. Treat corrections separately from normal repeats. Cancel obsolete queued messages and revalidate expiry immediately before delivery.

Record watch ID, event ID, consent version, enqueue time, delivery status, retries and terminal failure. Confirm recipient control, support one-step unsubscribe and remove bounced destinations. Hide sensitive details on lock screens. Do not represent this service as emergency notification. No paywall on current official links, corrections or material restrictions.

## C4 · Operator tools

Build queues for submissions, flagged duplicates, privacy requests, changed orders, facility corrections, invalidated trips and failed deliveries. Show evidence and change diffs, scoped role controls, assignment, escalation and appeal. Require review of bulk edits and reversals of restrictions. Before opening the form, demonstrate duplicate retry, zero trip, abuse report, correction, deletion, aggregate suppression, restored backup reconciliation and delayed-message cancellation.
