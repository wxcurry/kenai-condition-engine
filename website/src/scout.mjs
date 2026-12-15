import {element,matchPreset} from "./pilot.mjs"
import {states} from "./trip.mjs"
import {passageComparison} from "./brief.mjs"

const find = s => document.querySelector(s)
const form = find("form")
const tabs = [...document.querySelectorAll("#tabs button")]
let current

function clock(value) {
  const [hour,minute] = value.split(":").map(Number)
  return (hour%12 || 12) + (minute ? ":" + String(minute).padStart(2,"0") : "") + (hour<12?" AM":" PM")
}

export function syncControls(record) {
  const {start,end,hours,deadline} = form.elements
  const sample = record && matchPreset(record.trip,record.planning)
  const time = deadline.value || sample?.request.deadline
  find("#return").textContent = time ? "Return by " + clock(time) : "Set return time"
  find("#duration").textContent = hours.value + (hours.value==="1"?" hour":" hours") + " available"
  const fmt = date => new Date(date+"T12:00:00Z").toLocaleDateString("en-US",{month:"short",day:"numeric",year:"numeric",timeZone:"UTC"})
  find("#dateLabel").textContent = start.value ? fmt(start.value)+(end.value?" – "+fmt(end.value):"") : "Select dates"
  const menu = find("#scenario")
  find("#sampleLabel").textContent = menu.value==="summer"?"Sample data":"Sample · "+menu.selectedOptions[0].text
}

export function outlook(record) {
  current = record
  syncControls(record)
  for (const tab of tabs) tab.disabled = !record
  find("#outlookBody").hidden = !record
  for (const link of document.querySelectorAll(".links a:not([href='#saved'])")) link.hidden = !record
  if (!record) return
  const {data,planning} = record
  const active = tabs.find(t=>t.getAttribute("aria-pressed")==="true").textContent
  const observed = active === "Observed"
  const history = active === "History"
  const riverCards = [...document.querySelectorAll("#rivers a")]
  data.stations.forEach((station,i)=>{
    const card = riverCards[i]
    const day = station.observation?.day || data.alaska_date
    const series = planning.calendar.stations.find(s=>s.station_id===station.station_id)
    const sample = series.days.find(d=>d.day===day)?.history
    const text = observed ? (station.observation ? station.observation.daily_count+" fish · "+day : states[station.state])
      : history ? (sample?.median != null ? "Median "+sample.median+" fish · "+sample.sample_size+" years · "+day : "See historical gaps and ranges")
      : "Sockeye passage at the "+station.reach+" station."
    card.querySelector("span").textContent = text
  })
  const box = find("#tabText")
  const icon = find("#dates svg").cloneNode(true)
  const heading = observed?"Sample observations":history?"Historical passage":"Forecast unavailable"
  box.replaceChildren(icon,element("b",heading),observed?passageComparison(data,planning.calendar)[0] +
    ". Station counts cannot predict catches.":
    history?"Open either river for dates, gaps and sample sizes.":"A fishing forecast isn’t available for your selected dates.")
}

tabs.forEach(tab=>tab.onclick=()=>{
  for (const t of tabs) t.setAttribute("aria-pressed",String(t===tab))
  outlook(current)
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
  "River walk":"Look up the Soldotna Creek Park boardwalk. Confirm entrances, steps and path conditions with the park before visiting.",
  Hiking:"Choose a trail for your group’s walking distance and return time. Check the route and trailhead before leaving.",
  Wildlife:"Plan a quiet stop to look for birds or moose from a designated viewing area. Sightings are unpredictable.",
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
