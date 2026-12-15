# 12 · Tools, publishing and ongoing operation

## What operators need

Start with repeatable local commands and reviewed configuration files. Add a private administrative interface only where nontechnical editors need access. These are proposed capabilities, not current CLI commands.

| Tool | Required behavior and proof |
|---|---|
| Coverage editor | List place × activity × date × evidence, resolve IDs, flag overlapping geometry, show last review and preview exactly what changes |
| Source inspector | Compare last attempt, successful response, content hash, parsed rows, expected range, missing units and changed structure. Replay a permitted fixture offline |
| Regulatory desk | Side-by-side document diff, dated scope, unmatched notices, approval trail and before/after blocked decisions |
| Model laboratory | Freeze as-of inputs, run baselines, inspect errors and exclusions, record promotion evidence and revert a single model |
| Journey simulator | Run a synthetic request at a frozen time, show rejected candidates and dependency tree, compare two policies and export a redacted receipt |
| Service editor | Validate schedule calendars, exceptions, price basis, pickup points, permissions and expired partner information |
| Report moderation | Review flags, appeals, withdrawals, small-cell risks and downstream recomputation |
| Release console | Stage a bundle, validate hashes and references, preview representative pages, compare to prior release, verify public receipt and restore a prior version |
| Support console | Find a public decision by release and redacted request reference. Investigate failed alerts or payments only within assigned role |

## Collection and publication

Build a source registry with an owner and budget for each endpoint. These are initial **service targets to investigate**. Access terms, upstream publication cadence and demonstrated reliability take precedence. Never promise these intervals on the existing three-hour schedule.

| Family | Candidate check schedule | If the target cannot be met |
|---|---|---|
| Active hazards and applicable orders | Investigate event subscriptions or 5–15 minute checks in supported periods, plus review on document changes | Direct official links and time-stamped checks. Suppress time-sensitive assertions |
| Road incidents, parking and launch feeds | 5–15 minutes during staffed hours if permitted | Recent status with age, then unknown. Remove “live” |
| Weather, marine, gauges | 30–60 minutes or source issuance cadence, plus warning events | Enforce parameter and valid-period policy, suppress affected summaries |
| Sonar and weir series | Around actual posting windows in season, revisit recent revisions daily | Carry the observation date and gap. Never estimate a missing day as zero |
| Predicted tide and daylight tables | Precompute supported periods, check corrections and time-zone changes | Remove unsupported windows and point to authority |
| Operators, prices, trails and services | Before season, on provider updates, weekly checks during use and immediate closure review | Expire affected price, connection or eligibility. Offer contact |
| Historical seasons and model review | At finalization and revisions, formally before next season | Preserve dated comparison and withhold unreviewed forecast |

Calculate peak requests as enabled endpoints × polls × retries, including burst overlap. Deduplicate shared requests, honor retry guidance and conditional fetches, use timeouts and bounded backoff, isolate repeated failures and record skipped polls. Compute transfer and storage from actual payload sizes and permitted retention. Test winter and peak schedules separately.

1. Collect outside the visitor request. Persist attempts, safe original evidence and health. Enforce endpoint allowlists, size limits, type checks, redirect policy and unit/structure checks.
2. Build from one input manifest with a frozen clock. Create notices first, scope facts, run enabled models, generate decisions, validate all references, render accessible pages and add the manifest.
3. Reject broken schemas, unresolvable IDs, leaked private fields, unexpected record collapse, inconsistent timestamps, partial assets or mismatched versions. Quarantine one domain if it can be independently disabled. Never discard a known restriction on a failed refresh.
4. Stage an immutable version, compare source revision immediately before promotion and regenerate on a bounded race. On Pages, deploy a complete compatible artifact with the manifest and required older referenced files. With object storage, switch the final pointer only after files are available.
5. Verify the public release ID, hashes, timestamps, representative links, exact v1 payload, rendered warnings and service worker behavior from a clean session. Detect stale edge caches. Store a release receipt. A successful CI build alone does not establish public delivery.
6. If verification fails, stop promotion, restore compatible application files, keep the latest valid restrictions and mark expired data unavailable. Never roll a closure back to an obsolete open state. Rebuild with corrected facts and notify affected watchers.

## Browser performance, accessibility and offline behavior

- Proposed first-view targets on representative mobile hardware are under 200 KB compressed HTML, critical CSS, JS and facts before optional images or maps, largest contentful paint within 2.5 seconds, interaction latency within 200 ms and layout shift below 0.1 at the 75th percentile. Validate budgets on real constrained networks.
- Render essential text and authority links without JavaScript. Lazy-load maps, long histories and media. Use responsive assets, explicit dimensions, sensible cache keys and small per-area payloads. Test cold and repeated views, weak network and interrupted downloads.
- Target [WCAG 2.2 AA](https://www.w3.org/TR/WCAG22/). Test headings, landmarks, keyboard, screen reader, focus restoration, touch, high contrast, zoom, reduced motion, label association, table navigation and error recovery manually and automatically.
- Offer an explicit offline download with size estimate, last sync, terms and delete control. Cache a versioned shell, permitted facts, contacts and a static overview only after a complete download. Scope the worker to the chosen website path. Avoid intercepting existing v1 consumers.
- Recompute expiry on open, resume and network change. A saved forecast becomes history after expiry. Offline access never reports a successful fresh order or alert check. An incorrect local clock prompts a recheck. Never cache private API responses, payment pages or restricted tiles.
- Test a full cache, evicted storage, browser-private mode, partial update, new incompatible schema and a device going offline halfway through a trip. Preserve the last complete permitted copy until replacement succeeds.

## Trust, maintenance and incident handling

Use least-privilege roles for editor, regulatory reviewer, moderator, operator representative, model reviewer, support and publisher. Separate approvals for rule changes, model promotion and finances. Use managed credentials with multifactor authentication for privileged access after approval. Keep secrets, private submissions, exact personal locations, provider tokens and raw operational logs out of Git and public builds.

Validate user and partner data, escape rendered values, restrict links, use secure sessions, appropriate cross-site protections, rate limits and a restrictive content policy supported by the chosen host. Review dependencies, access logs, retention and incident response before private features. Encrypt sensitive storage and backups. Test restoring, deletion replay and credential rotation.

Monitor source lag and error rate by scope, observation age, approval backlog, publish latency, stale visits, broken routes, unsupported decisions, model drift, alert failures, refund disputes and cost per completed plan. Use privacy-preserving counts with no raw trip queries. Assign primary and backup coverage for peak season. If staff cannot cover time-sensitive reviews, downgrade the product promise automatically.

| Incident | Contain | Recover and prove |
|---|---|---|
| Wrong rule, missing hazard or unsafe implication | Disable affected recommendation and messages immediately. Post official links and scope | Verify authority, second review, corrected release, saved-plan invalidation and incident record |
| Incorrect station, units or forecast drift | Disable affected model and downstream rank, keep unrelated observations | Replay fixtures, compare baseline, review and re-enable by scope |
| Source or publish outage | Display age and unknown state. Freeze stale messages | Retry with limits, verify public receipt and check dependency freshness |
| Personal data exposure | Restrict access, stop affected publishing and involve designated incident owner | Review obligations, remediate, audit backup and deletion behavior before reopening |
| Business dispute or bad price | Remove affected offer from comparisons | Verify rate basis and correct affected quotes. Keep unrelated listings available |

Define recovery objectives by class before launch. Target immediate suppression of critical claims, restoration of basic public reading from the prior valid bundle within one hour and restoration of private records under an approved recovery agreement. Rehearse failures before peak season. Review operational burden, correction history and unmaintained pages after each season.

### Read-only synthetic restore drill

Retain the trusted directory name printed by the engine handoff command separately
from the transfer. Copy the full bundle, including schemas, into a fresh staging
directory. From the engine root run
`python -m kenai_engine.peninsula.inspect_handoff STAGING TRUSTED_ID`.
The ID is the original 64-character directory name. The command checks the tree
and reports byte count and scenario release IDs without regenerating artifacts.
Reject a mismatch, restore a verified copy, then test the browser pins separately.
A digest from the recipient's copy alone does not verify the transfer.

## P35 · One-hub expansion review

Start with the Soldotna pilot. Run from the engine root with the private inventory
and its matching SQLite snapshot. Keep reports and evidence outside the repository
and hosted assets. The audit contains internal owners.

```sh
PYTHONPATH=src python -m kenai_engine.peninsula.hub_audit soldotna
PYTHONPATH=src python -m kenai_engine.peninsula.hub_audit soldotna --reviews "$PRIVATE_REVIEW_FILE"
```

1. Check every location, including those without visible listings. Resolve manager
   placeholders, source ownership, cadence, deadlines, disputed evidence and
   current or upcoming closures. Renew sources before Alaska midnight on the due date.
2. Record one JSON object per location in a private array. Copy `place` and
   `fingerprint` from the report. Supply `reviewer`, `reviewed` and `expires`
   (dates YYYY-MM-DD). Use non-sensitive evidence references for the three checks below.
   Record actual boolean outcomes. Missing evidence keeps the hub on hold.
   - `support_test`, `support_confirmed` — test a correction, escalation and
     rollback with the assigned responder, including out-of-hours coverage.
   - `community_evidence`, `impact_accepted` — document local manager and community
     feedback, parking pressure, access, wildlife sensitivity and stop conditions.
   - `surfaces_checked`, `surfaces_passed` — record the tested build and applicable
     directory, Today, wildlife, itinerary, fishing, backup, saved and offline
     journeys. Exercise expired evidence, withdrawal and recovery on each.
3. Exit 1 means hold. Changed catalog evidence or expired reviews require a new
   check. Repeat after a deployment, new concern or change to any enabled surface.
   Exit 0 invites manual review only. Verify the referenced records independently
   before approving a single hub. Neither result publishes, changes planner access,
   nor authorizes adding another hub.

## PL02 · Catalog source permissions

The private catalog and the [limited readings authorization](phase-0.md)
have separate scopes. The legacy `public_facts` field is an eligibility
check for private trip calculations. It cannot clear public distribution.
A Verified description indicates evidence review only.

From the engine root, run these checks against a replayed inventory.
Keep the resulting reports, reviewer identities and supporting documents
outside Git, the website and build artifacts.

```sh
export PYTHONPATH=src
python -m kenai_engine.peninsula.source_permissions
python -m kenai_engine.peninsula.source_permissions --receipts "$PRIVATE_DECISIONS" --use directory
```

1. Resolve directory dependencies first, including identity, indoor setting,
   dated events and suspended listings that can reappear without deployment.
   For every disputed or unreviewed record, inspect the affected IDs before
   restoring any fact. Preserve unlinked research for provenance. Internal
   evidence needs a separate review before adding it to a public feature.
2. Check the primary authority, applicable terms and exceptions for the exact
   fields. Record who may fetch, at what rate, which transformations are
   permitted, raw and derived retention limits, required credit and links,
   scope of display, caching, commercial use and withdrawal terms. If unclear,
   withhold the claim or replace it with an approved direct link. A working
   URL, federal domain or acknowledgment of a request cannot establish consent.
3. Use a private JSON array with one decision per source. Copy `source` and
   `fingerprint` from the report. Record `reviewer`, `reviewed` and `expires`
   (Alaska dates), `authority` (reference to the grant or applicable policy),
   `attribution`, `fetch`, `transformation` and `retention` (specific terms).
   Set `processing_allowed` true only when the collection and handling comply.
   Record independent booleans for `directory`, `offline` and `commercial`.
   Unknown means false. Revoke by withdrawing the receipt or denying the use.
4. Repeat with `--use offline` or `--use commercial` for those additional uses.
   Both require directory permission. Changes to the source, linked records or
   listing scope invalidate the fingerprint. Recheck before the earlier expiry.
   Exit 1 holds the proposed release, exit 2 indicates invalid input. Exit 0
   requires independent manual review of the actual authority and rendered
   credits. The command cannot publish or change the private login.
5. Review wildlife copy, photos, maps, provider links, readings, saved exports
   and any new surfaces separately. Require the [hub review](#p35--one-hub-expansion-review)
   and explicit release approval. If rights are withdrawn, remove affected
   material, rebuild and verify the private package, and address retained copies.
