import {winter} from "./winter-data.mjs"

// Invert the itinerary's local map projection. Distances are approximate miles.
function miles([x,y],lon,lat) {
  const east = (x/300-152-lon)*Math.cos(lat*Math.PI/180)
  return 69.1*Math.hypot(east,61-y/600-lat)
}

export function rankedStations(route) {
  return winter.stations.map(station=>{
    let distance = Infinity
    let closest
    for (const {site} of route) {
      if (!site?.point) continue
      const gap = miles(site.point,station.lon,station.lat)
      if (gap<distance) {
        distance = gap
        closest = site.name
      }
    }
    return {station,distance,closest}
  }).sort((a,b)=>a.distance-b.distance || a.station.name.localeCompare(b.station.name))
}

export function nearProject(route) {
  const near = point=>winter.project.anchors.some(([lon,lat])=>miles(point,lon,lat)<=2)
  return route.some(({leg,site})=>(site?.point && near(site.point)) || leg?.points.some(near))
}

function element(tag,text) {
  return Object.assign(document.createElement(tag),{textContent:text})
}

export function showWinter(panel,plan,date) {
  const body = panel.querySelector(".winter-body")
  const route = plan?.route || []
  const stations = rankedStations(route)
  const label = element("label","NRCS snow station")
  const select = document.createElement("select")
  for (const {station,distance} of stations) {
    const gap = Number.isFinite(distance) ? " · "+distance.toFixed(1)+" mi" : ""
    select.add(new Option(station.name+gap,station.id))
  }
  label.append(select)
  const detail = document.createElement("div")
  detail.setAttribute("aria-live","polite")
  select.onchange = ()=>{
    const {station,closest,distance} = stations[select.selectedIndex]
    const source = element("a","NRCS station "+station.id+" ↗")
    source.href = "https://wcc.sc.egov.usda.gov/nwcc/site?sitenum="+station.id
    source.target = "_blank"
    detail.replaceChildren(element("strong",station.name+" · "+station.feet+" ft elevation"))
    if (closest) detail.append(element("p",distance.toFixed(1)+" mi in a straight line from "+closest+
      ". Snow can differ at your stop."))
    const list = document.createElement("ul")
    for (let offset=7;offset>0;offset--) {
      const day = new Date(Date.parse(winter.asOf)-offset*86400000).toISOString().slice(0,10)
      const value = station.days[day]
      const cell = element("li",day.slice(5))
      cell.append(element("strong",value==null ? "Missing" : value+" in"))
      list.append(cell)
    }
    detail.append(list,source)
  }
  const {project} = winter
  const heading = nearProject(route) ? "Route near a project marker" : "Regional road project"
  body.replaceChildren(element("p",(date ? "Trip day "+date+" · " : "")+"Archive from "+winter.asOf+
    ". Daily snow depth in inches by month and day. Check current reports before travel."),label,detail,
    element("p","Station depth cannot establish trail conditions or avalanche risk."),
    element("strong",heading+" · "+project.name),
    element("p","Alaska DOT&PF · "+project.dated+" · "+project.note+
      " Current impacts are unknown. Travel times are unchanged."))
  if (plan && !stations[0].closest) body.insertBefore(element("p","Add a mapped stop or stay to compare distances."),label)
  select.onchange()
}

if (typeof document!=="undefined") {
  const panel = document.querySelector("#winter[data-regional]")
  if (panel) showWinter(panel)
}
