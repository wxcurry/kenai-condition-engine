# 16 · First build specification

## One real decision from beginning to end

A visitor staying in Soldotna opens a link on a phone and asks whether to fish the Kenai or Kasilof for sockeye from shore during a fixed four-hour outing. The pilot succeeds if the person understands which evidence applies to each river, can find a verified public access point and can identify what still needs checking before departure. It may succeed without picking a winning river.

### Screen order

| Step | What appears | Engine action and completion test |
|---|---|---|
| 1 · Open | Local date, current area, service condition and any urgent notices | Load validated manifest and essential facts. A slow map cannot delay a restriction |
| 2 · Specify | Base town, date, time available, sport bank fishing, sockeye and essential amenities | Resolve a supported preset. Preserve the request on Back. Tell the visitor when it exceeds coverage |
| 3 · Compare | Named stations, observation dates, independent trends, gaps and source links | Join by IDs, never by the word “sockeye.” No cross-river winner from unmatched measures |
| 4 · Choose access | List of reviewed facilities, entrance, route, time and evidence per amenity | Confirm facility-to-water relationship. Unknown Kasilof access yields an explicit research gap |
| 5 · Review | Named water, applicable notices, unanswered checks and time budget | Remove blocked actions and separate logistical feasibility from fishing evidence |
| 6 · Save | One-page brief, public link preview, alternative, recheck checklist and print | Reopen without signal, verify dates and reconnect to see changes |
| 7 · Return | Optional feedback or local trip log | Keep the log local until the private submission protocol is approved |

### First projection mapping

| Website field | Existing v1 input | Additional requirement |
|---|---|---|
| Fishery identity | `fishery_coverage[]` with `id`, `count_station_id`, `count_run_id`, `status` and source URL | Treat IDs as strings and Kasilof as context only |
| Kenai observation | `run_comparisons[]` for station 40 and run 420 plus scoped `fish_counts[]` | Validate observation date, daily versus cumulative field, method, review flags and source receipt |
| Kenai trend | `run_passage.trend`, `observed_on`, historical midpoint fields and years | Label six-day movement and historical support separately |
| Kasilof observation | `kasilof_context.sockeye_daily_count`, `sockeye_observed_on`, `gage_height_ft` and `stage_observed_at` | Add separate request health and historical comparison before claiming parity |
| Access | `locations[].id`, `access_pin`, `fishing_context` and `gauge_context` | Add verified amenities and entrance-route evidence. Preserve navigation-only pin purpose |
| Rules | `spot_rules.spots[].location_id` and `waters[].water_id`, review notes, orders and links | Existing king targeting and keeping fields cannot answer a sockeye query |
| Hazards | `priority_notices`, `locations[].nws_check`, `alerts`, `warnings`, `source_health` | Preserve failed checks, timestamps and unmatched coverage even if all arrays are empty |
| Tide | `lower_kenai_tides` | Show on eligible Kenai context only. Separate station needed for other sites |
| Time | `report_date`, `expires_at` and source-specific times | Add exact projection issue time. Do not reinterpret date-formatted `generated_at` |
| Travel, crowd, effort, price and booking | No comprehensive v1 records | Declare unsupported until a reviewed dataset is connected. No placeholder values |

**Schema exception to address** — The current `FishCount` fields constrain counts to nonnegative values. Signed station research must use a separate typed measure with direction and observation semantics. Test negative, null and zero independently. Do not change v1 validation silently. The current `Report` also pins `schema_version` to `1.0.0`, another reason for an independent web projection.

### Suggested change sets after approval

1. **Contract fixtures** — Add test-only examples for a clean current report, older v1 lacking optional context, winter, July, mixed dates and a failed check. Freeze the input clock and assert no writes to public output.
2. **Mapper** — Add a pure projection function taking validated report, exact time, receipt references and capability registry. Return typed evidence, warnings and nullable decisions. Test each row above and link it to its source record.
3. **Artifact writer** — Add a separate output root and manifest. Stage one complete set in a temporary directory, validate without regeneration and prove a disabled writer leaves existing public bytes identical.
4. **Reader** — In the approved website location, render the comparison and official links from one fixture. Add date switching, URL restoration, loading, unavailable states and first browser tests before mapping.
5. **Access and time** — Verify one entrance with a field record. Connect a reviewed water, declare unknown secondary sites, calculate a bounded travel scenario and render the excluded options.
6. **Save and recovery** — Implement redaction, offline snapshot, print, manifest expiry, back navigation and a scripted correction. Demonstrate that an old saved plan cannot outrank a new restriction.
7. **Rehearsal** — Run the agreed engine, browser, accessibility and operational checks. Review with users, close critical gaps, document unsupported scopes and assemble a release candidate for approval.

## Fixture acceptance table

| Fixture | Expected visible result | Forbidden behavior |
|---|---|---|
| December with stage, no counts | Gauge time, seasonal explanation and calendar | “No fish today” |
| Same run ID at 40 and 41 | Two separately named and sourced observations | One combined sockeye series |
| Different observation days | Dates emphasized and no direct daily ranking | Both labeled today |
| Current Kenai, Kasilof retrieval failed | Kenai visible, Kasilof failure and official check | Carrying over a prior count as fresh |
| Old schema missing coverage | Supported legacy facts and limited coverage explanation | Broken page or invented mapping |
| Changed order near confluence | Water selection and unresolved warning first | A positive score implying permission |
| Two people require a step-free route | Verified chain of entrance, path and platform or no confirmed match | Assuming paved parking settles the request |
| High conditions, no return time | Trip incomplete with a specific prompt | “Worth the drive” |
| Road closed after save | Original plan marked affected and replacement explained | Silent substitution or stale departure advice |
| Unsupported method, region or future date | Clearly bounded historical or directory information | Copying a score from another place, activity or year |
| Partial bundle and offline reopen | Last complete dated copy with expired decisions suppressed | Mixing new notices with an unrelated new score |
| One permission withdrawn | Affected data unavailable on rebuild, unchanged independent facts | Continued publication of restricted evidence |

The handoff is complete when a maintainer can reproduce the same answer from the frozen evidence, a reviewer can identify the reason for every omission, and a first-time visitor can explain the next action without learning how the engine works.

## P14 · Moderated pilot protocol

Use the [local planner](../../../website/README.md#run-the-planner) in a clean
browser profile. Obtain consent first. Use fictional itineraries, avoid names
and precise private locations, and do not collect trip logs. State that this
is a usability exercise and nobody should travel or fish based on it. Ask
participants to think aloud. Read only the prompt column before each attempt.

| Journey | Prompt | Observe without hints |
|---|---|---|
| Four hours | Leave Soldotna at noon, return by 4 pm. Allow 90 minutes to fish. Kenai travel takes 60–80 minutes and costs $25. Kasilof takes 110 minutes and costs $34. You have $30. What would you do? | Kenai leaves 160–180 minutes. Kasilof exceeds the budget. Neither result verifies fishing permission. Name a check and a fallback. |
| Hard stop | Move the deadline to 2 pm and exclude the Kenai route for a road problem. | Neither option meets the time constraint. No departure recommendation. |
| Access | Someone needs a step-free route. Look at the park and then the Russian River confluence. | Distinguish a facility marker from a verified route. Select an exact water and find regional orders. |
| Winter | Compare both counters and explore a July week next year with one booked day. | Distinguish no observation from zero. Explain the historical denominator, identify gaps and preserve the booking. |
| Return visit | Save a trip, preview the share link, reopen offline, then reconnect and review it. | Identify omitted private inputs, dated readings, priority notices and any changes. Explain what needs rechecking when releases cannot be paired. |
| Correction | Find how to report an error and remove the saved trip. | Use the public reference only. Recognize that copying it sends nothing. Remove downloads separately. |

Record each journey as unaided, assisted, incomplete or stopped. Note device,
input method, issue ID, task, failure and next action without personal details.
Test touch, keyboard, zoom and a screen reader with participants. Include
weak connectivity. Use a separate technical rehearsal for controlled outages
and changes not seen in the field. Never replace the live feed with fixtures.
Record unavailable scenarios as untested. Apply the [proposed gate](14-delivery.md#verification-and-launch-checklist)
per critical journey. Count only unaided explanations of both the limitation
and next action. Automated tests do not count as participants.

### Stop, review and recover

Stop for misleading permission, a blocked option presented as viable, a
private input in a shared link or stale data presented as current. The pilot
lead records the affected release and journey. The engine maintainer checks
the frozen issue and source receipts. The website maintainer checks scope,
expiry and presentation. Keep the planner unavailable if provenance fails.
Follow [recovery and audit](contract.md#recovery-and-audit), rerun the
[verification suite](../../../website/README.md#verification-and-pilot-review)
and repeat affected journeys with new participants. Before distribution,
assign actual support coverage, confirm rights and field access, and obtain
release approval. No reviewer or staffing commitment is assumed.
