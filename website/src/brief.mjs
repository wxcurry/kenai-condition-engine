import {describeTrip, passageHistory, states} from "./trip.mjs"

export function passageComparison(data, calendar) {
  const day = calendar.latest_shared_day
  if (!day) {
    const missing = data.stations.filter(s=>!s.observation).map(s=>s.river + " · " + states[s.state])
    return ["No shared observation date", missing.join(" / ") || "The two station records have no days in common."]
  }
  const counts = data.stations.map(s => {
    const series = calendar.stations.find(r=>r.station_id===s.station_id && r.run_id===s.run_id)
    return s.river + " " + series.days.find(d=>d.day===day).daily_count + " fish"
  })
  return [
    calendar.latest_observations === "same_date"
      ? "Both stations reported for the same date" : "The latest counts cover different dates",
    "Last shared day · " + day + " · " + counts.join(" · ")
  ]
}

export function readings(data) {
  return data.stations.map(row => {
    const value = row.observation
      ? row.observation.daily_count + " fish on " + row.observation.day
      : states[row.state]
    return row.river + " · " + row.reach + " · " + value + " · Trend " + row.trend
  })
}

export function changes(before, after) {
  return after.map((value,i) => before[i] === value ? "" : before[i] + " → " + value).filter(Boolean)
}

export function knownSelection(selection, data) {
  const place = data.places.find(p=>p.id===selection?.place)
  return Boolean(place && typeof selection.water === "string" &&
    (!selection.water || Object.hasOwn(place.waters,selection.water)))
}

const alaskaTime = new Intl.DateTimeFormat("en-US", {
  timeZone:"America/Anchorage", month:"short", day:"numeric", year:"numeric",
  hour:"numeric", minute:"2-digit", timeZoneName:"short"
})

export function savedTime(value) {
  const instant = typeof value === "string" ? Date.parse(value) : NaN
  return Number.isFinite(instant) ? alaskaTime.format(instant) : "unknown"
}

function changeActions(events, plan, data) {
  // Older briefs lack scope. Keep all notices when the saved IDs cannot be resolved.
  const scoped = plan?.version === 1 && knownSelection(plan,data)
  const actions = new Map()
  for (const event of events) {
    if (scoped && event.places.length && !event.places.includes(plan.place)) continue
    if (scoped && event.waters.length && !event.waters.some(w=>
      w.place_id === plan.place && (!plan.water || w.water_id === plan.water))) continue
    const station = data.stations.find(s=>s.station_id===event.station_id && s.run_id===event.run_id)
    const labels = []
    if (station) labels.push(station.river+" · Station "+station.station_id+" · Run "+station.run_id)
    for (const source of event.sources) labels.push(source.replaceAll("_"," ").toUpperCase())
    if (scoped && (event.places.length || event.waters.length)) {
      const place = data.places.find(p=>p.id===plan.place)
      labels.push(place.name)
      for (const w of event.waters) {
        if (w.place_id===place.id && (!plan.water || plan.water===w.water_id))
          labels.push(place.waters[w.water_id] || "Former water · Check current boundaries")
      }
    }
    actions.set(event.event_id,[...labels,event.action].join(" · "))
  }
  return [...actions.values()]
}

export function reviewChanges(previous, current) {
  const {release,delta,data} = current
  if (previous.release === release) return []
  if (!delta || previous.release !== delta.previous_release_id || release !== delta.release_id)
    return ["No verified change list for this pair. Review notices, access and dates again."]
  return changeActions(delta.events,previous.plan,data)
}

export function savedDifference(row, current) {
  const {release,delta,cautions,data} = current
  const different = row.release !== release
  const matched = delta && row.release === delta.previous_release_id && release === delta.release_id
  return [
    "Compared with the latest readings · " + (different ? "Different release" : "Same release"),
    ...cautions,
    ...(different ? ["Saved report issued " + savedTime(matched ? delta.previous_issued_at : row.issued)] : []),
    "Latest report issued " + savedTime(data.issued_at),
    ...reviewChanges(row,current),
    ...changes(row.readings,readings(data))
  ].join("\n")
}

export function brief({trip, routes = [], comparison = [], data, planning, release, checked, expires, cautions, scope, stages, tides}, place, links) {
  return [
    "KENAI SCOUT · DATED FISHING BRIEF",
    "Saved snapshot. Recheck conditions, access and fishing rules before leaving.",
    ...cautions,
    "Report issued " + savedTime(data.issued_at) + " · Recheck by " + savedTime(expires),
    "Loaded " + checked + " · Release " + release,
    "",
    "Destination · " + (data.stations.find(s => s.station_id === trip.destination)?.river ?? "Compare rivers"),
    "Activity · " + ({bank:"Sport bank fishing for sockeye",boat:"Boat fishing",personal:"Personal use"})[trip.activity],
    ...comparison,
    ...routes.flatMap(r=>[r.river+" · "+r.state,...r.blocks,...r.facts,...r.checks]),
    ...describeTrip(trip, data),
    ...[["departure","Depart"],["travel","Round-trip minutes with buffer"],["minimum","Minimum fishing minutes"]]
      .filter(([key]) => trip[key]).map(([key,label]) => label + " · " + trip[key]),
    "",
    "Station counts cannot predict catches or rank rivers.",
    ...passageComparison(data,planning.calendar),
    ...readings(data),
    "Historical passage for " + trip.start + " · Same month and day in prior years",
    ...data.stations.map(s=>s.river + " · " + passageHistory(planning.calendar,s,trip.start)),
    ...stages,
    ...tides,
    "",
    "Kenai directory reference only · " + place.name,
    ...scope,
    "Kasilof access unknown. Recheck entrances, amenities, route and return time.",
    "Check weather, warnings, exact water, date, method, regulations and orders online.",
    ...links
  ].join("\n")
}

export function shareURL(base, trip) {
  const url = new URL(base)
  url.username = ""
  url.password = ""
  url.search = ""
  url.hash = ""
  for (const key of ["destination","start","end","hours","activity"]) {
    if (trip[key]) url.searchParams.set(key, trip[key])
  }
  return url.href
}
