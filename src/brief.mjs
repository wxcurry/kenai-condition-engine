import {describeTrip, states} from "./trip.mjs"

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

export function brief({trip, data, scenario, release, checked}, place, links) {
  return [
    "KENAI PENINSULA · SYNTHETIC " + scenario.toUpperCase() + " · REFERENCE ONLY",
    "No live checks. Never use this example as permission to fish or travel.",
    "Example issued " + data.issued_at + " · Expires " + data.expires_at,
    "Loaded " + checked + " · Release " + release,
    "",
    "Destination · " + (data.stations.find(s => s.station_id === trip.destination)?.river ?? "Compare rivers"),
    "Activity · " + ({bank:"Sport bank fishing for sockeye",boat:"Boat fishing",personal:"Personal use"})[trip.activity],
    ...describeTrip(trip, data),
    ...[["departure","Depart"],["travel","Round-trip minutes with buffer"],["minimum","Minimum fishing minutes"]]
      .filter(([key]) => trip[key]).map(([key,label]) => label + " · " + trip[key]),
    "",
    "Station counts cannot predict catches or rank rivers.",
    ...readings(data),
    "",
    "Kenai directory reference only · " + place.name,
    ...Object.values(place.waters),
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
