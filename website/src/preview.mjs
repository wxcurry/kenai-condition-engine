import {outlook,markNav} from "./scout.mjs"
import {readLive,validUntil} from "./contract.mjs"
import {clearBrief, updateBrief} from "./library.mjs"
import {changes, knownSelection, passageComparison, readings, reviewChanges, savedTime, shareURL} from "./brief.mjs"
import {describeTrip, routeEstimates, compareRoutes, states} from "./trip.mjs"
import {element, link, notices, drawPins, gauge, renderPilot, scope, stationDetails} from "./pilot.mjs"

const find = selector => document.querySelector(selector)
const form = find("form")
const cards = find("#cards")
const status = find("#status")
const content = find("#content")
let revision = 0

function card(row, trip, planning) {
  const {destination} = trip
  const article = document.createElement("article")
  const role = destination === "both" ? "" :
    row.station_id === destination ? "Selected · " : "Alternative · "
  const source = link("ADF&G · " + row.river + " counts ↗", row.source_url)
  const observation = row.observation
  const stage = planning.conditions.stages.find(g=>g.station_id===row.station_id)
  const series = element("details", "")
  series.id = "station-" + row.station_id
  const permalink = element("a", "Open " + row.river + " station")
  permalink.href = "#" + series.id
  series.append(element("summary", row.river + " station details"), element("p",
    "Sockeye · Run " + row.run_id + " · Station " + row.station_id +
    " · Independent station observations."))
  stationDetails(series, row, planning, trip.start)
  article.append(
    element("small", role + row.reach + " · Station " + row.station_id),
    element("h3", row.river),
    element("strong", observation ? observation.daily_count + " fish" : states[row.state]),
    element("p", observation ? "Observed " + observation.day : "No count available"),
    element("p", "Six-day trend · " + row.trend),
    source, element("p",gauge(stage)),
    link("USGS · Reference gauge ↗","https://waterdata.usgs.gov/monitoring-location/USGS-" + stage.gauge_id + "/"),
    series, permalink
  )
  return article
}

let active
function render(record) {
  const {data, trip, release} = record
  active = record
  find("#receipt").textContent = "Issued " + data.issued_at + " · Recheck by " + record.expires +
    " · Release " + release
  record.cautions = notices(record.context)
  record.routes = routeEstimates(trip,{...data,expires_at:record.expires})
  record.comparison = compareRoutes(trip,record.routes)
  renderPilot(record)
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

  find("#today").after(find("#releaseStatus"))
  status.textContent = "Engine checked " + savedTime(data.issued_at) + " · Alaska date " + data.alaska_date
  find("#update").disabled = false
  find("#summary").replaceChildren(...describeTrip(trip, data).map(line => element("p", line)))
  const [alignment, paired] = passageComparison(data,record.planning.calendar)
  find("#paired").replaceChildren(element("b",alignment),element("div",paired))
  cards.replaceChildren(...data.stations.map(row => card(row, trip, record.planning)))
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
  find("#urgent").hidden = true
  find("#alerts").hidden = true
  find("#alerts").replaceChildren()
  find("#alerts").before(find("#releaseStatus"))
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
  const notice = find("#reopened")
  notice.textContent = "Reopened with the latest readings. Review notices below. Your original brief is unchanged."
  const updates = reviewChanges(row,active)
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
  if (target!=="itinerary" && !await compare()) return
  markNav("#fish")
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
  const expires = validUntil(active)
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
  event.preventDefault()
  const target = anchor.hash
  const nav = ["#today","#fish","#explore","#plan","#saved"]
  markNav(nav.includes(target) ? target : "#fish")
  history.replaceState(history.state, "", target)
  if (target.startsWith("#station-")) return openStation()
  const section = find(target)
  if (section instanceof HTMLDetailsElement) section.open = true
  if (target === "#drive") markNav("#plan")
  section.tabIndex = -1
  section.focus()
  section.scrollIntoView()
})
history.scrollRestoration = "manual"
window.addEventListener("popstate", event => {
  if (location.search !== currentSearch || currentId !== event.state?.id) restore()
})
restore()
