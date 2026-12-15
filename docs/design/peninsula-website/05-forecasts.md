# 05 · Prediction program and public accountability

## Start by defining what success means

A fish crossing a counter, a fish present in a reach, a fish caught per hour, a parking spot available and a trip someone enjoyed are separate outcomes. Each requires its own observations, error measures and permission to publish. A useful product can launch with observations and historical distributions while every experimental model remains private.

### Model register

| ID and purpose | Target and first baseline | Challenger, evidence and metric | What to publish if it fails |
|---|---|---|---|
| M01 · Run acceleration | Change between compatible three-day totals. Baseline is the last observed trend | Predict next complete block from historical transitions and recent counts. Measure direction confusion, false surges and lead time | Last observed comparison only |
| M02 · Early or late run | Difference in days between final observed midpoint and the prior seasonal median | Update timing from partial cumulative curves. Score absolute day error and interval coverage at fixed origins | Historical midpoint range |
| M03 · Passage | Fish per station day at leads 1, 2, 3 and individually 4–7. Seasonal and persistence baselines | Test smoothed seasonal, lag regression and count models on matched origins. Report MAE, CRPS, bias, coverage and width | Dated counts and normal range |
| M04 · Relative river opportunity | Difference in comparable effort-standardized outcomes for matched dates, method and target | Compare paired sessions against always picking the historical leader. Measure regret, ties, coverage and correct order | Side-by-side independent facts |
| M05 · Similar seasons | Remaining trajectory, threshold onset, duration and peak date. Baseline uses all prior compatible years | Match partial curves using only known days, cross-validate neighbor count, keep donor year consistent across a path. Score timing and trajectory errors | All-year calendar and sample size |
| M06 · Crowding and parking | Facility occupancy band or verified queue at arrival. Baseline uses seasonal weekday and time | Test recent counts, event calendar and lagged demand. Measure false “space available,” absolute error and missingness | Timestamped last observation or external camera |
| M07 · Dipnet productivity | Catch per net-hour for the defined beach and method including zero trips | Pooled rate then count regression with effort offset. Compare out-of-sample count loss, rate error, zero calibration and coverage | Aggregates only after privacy review |
| M08 · Reach opportunity | Separate movement trajectories and catch per angler-hour by reach | Validate movement against independent telemetry and catch against effort. Score arrival errors, mass balance, CPUE and selection bias | Station-only evidence and reach conditions |
| M09 · Marine comfort | Voluntary ordinal motion reports by route segment and vessel class | Compare route-season baseline with wave, period, exposure and wind predictors. Measure understated discomfort and calibration | Official segment forecasts and operator link |
| M10 · Activity fit | Feasible and useful plan confirmed by traveler | Compare constraint-based sorting with approved preference model. Measure missed hard constraints, helpfulness and abandonment | Filtered list with reasons |
| M11 · Wildlife viewing | Broad-zone observation per documented outing with effort | Test season and effort model against reviewed seasonal guides. Measure detection calibration and survey coverage | General seasonal and habitat interpretation |

MAE is mean absolute error in the target's own units. CRPS evaluates the whole predictive distribution. CPUE is catch per unit of effort. Regret in a paired comparison is the observed difference between the best feasible alternative and the chosen option. Where the other outcome is unobserved, label it unscored.

## What the experimental work already tells us

- Main's README reports that its late sockeye shape-matching pilot did not consistently improve midpoint estimates for 2020–2026. Keep the historical display. Reproduce the pilot with frozen inputs before trying a new variant.
- In the separate `f48aa30` work, inspect `docs/design/migration-forecast.md`, `migration-governance.md`, `migration-transport.md` and `migration-regulatory-evidence.md` in that design directory. Check `docs/research/passage-replay.md`, `environment-and-creel.md` and `migration-evidence.md` at the same revision. These are branch findings, not production results.
- That work reports nominal 80% intervals covering only 26% and 38% of the early and late Chinook observations respectively in one multi-season replay. Its limited sockeye flow and temperature experiment also failed to beat persistence. Do not generalize these results to other targets or label the intervals reliable.
- Evaluate reuse of `passage.py`, `passage_archive.py`, `passage_replay.py`, `migration_transport.py`, `effort.py`, `forecast_archive.py` and `migration_governance.py`. Re-run the branch's fixtures, verify input rights and reproduce published receipts before integration. Port in isolated changes with a disabled production switch.

## Research and training pipeline

1. Write a one-page target definition for each model, including units, valid population, desired decision, lead, issue clock, forbidden proxies, error cost, baseline, acceptable missingness and stop condition. Lock it before viewing the held-out results.
2. Archive source snapshots and the first time each version was actually available. A historical file fetched today cannot recreate yesterday's publication schedule. Separate genuine issued forecasts, as-of replays and retrospective reconstructions in storage and on screen.
3. Set consistent Alaska issue times for experiments. Use the first full future local day for day-ahead models. Keep partial-day nowcasts separate. Pin source and code digests, configuration, model version, seed, training rows and excluded reasons.
4. Fit on previous seasons and only the available part of the current season. Use rolling origins, leave entire seasons out for final tests and group related sessions to prevent duplicate parties leaking between training and testing. Fit scaling, thresholds and neighbor selection inside the training split.
5. Compare each candidate on identical targets to seasonal median or mean, persistence and the current best model. Log how often each would abstain. Report results by station, method, season, horizon, run size, quality state and extreme conditions. Use season-level uncertainty estimates when enough independent seasons exist.
6. Test one added feature at a time. Record loss change, latency, missingness, drift, interpretability and rights. Evaluate simpler count or ordinal models before a tree ensemble. A more complex dependency needs review and a measurable improvement.
7. Score the original issued artifact when a label arrives. Keep first and revised outcomes, withdrawals and conflicting labels. A revised outcome produces a new evaluation receipt. Never change the original forecast. Repeated evaluations with identical inputs produce one result.
8. Run in shadow mode through the relevant season. Display results only after evidence review by the model owner, fisheries or domain reviewer and product owner. Enable a station and horizon independently. Disable on source method changes, calibration failure or unsupported input ranges.

### Movement and catch require additional evidence

For movement, use a directed network with time steps, explicit initial moving and holding stocks, entry flux, branch splits, travel distributions, residence, exits and uncertainty. Conserve fish across steps. Downstream observations must not reintroduce a cohort. Require compatible telemetry, dated detection windows and independent holdout stations. A downstream boundary at RM19 can inform an upstream scenario. It cannot reconstruct yesterday's river mouth without a separately validated inverse model. No supported path means no spatial estimate.

For catch, begin with total catch divided by total verified effort within a defined stratum. Keep bank, guided, boat and personal-use units separate. Test a Poisson model with log effort as an offset, then inspect dispersion, excess zeros and clustering before selecting an alternative. Account for method changes, reporting preferences, completion of limits and guide effects. Distinguish fish encountered, landed and kept. Do not estimate catchability separately from abundance without independent evidence for both.

## Promotion, rollback and public scorecard

For station forecasts retain the experimental governance screen as a proposed minimum for challenger review. Require paired live cases across at least two seasons, lower MAE and CRPS in each, complete comparable intervals, coverage at least as close to the nominal level and no greater mean width. Beating a poorly calibrated baseline is insufficient. Establish a minimum sample size and absolute calibration tolerance by target before publication. Sparse targets remain experimental.

For crowds, comfort and activity models agree on maximum consequential error rates with site managers, operators or users in advance. Validate each independently. A model that improves averages while increasing missed hard constraints stays off. Always retain a one-step fallback to supported facts.

Public accuracy pages show issue date, forecast curve, eventual observation, lead, sample size, baseline, exclusions, missing labels, revision history, metric definitions and largest misses. Provide seasonal and station filters and accessible tables. Include an example explaining how a wide interval affects a real choice. A visitor must be able to find a failed prediction as easily as a successful one. Suppress private low-volume breakdowns. Review each season's results before enabling the next.

### Private M03 persistence review

Run `python -m kenai_engine.peninsula.scorecard ISSUE ISSUE ...` with complete
verified archive directories from one mode. Supply all captures, including
corrections. The last issue of each Alaska day before the final day is the
origin. Repeated copies count once. Distinct simultaneous issues are ambiguous.
Each station/run/target year reports matched one-day mean absolute error and
signed bias (prediction minus observation, fish/day), exclusions and individual
cases. No matches yield null metrics. Days without an eligible forecast add no
target. The last issue is label evidence only.

The private `paired` section compares persistence and the same-day seasonal
median on the identical subset of matched targets with at least three historical
years. Each case lists its issue time, available sample years and median.
The comparison uses only the origin archive for historical counts. Later
archives may change label eligibility but cannot supply a missing baseline.
`insufficient_history` counts matched targets excluded from this pair.
Neither point estimate has uncertainty intervals or publication eligibility.
