# Phase 0 · Evidence, contracts and remaining gates

## Scope and ownership

The [website](../../../website/README.md) owns presentation in `website/`.
The Python package in `src/kenai_engine/` owns ingestion, interpretation,
scoring and the web contract. Both are in this repository. Keep the separate
Android app and existing Pages reader compatible. See the [integration
guide](website-handoff.md) for the supported transfer of synthetic fixtures.

| Package | Evidence available | Remaining gate |
|---|---|---|
| P00 | Ownership selected, public question review, six products checked, data terms inventoried | Direct interviews, rights clarification and hosting decision before public release |
| P01 | Frozen report, exact issue clock, content-addressed local receipts, two isolated collections, replay and restore tests | Decide durable off-machine retention and which raw bytes can be retained |
| P02 | 16 named locations and their water IDs, 10 facilities, separate series, documented first boardwalk | Field verification, next-season booklets, separate Kasilof and personal-use coverage |
| P03 | Synthetic static consumer and private web projection, strict replay, expiry, mixed-release and corruption tests | Review warning comprehension with pilot users and resolve distribution rights before any live release |
| P04 | Reproduced failed experiments and started a private persistence archive | Winter supplies no active targets. Independent in-season validation and approved scheduling still needed |

## R01–R03 · Planner and site boundary

Use a central travel-search form for the first product screen. Start with destination
or **Help me choose**, date or date range, activity and optional starting town. Preserve
locked dates. Follow with a hard return or check-in, access needs and preferences.
Use **Plan trip** as the action. Show evidence, limitations and a backup. Do not
imply seat availability, issue reservations or collect payment.

Public examples include [limited walking and a useful zero-catch trip](https://www.reddit.com/r/anchorage/comments/1lxmsh2/looking_for_a_spot_to_fish_for_reds_thats/),
[a Seward check-in changing lodging plans](https://www.reddit.com/r/AskAlaska/comments/1ung3x4/is_6am_early_enough_to_leave_anchorage_for_a_930/),
[fixed July travel dates](https://www.reddit.com/r/AskAlaska/comments/1uwl147/help_salmon_fishing_seward_alaska_july_1422/),
[half-day bank fishing with an alternative](https://www.reddit.com/r/AskAlaska/comments/1ctwv7c/fishing_in_kenai/)
and [Soldotna as a base](https://www.reddit.com/r/KenaiPeninsula/comments/1vk3dty/soldotna_stay/).
These are individual cases. They do not replace the planned interviews or establish demand.

| Public surface | Overlap to account for |
|---|---|
| [Alaska Fish Data](https://alaskafishdata.com/compare/) | Multi-station curves already exist alongside a [timing tool](https://alaskafishdata.com/run-timing/) |
| [Kenai Fishing](https://app.kenai-fishing.com/map/) | Access filters and [order listings](https://app.kenai-fishing.com/emergency-orders/) |
| [Alaska Fish Forecast](https://alaskafishforecast.com/default.php) | Historical and in-season station projections |
| [Salmon Finder](https://www.salmonfinder.com/2026/05/07/western-kenai-predictions) | Timing and uncertainty discussion for both rivers |
| [FishTopia](https://apps.apple.com/us/app/alaska-fishtopia/id1384360605) | Advertised offline map, comparison and alert features |
| [Dipnet Kenai](https://www.kenai.city/dipnet/page/dipnet-app) | Official municipal cameras, launch and camping status |

Test the complete constrained-trip decision against these tools. A public feature
listing does not verify performance, subscriptions or paid functionality.

## R04–R05 · Rights and station semantics

- [ADF&G copyright](https://www.adfg.alaska.gov/index.cfm?adfg=home.copyright)
  and [terms](https://www.adfg.alaska.gov/index.cfm?adfg=home.terms) favor direct links.
  Resolve rights separately for facts, excerpts, maps, archiving, commercial uses
  and offline copies before redistributing new material. No blanket permission assumed.
  Document exact endpoints, selected fields, retention, frequency, attribution, audience
  and duration in any inquiry. No outreach has been sent.
- [USGS](https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits)
  identifies its own data as US public domain. Check provenance and exclude third-party
  media. Review NOAA/NWS product-specific terms, rate limits, attribution, corrections
  and offline handling before serving those feeds. Municipal facilities, camera analysis,
  routes and partner content remain link-only pending review.
- [Kenai 40/420](https://www.adfg.alaska.gov/sf/FishCounts/index.cfm?ADFG=main.displayResults&COUNTLOCATIONID=40&SPECIESID=420)
  and [Kasilof 41/420](https://www.adfg.alaska.gov/sf/FishCounts/index.cfm?ADFG=main.displayResults&COUNTLOCATIONID=41&SPECIESID=420)
  are separate counter estimates. See [Kenai methods](https://www.adfg.alaska.gov/index.cfm?adfg=sonar.site_sonartools&site=3)
  and [Kasilof methods](https://www.adfg.alaska.gov/index.cfm?adfg=sonar.site_sonartools&site=5).
  Resolve the 2010 versus 2011 Kasilof sonar transition discrepancy before pooling.
  Missing counts are unknown. A monitoring calendar cannot determine opening dates.
- The v1 report retains legacy UTC calendar fields. The projection uses Alaska dates.
  Monitor actual publication lag, gaps and withdrawals during the next season. An OK fetch does not certify coverage.
  Retain exact receipt timestamps alongside v1's date-only generated field.

## R06–R07 and R12 · Model evidence

At experimental revision `f48aa30`, the following commands reproduced the prior
results in the migration worktree with `PYTHONPATH=src` and the engine environment.

```sh
for series in adfg:72:411 adfg:72:412; do
  python -m kenai_engine.passage_replay --manifest data/research/passage/published-seasons.json \
    --series "$series" --first-origin 2023-05-01 --last-origin 2026-08-31 --horizons 1
done
python -m kenai_engine.environment_replay --ref 320010dbb0f8112c52fe57294f867fa4bc9d8f78
python -m kenai_engine.passage_archive
python scripts/research/evaluate_creel.py
```

Nominal 80% Chinook coverage was 25.54% over 184 early and 38.42% over 203 late cases.
On 26 matched sockeye days persistence MAE was 27,403 fish, versus 83,681 with flow,
36,050 with temperature and 98,558 with both. Separate one-day regression MAE was
23,362 versus 22,239 for persistence across 33 cases. Late stratified creel error
exceeded pooling. Early stratification covered only 8 of 20 comparison rows.
[Telemetry study](https://doi.org/10.1186/s40317-014-0018-3) replay had only four
held-out detections per species at km 25.3. Do not infer fixed travel offsets.

The branch archive test produced 14 verification receipts, then zero duplicates.
The local Phase 0 benchmark stores only the previous observed daily count for the
next complete in-window Alaska day. Compare on matched station, run and day with
revision-aware labels before considering any model. Never promote on synthetic results.
The effort protocol still needs consent and independent sampling. Collect no user data here.

## R08–R09 · Local evidence limits

[ADF&G map page 6](https://www.adfg.alaska.gov/static/regulations/fishregulations/PDFs/southcentral/2026sc_sfregs_kenai_river.pdf#page=6)
and the [Soldotna guide, page 55](https://visitsoldotna.com/wp-content/uploads/2025/05/2025-Soldotna-Visitor-Guide-compressed.pdf#page=55)
support Soldotna Creek Park as a first public bank access candidate. Its boardwalk
connects to the Kenai mainstem. Confirm current toilets, stairs, parking, route surface,
distance and step-free access in person before making an accessibility claim.
Keep the launch at The Pillars separate from boat destinations. Do not collapse
Izaak Walton's two waters or the four Russian confluence choices.

The [corrected 2026 Kasilof order](https://www.adfg.alaska.gov/Static-sf/EONR/PDFs/2026/R2/CORRECTED_Kasilof%20EO%202026.pdf)
illustrates a species-focused notice with a narrower all-sport restriction.
Review supersession, geography, all applicable activities and effective times.
Do not use this historical document as current authority. Recheck
[regional orders](https://www.adfg.alaska.gov/sf/EONR/index.cfm?adfg=region.r2)
and each relevant current fishery before drawing a conclusion.

## Engineering handoff

- The CLI selects the same Alaska day for both river fetches. The private capture
  audits the scoped export before using a count. Wrong series, damaged rows,
  inconsistent dates, missing or conflicting counts withhold affected evidence.
  The baseline retains revisions separately. See [contract](contract.md).
- The first crosswalk covers 16 locations and 20 named water relationships. Ten
  entries are navigation facilities. The new companion file carries warning details,
  point checks, water matches, source status and dated Soldotna access references.
  It gives no verified access or fishing permission.
- The local planner uses replay-verified research readings, historical date
  queries, trip budgets and dated offline briefs. The [website handoff](website-handoff.md)
  keeps four pinned scenarios for automated regression tests only.
- External gates remain open for direct interviews, municipal or field review,
  seasonal rules, permissions, retention, hosting and in-season labels. No
  publication, permanent storage provider or model promotion is authorized.

## R04 · Hosted planner publication scope

This scope covers the independent Kenai Scout planner and dated personal
briefs. It does not expand Android v1, grant third-party syndication or
authorize advertising. Recheck the applicable source when adding a field.

| Material | Allowed use and limits |
|---|---|
| [ADF&G](https://www.adfg.alaska.gov/index.cfm?adfg=home.copyright) station 40 and 41, run 420 | The project owner confirmed reuse for current and historical counts. Attribute ADF&G and link each station. Use checked daily observations, dates, gaps and derived comparisons only. Keep four prior seasons for comparisons. Exclude reports, regulation text, figures, maps and logos. Permission is project-specific, not a general license from the website. |
| [USGS](https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits) 15266300 and 15242000 | USGS-produced gauge heights, feet and observation times only. Credit USGS and show [provisional status](https://waterdata.usgs.gov/provisional-data-statement/). No third-party media, safety inference or access claim. |
| [NOAA NOS](https://tidesandcurrents.noaa.gov/disclaimers.html) 9455742 | Credit NOAA for the next Kenai City Pier high and low, time and MLLW height. Mark as predictions, not navigation guidance. No extrapolation to other waters. |
| [NWS](https://www.weather.gov/disclaimer), rules, orders, local facilities and providers | Use direct official links. Do not mirror weather bulletins, maps, camera images, guide excerpts or operator copy. Retain the project's own location labels and navigation references. Do not infer permission, current conditions or availability from them. |
| Planner assets | Project owner cleared sockeye.webp and outdoors.webp for web publication. Use the existing planner assets only. |

Keep provider fetches in scheduled builds. Discard the build's raw workspace.
Publish only the approved projection with its original freshness limits.
Saved briefs remain on the device and retain dates and cautions. Withdraw
the affected projection and stop collection if a permission changes.
