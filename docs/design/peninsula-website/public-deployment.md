# Kenai Scout · Public planner and private builds

[The hosted planner](https://kenai-scout.wxcurry.workers.dev/) and activities directory are public with no login.
GitHub Pages serves the existing public report and Android v1 URLs independently.
Retain noindex. Public access does not certify source permissions, field checks or pilot outcomes.

## PL03 · Build scope

The profile is fixed at packaging. The Worker applies the build access policy before route
selection and denies unlisted pages, modules and APIs. URL parameters, hash
navigation and saved data cannot enable a feature. Every build writes
`scope.json` outside the asset tree with origin, routes, APIs and file hashes.
Keep this receipt with the build under review.

| Profile | Audience and content | Boundaries |
|---|---|---|
| `public` | Full planner, activities, multi-day itinerary with estimated costs, browser saves and four planner APIs | No login on the designated production origin. Operator worksheet and module omitted. |
| `private` (default) | Existing signed-in pilot, full directory, trip tools and personal saves | Retain production login and the dedicated KV binding. The optional `--without-economics` removes the worksheet, its aliases and module. |
| `fishing` | Isolated rehearsal for residents and visitors leaving Soldotna today, Kenai and Kasilof sockeye from shore | Only the published readings envelope and refresh. Show seasonal gaps, prior counts and user-entered time and cost checks. No catalog, saved-trip reader, vacation search, charter, operator or booking tools. |

The fishing profile rejects a production namespace. Its loopback origin is
separate from the full planner and local saves. It cannot publish or clear
existing downloads. Withdrawn offline copies still need user deletion.
For a [rehearsal](../../../website/README.md#fishing-only-rehearsal), review
the receipt, issue expiry, exact station identity, warnings and invalid routes.
Do not distribute this build. Require explicit scope approval, applicable
source and hub decisions, field and moderated checks and separate release
authorization before introducing any public origin. No destination is
implicitly approved by the private directory.

## Deployment

- GitHub Actions runs [Publish planner readings](../../../.github/workflows/publish-planner.yml)
  on main. Select the [hourly scheduler](#hourly-scheduler) separately. For
  manual refreshes leave both dispatch options off. Set repository variable
  `KENAI_PLANNER_ENABLED` to `false` to stop new jobs. Cancel any running job
  separately. Only this serialized writer may promote an issue.
- The job sends the [approved projection](contract.md) to the separate
  `kenai-scout-publish` Worker. The Actions secret `KENAI_PLANNER_PUBLISH_TOKEN`
  matches its `PUBLISH_TOKEN`. It grants no Cloudflare administration rights.
  Stage [publisher.jsonc](../../../website/cloudflare/publisher.jsonc) outside Git
  with the planner KV ID substituted for the placeholder and the relative paths
  to `publish.mjs` and `../src/contract.mjs` intact. Keep the test namespace separate.
  Deploy the publisher with HEAD support before enabling the
  [upload and readback job](../../../.github/scripts/publish-planner.py).
  Keep this support on rollback while that job is enabled.
- Build and verify the [private directory](10-itineraries.md#running-the-pilot)
  first. The package replays the local database and includes dated directory
  projections only. Keep the research files and database out of Git and Pages.
  Rebuild the public Worker to publish corrections or renew expired facts.
- Run `PYTHONPATH=src python website/scripts/cloudflare_site.py NEW_DIRECTORY --profile public --namespace-file ID_FILE`
  from the repository root with a private file containing only the planner KV ID.
  The new directory contains allowlisted assets and the Python comparison code.
  Deploy with Wrangler 4.173.1. Check the public scope receipt first.
  Worker-first routing covers every asset. Preview URLs and Worker logs are disabled.
  Keep noindex enabled. Only private builds require `PREVIEW_PASSWORD`.
  Confirm the final hostname before configuring canonical URLs, redirects or a sitemap.
  Never upload a local trial directory.
- After rollout, verify anonymous access and worksheet exclusion, run the [browser suite](../../../website/README.md#public-hosted-planner)
  and check the release ID on readings, refresh and date comparisons. A code
  deployment does not refresh readings. Confirm a new issue after a publisher run.
  Keep the free plan. Review quotas before wider use.

## Hourly scheduler

The repository variable `KENAI_PLANNER_SCHEDULER` selects the timer.
When unset, GitHub schedules publication at minute 49. With `cloudflare`,
the [Cron Trigger](../../../website/cloudflare/scheduler.jsonc) dispatches
the same workflow at the top of every hour. GitHub's timer then checks
for a recent successful publication and cannot publish. The Worker has no
HTTP route, storage or access to the planner login or upload secret.

1. Merge the dispatch workflow first. Keep the default timer while staging
   the scheduler with an empty cron list. Keep both preview URLs and
   workers.dev disabled. Never deploy the scheduler as the site or publisher.
2. Create a fine-grained GitHub token limited to this repository with Actions
   read/write. This can control other actions in the repository. Protect it as
   a Worker secret named `PLANNER_DISPATCH_TOKEN` using Wrangler's secure
   input. Track expiry and rotate it before it expires. Do not use a CLI login.
3. Deploy the checked-in scheduler configuration with Wrangler. Confirm
   its binding and trigger, then set the selector to `cloudflare`. Allow for
   [trigger propagation](https://developers.cloudflare.com/workers/configuration/cron-triggers/).
   Verify two consecutive **Kenai Scout hourly** runs and their hosted release IDs.
4. For rollback set the selector to `github`, remove the Cloudflare trigger
   using an empty cron list and verify the GitHub schedule. A late dispatch
   with `cloudflare_hourly` set cannot publish while GitHub is selected.

## Data flow and ownership

1. **Private job.** Collect only authorized sources, record attempt receipts,
   freeze the inputs and replay with `planning_inputs`. Keep raw captures,
   SQLite files, field observations, invoices and research benchmarks out of
   the web runtime. No browser action may launch a collection.
2. **Release builder.** Produce a versioned, explicitly allowlisted public
   projection and a matching server-only set of permitted historical counts
   for the engine comparison. Bind both to one release ID. Include observation dates,
   source checks, gaps, warnings, expiry and a change list only for a known
   preceding issue. Never relabel a `local_research` envelope as public.
3. **Promotion.** The publisher checks the envelope, field lists, references and
   expiry, then writes readings and series together as `current` with a
   SHA-256 digest. KV propagation is eventual. A browser can see an earlier
   valid pair during propagation. Reject a stale ID on comparison. Keep
   `previous` for operator review only, with its original deadline.
4. **Public planner.** Serve only approved UI assets and the four operations
   below. Reuse the engine's pure comparisons. Keep the local
   [preview server](../../../website/scripts/live.py) and its loopback
   restrictions intact. The handler only reads KV. The binding itself allows writes.
   The app has no collection credentials or archive access.

| Existing planner operation | Hosted behavior |
|---|---|
| GET `/api/v1/activities` | Return dated directory copy without private review records. |
| GET `/api/v1/readings` | Return the current approved projection with issue ID, original timestamps and digest. Check publication provenance separately from byte integrity. |
| POST `/api/v1/refresh` | Recheck the published pointer with an empty request. An unchanged issue keeps its original expiry. |
| POST `/api/v1/vacation` | Require the current `X-Kenai-Release` and at most 8 KiB of validated date criteria. Compute in memory against that issue's history. Reject a changed issue and prompt a reload. |

Version the public envelope and update both browser response validators
together. Keep the [local contract](contract.md#local-planner-transport)
unchanged. Pin each request to one release. Enforce HTTPS, same-origin
API calls, no-store responses and no referrer leakage. Verify rate limits,
timeouts and provider log handling before public use.

## What visitors can use

- Include current supported river comparisons, access references, historical
  windows, trip budgets, preferences, local saves, offline briefs, the Homer
  directory and box estimator. Preserve the mobile-first interface.
- Keep origin, access needs, deadlines, cost, route assumptions, priorities,
  packing inputs and saved briefs on the device. Current share links can
  contain destination, dates, hours and activity. Show a preview. Exclude
  query strings and request bodies from application, proxy and analytics logs.
  Disclose which date criteria leave the device for historical comparisons.
- A new origin cannot read existing local saves. Explain this before launch.
  Keep the loopback reader usable for earlier briefs. Test deletion, offline
  reopening and recovery after the app updates.
- Keep unconfirmed permissions, live crowd estimates, forecasts, prices,
  inventory and booking unavailable. Keep the private quote and observation
  tools off the public origin. No accounts, payments or tracking in this cut.

## First sizing check

A winter projection measured 52,579 bytes for readings (6,636 bytes gzip)
and 61,105 bytes for the paired KV value. One valid API call uses one KV
read. A visible hosted page rechecks every 15 minutes or at the earliest
expiry. A gap between expiry and a successful update withdraws readings.
Test peak season sizes, billed CPU and usage against [Workers limits](https://developers.cloudflare.com/workers/platform/limits/)
and [KV limits](https://developers.cloudflare.com/kv/platform/limits/) before launch.

For sizing, 24 hourly writes plus up to 24 previous copies cost at most 48
writes per day without manual dispatches. Each run adds one initial KV read
and up to six readbacks. Worker-first asset requests also count toward
request volume. Measure requests per visit and CPU on representative traffic.
Elapsed HTTP time and Worker startup time do not establish billed CPU.

## Local Cloudflare trial

The [trial launcher](../../../website/README.md#local-cloudflare-trial)
replays one local issue. It stages allowlisted assets, the shared Python
comparison code and a single local KV value containing readings and history.
The Worker verifies the pinned hash and original expiry on each request.
Refresh never collects. The trial has no remote bindings.

## Restricted Cloudflare test

The [test builder](../../../website/scripts/cloudflare_preview.py) generates
a small, separate browser test for the three operations. It accepts no input
release. It replays the synthetic summer scenario, exports two sample counts
and their generated history, and displays the original example dates. The
24-hour access window starts at build time. This test cannot certify the
production planner, agency permissions or performance with real payloads.

1. Confirm the free account and a dedicated, empty test KV namespace. Build in
   a new private temporary directory with the account's workers.dev subdomain.
   Keep local research, archives, production assets and the Pages workflow out.
2. Pin the test release and its digest together. Store only the generated
   `issue.json` as `current` in that namespace with an expiry. Deploy the
   matching Worker with a unique random `PREVIEW_PASSWORD` secret. The login
   name is `scout`. Do not put credentials in Git, URLs or command arguments.
3. Verify anonymous requests cannot retrieve the HTML, scripts or API.
   [Worker-first routing](https://developers.cloudflare.com/workers/static-assets/routing/worker-script/)
   applies to every asset. A missing password or expired test denies access.
   Test credentials over HTTPS only on the exact test host. Measure edge CPU,
   test mismatched releases and confirm recovery after [KV propagation](https://developers.cloudflare.com/kv/concepts/how-kv-works/).
4. Retire this separate test and its expiring data after the rehearsal.
   Never automate uploads of loopback releases.

## Delivery sequence and acceptance

| Stage | Work and evidence required to advance |
|---|---|
| 1 · Decide scope and cost | Product owner approves the separate origin, supported features and spending cap. Engine owner records redistribution, attribution, retention and offline rights per source and image. Exclude unapproved data. |
| 2 · Verify the contract offline | Build the public projection with a dedicated validator. Test expired, corrupt, mixed, synthetic, partial and superseded releases, simultaneous promotions and unchanged Android and Pages output. Test that a visit never contacts an upstream agency through the engine. |
| 3 · Select hosting | Compare providers on same-origin routing, scheduled jobs, storage isolation, logging controls, HTTPS, rollback and support. Budget monthly runtime, collection, storage and transfer from measured issue sizes, seasonal frequency and peak requests. Obtain approval before adopting a provider or making a purchase. |
| 4 · Rehearse privately | After staging approval, use a restricted preview with authorized evidence. Run Ruff, pytest, Node and the muted browser suite. Test mobile Chrome on the Galaxy A13, mobile Safari, keyboard, screen readers, zoom, poor connections and loss of the publisher. Demonstrate rollback and check public URLs for accidental exposure. |
| 5 · Pilot and release | Run the [six moderated journeys](16-pilot.md) and apply the [proposed pilot gate](14-delivery.md#verification-and-launch-checklist). Assign support and correction contacts. Review source credits, privacy, terms, domain, HTTPS and redirects. Obtain explicit public launch approval before switching traffic. |
| 6 · Verify production | Check the deployed build and release ID, expiry, notices, date search, blocked trip, packing, save, share and offline recovery. Confirm both existing Pages JSON URLs still work and no private material appears in responses or logs. |

The proposed pilot threshold is zero known critical errors, traceable
recommendations and at least 8 of 10 participants independently explaining
the limitation and next action for each critical journey. Automated tests
do not count as participant sessions.

## Catalog maintenance

Apply the [catalog permissions review](12-operations.md#pl02--catalog-source-permissions)
before any change of audience or reuse. The private worklist distinguishes
directory dependencies from internal evidence and unlinked research.

1. Run `PYTHONPATH=src python website/scripts/catalog_maintenance.py` locally each
   day and before deployment. Replay must match the private inventory. Keep
   output private. Review overdue, disputed and unreviewed records first, then
   the next 14 days. Check event citations expiring on or before the visit.
   Projection changes show what the hosted directory will do without edits.
   Source review deadlines and directory downgrades are different counts.
2. Follow each source's check instructions. Confirm the actual occurrence,
   cancellations, seasonal exceptions and reuse rights. Preserve disputed
   evidence and withhold unsupported claims. Never advance a review date
   merely because a page responds. Archive superseded evidence privately.
3. After approved edits run the [catalog build and verification](../../../website/README.md#run-the-planner),
   repeat the worklist and inspect removals, restorations and downgrades.
   Rebuild and deploy the public Worker with authorization. Compare the
   anonymous directory to engine replay and check worksheet exclusion.
4. After deployment or rollback run
   `PYTHONPATH=src python website/scripts/catalog_maintenance.py --install-monitor-schedule`
   against the matching catalog. Install the matching monitor script beside
   the existing publisher in the private Mac monitor folder. The schedule
   contains review counts by day and SHA-256 digests by transition time only.
   The ten-minute Mac check verifies public access and current projection
   integrity. Changed overdue or two-day counts trigger a separate reminder.
   Missing schedules and mismatches are monitor failures. Verify recovery
   after corrections. These checks require an awake, logged-in Mac.

## PL05 · Recovery rehearsal

Run `PYTHONPATH=src python website/scripts/check_cloudflare.py` with port
8788 free. The disposable local Worker starts empty, accepts a synthetic
issue, loses it to a truncated write and restores a separate copy. Require
503 on loss, identical readings and refresh bytes after restoration, and
the same comparison from the same history. The test uses no live KV writes.

For a live incident, check public scope first. If excluded data is exposed,
restrict traffic before investigating. Separate a Worker regression from
a bad publication by checking the deployed version, issue digest and latest
hourly run. For code rollback, use only a reviewed private build compatible
with the current catalog and API. For missing or damaged data, keep the
unavailable response and use the approved publisher with a fresh replay.
Never extend a deadline or promote `previous` directly. Verify the public
planner, release parity and catalog, then confirm a successful hourly run
and receipt of recovery by the responder. Keep off-machine restore testing
separate until a permitted backup and destination are available.

## Recovery and monitoring

Follow the [source-specific cadence](12-operations.md#collection-and-publication)
once rights and service limits are known. Monitor issue age, time to expiry,
failed jobs, response errors, mismatched releases and disappearing notices.
Inspect each Actions summary for release, deadline and source status.
The midnight Alaska refresh starts a new day. Comparisons stay unavailable
until the new issue arrives. No deadline is extended.
A warning flags failed receipts or less than 75 minutes of remaining coverage.
A successful readback verifies storage at the responding edge only. Check
the actual planner separately.
After a scheduled publication the job compares the last two scheduled start
times. A gap over 75 minutes fails the run after storage verification. Manual
refreshes and drills do not count. In Cloudflare mode the GitHub timer also
fails if no successful hourly publication started in the last 75 minutes.
That check can itself be delayed. Monitor both providers independently.

For a separate Mac check, run [monitor-planner.py](../../../.github/scripts/monitor-planner.py)
with Python 3.11 or later. It checks the homepage, script, worksheet exclusion,
response protections, readings digest, deadlines, catalog and hourly runs. The latest completed hourly
dispatch must succeed within 75 minutes. A pending dispatch can rely on
the preceding result. Manual refreshes and drills do not clear a failure. For a ten-minute user
LaunchAgent, install the monitor and publish-planner.py together in a private
Application Support directory and set `PLANNER_MAC_ALERTS=1`. Only changes
in failure state and recovery trigger notifications. The Mac must be awake,
logged in and online. No planner credentials are used.

To test GitHub Actions failure delivery, dispatch the workflow on main with
`test_notification=true`. Only the intentional failure job should run. Match
its run ID to the received notification and confirm publication was skipped.
Check the dispatch token owner's notifications and those of the last editor
of the [GitHub cron expression](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule).
Warnings alone do not trigger a failed run. Use the earliest applicable
report, gauge or tide deadline. Never reset it on refresh.

On a bad promotion, stop promotion and restore a compatible application and
still-valid release together. Never roll back past a known restriction. If no
safe pair exists, withdraw current comparisons, keep agency references and
dated local briefs accessible, and show when to retry. Require a successful
replay and repeat the affected journey before reopening. The existing Pages
workflow remains independently deployable throughout.
