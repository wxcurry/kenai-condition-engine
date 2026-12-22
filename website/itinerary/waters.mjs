import {areas,waters} from "./fishing-data.mjs"
import {sites} from "./access.mjs"
import {parks} from "./parks.mjs"

const kenai = "244-30-10010"
const kasilof = "244-30-10050"
const routes = {
  [kenai]:"Lower Kenai River",
  [kasilof]:"Kasilof River State Recreation Site",
  [kenai+"-2158"]:"Russian River area",
  [kasilof+"-2024"]:"Crooked Creek State Recreation Site",
  "244-10-10010":"Anchor River",
  "244-20-10100":"Deep Creek State Recreation Area",
  "244-30-10010-2137-0010":"Hidden Lake Campground"
}
const parkAccess = {
  "244-20-10090":"Ninilchik State Recreation Area",
  "247-90-10020-2002-0010":"Stormy Lake Boat Launch",
  [kenai+"-2050"]:"Funny River"
}
const activityWaters = {
  upper_kenai_float_fishing:kenai,kenai_lower_fishing:kenai,morgans_landing_fishing:kenai,
  russian_river_trails_fishing:kenai+"-2158",funny_river_site_fishing:kenai+"-2050",
  crooked_creek_fishing:kasilof+"-2024",kasilof_river_site_boating:kasilof,
  anchor_river_fishing:"244-10-10010",stormy_lake_fishing:"247-90-10020-2002-0010",
  stormy_lake_fishing_visit:"247-90-10020-2002-0010"
}

export const fishingWaters = waters.map(w => {
  const accessPoint = sites[routes[w.code]] ?? parks.find(p=>p.name===parkAccess[w.code])?.accessPoint
  const species = Object.keys(w.salmon)
  const detail = w.area ? w.area+" · Survey contours" :
    species.length ? species.join(" · ") : "No salmon code in this record"
  return {...w,id:"water-"+w.code,name:w.name || "Unnamed "+w.category.toLowerCase(),
    hub:w.code,place:w.code,detail,accessPoint}
}).sort((a,b) => Number(!!b.counters)-Number(!!a.counters) || Number(!!b.accessPoint)-Number(!!a.accessPoint) ||
  Number(!!b.area)-Number(!!a.area) || Number(a.name.startsWith("Unnamed"))-Number(b.name.startsWith("Unnamed")) ||
  a.name.localeCompare(b.name))

const byCode = new Map(fishingWaters.map(w=>[w.code,w]))
export const waterFor = activity => byCode.get(activity.code ?? activityWaters[activity.id])
export const unitNames = water => [...new Set(water.units.map(key=>areas[key].name))]
export function waterMatches(query,kind,species,stationOnly) {
  const terms = query.toLowerCase().split(/\s+/)
  return fishingWaters.filter(w => {
    if (kind && w.category!==kind || species && !w.salmon[species] || stationOnly && !w.counters?.length) return false
    const text = [w.name,w.code,...unitNames(w),...Object.keys(w.salmon),
      ...(w.counters || []).map(c=>c.id),...(w.gauges || []).map(g=>g.id)].join(" ").toLowerCase()
    return terms.every(term=>text.includes(term))
  })
}

// Only the two reviewed sockeye series have observations in Scout's release.
export function monitored(water) {
  return water?.code===kenai ? "40" : water?.code===kasilof ? "41" : null
}
