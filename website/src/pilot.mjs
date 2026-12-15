import {week} from "./trip.mjs"

const find = selector => document.querySelector(selector)
export function element(tag, text = "") {
  const node = document.createElement(tag)
  node.textContent = text
  return node
}

export function link(label, href) {
  const url = new URL(href)
  if (url.username || url.password || url.protocol !== "https:" || !["www.adfg.alaska.gov","alerts.weather.gov",
    "visitsoldotna.com","tidesandcurrents.noaa.gov"].includes(url.host)) throw Error("Unknown source")
  const a = element("a",label)
  a.href = url.href
  return a
}

const label = value => value?.replaceAll("_"," ") || "unknown"
const money = cents => "$" + (cents/100).toFixed(2)
const paragraph = text => element("p",text)

export function notices(c) {
  return [...new Set([
    ...c.priority_notices.map(n => [n.label,n.title,n.details,n.starts,n.ends].filter(Boolean).join(" · ")),
    ...c.alerts.filter(a => !c.priority_notices.some(n => n.title === a.title))
      .map(a => [a.title,a.summary,a.effective,a.expires].filter(Boolean).join(" · ")),
    ...c.warnings.map(w => w.user_message),
    ...c.emergency_orders.filter(o=>!c.priority_notices.some(n=>n.title===o.title))
      .map(o=>[o.title,o.summary,o.effective_date,o.expires_date].filter(Boolean).join(" · ")),
    ...(c.unresolved_orders ?? []).map(o => "Unresolved order · " + o.title),
    ...Object.entries(c.point_checks).filter(([,p]) => p && !p.verified)
      .map(([key,p]) => label(key) + " · " + (p.reason || "Incomplete point check"))
  ].filter(Boolean))]
}

export function matchPreset(trip, planning) {
  return planning.presets.find(({request:r}) =>
    trip.start === r.start && !trip.end && trip.activity === r.activity &&
    trip.origin === r.origin && trip.destination === r.destination && +trip.hours === r.hours &&
    !["access","departure","deadline","minimum","budget","travel","cost"].some(key=>trip[key]))
}

export function presetLines(preset, stations) {
  if (!preset) return []
  const {request:r,options} = preset
  return [
    "Soldotna example · Depart " + r.departure + " · Return by " + r.deadline +
      " Alaska time · " + r.minimum + " min minimum · " + money(r.budget_cents) + " budget",
    ...options.map(o => {
      const e = r.estimates.find(e=>e.station_id === o.station_id)
      const river = stations.find(s=>s.station_id === o.station_id).river
      const cost = money(e.cost_cents) + (e.cost_incomplete ? " partial cost" : "–" + money(e.cost_max_cents))
      const window = o.window_start && o.window_end
        ? " · " + o.window_start.slice(11,16) + "–" + o.window_end.slice(11,16) + " AK" : ""
      return river + " · " + label(o.state) + " · " + o.usable_minutes + " min available" + window + " after " +
        e.travel_minutes + " min travel and setup · " + cost + " · " + label(o.cost_status) +
        (o.blockers.length ? " · " + o.blockers.join(" ") : "")
    }), preset.fallback
  ]
}

export function gauge(g) {
  return "Gauge " + g.gauge_id + " · " + (g.state === "observed"
    ? g.feet + " ft at " + g.observed_at + " · Expires " + g.expires_at : label(g.state))
}

export function stationDetails(series, row, plan) {
  const calendar = plan.calendar.stations.find(s=>s.station_id === row.station_id)
  const stage = plan.conditions.stages.find(s=>s.station_id === row.station_id)
  const trend = calendar.observed_trend
  series.append(paragraph(gauge(stage)),paragraph(plan.conditions.stage_limit))
  if (trend) series.append(paragraph("Three-day totals through " + trend.through + " · " +
    trend.prior_three + " → " + trend.recent_three))
  series.append(paragraph("Complete monitoring seasons · " +
    (calendar.complete_seasons.map(s=>s.year).join(", ") || "None") + ". Excluded · " +
    Object.entries(calendar.excluded_seasons).map(([y,r])=>y + " " + label(r)).join(", ")))
  const supported = calendar.days.filter(d=>d.history?.sample_size)
  if (supported.length) {
    const d = supported.find(d=>d.day===row.observation?.day) ?? supported[0]
    const h = d.history
    series.append(paragraph(d.day + " · " + h.sample_size + " historical years · " +
      (h.median == null ? "Insufficient history" : "Range " + h.minimum + "–" + h.maximum + " · Median " + h.median)))
  }
  const history = element("details")
  history.append(element("summary","Daily history and gaps"))
  for (const d of calendar.days) {
    const h = d.history
    const stats = h ? h.sample_size + " years (" + h.years.join(", ") + ") · " +
      (h.median == null ? "Insufficient history" : "Range " + h.minimum + "–" + h.maximum +
       " · Median " + h.median) : "No historical sample"
    history.append(paragraph(d.day + " · " + (d.daily_count ?? label(d.state)) +
      " · Cumulative " + (d.cumulative_count ?? "unknown") + " · " + stats))
  }
  series.append(history)
}

export function renderPilot(record) {
  const {data,planning:p,context:c,trip} = record
  record.stages = p.conditions.stages.map(gauge)
  const alerts = find("#alerts")
  alerts.hidden = !record.cautions.length
  find("#urgent").hidden = alerts.hidden
  alerts.replaceChildren(element("b","Review before comparing · Synthetic notices"),
    ...record.cautions.slice(0,c.priority_notices.length).map(paragraph))
  if (record.cautions.length > c.priority_notices.length) {
    const details = element("details")
    details.append(element("summary","Source warnings and unresolved checks"),
      ...record.cautions.slice(c.priority_notices.length).map(paragraph))
    alerts.append(details)
  }
  for (const n of c.priority_notices) if (n.official_url) alerts.append(link(n.label,n.official_url)," ")
  const preset = matchPreset(trip,p)
  record.example = presetLines(preset,data.stations)
  const drive = find("#estimate")
  drive.replaceChildren(element("b",preset ? "Engine preset · Fictional estimates" :
    "Custom trip · Your estimates only. No matching engine preset."))
  drive.append(...record.example.map(paragraph))
  if (preset) {
    const details = element("details")
    details.append(element("summary","Remaining checks by river"))
    for (const o of preset.options) details.append(paragraph(
      data.stations.find(s=>s.station_id===o.station_id).river + " · " + o.checks.join(" ")))
    drive.append(details)
  }
  const methods = find("#sources")
  methods.replaceChildren(paragraph(p.calendar.methods),paragraph(p.calendar.limitation))
  for (const o of c.reviewed_notices ?? []) methods.append(paragraph("Reviewed regional notice · " + o.title))
  for (const s of c.sources) methods.append(paragraph([s.source, "Fetch " + s.status, s.fetched_at,
    "Last success " + (s.last_success_at ?? "unknown"), "Freshness " + label(s.freshness),
    "Count audit " + label(s.count_audit), "Explicit gaps " + (s.explicit_gaps ?? "unknown")].join(" · ")))
  for (const h of p.history_checks) methods.append(paragraph("Station " + h.station_id +
    " history · " + h.state + " · " + h.days + " days · " + (h.checked_at ?? "No check")))
  for (const m of p.methods) methods.append(paragraph(m.target + " · " + m.forecast + ". " + m.limitation))
  const pier = p.conditions.lower_kenai_pier
  const tide = find("#tide")
  tide.replaceChildren()
  if (pier) {
    tide.append(link(pier.station_name + " · " + pier.datum,pier.official_url))
    for (const event of [pier.next_high,pier.next_low]) if (event) tide.append(paragraph(
      (event.tide_type==="H"?"High":"Low") + " · " + event.height_ft + " ft · " + event.predicted_at))
    tide.append(paragraph(p.conditions.tide_limit))
  }
  const stations = data.stations.map(s=>p.calendar.stations.find(r=>r.station_id===s.station_id))
  find("#week").replaceChildren(...week(trip.start,stations).map(([day,...counts])=>{
    const tr = element("tr")
    const th = element("th",day)
    th.scope = "row"
    tr.append(th)
    for (const count of counts) tr.append(element("td",count))
    return tr
  }))
  const forecast = find("#forecast")
  forecast.replaceChildren(element("b","Next seven days after issue · No prediction"))
  for (const s of stations) forecast.append(paragraph("Station " + s.station_id + " · " +
    s.forecast[0].day + " to " + s.forecast.at(-1).day + " · " +
    [...new Set(s.forecast.map(f=>label(f.state)))].join(", ")))
  renderVacation(p.vacation_example,data.stations,trip)
}

export function vacationPeriods(vacation, stations) {
  const dates = [...new Set(vacation.windows.map(w=>w.start))].sort()
  return dates.map(start=>{
    const pair = vacation.windows.filter(w=>w.start===start)
    const rows = stations.map(s=>pair.find(w=>w.station_id===s.station_id && w.run_id===s.run_id))
    if (pair.length !== stations.length || rows.some(w=>!w || w.end !== pair[0].end))
      throw Error("Incomplete vacation comparison")
    return {start,end:pair[0].end,stations:rows}
  })
}

function comparisonTable(caption, labels) {
  const table = element("table")
  table.append(element("caption",caption))
  const heading = table.createTHead().insertRow()
  for (const text of labels) {
    const th = element("th",text)
    th.scope = "col"
    heading.append(th)
  }
  table.createTBody()
  return table
}

function renderVacation(vacation, stations, trip) {
  const {request:r,prior_years:years} = vacation
  const panel = find("#vacation")
  const periods = vacationPeriods(vacation,stations)
  const names = stations.map(s=>s.river)
  const dates = new Intl.DateTimeFormat("en-US",{month:"short",day:"numeric",timeZone:"UTC"})
  const range = p=>dates.formatRange(new Date(p.start),new Date(p.end))
  const table = comparisonTable("Matching years out of complete years", [r.start.slice(0,4),...names])
  const detail = element("div")
  detail.id = "yearBreakdown"
  detail.setAttribute("aria-live","polite")
  const buttons = periods.map(period=>{
    const row = table.tBodies[0].insertRow()
    const th = element("th")
    th.scope = "row"
    const button = element("button",range(period))
    button.setAttribute("aria-controls",detail.id)
    button.onclick = () => {
      for (const b of buttons) b.setAttribute("aria-pressed",String(b===button))
      const breakdown = comparisonTable("Days reaching the threshold · " + range(period), ["Year",...names])
      for (const year of years) {
        const tr = breakdown.tBodies[0].insertRow()
        const header = element("th",year)
        header.scope = "row"
        tr.append(header)
        for (const w of period.stations) {
          const days = w.qualifying_days_by_year[year]
          tr.append(element("td",days ?? (Object.hasOwn(w.qualifying_days_by_year,year) ? "Missing" : label(w.state))))
        }
      }
      detail.replaceChildren(breakdown)
    }
    th.append(button)
    row.append(th)
    for (const w of period.stations) row.append(element("td",w.state === "supported"
      ? w.matched_years + " of " + w.complete_years : label(w.state)))
    return button
  })
  const exact = periods.findIndex(p=>p.start===trip.start && p.end===trip.end)
  panel.replaceChildren(element("summary","Vacation dates · Historical example"),
    paragraph("A year matches when at least " + r.minimum_count + " sockeye passed that counter on " +
      r.minimum_days + " or more of the " + r.length_days + " days. This cannot predict catches or opening dates."),
    paragraph((exact < 0 ? "These sample dates are separate from your trip. " :
      "Your trip covers " + range(periods[exact]) + ", " + r.start.slice(0,4) + ". ") +
      "Choose a range to inspect its history. Your trip dates stay fixed."),
    table,detail,paragraph("Missing means a day was unrecorded, so the year is excluded. Zero means every day was recorded and none reached the threshold. Compare the same years across stations."))
  buttons[exact < 0 ? 0 : exact].click()
}

export function drawPins(data, conditions, picker) {
  const map = find("#map")
  const legend = find("#legend")
  map.replaceChildren()
  legend.replaceChildren()
  const pins = Object.entries(conditions.navigation)
  const lats = pins.map(([,p])=>p.lat)
  const lons = pins.map(([,p])=>p.lon)
  const scale = (v,range) => 6 + 88*(v-Math.min(...range))/(Math.max(...range)-Math.min(...range))
  pins.forEach(([id,p],i)=>{
    const name = data.places.find(item=>item.id===id).name
    const marker = element("button",i+1)
    marker.title = name
    marker.setAttribute("aria-label",name)
    marker.style.left = scale(p.lon,lons) + "%"
    marker.style.top = 100-scale(p.lat,lats) + "%"
    const entry = element("button",(i+1) + ". " + name)
    for (const button of [marker,entry]) {
      button.dataset.pin = id
      button.onclick = () => {
        picker.value = id
        picker.onchange()
        picker.focus()
      }
    }
    map.append(marker)
    legend.append(entry)
  })
}

export function scope(record, place, water) {
  const {context:c,planning:p} = record
  for (const button of document.querySelectorAll("[data-pin]"))
    button.setAttribute("aria-pressed",button.dataset.pin === place.id)
  const pin = p.conditions.navigation[place.id]
  const point = c.point_checks[place.id]
  const w = c.waters.find(row=>row.place_id === place.id && row.water_id === water)
  const ref = c.access_references.find(row=>row.place_id === place.id && row.water_id === water)
  const lines = [
    pin ? "Navigation only · " + pin.lat + ", " + pin.lon : "Reach only · No facility pin",
    "Point weather · " + (point?.verified ? "Checked" : "Unverified") +
      " · " + (point?.checked_at ?? "No check time"),
    ...(point?.notices ?? []).map(n=>n.title + " · " + label(n.status)),
    ...(w ? ["Orders · " + label(w.orders_check_status) + " · Checked " +
      (w.checked_at ?? "unknown") + " · Unmatched notices " + w.unmatched,
      ...w.orders.map(o=>o.title + " · " + o.summary)] : ["No exact water check selected."]),
    ...(ref ? [ref.guide_year + " guide · " + ref.documented.join(", ") +
      ". Recheck " + ref.needs_field_check.join(", ")] : [])
  ]
  const panel = find("#checks")
  panel.replaceChildren(...lines.map(paragraph))
  if (w?.source) panel.append(link("Rulebook reference",w.source))
  if (ref) panel.append(" · ",link("Official map",ref.official_map)," · ",link("Visitor guide",ref.visitor_guide))
  record.scope = lines
}
