import {readPublished,validUntil} from "./contract.mjs"
import {card,element,notices} from "./pilot.mjs"
import {passageComparison,savedTime} from "./brief.mjs"
import {routeEstimates} from "./trip.mjs"

const find = id=>document.getElementById(id)
const form = document.querySelector("form")
const refresh = find("refresh")
let active, timer, revision = 0

function clear() {
  clearTimeout(timer)
  active = null
  find("paired").hidden = find("estimate").hidden = true
  for (const id of ["cards","alerts","paired","results"]) find(id).replaceChildren()
}

function expire() {
  if (!active) return
  clearTimeout(timer)
  const remaining = validUntil(active)-Date.now()
  if (remaining>0) {
    timer = setTimeout(expire,remaining)
    return
  }
  clear()
  find("status").textContent = "Readings expired. Refresh before comparing."
}

function fields(row) {
  const group = element("fieldset")
  group.className = "fields"
  group.append(element("legend",row.river))
  for (const [key,title] of [["travel","Round trip (min)"],["cost","Party cost ($)"],["exclude","Skip this route"]]) {
    const label = element("label",title)
    const input = element("input")
    input.name = key+row.station_id
    input.type = key==="exclude" ? "checkbox" : "number"
    if (key==="exclude") input.value = "Route unavailable"
    else {
      input.min = key==="travel" ? "1" : "0"
      input.step = key==="travel" ? "1" : "0.01"
    }
    label.append(input)
    group.append(label)
  }
  return group
}

async function load(refreshing) {
  const token = ++revision
  clear()
  refresh.hidden = false
  refresh.disabled = true
  find("status").textContent = "Checking both rivers…"
  try {
    const record = await readPublished(refreshing)
    if (token!==revision) return
    const {data,planning,context} = record
    const trip = {destination:"both",start:data.alaska_date}
    find("alerts").replaceChildren(...notices(context).map(text=>element("p",text)))
    find("paired").replaceChildren(...passageComparison(data,planning.calendar).map(text=>element("p",text)))
    find("cards").replaceChildren(...data.stations.map(row=>card(row,trip,planning)))
    if (!find("routes").childElementCount) find("routes").append(...data.stations.map(fields))
    find("status").textContent = "Issued "+savedTime(data.issued_at)+" · Recheck by "+savedTime(new Date(validUntil(record)).toISOString())
    active = record
    find("paired").hidden = find("estimate").hidden = false
    expire()
  } catch {
    if (token!==revision) return
    clear()
    find("status").textContent = "Current readings unavailable. Use the official links and retry."
  } finally {
    if (token===revision) refresh.disabled = false
  }
}

form.oninput = ()=>find("results").replaceChildren()
form.onsubmit = event=>{
  event.preventDefault()
  expire()
  if (!active) return
  const trip = {...Object.fromEntries(new FormData(form)),origin:"Soldotna",activity:"bank",
    routes:"separate",destination:"both",hours:"24",start:active.data.alaska_date}
  const routes = routeEstimates(trip,active.data)
  find("results").replaceChildren(...routes.map(row=>{
    const box = element("article")
    box.append(element("h3",row.river+" · "+row.state),
      ...[...row.blocks,...row.checks,...row.facts].map(text=>element("p",text)))
    return box
  }))
}
refresh.onclick = ()=>load(true)
document.addEventListener("visibilitychange",expire)
window.addEventListener("pageshow",e=>{ if (e.persisted) load(false) })
load(false)
