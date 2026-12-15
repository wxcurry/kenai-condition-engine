import {describeTrip, states} from "./trip.mjs"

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

export function savedDifference(row, current) {
  const {release,delta,cautions,scenario,data} = current
  const different = row.release !== release
  const matched = delta && row.release === delta.previous_release_id && release === delta.release_id
  return [
    "Compared with open " + scenario + " example · " + (different ? "Different release" : "Same release"),
    ...cautions,
    ...(matched ? delta.events.map(e => e.action) :
      different ? ["No verified change list for this pair. Review notices, access and dates again."] : []),
    ...changes(row.readings,readings(data))
  ].join("\n")
}

export function brief({trip, data, planning, scenario, release, checked, cautions, example, scope, stages}, place, links) {
  return [
    "KENAI PENINSULA · SYNTHETIC " + scenario.toUpperCase() + " · REFERENCE ONLY",
    "No live checks. Never use this example as permission to fish or travel.",
    ...cautions,
    "Example issued " + data.issued_at + " · Expires " + data.expires_at,
    "Loaded " + checked + " · Release " + release,
    "",
    "Destination · " + (data.stations.find(s => s.station_id === trip.destination)?.river ?? "Compare rivers"),
    "Activity · " + ({bank:"Sport bank fishing for sockeye",boat:"Boat fishing",personal:"Personal use"})[trip.activity],
    ...describeTrip(trip, data, example),
    ...example,
    ...[["departure","Depart"],["travel","Round-trip minutes with buffer"],["minimum","Minimum fishing minutes"]]
      .filter(([key]) => trip[key]).map(([key,label]) => label + " · " + trip[key]),
    "",
    "Station counts cannot predict catches or rank rivers.",
    ...passageComparison(data,planning.calendar),
    ...readings(data),
    ...stages,
    "",
    "Kenai directory reference only · " + place.name,
    ...scope,
    "Kasilof access unknown. Recheck entrances, amenities, route and return time.",
    "Check weather, warnings, exact water, date, method, regulations and orders online.",
    ...links
  ].join("\n")
}

export function shareURL(base, trip, example) {
  const url = new URL(base)
  url.search = ""
  url.hash = ""
  for (const key of ["destination","start","end","hours","activity"]) {
    if (trip[key]) url.searchParams.set(key, trip[key])
  }
  url.searchParams.set("example", example)
  return url.href
}
