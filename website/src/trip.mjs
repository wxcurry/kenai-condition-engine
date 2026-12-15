export function describeTrip(trip, data) {
  const dates = trip.end ? trip.start + " to " + trip.end : trip.start
  const lines = [
    [dates, trip.origin || "Origin undecided", trip.hours + " h available",
      trip.deadline && "Return by " + trip.deadline + " Alaska time", trip.access]
      .filter(Boolean).join(" · ")
  ]
  if (trip.activity !== "bank") {
    lines.push("Only sport bank fishing for sockeye is covered. The counters below are for reference only.")
  }
  if (trip.start !== data.alaska_date || (trip.end && trip.end !== trip.start)) {
    lines.push("No trip-specific coverage for these dates. The current report covers " + data.alaska_date + ".")
  }
  if (trip.access) lines.push("No confirmed match for your access requirement.")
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

const alaskaClock = new Intl.DateTimeFormat("en-US", {
  timeZone:"America/Anchorage", hourCycle:"h23", year:"numeric", month:"2-digit",
  day:"2-digit", hour:"2-digit", minute:"2-digit", second:"2-digit"
})

function alaskaOffset(instant) {
  const f = Object.fromEntries(alaskaClock.formatToParts(instant).map(p=>[p.type,p.value]))
  const local = f.year.padStart(4,"0") + "-" + f.month + "-" + f.day + "T" +
    f.hour + ":" + f.minute + ":" + f.second + "Z"
  return Date.parse(local) - instant
}

function alaskaInstant(day, time) {
  const wall = Date.parse(day + "T" + time + "Z")
  if (!Number.isFinite(wall)) return null
  // Try both sides of a possible transition. A skipped time has no match, a repeated time two.
  const dayMs = 86400000
  const offsets = new Set([alaskaOffset(wall - dayMs),alaskaOffset(wall + dayMs)])
  const matches = [...offsets].filter(offset=>alaskaOffset(wall - offset) === offset)
  return matches.length === 1 ? wall - matches[0] : null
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
    const start = alaskaInstant(trip.start,trip.departure)
    const end = alaskaInstant(trip.start,trip.deadline)
    if (start === null || end === null) {
      const field = start === null ? "departure" : "return"
      lines.push("Choose a different " + field + " time. The Alaska clock change skips or repeats this time.")
    } else if (end <= start) lines.push("Return must be after departure on the same day.")
    else if (!trip.travel) lines.push("Add round-trip minutes including a delay buffer.")
    else {
      const remaining = Math.min((end-start)/60000, Number(trip.hours)*60) - Number(trip.travel)
      if (remaining <= 0 || remaining < Number(trip.minimum)) {
        lines.push("Not enough time. Shorten travel or change your outing.")
      } else lines.push(remaining + " minutes left after travel and buffer, using your estimates.")
    }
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

// Only the engine's historical sample crosses years. An observation stays on its exact date.
export function passageHistory(calendar, station, day) {
  const year = Number(calendar.alaska_date.slice(0,4))
  if (![year,year+1].includes(Number(day.slice(0,4)))) return "Outside date coverage"
  const series = calendar.stations.find(s=>s.station_id===station.station_id && s.run_id===station.run_id)
  const row = series.days.find(d=>d.day===year+day.slice(4))
  if (!row) return "Outside monitoring season"
  const h = row.history
  if (!h) return "No historical sample"
  const years = h.years.join(", ")
  if (h.median == null) return "Insufficient history · " + years
  const format = n => n.toLocaleString("en-US")
  return "Median " + format(h.median) + " fish · Range " + format(h.minimum) + "–" +
    format(h.maximum) + " · " + years
}
