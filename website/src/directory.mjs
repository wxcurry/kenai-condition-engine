import {setCatalog} from "./today.mjs"
import {readDirectory} from "./contract.mjs"
import {element} from "./pilot.mjs"

const get = name => document.getElementById("activity-" + name)
const search = get("search"), hub = get("hub"), type = get("type"), level = get("level")
const results = get("results"), count = get("count"), more = get("more")
const filters = document.querySelector("#explore .fields")
const reset = get("reset"), retry = get("retry")
const setting = get("setting")
const title = document.querySelector("#directory-title")
const alaska = new Intl.DateTimeFormat("en-US",{timeZone:"America/Anchorage"})
let items = [], limit = 12, day, revision = 0

function townHash(name) {
  return "#explore/" + encodeURIComponent(name)
}

function openTown() {
  if (!location.hash.startsWith("#explore/")) return
  const town = items.find(item => townHash(item.hub) === location.hash)
  if (!town) return
  hub.value = town.hub
  render()
  document.querySelector("#explore").scrollIntoView()
}

function card(item) {
  const box = element("article")
  const badge = element("small",item.level)
  badge.className = item.level
  const source = element("a",item.publisher + " ↗")
  source.href = item.source
  source.target = "_blank"
  source.rel = "noopener noreferrer"
  box.append(badge,element("h3",item.name),element("b",item.hub + " · " + item.category + (item.indoor ? " · Indoors" : "")),
    element("p",item.place))
  if (item.detail) box.append(element("p",item.detail),element("time","Checked " + item.checked + " · Review by " + item.review_by))
  else box.append(element("p",item.note || "Confirm availability and visitor requirements with the operator."))
  box.append(source)
  if (item.indoor && item.indoor_source !== item.source) {
    const evidence = source.cloneNode()
    evidence.href = item.indoor_source
    evidence.textContent = "Indoor setting ↗"
    box.append(evidence)
  }
  return box
}

function render(expand = false) {
  title.textContent = hub.value ? "Explore " + hub.value : "Explore the Peninsula"
  const query = search.value.trim().toLowerCase()
  const matches = items.filter(item =>
    (!hub.value || hub.value === item.hub) && (!type.value || type.value === item.category) &&
    (!setting.value || item.indoor) && (!level.value || level.value === item.level) &&
    [item.name,item.place,item.hub,item.category,item.detail].join(" ").toLowerCase().includes(query))
  if (!expand) {
    limit = 12
    results.replaceChildren()
  }
  const start = results.childElementCount
  results.append(...matches.slice(start,limit).map(card))
  more.hidden = matches.length <= limit
  reset.hidden = !(query || type.value || level.value || setting.value || hub.value)
  count.textContent = matches.length ?
    "Showing " + results.childElementCount + " of " + matches.length + " activities" :
    "No activities match. Try another area or clear the filters."
  if (expand) {
    const first = results.children[start]
    first.tabIndex = -1
    first.focus()
  }
}

async function load() {
  const token = ++revision
  day = alaska.format()
  retry.hidden = true
  try {
    const next = await readDirectory()
    if (revision !== token) return
    items = next
    setCatalog(items)
    for (const [select,key] of [[hub,"hub"],[type,"category"]]) {
      const previous = select.value
      select.length = 1
      for (const value of [...new Set(items.map(item => item[key]))].sort())
        select.add(new Option(value,value))
      select.value = previous
    }
    filters.hidden = false
    render()
    openTown()
  } catch {
    if (revision !== token) return
    items = []
    setCatalog(items)
    results.replaceChildren()
    filters.hidden = more.hidden = reset.hidden = true
    count.textContent = "Activity catalog unavailable. Check your connection and retry."
    retry.hidden = false
  }
}

function updateTown() {
  history.replaceState(history.state,"",hub.value ? townHash(hub.value) : "#explore")
}
filters.addEventListener("input", event => {
  if (event.target === hub) updateTown()
  render()
})
more.onclick = () => { limit += 12; render(true) }
reset.onclick = () => {
  for (const field of [search,hub,type,level,setting]) field.value = ""
  updateTown()
  render()
  search.focus()
}
retry.onclick = load
window.addEventListener("hashchange",openTown)
function recheck(event) {
  if (event?.persisted || day !== alaska.format()) {
    items = []
    setCatalog(items)
    render()
    load()
  }
}
window.addEventListener("pageshow",recheck)
document.addEventListener("visibilitychange",recheck)
setInterval(recheck,30000)
load()
