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
  if (trip.routes==="separate") {
    lines.push("Verify the exact water, fishing rules, weather, roads, access and return route for each option.")
  } else lines.push(...budget(trip))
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
  if (!Number.isFinite(wall) || new Date(wall).toISOString().slice(0,16)!==day+"T"+time) return null
  // Try both sides of a possible transition. A skipped time has no match, a repeated time two.
  const dayMs = 86400000
  const offsets = new Set([alaskaOffset(wall - dayMs),alaskaOffset(wall + dayMs)])
  const matches = [...offsets].filter(offset=>alaskaOffset(wall - offset) === offset)
  return matches.length === 1 ? wall - matches[0] : null
}

function schedule(trip) {
  if (!trip.deadline || !trip.departure) {
    return {prompt:trip.deadline ? "Add departure time. The return deadline cannot be verified." :
      "Add a return time to check your schedule."}
  }
  if (trip.end && trip.end !== trip.start) return {prompt:"Choose one date for a same-day calculation."}
  const start = alaskaInstant(trip.start,trip.departure)
  const end = alaskaInstant(trip.start,trip.deadline)
  if (start === null || end === null) {
    const field = start === null ? "departure" : "return"
    return {prompt:"Choose a different " + field + " time. The Alaska clock change skips or repeats this time."}
  }
  if (end <= start) return {block:"Return must be after departure on the same day."}
  return {start, stop:Math.min(end,start + Number(trip.hours)*3600000)}
}

const time = new Intl.DateTimeFormat("en-US", {
  timeZone:"America/Anchorage",hour:"numeric",minute:"2-digit",timeZoneName:"short"
})

function estimate(trip, suffix) {
  const field = key => trip[key+suffix] || ""
  const travel = field("travel")
  const longest = field("longest") || travel
  const outbound = field("outbound")
  const cost = field("cost")
  const upper = field("upper")
  const exclude = field("exclude")
  const blocks = [], checks = [], facts = []
  if (exclude) blocks.push("Excluded by you · " + exclude)
  if (cost) {
    const price = "$" + cost + (upper ? "–$" + upper : "")
    if (trip.budget && +cost > +trip.budget) blocks.push("Budget $" + trip.budget + " exceeded")
    else if (trip.budget && +upper > +trip.budget) checks.push("Upper cost exceeds budget. Confirm the total.")
    facts.push("Estimated cost " + price + (trip.budget
      ? " · Budget $" + trip.budget + (+(upper || cost) <= +trip.budget ? " within limit" : "")
      : " · No spending limit entered"))
  } else if (trip.budget) checks.push("Budget $" + trip.budget + " · Cost unknown")
  else if (suffix) checks.push("Cost unknown")
  const {start,stop,prompt,block} = schedule(trip)
  const minimum = Number(trip.minimum || 1)
  if (prompt) checks.push(prompt)
  if (block) blocks.push(block)
  if (!travel) checks.push("Add round-trip minutes including a delay buffer.")
  if (suffix && travel) facts.push("Round trip " + travel + (longest!==travel ? "–"+longest : "") +
    " min" + (outbound ? " · Outbound " + outbound + " min" : ""))
  let low = null, high = null
  if (stop != null) {
    const available = (stop-start)/60000
    if (travel) {
      low = Math.max(0,available-Number(longest))
      high = Math.max(0,available-Number(travel))
      if (high < minimum) blocks.push("Not enough time. Shorten travel or change your outing.")
      else {
        if (low < minimum) checks.push("Delays could leave too little fishing time.")
        facts.push((low===high ? low : low+"–"+high) + " minutes left after travel and buffer, using your estimates.")
      }
    } else if (available < minimum) blocks.push("Not enough time even before travel.")
  } else if ((!trip.departure || !trip.deadline) && (!trip.end || trip.start===trip.end) &&
      Number(travel)+minimum > Number(trip.hours)*60) {
    blocks.push("Not enough time for travel and fishing within your available hours.")
  }
  if (outbound && low >= minimum && !blocks.length && trip.activity==="bank") {
    const arrival = start + Number(outbound)*60000
    facts.push("Estimated fishing window with delays · " + time.format(arrival) + " to " +
      time.format(arrival+low*60000))
  }
  return {blocks,checks,facts,low,high,start,stop}
}

export function routeEstimates(trip,data) {
  if (trip.routes!=="separate") return []
  return data.stations.filter(s=>trip.destination==="both" || trip.destination===s.station_id).map(s=>{
    const result = estimate(trip,s.station_id)
    const {blocks,checks,low,start,stop} = result
    const supported = trip.activity==="bank"
    const dated = trip.start===data.alaska_date
    if (!trip.origin) checks.push("Choose a starting town.")
    if (!trip.minimum) checks.push("Set a minimum fishing time.")
    if (!supported) checks.push("Only sockeye fishing from shore is covered.")
    if (!dated) checks.push("No trip-specific evidence for this date.")
    else if (!s.observation) checks.push("No current count. Check the monitoring dates.")
    if (start<Date.parse(data.issued_at) || stop>=Date.parse(data.expires_at))
      checks.push("The report misses part of this outing. Recheck before travel.")
    if (trip.access) checks.push("No confirmed match for " + trip.access + ".")
    if (s.station_id==="41") checks.push("No reviewed Kasilof facility.")
    const state = blocks.length ? "Blocked" : !supported ? "Unavailable" :
      !trip.origin || low===null || !dated ? "Planning only" : "Needs verification"
    return {...result,river:s.river,state}
  })
}

export function budget(trip) {
  const {blocks,checks,facts} = estimate(trip,"")
  return [...blocks,...checks,...facts,"Routes and delays are unverified. Arithmetic alone cannot confirm a trip."]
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

// Exact-day observations and same-month/day history must never share a date lookup.
export function passageWeek(calendar, station, start) {
  const series = calendar.stations.find(s=>s.station_id===station.station_id && s.run_id===station.run_id)
  return week(start,[series]).map(([date,count])=>{
    const sample = historicalDay(calendar,series,date)?.history
    return {date,observed:count==="—" ? null : count,median:sample?.median ?? null,
      years:sample?.years ?? [],missing:sample?.missing_years ?? calendar.prior_years}
  })
}

function historicalDay(calendar,series,day) {
  const year = calendar.alaska_date.slice(0,4)
  if (![+year,+year+1].includes(Number(day.slice(0,4)))) return null
  return series.days.find(d=>d.day===year+day.slice(4))
}

// Only the engine's historical sample crosses years. An observation stays on its exact date.
export function passageHistory(calendar, station, day) {
  const series = calendar.stations.find(s=>s.station_id===station.station_id && s.run_id===station.run_id)
  const row = historicalDay(calendar,series,day)
  if (row===null) return "Outside date coverage"
  if (!row) return "Outside monitoring season"
  const h = row.history
  if (!h) return "No historical sample"
  const years = h.years.join(", ")
  if (h.median == null) return "Insufficient history · " + years
  const format = n => n.toLocaleString("en-US")
  return "Median " + format(h.median) + " fish · Range " + format(h.minimum) + "–" +
    format(h.maximum) + " · " + years
}

// A calendar may sync elsewhere. Only the chosen recheck instant and generic text leave here.
export function reminder(trip, local, now = Date.now()) {
  if (!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(local))
    throw Error("Choose an Alaska date and time.")
  const [day,clock] = local.split("T")
  const instant = alaskaInstant(day,clock)
  if (instant===null) throw Error("Choose another time. The Alaska clock change skips or repeats this time.")
  if (instant<=now) throw Error("Choose a future time.")
  if (day===trip.start && trip.deadline && clock>=trip.deadline)
    throw Error("Choose a reminder before your return deadline.")
  if (day>trip.start || (day===trip.start && trip.departure && clock>=trip.departure))
    throw Error("Choose a reminder before departure or on an earlier date.")
  const stamp = value=>new Date(value).toISOString().slice(0,19).replace(/[-:]/g,"")+"Z"
  return [
    "BEGIN:VCALENDAR","VERSION:2.0","PRODID:-//Kenai Scout//Trip Recheck//EN",
    "BEGIN:VEVENT","UID:"+crypto.randomUUID()+"@kenai-scout.local",
    "DTSTAMP:"+stamp(now),"DTSTART:"+stamp(instant),"DURATION:PT5M",
    "SUMMARY:Recheck trip conditions","TRANSP:TRANSPARENT",
    "DESCRIPTION:Check current rules and notices. Review access and weather.",
    "BEGIN:VALARM","ACTION:DISPLAY","TRIGGER:PT0M","DESCRIPTION:Recheck trip conditions",
    "END:VALARM","END:VEVENT","END:VCALENDAR",""
  ].join("\r\n")
}
