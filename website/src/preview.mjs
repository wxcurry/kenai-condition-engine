import {setPier} from "./today.mjs"
import {backupLines,checkBackup,checkFishing,renderBackup,renderOuting} from "./backup.mjs"
import {outlook,markNav} from "./scout.mjs"
import {readLive,validUntil} from "./contract.mjs"
import {clearBrief, updateBrief} from "./library.mjs"
import {changes, knownSelection, passageComparison, readings, reviewChanges, savedTime, shareURL} from "./brief.mjs"
import {describeTrip, routeEstimates, compareRoutes} from "./trip.mjs"
import {advisoryText, noticeLabels, relevantNotices, link, addWeatherArt, element, notices, drawPins, card, renderPilot, scope} from "./pilot.mjs"

const find = selector => document.querySelector(selector)
const form = find("form")
const cards = find("#cards")
const status = find("#status")
const content = find("#content")
let revision = 0

let active
function renderOfficial(checks,rows=null) {
  find("#ruleFilter").hidden = !rows
  find("#pendingRule").replaceChildren()
  const panel = find("#officialChecks")
  if (!panel) return
  panel.hidden = !checks
  const days = find("#weatherDays"), links = find("#orderLinks")
  days.replaceChildren()
  links.replaceChildren()
  if (!checks) return
  const fresh = source => source.status === "ok" && Date.now()-Date.parse(source.checked_at)<3*3600000
  const checked = source => new Intl.DateTimeFormat("en-US",{
    timeZone:"America/Anchorage",dateStyle:"medium",timeStyle:"short"
  }).format(new Date(source.checked_at))+" Alaska time"
  const {weather,orders} = checks
  if (fresh(weather)) {
    find("#weatherStatus").textContent = "Checked "+checked(weather)+"."
    for (const forecast of weather.days) {
      const card = element("article")
      addWeatherArt(card,forecast.summary)
      const day = new Intl.DateTimeFormat("en-US",{
        timeZone:"UTC",weekday:"short",month:"short",day:"numeric"
      }).format(new Date(forecast.day))
      const format = value => value === null ? "not available" : value+"°F"
      card.append(element("b",day),element("p",forecast.summary),
        element("small","High "+format(forecast.high_f)+" · Low "+format(forecast.low_f)))
      days.append(card)
    }
  } else find("#weatherStatus").textContent = "No current forecast in the latest update. Check the NWS link below."
  find("#ordersStatus").textContent = fresh(orders)
    ? "Northern Kenai listing checked "+checked(orders)+". "+(orders.items.length
      ? "These regional links are not a determination for your water, species or method."
      : "No unexpired entries were returned by this check. That does not mean fishing is open.")
    : "No current agency listing check. Use the official link below; rules are not verified."
  const byURL = new Map((rows ?? []).map(n=>[n.source_url,n]))
  if (fresh(orders)) for (const order of orders.items) {
    const notice = byURL.get(order.url)
    if (!notice && rows) continue
    const row = element("li"), link = element("a",order.title+" ↗")
    link.href = order.url
    if (notice) {
      row.dataset.kind = notice.classification
      row.append(element("strong",noticeLabels[notice.classification])," · ")
    }
    row.append(link)
    row.append(order.expires ? " · Listed expiration "+order.expires : " · No expiration shown in the index")
    links.append(row)
  }
}

function showAdvisories(record) {
  const rows = relevantNotices(record.context,find("#ruleSpecies").value)
  renderOfficial(record.official,record.data.mode==="public" && record.context.reviewed_notices ? rows : null)
  record.cautions = notices(record.context,record.official)
  const pending = rows.find(n=>n.classification==="pending")
  if (pending) {
    const title = "Statewide advisory · "+noticeLabels.pending
    find("#pendingRule").append(element("strong",title),element("p",advisoryText),
      link("View official regulation update ↗",pending.source_url))
    record.cautions.push(title+" · "+advisoryText+" "+pending.source_url)
  }
}

function render(record) {
  const {data, trip, release} = record
  active = record
  find("#receipt").textContent = "Issued " + data.issued_at + " · Recheck by " + record.expires +
    " · Release " + release
  const species = find("#ruleSpecies")
  species.value = trip.activity==="bank" ? "sockeye" : "general"
  species.onchange = () => {
    if (active!==record) return
    showAdvisories(record)
    updateBrief(record,reopen)
  }
  showAdvisories(record)
  record.routes = routeEstimates(trip,{...data,expires_at:record.expires})
  record.comparison = compareRoutes(trip,record.routes)
  renderPilot(record)
  setPier(record.planning.conditions.lower_kenai_pier,validUntil(record))
  const picker = find("#place")
  const selection = history.state?.selection
  if (selection && !knownSelection(selection,data)) throw Error("Unknown saved water")
  picker.replaceChildren(...data.places.map(p => new Option(p.name, p.id)))
  picker.value = selection?.place ?? "soldotna_creek_park"
  drawPins(data,record.planning.conditions,picker)
  picker.onchange = () => {
    const place = data.places.find(p => p.id === picker.value)
    find("#waters").replaceChildren(
      element("h3", place.name),
      element("b", place.kind === "reach" ? "Reach" : "Navigation only"),
      ...Object.values(place.waters).map(water => element("p", "↳ " + water))
    )
    const water = find("#water")
    const last = history.state?.selection
    water.replaceChildren(new Option("Choose the exact water", ""),
      ...Object.entries(place.waters).map(([id, name]) => new Option(name, id)))
    if (last?.place === place.id) water.value = last.water
    else if (water.options.length === 2) water.selectedIndex = 1
    water.onchange = () => {
      find("#scope").textContent = water.value
        ? water.selectedOptions[0].text + " · Rules unresolved. Check the official maps and orders."
        : "Several waters share this location. Choose one before checking restrictions."
      scope(record,place,water.value)
      const selection = {place:place.id,water:water.value}
      history.replaceState({...history.state,selection},"")
      updateBrief(record,reopen)
    }
    water.onchange()
  }

  find("#dayPlan").after(find("#releaseStatus"))
  status.textContent = "Engine checked " + savedTime(data.issued_at) + " · Alaska date " + data.alaska_date
  find("#update").disabled = false
  find("#summary").replaceChildren(...describeTrip(trip, data).map(line => element("p", line)))
  const [alignment, paired] = passageComparison(data,record.planning.calendar)
  find("#paired").replaceChildren(element("b",alignment),element("div",paired))
  cards.replaceChildren(...data.stations.map(row => card(row, trip, record.planning, {itinerary:true})))
  const facilities = data.places.filter(place => place.kind === "navigation_only")
  const park = facilities.find(place => place.id === "soldotna_creek_park")
  find("#candidate").textContent = park
    ? "Kenai location to research · " + park.name + " — " + park.waters.soldotna_creek_park_kenai
    : "No reviewed Kenai candidate in this report."
  find("#access ul").replaceChildren(...data.places.map(place => {
    const item = element("li", place.name + (place.kind === "reach" ? " · Reach" : " · Navigation only"))
    item.append(element("div", Object.values(place.waters).join(" / ")))
    return item
  }))
  picker.onchange()
  content.hidden = false
  const local = data.mode === "local_research"
  if (local) renderBackup(record.backup)
  find("#fishTrip").hidden = !local
  outlook(record)
  today()
  openStation()
}

function clear(message) {
  clearTimeout(timer)
  find("#windows").onsubmit = null
  find("#update").disabled = true
  find("#reopened").hidden = true
  find("#retry").hidden = true
  active = null
  renderOfficial(null)
  setPier(null,0)
  find("#urgent").hidden = true
  find("#alerts").hidden = true
  find("#alerts").replaceChildren()
  find("#alerts").before(find("#releaseStatus"))
  resetDrive()
  find(".backup").hidden = true
  resetFish()
  find("#fishTrip").hidden = true
  outlook(null)
  clearBrief()
  revision++
  content.hidden = true
  cards.replaceChildren()
  status.textContent = message
}

let timer
async function load(previous, force = false) {
  clear(location.protocol === "https:" ? "Checking published readings…" : "Checking USGS, NOAA, NWS and ADF&G sources…")
  if (force) status.scrollIntoView()
  const request = revision
  const trip = inputs()
  try {
    const record = await readLive(force)
    if (request !== revision) return
    const {data,release} = record
    render({...record, trip, checked:new Date().toISOString(),
      expires:new Date(validUntil(record)).toISOString()})
    if (previous) {
      const prior = {release:previous.release,plan:{version:1,...history.state?.selection}}
      const diff = [...reviewChanges(prior,record),...changes(readings(previous.data), readings(data))]
      status.textContent += previous.release === release
        ? " · Rechecked. Latest verified release unchanged."
        : " · New source check. " + (diff.join(" / ") || "No change recorded for this selection.")
      if (force) status.scrollIntoView()
    }
    return true
  } catch (error) {
    if (request !== revision) return
    const waiting = location.protocol === "https:" && error.cause === 503
    clear(waiting
      ? "No current release. Check official sources below. We’ll retry in five minutes while this page is open."
      : "Verified readings unavailable. Check your connection and clock, then retry.")
    find("#retry").hidden = false
    // Trip edits, manual retries and navigation all cancel this timer through clear().
    if (waiting) timer = setTimeout(()=>load(), 300000)
  }
}

const privateFields = ["origin", "access", "deadline", "departure", "travel", "minimum", "cost", "budget"]
const routeFields = ["routes"]
for (const id of ["40","41"]) {
  const group = find("#route").content.querySelector("fieldset").cloneNode(true)
  group.dataset.station = id
  group.querySelector("legend").textContent = form.elements.destination.querySelector('[value="'+id+'"]').text
  for (const control of group.elements) {
    control.name += id
    routeFields.push(control.name)
  }
  find("#routes").append(group)
}
const preferenceFields = [...find("#preferences").elements].map(field=>field.name)
privateFields.push(...routeFields,...preferenceFields)

function syncRoutes(planner) {
  const fields = planner.elements
  const separate = fields.routes.value==="separate"
  planner.querySelector("#quick").hidden = separate
  fields.travel.disabled = fields.cost.disabled = separate
  planner.querySelector("#routes").hidden = !separate
  planner.querySelector("#preferences").disabled = !separate
  fields.quietExtra.disabled = planner.querySelector("#quiet").hidden = fields.priority.value!=="quiet"
  const preferred = fields.preferred.value, limit = fields.travelLimit.value
  fields.travelLimit.setCustomValidity(preferred && limit && +preferred > +limit
    ? "Your maximum must cover your preferred round trip." : "")
  for (const group of planner.querySelectorAll("[data-station]")) {
    const id = group.dataset.station
    group.disabled = group.hidden = !separate || !["both",id].includes(fields.destination.value)
    const travel = fields["travel"+id].value
    const cost = fields["cost"+id].value
    for (const [key,base,invalid,message] of [
      ["longest",travel,(a,b)=>a<b,"Delayed travel must be at least the round trip."],
      ["outbound",travel,(a,b)=>a>b,"Outbound time must fit the round trip."],
      ["upper",cost,(a,b)=>a<b,"Upper cost must be at least the party cost."]
    ]) {
      const field = fields[key+id]
      field.setCustomValidity(field.value && (!base || invalid(+field.value,+base)) ? message : "")
    }
  }
}

// Disabled routes stay editable during the session but never enter a saved comparison.
function inputs() {
  const trip = Object.fromEntries(new FormData(form))
  for (const key of privateFields) trip[key] ??= ""
  return trip
}

let currentSearch
let currentId

function restore() {
  currentSearch = location.search
  currentId = history.state?.id
  form.reset()
  syncRoutes(form)
  form.elements.end.min = ""
  const params = new URLSearchParams(location.search)
  form.elements.start.value = alaskaDate()
  for (const field of form.elements) {
    if (!field.name) continue
    const value = privateFields.includes(field.name)
      ? history.state?.[field.name] ?? null : params.get(field.name)
    if (value === null) continue
    const original = field.value
    field.value = value
    if (field.value !== value || !field.validity.valid) field.value = original
  }
  syncRoutes(form)
  find("#drive").open = privateFields.slice(2).some(name => form.elements[name].value)
  if (!validDates()) form.elements.end.value = ""
  validDates()
  return load()
}

function validDates() {
  const {start, end} = form.elements
  end.min = start.value
  return end.validity.valid
}

function remember(trip, selection) {
  currentId = crypto.randomUUID()
  const local = {id:currentId,selection}
  for (const name of privateFields) {
    local[name] = trip[name]
  }
  currentSearch = new URL(shareURL(location.href, trip)).search
  history.pushState(local, "", currentSearch)
}

function compare() {
  validDates()
  if (!form.reportValidity()) return
  remember(inputs(),history.state?.selection)
  return load()
}

// Validate the whole local request before changing any control or history entry.
function validSavedTrip(trip) {
  if (!trip || typeof trip !== "object") return false
  const draft = form.cloneNode(true)
  const fields = [...draft.elements].filter(field=>field.name)
  if (Object.keys(trip).length !== fields.length) return false
  for (const field of fields) {
    const value = trip[field.name]
    if (typeof value !== "string") return false
    field.value = value
    if (field.value !== value || field.selectedIndex === -1) return false
  }
  draft.elements.end.min = trip.start
  syncRoutes(draft)
  return draft.checkValidity()
}

function resetDrive() {
  const {scope,admission,journey} = find("#backupVisit").selectedOptions[0]?.dataset || {}
  find("#trailField").hidden = !find("#backupVisit").selectedOptions[0]?.dataset.trail
  find("#trailConfirmed").checked = false
  find("#driveScope").textContent = scope || ""
  find("#quoteField").hidden = !admission
  find("#bookingFields").hidden = admission !== "reserved"
  for (const id of ["partyQuote","bookedStart","bookedEnd","checkInLead"]) find("#"+id).value = ""
  find("#transferFields").hidden = journey !== "transfer"
  for (const id of ["shoreArrival","pickupTime","pickupLead"]) find("#"+id).value = ""
  find("#returnChecks").hidden = !journey
  find("#returnInstructions").textContent = journey==="camp"
    ? "Choose the next day as the trip end date and set the return deadline for that day. Include the entire night in hours available (24 maximum). Confirm both days with the manager."
    : journey==="transfer"
      ? "Enter the complete round trip, arrival at the destination and departure back. Confirm local transport, weather, return check-in and an offline disruption plan."
      : "Confirm weather, tides, sailing status and return to the original harbor with the operator. Keep a disruption plan offline."
  find("#returnConfirmed").checked = false
  find("#offlineReady").checked = false
  find("#bookingConfirmed").checked = false
  find("#backupConfirmed").checked = false
  find("#backupCost").value = ""
}
let backupRevision = 0
function invalidateBackup() {
  backupRevision++
  if (!active) return
  const hadResult = active.backup!==undefined
  delete active.backup
  renderBackup(undefined)
  find(".backup div").replaceChildren()
  if (hadResult) updateBrief(active,reopen)
}
find(".backup").oninput = invalidateBackup
find("#backupVisit").onchange = resetDrive

async function refreshBackup(event,savedId) {
  if (event && find("#backupVisit").value && !find("#backupConfirmed").checked) {
    invalidateBackup()
    find(".backup div").textContent = "Confirm the selected outing before checking it."
    find("#backupConfirmed").focus()
    return false
  }
  const cost = find("#backupCost")
  if (event && ![cost,find("#partyQuote"),find("#bookedStart"),find("#bookedEnd"),find("#checkInLead"),find("#shoreArrival"),find("#pickupTime"),find("#pickupLead")]
    .every(field=>field.reportValidity())) return false
  const drive = event && {
    activity:find("#backupVisit").value,
    confirmed:find("#backupConfirmed").checked,
    cost:cost.value,
    trail:find("#trailConfirmed").checked,
    quote:find("#partyQuote").value,
    booked:find("#bookingConfirmed").checked,
    shoreArrival:find("#shoreArrival").value,
    pickup:find("#pickupTime").value,
    pickupLead:find("#pickupLead").value,
    returnConfirmed:find("#returnConfirmed").checked,
    offlineReady:find("#offlineReady").checked,
    start:find("#bookedStart").value,
    end:find("#bookedEnd").value,
    lead:find("#checkInLead").value
  }
  resetDrive()
  invalidateBackup()
  const token = backupRevision
  const record = active
  find("#checkBackup").disabled = true
  find(".backup div").textContent = "Checking backup…"
  const backup = await checkBackup(record,record.trip,drive,savedId)
  if (active!==record || token!==backupRevision) return false
  record.backup = backup
  renderBackup(backup)
  updateBrief(record,reopen)
  today()
  return active===record
}
find("#checkBackup").onclick = refreshBackup

let fishRevision = 0
const fishBody = find("#fishTrip div")
function resetFish() {
  fishRevision++
  fishBody.replaceChildren()
  find("#fishScope").textContent = find("#fishVisit").selectedOptions[0]?.dataset.scope || ""
  const method = find("#fishVisit").selectedOptions[0]?.dataset.fishery?.split("_").at(-1)
  find("#fishBank").closest("label").hidden = method!=="bank"
  find("#iceFields").hidden = method!=="ice"
  find("#anglerBooking").hidden = !["guided","offshore"].includes(method)
  find("#marineField").hidden = method!=="offshore"
  for (const input of find("#fishTrip").querySelectorAll("input")) {
    if (input.type==="checkbox") input.checked = false
    else input.value = ""
  }
  find("#checkFish").disabled = false
}
find("#fishVisit").onchange = resetFish
find("#fishTrip").oninput = () => {
  fishRevision++
  fishBody.replaceChildren()
  find("#checkFish").disabled = false
}
find("#checkFish").onclick = async () => {
  const record = active
  const select = find("#fishVisit")
  const cost = find("#fishCost")
  if (!record || !cost.reportValidity()) return
  if (!find("#anglerBooking").hidden && ![...find("#anglerBooking").querySelectorAll("input")]
    .every(input=>input.reportValidity())) return
  const drive = {
    confirmed:true,activity:select.value,fishery:select.selectedOptions[0]?.dataset.fishery,
    cost:cost.value,rules:find("#fishRules").checked,bank:find("#fishBank").checked,
    ice:find("#iceToday").checked,icePlan:find("#icePlan").checked,
    quote:find("#anglerQuote").value,start:find("#anglerStart").value,
    end:find("#anglerEnd").value,lead:find("#anglerLead").value,
    booked:find("#anglerGuide").checked,guide:find("#anglerGuide").checked,
    marine:find("#anglerMarine").checked,returnConfirmed:find("#anglerReturn").checked,
    offlineReady:find("#anglerOffline").checked
  }
  resetFish()
  const token = fishRevision
  find("#checkFish").disabled = true
  const result = await checkFishing(record,drive)
  if (record!==active || token!==fishRevision) return
  find("#checkFish").disabled = false
  if (!result || result.blocked) {
    fishBody.textContent = result?.blocked ? "A route exclusion prevents a fishing recommendation." :
      "Fishing check unavailable. Choose an outing, enter all costs and verify the required conditions."
    return
  }
  const lines = backupLines(result)
  lines[0] = result.alternative ? "Recommended fishing outing · "+result.alternative.place : "No verified fishing outing"
  renderOuting(fishBody,lines,result)
  record.fishExpires = result.expires
  today()
}

async function reopen(row) {
  let {trip,place,water} = row.plan
  // Old briefs can lack a whole group. Never silently repair a partial group.
  for (const group of [routeFields,preferenceFields]) {
    if (trip && typeof trip==="object" && group.every(key=>!Object.hasOwn(trip,key)))
      trip = {...trip,...Object.fromEntries(group.map(key=>[key,""]))}
  }
  if (!validSavedTrip(trip)) {
    const message = find("#message")
    message.textContent = "Saved inputs are incompatible. The original brief is still available."
    message.tabIndex = -1
    message.focus()
    return
  }
  // Only recover inputs. Saved text is never a data source.
  remember(trip,{place,water})
  if (!await restore()) {
    if (!find("#retry").hidden) find("#retry").focus()
    return
  }
  const visits = find("#backupVisit")
  visits.value = Array.from(visits.options).some(o=>o.value===row.backupId) ? row.backupId : ""
  resetDrive()
  if (row.backupId && !await refreshBackup(null,row.backupId)) return
  const notice = find("#reopened")
  notice.textContent = "Reopened with the latest readings. Review notices below. Your original brief is unchanged."
  const updates = reviewChanges(row,active)
  if (row.backupId) {
    if (row.backupId!==active.backup?.alternative?.activity_id)
      updates.push("The saved backup is no longer verified. Check the new result before leaving.")
    updates.push(...backupLines(active.backup))
  }
  if (updates.length) {
    const list = element("ul")
    list.append(...updates.map(action=>element("li",action)))
    notice.append(list)
  }
  notice.hidden = false
  markNav("#plan")
  notice.focus()
  notice.scrollIntoView()
}

find("#preset").addEventListener("input", event => {
  if (event.target.value) form.elements.hours.value = event.target.value
})
form.addEventListener("input", event => {
  if (event.target.id === "focus") return
  syncRoutes(form)
  if (event.target.name === "hours") find("#preset").value = ""
  validDates()
  clear("Trip changed. Select Plan trip to recheck the readings.")
})
form.addEventListener("submit", async event => {
  event.preventDefault()
  let target = find("#focus").value
  if (target==="dayPlan") {
    const mode = find("#dayPlan [data-key=mode]")
    if (!mode.closest("fieldset").disabled) { mode.value = "My trip was canceled"; mode.onchange() }
  }
  if (!["itinerary","seward","bay","dayPlan"].includes(target) && !await compare()) return
  markNav(target==="dayPlan" ? "#today" : target==="estimate" ? "#plan" : "#fish")
  if (target==="fish" && active.routes.length) target = "estimate"
  const section = find(target === "fish" ? "#heading" : "#" + target)
  if (section instanceof HTMLDetailsElement) section.open=true
  section.tabIndex = -1
  section.focus()
  section.scrollIntoView()
})
find("#retry").onclick = () => load()
find("#update").onclick = find("#refresh").onclick = () => load(active,true)
function openStation() {
  if (!active || !/^#station-4[01]$/.test(location.hash)) return
  const panel = find(location.hash)
  markNav("#fish")
  panel.open = true
  panel.querySelector("summary").focus()
  panel.scrollIntoView()
}
window.addEventListener("hashchange", openStation)
const alaska = new Intl.DateTimeFormat("en-CA", {
  timeZone:"America/Anchorage", year:"numeric", month:"2-digit", day:"2-digit"
})
function alaskaDate() {
  const parts = Object.fromEntries(alaska.formatToParts(new Date()).map(p=>[p.type,p.value]))
  return parts.year+"-"+parts.month+"-"+parts.day
}

function today() {
  find("#today").textContent = "Today in Alaska · " + alaskaDate() +
    (navigator.onLine ? "" : " · Offline")
  if (!active) return
  clearTimeout(timer)
  const expires = Math.min(validUntil(active),active.backup?.expires ?? Infinity,active.fishExpires ?? Infinity)
  const issued = Date.parse(active.data.issued_at)
  const now = Date.now()
  // A device clock slightly ahead of the server must not cause a fetch loop.
  const recheck = active.data.mode === "public" ? Date.parse(active.checked) + 900000 :
    Math.max(issued + 900000, Date.parse(active.checked) + 30000)
  if (now < issued || now >= expires || (now >= recheck && !document.hidden)) {
    if (!currentId && !location.search && form.elements.start.value===active.data.alaska_date)
      form.elements.start.value = alaskaDate()
    load(active)
    return
  }
  find("#expiry").textContent = "Recheck by " + savedTime(active.expires) + ". Conditions can change earlier."
  const next = document.hidden ? expires : Math.min(expires,recheck)
  timer = setTimeout(today,Math.max(250,next-now))
}
today()
document.addEventListener("visibilitychange",today)
for (const event of ["pageshow","online","offline","focus"]) window.addEventListener(event,today)
find("form [type=submit]").disabled = false
document.addEventListener("click", event => {
  const anchor = event.target.closest("a")
  if (!anchor?.getAttribute("href")?.startsWith("#") || event.metaKey || event.ctrlKey || event.shiftKey) return
  if (anchor.hash.startsWith("#explore/")) return
  event.preventDefault()
  const target = anchor.hash
  if (target==="#today") find("#dayPlan").open = true
  const nav = ["#today","#fish","#explore","#plan","#saved"]
  markNav(nav.includes(target) ? target : "#fish")
  history.replaceState(history.state, "", target)
  if (target.startsWith("#station-")) return openStation()
  const section = find(target)
  if (section instanceof HTMLDetailsElement) section.open = true
  if (target === "#drive") markNav("#plan")
  if (target === "#legend") find("#facilities").open = true
  section.tabIndex = -1
  section.focus()
  section.scrollIntoView()
})
history.scrollRestoration = "manual"
window.addEventListener("popstate", event => {
  if (location.search !== currentSearch || currentId !== event.state?.id) restore()
})
restore()

find("#tripDates").addEventListener("click",event => {
  const {start,end} = form.elements
  if (!start.validity.valid || !validDates()) {
    event.preventDefault()
    find("#dates").open = true
    const invalid = start.validity.valid ? end : start
    invalid.reportValidity()
    return
  }
  event.currentTarget.hash = new URLSearchParams({start:start.value,end:end.value || start.value})
})
