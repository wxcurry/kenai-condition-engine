export function describeTrip(trip, data) {
  const dates = trip.end ? trip.start + " to " + trip.end : trip.start
  const lines = [
    [dates, trip.origin || "Origin undecided", trip.hours + " h available",
      trip.deadline && "Return by " + trip.deadline + " Alaska time", trip.access]
      .filter(Boolean).join(" · ")
  ]
  if (trip.activity !== "bank") {
    lines.push("Only sport bank fishing for sockeye is covered. The counters below are reference examples only.")
  }
  if (trip.start !== data.alaska_date || (trip.end && trip.end !== trip.start)) {
    lines.push("No trip-specific coverage for these dates. The example below is fixed to " + data.alaska_date + ".")
  }
  if (trip.access) lines.push("No confirmed match for your access requirement.")
  lines.push(trip.deadline
    ? "Travel and walking times are unknown. The return deadline cannot be verified."
    : "Add a return time to check your schedule. Travel and walking times are unknown.")
  lines.push("Backup plan · If access or rules remain unclear, postpone fishing and recheck another day.")
  return lines
}

export const states = {
  off_season: "Outside monitoring season",
  failed: "Source check failed",
  missing: "Count missing",
  conflicting: "Conflicting counts",
  stale: "Count out of date",
  unsupported: "Outside coverage",
  unverified: "Source unverified"
}
