import {element} from "./pilot.mjs"
import {packingEstimate,passageHistory,states} from "./trip.mjs"
import {passageComparison,savedTime} from "./brief.mjs"

const find = s => document.querySelector(s)
const form = find("form")
const tabs = [...document.querySelectorAll("#tabs button")]
let current

// Keep native pickers and their accessible names while allowing long choices to wrap.
const labels = [...form.querySelectorAll(".control select")].map(select=>{
  const value = element("span")
  value.className = "picked"
  value.setAttribute("aria-hidden","true")
  select.after(value)
  const sync = ()=>{value.textContent = select.selectedOptions[0]?.textContent || ""}
  select.addEventListener("change",sync)
  return sync
})
const syncLabels = ()=>labels.forEach(sync=>sync())
window.addEventListener("pageshow",syncLabels)
new ResizeObserver(([entry])=>{
  document.documentElement.style.setProperty("--nav",entry.target.offsetHeight+"px")
}).observe(find("nav"))

function clock(value) {
  const [hour,minute] = value.split(":").map(Number)
  return (hour%12 || 12) + (minute ? ":" + String(minute).padStart(2,"0") : "") + (hour<12?" AM":" PM")
}

export function syncControls(record) {
  syncLabels()
  const {start,end,hours,deadline} = form.elements
  const time = deadline.value
  find("#return").textContent = time ? "Return by " + clock(time) : "Set return time"
  find("#duration").textContent = hours.value + (hours.value==="1"?" hour":" hours") + " available"
  const fmt = date => new Date(date+"T12:00:00Z").toLocaleDateString("en-US",{month:"short",day:"numeric",year:"numeric",timeZone:"UTC"})
  find("#dateLabel").textContent = start.value ? fmt(start.value)+(end.value?" – "+fmt(end.value):"") : "Select dates"
  const feed = find("#feed")
  feed.href = record ? "#methods" : "#status"
  feed.toggleAttribute("data-ready",!!record)
  feed.textContent = record ? "Source checks" : "Check readings"
}

export function outlook(record) {
  current = record
  syncControls(record)
  for (const tab of tabs) tab.disabled = !record
  find("#outlookBody").hidden = !record
  for (const link of document.querySelectorAll(".links a:not([href='#saved'])")) link.hidden = !record
  if (!record) return
  const {data,planning,trip} = record
  const active = tabs.find(t=>t.getAttribute("aria-pressed")==="true").textContent
  const observed = active === "Observed"
  const history = active === "History"
  const riverCards = [...document.querySelectorAll("#rivers a")]
  data.stations.forEach((station,i)=>{
    const card = riverCards[i]
    const gauge = planning.conditions.stages.find(g=>g.station_id===station.station_id)
    const stage = gauge.state==="observed" ? gauge.feet+" ft · "+savedTime(gauge.observed_at) : gauge.state
    const count = station.observation ? station.observation.daily_count+" fish · "+station.observation.day : states[station.state]
    const text = observed ? count + "\nUSGS gauge · " + stage
      : history ? passageHistory(planning.calendar,station,trip.start)
      : "Sockeye passage at the "+station.reach+" station."
    card.querySelector("span").textContent = text
  })
  const box = find("#tabText")
  const icon = find("#dates svg").cloneNode(true)
  const heading = observed?"Station observations":history?"Historical passage":"Forecast unavailable"
  box.replaceChildren(icon,element("b",heading),observed?passageComparison(data,planning.calendar)[0] +
    ". Water levels are reference gauge readings. Station counts cannot predict catches.":
    history?"Same month and day as "+trip.start+". Historical counts cannot predict catches.":
      "A fishing forecast isn’t available for your selected dates.")
  if (!observed) {
    const explore = element("a","Explore fishing dates →")
    explore.href = "#vacation"
    box.append(" ",explore)
  }
}

tabs.forEach(tab=>tab.onclick=()=>{
  for (const t of tabs) t.setAttribute("aria-pressed",String(t===tab))
  outlook(current)
})
const dates = find("#dates")
dates.addEventListener("keydown",event=>{
  if (event.key==="Escape" && dates.open) {
    event.preventDefault()
    dates.open = false
    dates.querySelector("summary").focus()
  }
})
find("#applyDates").onclick=()=>{
  if (form.elements.start.reportValidity() && form.elements.end.reportValidity()) {
    find("#dates").open = false
    find("#dates summary").focus()
  }
}
document.addEventListener("click",event=>{
  if (!event.target.closest("#dates")) find("#dates").open=false
})
form.addEventListener("invalid", event=>{
  const panel = event.target.closest("details")
  if (panel) panel.open=true
},true)

const ideas = {
  Hiking:"Choose a trail for your group’s walking distance and return time. Check the route and trailhead before leaving.",
  Camping:"Compare campground opening dates, reservation requirements and amenities before planning an overnight stay.",
  Boating:"Ask your operator about launch access, boarding time and the cancellation policy.",
  Winter:"Consider a short ski outing. Check daylight, grooming and trail openings before choosing a route."
}
const dialog = find("#idea")
for (const button of document.querySelectorAll("[data-idea]")) button.onclick=()=>{
  const idea = button.dataset.idea
  dialog.querySelector("h2").textContent = idea
  dialog.querySelector("p").textContent = ideas[idea]
  dialog.showModal()
}
dialog.querySelector("button").onclick=()=>dialog.close()

export function markNav(hash) {
  for (const link of document.querySelectorAll("nav a")) {
    if (link.hash===hash) link.setAttribute("aria-current","location")
    else link.removeAttribute("aria-current")
  }
}

if (["#charters","#coastal"].includes(location.hash)) find(location.hash).open = true
const packing = find("#packing")
const packed = packing.querySelector("output")
packing.addEventListener("input",event=>{
  packed.value = ""
  if (event.target.name==="unit")
    for (const field of packing.querySelectorAll("input")) field.value = ""
})
packing.addEventListener("submit",event=>{
  event.preventDefault()
  const weights = Object.fromEntries(new FormData(packing))
  const result = packingEstimate(weights)
  packed.value = result ? result.boxes + (result.boxes===1 ? " box" : " boxes") +
    " · Up to " + result.payload + " " + weights.unit + " of fish per box" :
    "No room for fish. Check the gross limit, box weight and coolant."
})
packing.hidden = false
