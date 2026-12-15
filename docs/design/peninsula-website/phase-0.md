# Phase 0 · Evidence, contracts and remaining gates

## Scope and ownership

The master plan applies to the Kenai Peninsula website. The separate local repository
`kenai-peninsula-website` owns browser presentation. The existing Python repository
owns ingestion, interpretation, scoring and the web contract. The local worktree is
`~/.codex/worktrees/peninsula-plan/kenai-condition-engine` on
`codex/peninsula-phase-0`. The website checkout is
`~/Documents/GitHub/kenai-peninsula-website` on `codex/phase-0`.

| Package | Evidence available | Remaining gate |
|---|---|---|
| P00 | Ownership selected, public question review, six products checked, data terms inventoried | Direct interviews, rights clarification and hosting decision before public release |
| P01 | Frozen report, exact issue clock, content-addressed local receipts, two isolated collections, replay and restore tests | Decide durable off-machine retention and which raw bytes can be retained |
| P02 | 16 named locations and their water IDs, 10 facilities, separate series, documented first boardwalk | Field verification, next-season booklets, separate Kasilof and personal-use coverage |
| P03 | Synthetic static consumer and private web projection, strict replay, expiry, mixed-release and corruption tests | No live publication. Require full warning parity and gated rights before accepting live data |
| P04 | Reproduced failed experiments and started a private persistence archive | Winter supplies no active targets. Independent in-season validation and approved scheduling still needed |

## R01–R03 · Planner and site boundary

Use a central travel-search form for the first product screen. Start with destination
or **Help me choose**, date or date range, activity and optional starting town. Preserve
locked dates. Follow with a hard return or check-in, access needs and preferences.
Use **Compare trips** as the action. Show evidence, limitations and a backup. Do not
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
- High-risk technical gap for live use: v1 uses some UTC calendar checks and some
  Alaska dates. The projection uses Alaska dates and suppresses future observations.
  Independently test midnight source activation, parser row losses, conflicting raw
  revisions, lag and withdrawals before promotion. An OK fetch does not certify coverage.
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

- The projection requires a matching latest Kenai station/run daily record without
  parser or review flags. Kasilof still depends on its separate context summary.
  Test coverage includes the next July monitoring boundary in Alaska, all place and
  water IDs against v1, and unknown permission across the season change.
- Use the [private reconciliation command](contract.md#private-benchmark-review)
  for P04. In-season validation still needs repeated independent observations.
- Website fixtures pin the generating release. Producer changes can change the ID
  even when evidence is identical. Refresh complete synthetic pairs together.
- The website can proceed locally with the [pilot](16-pilot.md) using examples.
  Add source links, explicit failure states, request restoration and browser tests.
  Before live use, the engine still owes notice details, source-specific evidence,
  withdrawal handling and reviewed access and rule coverage. Never infer an all-clear
  from notice totals or use station counts as trip rankings.
