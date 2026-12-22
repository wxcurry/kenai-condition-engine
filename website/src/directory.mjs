import {drawHistory} from "./wildlife.mjs"
import {localDay} from "./day-plan.mjs"
import {readDirectory} from "./contract.mjs"
import {element} from "./pilot.mjs"

const get = name => document.getElementById("activity-" + name)
const search = get("search"), hub = get("hub"), type = get("type"), level = get("level")
const results = get("results"), count = get("count"), more = get("more")
const filters = document.querySelector("#explore .fields")
const reset = get("reset"), retry = get("retry")
const setting = get("setting")
const title = document.querySelector("#directory-title")
const pockets = document.querySelector(".activity-pockets")
const pocketButtons = [...(pockets?.querySelectorAll("button") ?? [])]
const wildlife = document.querySelector("#wildlife")
const setCatalog = wildlife ? (await import("./today.mjs")).setCatalog : () => {}
const waterCategories = new Set(["Boating","Marine","Paddling","Rafting"])
let pocket = ""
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
  const add = element("a","Add to itinerary →")
  add.href = "./itinerary.html#activity=" + encodeURIComponent(item.id)
  add.className = "itinerary-add"
  box.append(add)
  return box
}

function render(expand = false) {
  for (const button of pocketButtons) {
    const selected = button.dataset.pocket === pocket || !pocket && button.dataset.pocket === type.value
    button.setAttribute("aria-pressed", String(selected))
  }
  title.textContent = hub.value ? "Explore " + hub.value : "Explore the Peninsula"
  const query = search.value.trim().toLowerCase()
  const matches = items.filter(item =>
    (!hub.value || hub.value === item.hub) && (!type.value || type.value === item.category) &&
    (!setting.value || item.indoor) && (!level.value || level.value === item.level) &&
    (pocket !== "water" || waterCategories.has(item.category)) &&
    (pocket !== "indoor" || item.indoor) &&
    [item.name,item.place,item.hub,item.category,item.detail].join(" ").toLowerCase().includes(query))
  if (!expand) {
    limit = 12
    results.replaceChildren()
  }
  const start = results.childElementCount
  results.append(...matches.slice(start,limit).map(card))
  more.hidden = matches.length <= limit
  reset.hidden = !(query || type.value || level.value || setting.value || hub.value || pocket)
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
    items = next.items
    showGuide(next.guide,next.history)
    setCatalog(items)
    for (const [select,key] of [[hub,"hub"],[type,"category"]]) {
      const previous = select.value
      select.length = 1
      for (const value of [...new Set(items.map(item => item[key]))].sort())
        select.add(new Option(value,value))
      select.value = previous
    }
    filters.hidden = false
    if (pockets) pockets.hidden = false
    render()
    openTown()
  } catch {
    if (revision !== token) return
    items = []
    showGuide([])
    setCatalog(items)
    results.replaceChildren()
    filters.hidden = more.hidden = reset.hidden = true
    if (pockets) pockets.hidden = true
    count.textContent = "Activity catalog unavailable. Check your connection and retry."
    retry.hidden = false
  }
}

function updateTown() {
  history.replaceState(history.state,"",hub.value ? townHash(hub.value) : pockets ? location.pathname : "#explore")
}
const season = document.querySelector("#wildSeason")
const topic = document.querySelector("#wildTopic")
const browse = document.querySelector("#wildListings")
let guides = [], records = []
function showGuide(rows,history=[]) {
  if (!wildlife) return
  guides = rows
  records = history
  drawHistory(document.querySelector("#wildHistory"),records,items,{season:season.value,topic:topic.value})
  const available = new Set(items.filter(item=>item.category==="Wildlife").map(item=>item.id))
  browse.disabled = !available.size
  for (const option of document.querySelectorAll("#backupVisit option[data-wildlife]")) {
    option.hidden = option.disabled = !available.has(option.value)
    if (option.disabled && option.selected) {
      const visit = document.querySelector("#backupVisit")
      visit.value = ""
      visit.dispatchEvent(new Event("change",{bubbles:true}))
    }
  }
  const date = localDay(Date.now())
  const current = rows.filter(row=>row.checked<=date && date<row.review_by)
  const matches = current.filter(row=>(!season.value || row.seasons.includes(season.value)) &&
    (!topic.value || row.topic===topic.value))
  const cards = document.querySelector("#wildCards")
  cards.replaceChildren()
  for (const row of matches) {
    const box = element("article")
    const source = element("a",row.publisher+" ↗")
    source.href = row.source
    source.target = "_blank"
    source.rel = "noopener noreferrer"
    box.append(element("b",row.area+" · "+row.seasons.join(" / ")),element("h3",row.title),
      element("p",row.description),element("time","Reviewed "+row.checked+" · Review by "+row.review_by),source)
    cards.append(box)
  }
  document.querySelector("#wildStatus").textContent = !current.length ?
    "No current seasonal guide. Check manager notices before visiting." : matches.length ?
    "Showing "+matches.length+" regional guides. Check opening and access separately." :
    "No reviewed guide for this selection. Try all seasons or another interest."
}
if (wildlife) {
  wildlife.hidden = false
  wildlife.open = location.hash==="#wildlife"
  season.onchange = topic.onchange = ()=>showGuide(guides,records)
  document.querySelector("#openWildlife").onclick = ()=>{
    wildlife.open = true
    history.replaceState(history.state,"","#wildlife")
    wildlife.querySelector("summary").focus()
    wildlife.scrollIntoView()
  }
  browse.onclick = ()=>{
    search.value = hub.value = level.value = setting.value = ""
    type.value = "Wildlife"
    updateTown()
    render()
    type.focus()
    document.querySelector("#explore").scrollIntoView()
  }
}

for (const button of pocketButtons) button.onclick = () => {
  const choice = button.dataset.pocket
  const active = button.getAttribute("aria-pressed") === "true"
  type.value = ""
  setting.value = ""
  pocket = !active && ["water","indoor"].includes(choice) ? choice : ""
  if (!active && !pocket && [...type.options].some(option => option.value === choice)) type.value = choice
  render()
}

filters.addEventListener("input", event => {
  if (event.target === hub) updateTown()
  if (event.target === type || event.target === setting) pocket = ""
  render()
})
more.onclick = () => { limit += 12; render(true) }
reset.onclick = () => {
  pocket = ""
  for (const field of [search,hub,type,level,setting]) field.value = ""
  updateTown()
  render()
  search.focus()
}
retry.onclick = load
window.addEventListener("hashchange",openTown)
function recheck(event) {
  const ended = items.some(item=>item.event_end && Date.parse(item.event_end)<=Date.now())
  if (event?.persisted || ended || day !== alaska.format()) {
    items = []
    showGuide([])
    setCatalog(items)
    render()
    load()
  }
}
window.addEventListener("pageshow",recheck)
document.addEventListener("visibilitychange",recheck)
setInterval(recheck,30000)
load()
