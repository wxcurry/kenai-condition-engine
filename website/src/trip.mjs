export function describeTrip(trip, data, example = []) {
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
  if (example.length) return lines
  lines.push(...budget(trip))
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

function minutes(time) {
  const [hour, minute] = time.split(":").map(Number)
  return hour * 60 + minute
}

export function budget(trip) {
  const lines = []
  if (trip.cost) {
    lines.push("Estimated cost $" + trip.cost + (trip.budget
      ? " · Budget $" + trip.budget + (+trip.cost > +trip.budget ? " exceeded" : " within limit")
      : " · No spending limit entered"))
  } else if (trip.budget) lines.push("Budget $" + trip.budget + " · Cost unknown")
  if (!trip.deadline || !trip.departure) {
    lines.push(trip.deadline ? "Add departure time. The return deadline cannot be verified." : "Add a return time to check your schedule.")
  } else if (trip.end && trip.end !== trip.start) {
    lines.push("Choose one date for a same-day calculation.")
  } else {
    const window = minutes(trip.deadline) - minutes(trip.departure)
    const remaining = Math.min(window, Number(trip.hours)*60) - Number(trip.travel)
    if (window <= 0) lines.push("Return must be after departure on the same day.")
    else if (!trip.travel) lines.push("Add round-trip minutes including a delay buffer.")
    else if (remaining <= 0 || remaining < Number(trip.minimum)) {
      lines.push("Not enough time. Shorten travel or change your outing.")
    } else lines.push(remaining + " minutes left after travel and buffer, using your estimates.")
  }
  lines.push("Routes and delays are unverified. Arithmetic alone cannot confirm a trip.")
  return lines
}

export function week(start, stations) {
  const day = new Date(start + "T00:00:00Z")
  return Array.from({length:7}, () => {
    const date = day.toISOString().slice(0,10)
    day.setUTCDate(day.getUTCDate()+1)
    return [date, ...stations.map(({days}) =>
      days.find(d=>d.day===date)?.daily_count ?? "—")]
  })
}
