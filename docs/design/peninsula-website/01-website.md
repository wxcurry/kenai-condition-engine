# 01 · The website from first visit to return trip

## Navigation and content

Use **Today · Fish · Explore · Plan · Saved** as the primary destinations. Keep Compare and the public access map one action away from Fish. Put Search, accessibility preferences, notices and “Why this result?” within reach on every page. Show a dated coverage banner when a route has only historical information. Name the area on every deep link.

| Proposed path | First question and controls | Answer and next action |
|---|---|---|
| `/` and `/today/` | Where are you based, what do you want to do, when are you free? | Conditions affecting the selected place, primary option, reason, backup, recheck time and Save |
| `/fish/` | Species, day or weekend, bank, boat, guided or personal use | Sport and personal use kept separate, run cards, open questions, compare and rules |
| `/fish/runs/{series}/` | Where are we in the run? | Daily and cumulative counts, normal range, last observation, method, revisions, historical and qualified forecast tabs |
| `/fish/compare/` | Two or three waters, one target and a shared period | Aligned measures, exclusions, nearest comparable option, “Why can't these be ranked?” |
| `/fish/rules/` | Water, segment, date, activity, applicable eligibility, species, method, intent | Reviewed restrictions, applicability gaps, official links and effective dates |
| `/access/` and `/places/{slug}/` | Public facilities that meet hard needs | List or map, amenity evidence, travel, costs, linked waters, notices, save this entrance |
| `/places/{slug}/crowds/` | Parking, launch queue, beach or platform? | Latest evidence, typical pattern, projected band when qualified, other facilities |
| `/plan/drive/` | Origin, departure, return, budget, patience with crowds | Time available, trade-offs, another day or destination, missing checks |
| `/plan/dates/` | Flexible week or booked dates? | Calendar with range, support years, alternatives, update reminders |
| `/plan/day/` and `/plan/change/` | Fixed commitments, party needs, transport, cancellation | Timed itinerary, conflicts, alternate itinerary, printable handoff |
| `/explore/{town}/` | Interests, cost, duration, gear, accessibility | Indoor, outdoor, tide and wildlife opportunities plus dated seasonal notes |
| `/marine/` and `/tides/` | Port, excursion type, station, date | Exposure by segment, forecast age, official advisories, tide events and limitations |
| `/transport/` and `/trails/` | Pickup, destination, latest return, luggage | Sourced schedule legs, buffers, access notes, operator confirmation checklist |
| `/charters/` and `/catch-home/` | Compare suitable trips or price a catch | Verified operator cards, estimate breakdown, handoff to provider |
| `/report/` | What happened on your outing? | Review consent, send once, receipt, correction and withdrawal |
| `/saved/` and `/alerts/` | Which plans and changes matter? | Local saves, refreshed differences, watch settings and delete controls |
| `/accuracy/`, `/methods/`, `/sources/`, `/coverage/` | How reliable is this answer here? | Issued predictions, misses, denominators, source status and known gaps |
| `/partners/`, `/pricing/`, `/help/` | How can I update a listing, get help or buy access? | Change request, transparent terms, receipt recovery and support |
| `/about/`, `/privacy/`, `/accessibility/`, `/corrections/` | Who owns this and how can I challenge it? | Contacts, editorial independence, data controls, correction record |

Paths are logical. Respect the existing Pages project prefix if hosted there. Each durable route needs a static or server-rendered title, canonical URL, heading, description, Alaska date and links back to the parent place. Redirect old public slugs. A retired facility page explains the retirement and links to alternatives. Keep personalized plans, searches, account routes and draft content out of search indexes.

## First-screen layout

1. Show area, local date, network state and last meaningful update. Offer Today, Tomorrow, This weekend and Pick dates. Echo exact dates, especially on Sunday. Use the next full Saturday–Sunday pair for the weekend shortcut and offer the remainder of this weekend separately.
2. Ask “Fish, explore, or change a plan?” and accept a place or corridor. Defaults are editable. Do not request GPS on page load. An optional approximate-location action suggests a town and immediately discards coordinates.
3. Put applicable official notices above every affected result. Keep active, unresolved and unverified states distinct. If the result is withheld, display that explanation where the recommendation would normally appear.
4. Present one action, one alternative and the constraint that matters most. Show travel, activity time, confidence in the evidence and cost range without opening a chart. Offer Change priorities, Compare, Save and Sources.
5. Expand to observations, forecasts and history in separate labeled sections. A chart always has a table, units, station, sampling dates, gaps and a link to the original source. A dashed prediction starts after the issue boundary. Do not interpolate missing days.
6. End with the next check, backup, source corrections and an optional “Was this useful?” prompt. Keep all official notices visible when users return via browser history.

## Representative end-to-end tests

| Person and starting constraint | Required sequence | If the preferred plan fails |
|---|---|---|
| Resident driving from Anchorage for personal use | Select eligibility category, beach, method, departure and hard return → compare North, South and Kasilof → inspect orders, facilities and tide references → save | An unknown order stops an actionable recommendation. Offer the official check and a different verified activity |
| Local avoiding July traffic | Select Soldotna errands, desired time and parking tolerance → view dated corridor issues and congestion evidence | Show verified incident details and alternate time. Avoid claiming stores have supplies |
| First-time bank angler | Select no boat, no waders preferred, restroom essential, walking limit → browse known public access → choose actual water and view rules | A launch alone cannot satisfy bank access. Show unknown amenities separately and equipment rental contacts if verified |
| Returning angler | Open saved Russian River confluence → choose marked water → inspect current orders and change history | Never inherit nearby mainstem decisions. Recheck after a changed document |
| Family planning one week in July | Lock flights, compare two date ranges and species → review historical variability → shortlist guide or DIY → set reminder | Explain when historical runs overlap poorly. Keep a flexible alternate day and an indoor backup |
| Homer charter party | Compare private and shared options → review route comfort → estimate processing and flight deadlines | A missed freeze deadline invalidates that baggage option. Offer shipping or operator confirmation |
| Seward visitor without a car | Enter train check-in and luggage pickup → cancel tour → rebuild from current town | A route with no verified return becomes a candidate to confirm, never the primary plan |
| Kachemak Bay overnight visitor | Choose drop-off, pickup, trail variant and available daylight → save evidence offline | A trail conflict or missing return booking leaves an explicit incomplete itinerary |

## Interaction details

- Preserve filters, scroll position and map selection across Back, Compare and detail views. Show changed constraints as removable chips with accessible text. Reset asks before clearing an edited itinerary.
- Use labeled inputs with examples, an error summary linked to fields, time-zone text and explicit currency. Validate date order, party counts, minimum time, incompatible methods and return deadlines before running a search. Keep valid answers after errors.
- At phone width stack comparisons by measure with persistent place names. Offer one-column list mode alongside a touch map. Keyboard selection, Escape, visible focus, non-color status labels, 200% zoom and reduced motion are release tests. Keep reference links usable without scripts.
- Distinguish first load, refreshing an existing answer, empty results, unsupported scope, upstream failure, incompatible schema, expired and offline. Show the previous answer as dated history during refresh. Never quietly relax mobility, cost or time requirements.
- Use plain English first. Expand agency names once, explain terms such as passage and datum, support miles or kilometers and familiar temperature units, and retain original agency units for verification. Test translation demand before adding languages. Human review is essential for translated rules.
- Give every community page local content and an owner. Publish sitemap entries only for meaningful, maintained pages. Suppress empty filter combinations, misleading “live” titles, expired event snippets and copied operator descriptions. Test direct navigation after a cold reload.

## Save, share and print

Store an optional local trip record with version, public place IDs, date range, activity, selected legs, creation time and evidence bundle ID. Keep costs, accessibility details and residency out of shared URLs. Show the exact redacted preview before sharing. Recipients reopen public facts and recheck availability. Never publish a personal itinerary by default.

A printable day sheet fits the primary plan and backup on the first page. Include departure, hard deadlines, contacts, official links, last successful checks, unknowns and “recheck before leaving.” Additional pages carry evidence and route details. A paper copy has no live status. Local deletion clears the saved record, cached personal data and any pending submission after an explicit warning.
