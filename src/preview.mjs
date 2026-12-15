import {readEvidence} from "./contract.mjs"
import {describeTrip, states} from "./trip.mjs"

const find = selector => document.querySelector(selector)
const menu = find("#scenario")
const form = find("form")
const cards = find("#cards")
const status = find("#status")
const content = find("#content")
let revision = 0

function element(tag, text) {
  const node = document.createElement(tag)
  node.textContent = text
  return node
}

function card(row, destination) {
  const article = document.createElement("article")
  const role = destination === "both" ? "" :
    row.station_id === destination ? "Selected · " : "Alternative · "
  const source = element("a", "ADF&G · " + row.river + " counts ↗")
  source.href = row.source_url
  const observation = row.observation
  article.append(
    element("small", role + row.reach + " · Station " + row.station_id),
    element("h3", row.river),
    element("strong", observation ? observation.daily_count + " fish" : states[row.state]),
    element("p", observation ? "Observed " + observation.day : "No count available"),
    element("p", "Six-day trend · " + row.trend),
    source
  )
  return article
}

function render(data, trip) {
  status.textContent = "Synthetic example · Alaska date " + data.alaska_date + " · No live conditions"
  find("#summary").replaceChildren(...describeTrip(trip, data).map(line => element("p", line)))
  cards.replaceChildren(...data.stations.map(row => card(row, trip.destination)))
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
  content.hidden = false
}

function clear(message) {
  revision++
  content.hidden = true
  cards.replaceChildren()
  status.textContent = message
}

async function load() {
  clear("Checking example…")
  const request = revision
  const scenario = menu.value
  const trip = Object.fromEntries(new FormData(form))
  try {
    const [manifest, evidence] = await Promise.all(
      ["manifest.json","evidence.json"].map(file =>
        fetch("./fixtures/" + scenario + "/" + file, {cache:"no-store"})))
    if (!manifest.ok || !evidence.ok) throw Error()
    const data = await readEvidence(await manifest.json(), await evidence.arrayBuffer(), scenario)
    if (request === revision) render(data, trip)
  } catch {
    if (request === revision) clear("Example unavailable. Check the files and local server.")
  }
}

const privateFields = ["origin", "access", "deadline"]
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
  if (!validDates()) form.elements.end.value = ""
  validDates()
  load()
}

function validDates() {
  const {start, end} = form.elements
  end.min = start.value
  return end.validity.valid
}

function compare() {
  validDates()
  if (!form.reportValidity()) return
  const params = new URLSearchParams(new FormData(form))
  params.set("example", menu.value)
  currentId = crypto.randomUUID()
  const local = {id: currentId}
  for (const name of privateFields) {
    local[name] = params.get(name)
    params.delete(name)
  }
  currentSearch = "?" + params
  history.pushState(local, "", currentSearch)
  load()
}

form.addEventListener("input", () => {
  validDates()
  clear("Trip changed. Compare trips to update the example.")
})
form.addEventListener("submit", event => {
  event.preventDefault()
  compare()
  find("#heading").focus()
})
menu.addEventListener("change", () => {
  clear("Check trip dates and compare again.")
  compare()
})
find("button").disabled = false
find("nav").addEventListener("click", event => {
  if (!event.target.hash || event.metaKey || event.ctrlKey || event.shiftKey) return
  event.preventDefault()
  const target = event.target.hash === "#access" && content.hidden ? "#fish" : event.target.hash
  history.replaceState(history.state, "", target)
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
