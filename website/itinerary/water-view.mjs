import {readLive,validUntil} from "../src/contract.mjs"
import {element as el,gauge,link} from "../src/pilot.mjs"
import {states} from "../src/trip.mjs"
import {monitored,unitNames,waterFor,waterMatches} from "./waters.mjs"

export function waterBrowser(card) {
  const byId = id=>document.getElementById(id)
  const panel = byId("fishingWaters")
  const more = byId("waterMore")
  const selected = new URLSearchParams(window.location.search).get("station")
  if (selected==="40" || selected==="41") {
    byId("waterQuery").value = selected==="40" ? "Kenai River 15266300" : "Kasilof River 15242000"
  }
  let limit = 24
  function show() {
    if (!panel.open) return
    const matches = waterMatches(byId("waterQuery").value,byId("waterKind").value,
      byId("salmonKind").value,byId("counterOnly").checked)
    byId("waterCount").textContent = matches.length ?
      "Showing "+Math.min(limit,matches.length)+" of "+matches.length+" · Select a water to review" :
      "No matches. Try clearing a filter."
    byId("waterList").replaceChildren(...matches.slice(0,limit).map(w=>card(w)))
    more.hidden = matches.length<=limit
  }
  panel.ontoggle = show
  panel.oninput = () => {
    limit = 24
    byId("waterList").scrollTop = 0
    show()
  }
  more.onclick = () => {
    limit += 24
    show()
    byId("waterList").children[limit-24]?.focus()
  }
}

function observations(section,id) {
  const button = el("button","Check Scout readings")
  button.type = "button"
  const output = el("p")
  output.setAttribute("role","status")
  section.append(button,output)
  button.onclick = async () => {
    button.disabled = true
    output.textContent = "Checking current release…"
    try {
      const record = await readLive()
      if (!output.isConnected) return
      const row = record.data.stations.find(s=>s.station_id===id && s.run_id==="420")
      const stage = record.planning.conditions.stages.find(g=>g.station_id===id)
      const observation = row.observation
      const count = observation ? observation.daily_count+" on "+observation.day : states[row.state]
      output.textContent = "Sockeye · Station "+id+" · "+count+" · "+gauge(stage)
      button.hidden = true
      setTimeout(()=>{
        output.textContent = "Reading expired. Check again."
        button.hidden = false
      },Math.max(0,validUntil(record)-Date.now()))
    } catch {
      output.textContent = "Current release unavailable. Check the agency links."
    } finally {
      button.disabled = false
    }
  }
}

export function waterDetails(container,activity) {
  const water = waterFor(activity)
  container.replaceChildren()
  container.hidden = !water
  if (!water) return
  const units = unitNames(water)
  container.append(el("strong",activity.code ? "ADF&G · "+water.code : water.name+" · "+water.code))
  if (monitored(water)) observations(container,monitored(water))
  if (water.area) {
    container.append(el("p",water.area+" · Surveyed lake. Contour shapes are for context only."))
  } else {
    const stages = Object.entries(water.salmon).map(([fish,stage])=>fish+" · "+stage)
    container.append(el("p","2026 catalog · Habitat records do not indicate current fish presence or catch odds."),
      el("p",stages.join("\n") || water.detail),
      link("ADF&G habitat codes ↗","https://www.adfg.alaska.gov/sf/SARR/AWC/index.cfm?adfg=defs.codes"))
  }
  container.append(el("p","Mapped area overlaps · "+(units.join(" / ") || "No area matched")+
    ". Check exact reach, species and date. Access and permission are unverified."),
    link("Sport fishing regulations ↗","https://www.adfg.alaska.gov/index.cfm?adfg=fishregulations.sport"),
    " · ",link("Emergency orders ↗","https://www.adfg.alaska.gov/sf/EONR/index.cfm?adfg=region.r2"))
  const references = el("details")
  references.append(el("summary","Count stations and stream gauges"))
  if (water.counters?.length) {
    references.append(el("p","Water-wide references. Check reporting dates. Counters are not visitor access points."))
    for (const c of water.counters) {
      references.append(link("ADF&G "+c.id+" · "+c.species+" · "+c.method+" ↗",
        "https://www.adfg.alaska.gov/sf/FishCounts/index.cfm?ADFG=main.LocSelectYearSpecies&COUNTLOCATIONID="+c.id),
        c.point ? "" : " · Pin withheld (coordinates disagree)",el("br"))
    }
  }
  for (const g of water.gauges || []) {
    references.append(link("USGS "+g.id+" · "+g.name+" ↗",
      "https://waterdata.usgs.gov/monitoring-location/USGS-"+g.id+"/"),el("br"))
  }
  if (water.gauges?.length) container.append(references)
  else container.append(el("p","No reviewed stream gauge match."))
  for (const a of container.querySelectorAll("a")) a.target = "_blank"
}
