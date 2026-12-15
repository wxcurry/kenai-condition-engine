# Mission statement

Help people decide **where to go on the Kenai Peninsula, when to leave, what to expect, and what to do if the plan falls through**. Give anglers a reliable way to compare fishing opportunities, residents a way to avoid wasted drives and crowded facilities, and visitors a way to fit a memorable day around weather, cost, transportation and fixed reservations.

The website will bring official observations, dated local knowledge, verified public access, forecasts and voluntary reports into a single trip plan. It will ask only for constraints that change the answer. Each recommendation will name the place and time it covers, explain what changed, identify missing evidence and offer a realistic alternative when one exists. When the evidence cannot support a trip, the site will explain what to check next. People will be able to read, save, share and print that reasoning from a browser without installing anything.

## Kenai Peninsula Decision Engine

**Master plan · December 2026**

Start the [local fishing planner](../../../website/README.md#run-the-planner) for current
gauge readings, seasonal counter status, notices and historical comparisons.
See the [Phase 1 website handoff](website-handoff.md) and [engine commands](contract.md).
The [trip calculator](trips.md), [historical calendar](calendar.md) and [saved-trip comparisons](changes.md)
are available locally. [Phase 0 research](phase-0.md) explains the outstanding evidence gates.
The [website](../../../website/README.md) and Python engine share a repository.
The trip selector centers destination, dates and activity with an optional starting town.
The [separate public deployment plan](public-deployment.md) proposes how to
serve the full planner while preserving the existing Pages report and Android URLs.

The working name describes the project. Brand, domain, hosting, staffing, commercial terms and launch are open decisions. This is a design proposal for a website. Existing app consumers remain supported. The examples below are design fixtures, never current conditions or fishing instructions.

### What a good answer feels like

> **Should we drive to the Kenai to dipnet tomorrow?**
> We have a new count from the upriver sonar. We don't have a verified report from either beach for tomorrow's tide. The north lot status is old. Check the city's facilities page and the current personal-use orders before you leave. Save both beaches and compare Kasilof separately.

> **Can we fish from shore for two hours with Grandpa?**
> Compare established platforms by walking distance, surface, steps, seating and restrooms. Exclude places with unverified step-free access if that is essential. Show the matching water and rules separately. Offer a nearby non-fishing stop the whole family can use.

> **Our Seward boat tour was canceled. We have a train to catch.**
> Keep the train, luggage pickup and check-in time fixed. Rebuild the open part of the day from reachable activities, leave time to return, and list the schedule or reservation that still needs confirmation.

### The first useful release

Build the journey from **a date and a question to one explained comparison**. Start with Kenai and Kasilof sockeye observations, public Kenai access, a date selector, a source-backed alternative and a saved trip card. Support the answer “we can't compare those yet.” Launch short-term predictions, personalized rankings and alerts in stages as their evidence and delivery systems qualify. A person planning in winter should still get a useful historical calendar and a list of things to reconfirm.

| Reader | Start here | Decision to make |
|---|---|---|
| Product owner | [01 · Website and journeys](01-website.md), [14 · Delivery](14-delivery.md), [16 · First build](16-pilot.md) | What should a visitor be able to finish first? |
| Engine maintainer | [02 · Current system](02-current-system.md), [03 · Data contracts](03-data.md) | What can we reuse without changing existing reports? |
| Fisheries and science | [04 · Waters and fisheries](04-fisheries.md), [05 · Forecasting](05-forecasts.md) | Which claims have acceptable evidence? |
| Trip planner team | [06 · Decisions](06-decisions.md), [07 · Access and crowds](07-access.md) | How do we build a feasible recommendation? |
| Community and trust | [08 · Reports and alerts](08-community.md), [12 · Operations](12-operations.md) | How will people contribute safely and keep information current? |
| Tourism and partners | [09 · Coastal activities](09-coast.md), [10 · Itineraries](10-itineraries.md), [11 · Commercial tools](11-business.md) | How will a canceled outing, a charter or a catch get handled? |
| Research lead | [13 · Research register](13-research.md), [15 · Sources](15-sources.md) | Which facts, permissions and customer behaviors need validation? |

### Coverage of the ten opportunity areas

| Area | Commitment in this plan | Evidence of completion |
|---|---|---|
| 1. Opportunity portfolio | Fishing first, then trip logistics, then Peninsula activities | Every opportunity has a delivery package and fallback in 14 |
| 2. Prediction and competitors | Track six products and test statistical and machine-learning challengers | Reproducible comparisons in 05, 13 and 15 |
| 3. Angler questions | Timing, drive value, fish location, crowds, public access and rules | Trips and negative cases in 01, 04, 06 and 07 |
| 4. Fishing-adjacent decisions | Processing, shipping, charter fit and marine comfort | Comparable quotes and route evidence in 09 and 11 |
| 5. Visitors and residents | Daily recommendations, cancellations, Seward, Kachemak Bay, tides and wildlife | Feasible time blocks and fallback plans in 09–10 |
| 6. Eleven prediction targets | Each gets a target, baseline, validation and suppression policy | Model ledger in 05 and consented effort workflow in 08 |
| 7. Differentiation | Explanations, public results, alternatives, preferences, notifications and offline trips | Browser and publishing tests in 01, 06, 08 and 12 |
| 8. Revenue | Six pricing tests, local partnerships and independent ranking | Purchase, refund and bias tests in 11 |
| 9. Sequencing | Fishing decisions, complete fishing trips, Peninsula-wide planning | Dependencies, owners and release gates in 14 |
| 10. Five priorities | Worth the Drive, river comparison, crowds, catch prediction and vacation dates | Five outcome tests in 14, including the option to withhold a model |

### Geographic boundary

Recommend destinations on the Kenai Peninsula and the adjoining waters and across-bay trips served by its communities. Anchorage can be an origin, an airport connection or a source of drive time. A home city can be a shipping destination. Neither expands the tourism catalog. Plan around named corridors and operators, never a generic Alaska-wide feed.

### Success

The primary measure is the share of sampled planning sessions in which someone can identify a feasible next action, its biggest uncertainty and a fallback, then confirms the answer helped. Include decisions to wait or cancel. Ask a short voluntary follow-up and report response bias and unknown outcomes. Also track missed constraints, unsupported claims, forecast error and community impact. A longer visit, more bookings or a bigger harvest alone cannot establish success.
