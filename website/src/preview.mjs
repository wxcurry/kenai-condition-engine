import {outlook,markNav} from "./scout.mjs"
import {readPilot} from "./contract.mjs"
import {clearBrief, updateBrief} from "./library.mjs"
import {changes, knownSelection, passageComparison, readings, shareURL} from "./brief.mjs"
import {describeTrip, states} from "./trip.mjs"
import {element, link, notices, drawPins, renderPilot, scope, stationDetails} from "./pilot.mjs"

const find = selector => document.querySelector(selector)
const menu = find("#scenario")
const form = find("form")
const cards = find("#cards")
const status = find("#status")
const content = find("#content")
let revision = 0

function card(row, destination, planning) {
  const article = document.createElement("article")
  const role = destination === "both" ? "" :
    row.station_id === destination ? "Selected · " : "Alternative · "
  const source = link("ADF&G · " + row.river + " counts ↗", row.source_url)
  const observation = row.observation
  const series = element("details", "")
  series.id = "station-" + row.station_id
  const permalink = element("a", "Open station link")
  permalink.href = "#" + series.id
  series.append(element("summary", "Station details"), element("p",
    "Sockeye · Run " + row.run_id + " · Station " + row.station_id +
    " · Independent station observations."))
  stationDetails(series, row, planning)
  article.append(
    element("small", role + row.reach + " · Station " + row.station_id),
    element("h3", row.river),
    element("strong", observation ? observation.daily_count + " fish" : states[row.state]),
    element("p", observation ? "Observed " + observation.day : "No count available"),
    element("p", "Six-day trend · " + row.trend),
    source, series, permalink
  )
  return article
}

let active
function render(record) {
  const {data, trip, release} = record
  active = record
  find("#receipt").textContent = "Issued " + data.issued_at + " · Expires " + data.expires_at +
    " · Synthetic release " + release
  record.cautions = notices(record.context)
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
  status.textContent = "Synthetic example · Alaska date " + data.alaska_date + " · No live conditions"
  find("#summary").replaceChildren(...describeTrip(trip, data, record.example).map(line => element("p", line)))
  const [alignment, paired] = passageComparison(data,record.planning.calendar)
  find("#paired").replaceChildren(element("b",alignment),element("div",paired))
  cards.replaceChildren(...data.stations.map(row => card(row, trip.destination, record.planning)))
  const facilities = data.places.filter(place => place.kind === "navigation_only")
  const park = facilities.find(place => place.id === "soldotna_creek_park")
  find("#candidate").textContent = park
    ? "Kenai location to research · " + park.name + " — " + park.waters.soldotna_creek_park_kenai
    : "No reviewed Kenai candidate in this example."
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

async function load(previous) {
  clear("Checking example…")
  const request = revision
  const scenario = menu.value
  const trip = Object.fromEntries(new FormData(form))
  try {
    const record = await readPilot(scenario, async path => {
      const response = await fetch("./fixtures/" + path, {cache:"no-store"})
      if (!response.ok) throw Error("Unavailable")
      return response.arrayBuffer()
    })
    if (request !== revision) return
    const {data,release} = record
    render({...record, trip, checked:new Date().toISOString()})
    if (previous) {
      const diff = changes(readings(previous.data), readings(data))
      status.textContent += previous.release === release
        ? " · Rechecked, same example release."
        : " · Release changed. " + diff.join(" / ")
      find("#status").scrollIntoView()
    }
    return true
  } catch {
    if (request === revision) {
      clear("Example unavailable. Check the files and local server.")
      find("#retry").hidden = false
    }
  }
}

const privateFields = ["origin", "access", "deadline", "departure", "travel", "minimum", "cost", "budget"]
let currentSearch
let currentId

function restore() {
  currentSearch = location.search
  currentId = history.state?.id
  form.reset()
  form.elements.end.min = ""
  const params = new URLSearchParams(location.search)
  menu.value = params.get("example") || "summer"
  if (!menu.value) menu.value = "summer"
  if (params.has("example")) form.elements.origin.value = ""
  for (const field of form.elements) {
    if (!field.name) continue
    const value = privateFields.includes(field.name)
      ? history.state?.[field.name] ?? null : params.get(field.name)
    if (value === null) continue
    const original = field.value
    field.value = value
    if (field.value !== value || !field.validity.valid) field.value = original
  }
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
  currentSearch = new URL(shareURL(location.href, trip, menu.value)).search
  history.pushState(local, "", currentSearch)
}

function compare() {
  validDates()
  if (!form.reportValidity()) return
  remember(Object.fromEntries(new FormData(form)),history.state?.selection)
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
  return draft.checkValidity()
}

async function reopen({trip,place,water}) {
  if (!validSavedTrip(trip)) {
    const message = find("#message")
    message.textContent = "Saved inputs are incompatible. The original brief is still available."
    message.tabIndex = -1
    message.focus()
    return
  }
  // Keep the open scenario and verify its files again. Saved text is never a data source.
  remember(trip,{place,water})
  if (!await restore()) {
    if (!find("#retry").hidden) find("#retry").focus()
    return
  }
  const notice = find("#reopened")
  notice.textContent = "Reopened with the " + active.scenario +
    " example. Review the checks below. Your original brief is unchanged."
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
  if (event.target.name === "hours") find("#preset").value = ""
  validDates()
  clear("Trip changed. Select Plan trip to update the example.")
})
form.addEventListener("submit", async event => {
  event.preventDefault()
  if (!await compare()) return
  markNav("#fish")
  const target = find("#focus").value
  const section = find(target === "fish" ? "#heading" : "#" + target)
  if (target==="vacation") section.open=true
  section.tabIndex = -1
  section.focus()
  section.scrollIntoView()
})
menu.addEventListener("change", () => {
  clear("Check trip dates and compare again.")
  compare()
})
find("#retry").onclick = () => load()
find("#refresh").onclick = () => load(active)
function openStation() {
  if (!active || !/^#station-4[01]$/.test(location.hash)) return
  const panel = find(location.hash)
  markNav("#fish")
  panel.open = true
  panel.querySelector("summary").focus()
  panel.scrollIntoView()
}
window.addEventListener("hashchange", openStation)
function today() {
  if (active) {
    const now = Date.now()
    find("#expiry").textContent = now >= Date.parse(active.data.expires_at)
      ? "Expired example · Historical reference only."
      : now < Date.parse(active.data.issued_at)
        ? "Example issued after device time. Check your clock and the example date."
        : "Simulation only · No current verification."
  }
  const date = new Intl.DateTimeFormat("en-US", {timeZone:"America/Anchorage", dateStyle:"long"})
  find("#today").textContent = "Today in Alaska · " + date.format(new Date()) +
    (navigator.onLine ? " · No live feed" : " · Offline")
}
today()
setInterval(today, 60000)
for (const event of ["pageshow","online","offline","focus"]) window.addEventListener(event, today)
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
  section.tabIndex = -1
  section.focus()
  section.scrollIntoView()
})
history.scrollRestoration = "manual"
window.addEventListener("popstate", event => {
  if (location.search !== currentSearch || currentId !== event.state?.id) restore()
})
restore()
