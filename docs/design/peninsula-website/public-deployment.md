# Kenai Scout · Separate public deployment plan

**Public launch remains a proposal.** Keep the current report and Android v1 URLs on GitHub Pages.
Keep the full planner on loopback until the deployment design and launch are
approved. No separate charter page, hosting account, domain or spending is
part of this plan.

## Recommended deployment

Use a dedicated HTTPS origin for the planner. Serve the existing mobile UI
and a small Python API on the same origin. Run collection on a private
schedule, independently of visitor traffic. A single managed application
with a scheduled job and a restricted release store is the first option to
cost. Choose a provider only after checking the requirements below.

| Option | What it would take | Decision |
|---|---|---|
| Separate planner origin with Python API | One web runtime, scheduled publisher, restricted storage and operational coverage | Recommended. Preserves engine-owned date calculations and the full planner experience. |
| Static files alone | Port historical comparisons to the browser or precompute combinations of dates, thresholds and protected days | Defer. Copying the site would leave its three API calls unanswered. |
| Extend the current report deployment | Couple planner releases to the dashboard and its three-hour publication schedule | Keep separate so a planner outage or rollback leaves existing clients alone. |

## Data flow and ownership

1. **Private job.** Collect only authorized sources, record attempt receipts,
   freeze the inputs and replay with `planning_inputs`. Keep raw captures,
   SQLite files, field observations, invoices and research benchmarks out of
   the web runtime. No browser action may launch a collection.
2. **Release builder.** Produce a versioned, explicitly allowlisted public
   projection and a matching server-only set of permitted historical counts
   for `compare_dates`. Bind both to one release ID. Include observation dates,
   source checks, gaps, warnings, expiry and a change list only for a known
   preceding issue. Never relabel a `local_research` envelope as public.
3. **Promotion.** An independent, read-only validator checks schemas, permitted
   files and fields, digests, references, notice parity and freshness. Promote
   the validated pair atomically by switching one current-release pointer.
   Reject an older job that finishes late. Preserve a previous compatible
   release privately for recovery.
4. **Public app.** Serve only approved UI assets and the three operations
   below. Reuse the engine's pure comparisons. Keep the local
   [preview server](../../../website/scripts/live.py) and its loopback
   restrictions intact. Give the runtime read-only access to the promoted
   pair. It needs no collection credentials or archive access.

| Existing planner operation | Proposed public behavior |
|---|---|
| GET `/api/v1/readings` | Return the current approved projection with issue ID, original timestamps and digest. Check publication provenance separately from byte integrity. |
| POST `/api/v1/refresh` | Recheck the published pointer with an empty request. An unchanged issue keeps its original expiry. |
| POST `/api/v1/vacation` | Require the current `X-Kenai-Release` and at most 8 KiB of validated date criteria. Compute in memory against that issue's history. Reject a changed issue and prompt a reload. |

Version the public envelope and update both browser response validators
together. Keep the [local contract](contract.md#local-planner-transport)
unchanged. Pin each request to one release. Enforce HTTPS, same-origin
requests, bounded request rates and timeouts, no-store API responses and
no referrer leakage. Cache only versioned public assets.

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

One local winter readings response including changes measured 133,714 bytes
raw and 10,084 bytes with trial gzip compression. At 10,000 reads that is
about 1.34 GB raw or 101 MB compressed, excluding UI assets, historical
queries, headers and retries. This is a sizing example. The public projection
does not exist yet. Repeat the measurement with peak-season data, test the
15-minute browser recheck and measure historical query CPU time before
requesting a hosting quote. Compare idle cost and a peak month against the
approved cap, including monitoring and backup retention.

## Local Cloudflare trial

The [trial launcher](../../../website/README.md#local-cloudflare-trial)
replays one local issue. It stages allowlisted assets, the shared Python
comparison code and a single local KV value containing readings and history.
The Worker verifies the pinned hash and original expiry on each request.
Refresh never collects. There is no remote namespace, account binding,
automatic promotion, Cloudflare deployment or scheduled planner workflow.

A winter rehearsal used 154,650 bytes in KV and a 6.09 MiB uncompressed
Worker bundle. For 60 warm requests per case on one development machine,
median loopback latency was 5.0 ms for readings and 5.5 ms for a 62-day
search with 31-day trips. Hosted startup, billed CPU, traffic and seasonal
load remain unmeasured. Check the [Workers limits](https://developers.cloudflare.com/workers/platform/limits/)
and [KV limits](https://developers.cloudflare.com/kv/platform/limits/)
against real usage before committing to free hosting. One valid API call
uses one KV read. A visible page can recheck every 30 seconds once a
pinned issue is 15 minutes old. Set a suitable polling interval before hosting.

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
4. Remove the test deployment and test data when finished. A scheduled GitHub
   Actions publisher for the planner follows hosted verification, source
   permissions and logging review. Never automate uploads of loopback releases.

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

## Recovery and monitoring

Follow the [source-specific cadence](12-operations.md#collection-and-publication)
once rights and service limits are known. Monitor issue age, time to expiry,
failed jobs, response errors, mismatched releases and disappearing notices.
Alert the assigned operator before expiry. Use the earliest applicable
report, gauge or tide deadline. Never reset it on refresh.

On a bad promotion, stop promotion and restore a compatible application and
still-valid release together. Never roll back past a known restriction. If no
safe pair exists, withdraw current comparisons, keep agency references and
dated local briefs accessible, and show when to retry. Require a successful
replay and repeat the affected journey before reopening. The existing Pages
workflow remains independently deployable throughout.
