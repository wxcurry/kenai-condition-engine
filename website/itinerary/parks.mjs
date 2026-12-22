import {parkData} from "./park-data.mjs"
import {sites} from "./access.mjs"

const index = "https://dnr.alaska.gov/parks/aspunits/kenai/"
const destination = {
  "Ninilchik State Recreation Area":"Entrance Road",
  "Diamond Creek State Recreation Site":"Small Lot At End"
}

export const parks = parkData.map(feature => {
  const {park,category,name,segments,miles} = feature
  const bay = park.startsWith("Kachemak Bay")
  const caines = park.startsWith("Caines Head")
  const marine = park.endsWith("Marine Park") || park.startsWith("South Beach")
  const gateway = bay ? "Kachemak Bay State Park" : caines ? "Lowell Point State Recreation Site" :
    marine ? "Seward Small Boat Harbor" : park === "Anchor River State Recreation Area" ? "Anchor River" : park
  const source = index+(bay ? "kachemakbaysp.htm" : caines ? "cainesheadsra.htm" : "kenaiindex.htm")
  const warning = bay ? "No road to the park. Arrange boat or air access and plan the return." :
    caines ? "Coastal hiking depends on very low tides. Check both directions or arrange a boat." :
    marine ? "Confirm marine access and return transport. The drive covers the departure point only." : ""
  const detail = category === "Trail" ? miles+" mi mapped segment" :
    category === "Cabin" ? "Check reservations and overnight access" :
    segments ? segments+" mapped road segment"+(segments===1 ? "" : "s") :
    "Park boundary"
  const entry = category==="Park" && destination[park] ?
    parkData.find(p=>p.park===park && p.name===destination[park]) : null
  const road = entry ?? feature
  const access = road.node != null ?
    {node:road.node,point:road.point,name:park+" · "+road.name} : sites[gateway]
  return {...feature,hub:park,place:park,source,warning,detail,accessPoint:access}
})

export const parkRoads = new Map(parks.filter(p=>p.node != null).map(p=>[p.id,p.accessPoint]))

export function parkMatches(park,kind,query) {
  const terms = query.toLowerCase().trim().split(/\s+/)
  return parks.filter(p => (!park || p.park===park) && (!kind || p.category===kind) &&
    terms.every(term => (p.park+" "+p.name+" "+p.category).toLowerCase().includes(term))).sort((a,b)=>
      a.park.localeCompare(b.park) || Number(b.category==="Park")-Number(a.category==="Park") || a.name.localeCompare(b.name))
}
