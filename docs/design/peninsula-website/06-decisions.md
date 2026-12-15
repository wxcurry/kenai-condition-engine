# 06 · Worth the Drive, river comparisons and vacation dates

## D1 · Trip request and feasibility

The same conditions mean different things to a Soldotna resident with an hour free and a family driving from Anchorage. Capture constraints progressively. A person can inspect public evidence without creating a profile.

| Ask | Use | Default when omitted |
|---|---|---|
| Origin town or selected departure point, transport mode | Reachable corridor and travel range | Display destination facts without a personal travel verdict |
| Earliest departure, latest return, fixed commitments | Fit the full outing including return and preparation | Ask for the missing boundary before promising a fit |
| Target activity, species, method, intended action | Select compatible evidence and authorities | Browsing only until scoped |
| Party size, mobility requirements, maximum walk, gear, parking needs | Reject incompatible facilities or activities | Unknown attributes displayed. Ask which are essential |
| Maximum spend, vehicle economy, fuel price, willingness to drive | Round-trip cost and time comparison | Show known subtotal, ranges and exclusions |
| Priorities such as quiet, short drive, family amenities or fishing | Select a published preference profile or later custom weights | Balanced preset with visible weights |
| Date flexibility and backup interests | Search another day, area or activity | Stay inside requested date and activity |

**Calculation order**

1. Resolve aliases and times. Generate a bounded set of public facilities and reachable activities with documented connections. Reject duplicate aliases and unreachable transfers.
2. Check legal scope, relevant hazards, closures, access, schedule, capacity, transport, daylight requirements and mandatory personal constraints before scoring. A known violation excludes the candidate. A missing hard fact moves it to **needs verification**. Retain reasons for both.
3. Compute earliest arrival using the conservative outbound time, parking, walk and setup. Compute latest finish from the deadline minus return travel, teardown, return walk, luggage and buffers. Intersect the result with verified activity hours, available appointment slots and user windows. Subtract closures and fixed calendar blocks. Reject fragments shorter than minimum usable duration.
4. For each surviving window, choose evidence valid across the actual segment. Aggregate gusts by relevant maximum, cumulative costs by sum, delays as ranges and official restrictions by their precise scope. Do not infer a half-hour fishing peak from a daily count.
5. Check all hard budgets against upper cost estimates. If only a lower bound is known and already exceeds the limit, exclude. If the upper bound is unknown or straddles the cap, require confirmation. Optional expenses remain clearly itemized.
6. Return one of blocked, needs verification, planning only, eligible for comparison or unavailable. “Eligible” is an internal status that indicates reviewed trip constraints. It is never a legal or safety guarantee.

### Worked time and cost check

Synthetic example. Leave at 06:00 and return by 15:00. Allow 150 minutes each way, 30 minutes to park and prepare and 30 to pack up. That leaves 09:00–12:00. If access ends at 11:00, only two hours remain. A three-hour minimum eliminates this trip even with an excellent fishing rating.

For 240 total miles at 20 miles per gallon and $4 per gallon, fuel is $48. Add a hypothetical $15 parking fee for $63 known cost. Two paying travelers splitting that evenly owe $31.50 each before other expenses. With a hard $60 total cap, remove the option. Store money as integer cents and preserve the stated unit, day and party basis.

## D2 · Ranking and explanation

Begin with comparisons, then test the following **proposed scoring prototype** on synthetic and real decisions. Validate weights through user research before adoption. Store every component transformation in the engine with its version, original value, units, direction and evidence class.

| Optional preference | Balanced fishing | Quiet outing | Short family trip |
|---|---:|---:|---:|
| Supported fishing suitability | 40 | 25 | 20 |
| Usable time relative to desired duration | 20 | 15 | 20 |
| Preferred crowd level | 10 | 35 | 10 |
| Travel and discretionary cost preference | 15 | 10 | 20 |
| Optional amenities and comfort | 15 | 15 | 30 |

- Use the same comparable factors for all candidates. Never treat a missing value as zero, typical or perfect. Use a published reduced profile only if every candidate lacks the same optional factor and the user accepts the omission. Otherwise display partial comparisons without an overall rank.
- Candidate transforms for testing include usable minutes divided by desired minutes capped at one, verified optional amenities met divided by requested amenities, and a disclosed travel range between preferred and maximum. Validate crowd-band utilities with users. Remove unrequested dimensions consistently. Never count the same weather, travel or legal effect twice.
- With complete supported inputs, compute `100 × sum(weight × normalized value) / sum(weight)`. Round only the displayed result. A hypothetical balanced vector of 0.8, 1, 0.4, 0.6 and 1 yields 80. The result measures match to preferences. Actual catch odds and confidence get separate labels.
- Carry ranges through monotone transformations. If score ranges overlap or a plausible change in assumptions flips the winner, say “similar options” and display the trade-off. Use alphabetical order for genuine ties. Test sensitivity to user priorities and data uncertainty separately.
- Evidence quality is constrained by the weakest required dependency. Give each claim a source, age and limitation. Do not inflate confidence by averaging unrelated sources. Publication evidence tiers are validated, source-backed, inferred, hypothesis and insufficient evidence. Exclude the last two from ranking.
- Record which constraint excluded each attractive option, two leading reasons for the selected option and the most important disadvantage. Compare to the prior decision only when scope and profile match. Attribute changes to new facts, expiry, changed preferences or a policy revision.

## D3 · Kenai versus Kasilof

Match dates, species, family of methods, use class, origin and evaluation horizon. Show independent station trends, percentile relative to each river's own history, freshness, access, expected crowds, tide reference, conditions and missing facts. Never compare fish per net-hour with fish per angler-hour. Separate a **better logistical fit** from **better fishing evidence**.

The first version can say “Kasilof fits your time budget. We don't have enough comparable catch data to say which river is fishing better.” If either river is out of scope, show why. Add Russian and other waters through the same capability registry. A comparison page remains useful with zero eligible recommendations.

## D4 · Vacation planner

1. Ask for fixed dates or earliest start, latest departure, desired trip length, base town, available fishing days, skills, guided preference and species flexibility.
2. Enumerate contiguous local date ranges of that length. Respect booked transit, rest days, processing deadlines and non-fishing commitments. Avoid suggesting a hotel move without showing its time and cost.
3. For every comparable complete historical season, calculate the number of qualifying station days inside each range using an explicit station event definition. Count the proportion of seasons meeting the requested minimum. Show numerator, denominator, exclusions, distribution and sensitivity to moving dates by one or several days.
4. Preserve correlation within seasons. Do not multiply independent daily probabilities to predict week success. Label station opportunity as a historical comparison. Do not promise a catch, available guide, rule status or weather months out.
5. Display the strongest supported date range, a different run or river, and a fallback day. Warn about possible gaps between runs. When ranges are similar, say so. If booking dates are fixed, optimize within them.
6. Revisit the plan as forecasts become available. Provide optional checkpoints at booking, a week out, 72 hours out, the prior evening and day of departure. Each refresh identifies what changed without moving paid reservations.

## D5 · Alternatives

Search first for a different time at the same place, then a public site with a different limiting factor, then another feasible river, then another activity if allowed. A backup sharing the same closed road or weather exposure is a weak fallback. Show shared dependencies and prefer independent alternatives. When none qualify, show a concrete recheck action and let the user deliberately change one constraint. Keep a canceled or blocked item out of automatic substitutions.
