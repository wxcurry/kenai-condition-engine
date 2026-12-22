import {passageHistory,passageWeek,week,states} from "./trip.mjs"
import {savedTime} from "./brief.mjs"
import {compareDates} from "./contract.mjs"

const find = selector => document.querySelector(selector)
export function element(tag, text = "") {
  const node = document.createElement(tag)
  node.textContent = text
  return node
}

export function link(label, href) {
  if (typeof href !== "string" || !URL.canParse(href)) return element("span",label)
  const url = new URL(href)
  if (url.username || url.password || url.protocol !== "https:" || !["www.adfg.alaska.gov","alerts.weather.gov",
    "visitsoldotna.com","tidesandcurrents.noaa.gov","waterdata.usgs.gov",
    "api.weather.gov","www.weather.gov"].includes(url.host)) return element("span",label+" · Check the agency website")
  const a = element("a",label)
  a.href = url.href
  return a
}

const label = value => value?.replaceAll("_"," ") || "unknown"
const paragraph = text => element("p",text)

const names = {
  adfg_emergency_orders:"ADF&G emergency orders", adfg_regional_order_check:"ADF&G Northern Kenai notices",
  nws:"NWS weather and alerts", usgs_statistics:"USGS historical river flow",
  usgs:"USGS Kenai gauge", kasilof_usgs:"USGS Kasilof gauge", noaa_tides:"NOAA tides",
  adfg_fish_counts:"ADF&G Kenai fish counts", kasilof_adfg_fish_counts:"ADF&G Kasilof fish counts",
  weather:"NWS Soldotna forecast", orders:"ADF&G regional index"
}
const sourceName = id => names[id] ?? label(id)
const legal = id => ["adfg_emergency_orders","adfg_regional_order_check","orders"].includes(id)

export function lastSuccess(s, browser = globalThis.window) {
  const success = s.last_success_at ?? (s.status==="ok" && (!s.report_status || s.report_status==="ok")
    ? s.fetched_at ?? s.checked_at : null)
  const key = "scout.lastSuccess."+s.source
  try {
    const previous = browser?.localStorage.getItem(key)
    if (success && !(Date.parse(previous)>=Date.parse(success))) browser?.localStorage.setItem(key,success)
    if (!success && Date.parse(previous)<=Date.parse(s.fetched_at ?? s.checked_at))
      return savedTime(previous)+" (last seen on this browser)"
  } catch { /* Storage can be disabled. The current receipt still works. */ }
  return savedTime(success)
}

const orderTitle = (order,official) =>
  official?.orders.items.find(row=>row.url===order.source_url)?.title ?? order.title
const regulationNotice = n => n.label!=="Weather hazard" && n.title!=="Weather data unavailable"

export const noticeLabels = {
  active:"Active regional closure or limit", unresolved:"Unresolved order or notice",
  pending:"Pending regulatory change", information:"Informational announcement",
  reviewed:"Reviewed · No change for monitored Kenai waters"
}
export const advisoryText = "Proposed rules cover species identification for retained king salmon, lingcod and rockfish, plus measurable length for king salmon and lingcod where size limits apply. The effective date is unconfirmed. Check current ADF&G rules before processing your catch."

export function relevantNotices(c,species) {
  return (c.reviewed_notices ?? []).filter(n=>n.classification &&
    (n.classification!=="pending" || species==="general" || n.species.includes(species)))
}

export function noticeGroups(c,official) {
  const rules = new Set(), conditions = new Set()
  const add = (isRule,text) => (isRule ? rules : conditions).add(text)
  for (const n of c.priority_notices) {
    if (n.label==="Source needs review" && c.warnings.some(w=>w.user_title===n.title)) continue
    add(regulationNotice(n),
      [n.label,n.title,n.details,n.starts,n.ends].filter(Boolean).join(" · "))
  }
  for (const n of relevantNotices(c,"general")) {
    if (n.classification==="active" || (n.classification==="unresolved" && !c.unresolved_orders))
      rules.add(noticeLabels[n.classification]+" · "+n.title)
  }
  if (c.unresolved_orders===null) rules.add("Water-specific order checks unavailable. Review current ADF&G notices.")
  else for (const o of c.unresolved_orders) rules.add(noticeLabels.unresolved+" · "+orderTitle(o,official))
  for (const a of c.alerts) if (!c.priority_notices.some(n=>n.title===a.title))
    conditions.add([a.title,a.summary,a.effective,a.expires].filter(Boolean).join(" · "))
  for (const o of c.emergency_orders) if (!c.priority_notices.some(n=>n.title===o.title))
    rules.add([o.title,o.summary,o.effective_date,o.expires_date].filter(Boolean).join(" · "))
  for (const w of c.warnings) {
    if (w.user_message==="Required source data is missing from the latest report." &&
      c.warnings.some(other=>other.source===w.source && other.user_message!==w.user_message)) continue
    const receipt = c.sources.find(s=>s.source===w.source)
    add(w.affects_legal_status || legal(w.source),[sourceName(w.source),w.user_title,w.user_message,
      "Last success "+(receipt ? lastSuccess(receipt) : "unknown")].filter(Boolean).join(" · "))
  }
  for (const s of c.sources) if ((s.status!=="ok" || (s.freshness && s.freshness!=="current") ||
    (s.report_status && s.report_status!=="ok")) && !c.warnings.some(w=>w.source===s.source))
    add(legal(s.source),[sourceName(s.source),s.status,s.report_status,s.freshness,
      "Last success "+lastSuccess(s)].filter(Boolean).join(" · "))
  for (const [key,p] of Object.entries(c.point_checks)) if (p && !p.verified)
    conditions.add(label(key)+" · "+(p.reason || "Incomplete point check"))
  for (const [source,s] of Object.entries(official ?? {})) if (s.status!=="ok")
    add(legal(source),sourceName(source)+" unavailable · Last success "+lastSuccess({...s,source}))
  return [["Fishing regulations and orders",[...rules]],["Weather and river conditions",[...conditions]]]
}

export function notices(c,official) {
  return noticeGroups(c,official).flatMap(([,lines])=>lines)
}

export function renderNotices(panel,c,official) {
  panel.replaceChildren()
  for (const [title,lines] of noticeGroups(c,official)) {
    if (!lines.length) continue
    panel.append(element("b",title))
    const regional = relevantNotices(c,"general")
    for (const line of lines) {
      const row = regional.find(n=>n.classification==="active" &&
        line===noticeLabels.active+" · "+n.title)
      if (row) {
        const item = paragraph(noticeLabels.active+" · ")
        item.append(link(row.title+" ↗",row.source_url))
        panel.append(item)
      } else panel.append(paragraph(line))
    }
    const rules = title.startsWith("Fishing")
    for (const n of c.priority_notices) if (n.official_url &&
      regulationNotice(n)===rules)
      panel.append(link(n.title+" ↗",n.official_url)," ")
    if (rules) for (const n of regional) {
      if (n.classification==="unresolved" && !c.unresolved_orders)
        panel.append(link(n.title+" ↗",n.source_url)," ")
    }
    if (rules) for (const order of c.unresolved_orders ?? []) if (order.source_url)
      panel.append(link("Review ADF&G notice ↗",order.source_url)," ")
  }
}

export function gauge(g) {
  return "Gauge " + g.gauge_id + " · " + (g.state === "observed"
    ? g.feet + " ft at " + savedTime(g.observed_at) + " · Expires " + savedTime(g.expires_at) : label(g.state))
}

function passageChart(calendar,station,start) {
  const rows = passageWeek(calendar,station,start)
  const box = element("figure")
  box.className = "passage"
  box.append(element("figcaption",station.river+" · Seven days from "+start))
  const scale = Math.max(1,...rows.flatMap(row=>[row.observed,row.median]))
  if (rows.every(row=>row.observed===null && row.median===null)) {
    box.append(paragraph("No observations or supported medians for this week. See monitoring dates above."))
    return box
  }
  box.append(paragraph("Daily passage and prior-year medians for the same month and day. Missing values are unknown."))
  for (const row of rows) {
    const day = element("div")
    day.append(element("b",row.date))
    for (const [name,value] of [["Observed",row.observed],["Median",row.median]]) {
      const line = element("div",name+" · "+(value===null ? "Unavailable" : value.toLocaleString("en-US")+" fish"))
      if (value!==null) {
        const bar = element("span")
        bar.setAttribute("aria-hidden","true")
        bar.style.width = value/scale*100+"%"
        line.append(bar)
      }
      day.append(line)
    }
    if (row.years.length) day.append(element("div","Years · "+row.years.join(", ")+
      (row.missing.length ? " · Missing "+row.missing.join(", ") : "")))
    box.append(day)
  }
  return box
}

export function stationDetails(series, row, plan, start) {
  const calendar = plan.calendar.stations.find(s=>s.station_id === row.station_id)
  const trend = calendar.observed_trend
  series.append(paragraph(plan.conditions.stage_limit))
  if (trend) series.append(paragraph("Three-day totals through " + trend.through + " · " +
    trend.prior_three + " → " + trend.recent_three))
  series.append(paragraph("Complete monitoring seasons · " +
    (calendar.complete_seasons.map(s=>s.year).join(", ") || "None") + ". Excluded · " +
    Object.entries(calendar.excluded_seasons).map(([y,r])=>y + " " + label(r)).join(", ")))
  series.append(paragraph("Monitoring window · " + calendar.days[0].day + " to " + calendar.days.at(-1).day),
    paragraph("Historical passage for " + start + " · " + passageHistory(plan.calendar,row,start)))
  series.append(passageChart(plan.calendar,row,start))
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

export function card(row, trip, planning, {itinerary=false}={}) {
  const {destination} = trip
  const article = document.createElement("article")
  const role = destination === "both" ? "" :
    row.station_id === destination ? "Selected · " : "Alternative · "
  const source = link("ADF&G · " + row.river + " counts ↗", row.source_url)
  const observation = row.observation
  const stage = planning.conditions.stages.find(g=>g.station_id===row.station_id)
  const series = element("details", "")
  series.id = "station-" + row.station_id
  const permalink = element("a", "Open " + row.river + " station")
  permalink.href = "#" + series.id
  series.append(element("summary", row.river + " station details"), element("p",
    "Sockeye · Run " + row.run_id + " · Station " + row.station_id +
    " · Independent station observations."))
  if (itinerary) {
    const map = element("a","Explore "+row.river+" habitat and stations →")
    map.href = "./itinerary.html#station="+row.station_id
    series.append(map)
  }
  stationDetails(series, row, planning, trip.start)
  article.append(
    element("small", role + row.reach + " · Station " + row.station_id),
    element("h3", row.river),
    element("strong", observation ? observation.daily_count + " fish" : states[row.state]),
    element("p", observation ? "Observed " + observation.day : "No count available"),
    element("p", "Six-day trend · " + row.trend),
    source, element("p",gauge(stage)),
    link("USGS · Reference gauge ↗","https://waterdata.usgs.gov/monitoring-location/USGS-" + stage.gauge_id + "/"),
    series, permalink
  )
  return article
}

export function renderPilot(record) {
  const {data,planning:p,context:c,trip} = record
  record.stages = p.conditions.stages.map(gauge)
  const alerts = find("#alerts")
  alerts.hidden = !notices(c,record.official).length
  find("#urgent").hidden = alerts.hidden
  renderNotices(alerts,c,record.official)
  const estimate = find("#estimate")
  estimate.replaceChildren(element("b","Worth the drive"),
    paragraph("Use your own time and cost estimates. Check each route and water before leaving."))
  if (!alerts.hidden) {
    const warning = element("a","Review fishing notices before comparing")
    warning.href = "#alerts"
    estimate.append(warning,element("br"))
  }
  if (!record.routes.length) {
    const edit = element("a","Compare time and costs by river")
    edit.href = "#drive"
    estimate.append(edit)
  }
  if (record.comparison.length) {
    const box = element("div")
    box.id = "tradeoff"
    const [heading,...details] = record.comparison
    box.append(element("h3",heading),...details.map(paragraph))
    const edit = element("a","Edit travel preferences")
    edit.href = "#drive"
    box.append(edit)
    estimate.append(box)
  }
  for (const route of record.routes) {
    const card = element("article")
    card.toggleAttribute("data-blocked",route.blocks.length>0)
    card.append(element("h3",route.river),element("b",route.state),
      ...[...route.blocks,...route.facts,...route.checks].map(paragraph))
    estimate.append(card)
  }
  const methods = find("#sources")
  methods.replaceChildren(paragraph(p.calendar.methods),paragraph(p.calendar.limitation))
  for (const o of c.reviewed_notices ?? []) if (!o.classification) methods.append(paragraph("Reviewed regional notice · " + o.title))
  for (const [source,s] of Object.entries(record.official ?? {}))
    methods.append(paragraph(sourceName(source)+" · "+s.status+" · Last success "+lastSuccess({...s,source})))
  for (const s of c.sources) methods.append(paragraph([sourceName(s.source), "Fetch " + s.status, s.fetched_at,
    "Last success " + lastSuccess(s), "Freshness " + label(s.freshness),
    "Count audit " + label(s.count_audit), "Explicit gaps " + (s.explicit_gaps ?? "unknown")].join(" · ")))
  for (const h of p.history_checks) methods.append(paragraph("Station " + h.station_id +
    " history · " + h.state + " · " + h.days + " days · " + (h.checked_at ?? "No check")))
  for (const m of p.methods) methods.append(paragraph(m.target + " · " + m.forecast + ". " + m.limitation))
  const pier = p.conditions.lower_kenai_pier
  const tide = find("#tide")
  tide.replaceChildren()
  record.tides = []
  if (pier && (pier.next_high || pier.next_low)) {
    tide.append(link(pier.station_name + " · NOAA tide predictions · " + pier.datum,pier.official_url))
    for (const event of [pier.next_high,pier.next_low].filter(Boolean)
      .sort((a,b)=>Date.parse(a.predicted_at)-Date.parse(b.predicted_at))) {
      const line = (event.tide_type==="H"?"High":"Low") + " · " + event.height_ft + " ft · " + savedTime(event.predicted_at)
      tide.append(paragraph(line))
      record.tides.push(pier.station_name + " · " + pier.datum + " · " + line)
    }
    tide.append(paragraph(p.conditions.tide_limit))
  } else tide.append(paragraph("Kenai City Pier predictions unavailable."))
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
  setupDates(record)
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
  const panel = find("#windowResults")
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
  panel.replaceChildren(
    paragraph("At least " + r.minimum_count.toLocaleString("en-US") + " sockeye on " + r.minimum_days +
      " or more available days per " + r.length_days + "-day trip. Choose a range to inspect its history. Your planner dates stay fixed."),
    ...(r.unavailable.length ? [paragraph("Excluded days · " + r.unavailable.join(", "))] : []),
    table,detail,paragraph("Missing means a day was unrecorded, so the year is excluded. Zero means every required day was recorded and none reached the threshold. Compare the same years across stations."))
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
    marker.setAttribute("aria-label",(i+1) + ". " + name)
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

// Fixed navigation targets only. No engine-supplied URL or trip input goes to these sites.
const stateParks = ["Alaska State Parks opening list", "https://dnr.alaska.gov/parks/asp/open.htm"]
const soldotna = ["Soldotna parks directory", "https://www.soldotna.org/departments/parks_recreation/parks_directory.php"]
const arrivalSources = new Map([
  ["izaak_walton", stateParks],
  ["morgans_landing", stateParks],
  ["funny_river_srs", stateParks],
  ["gilman_river_center", ["Ask the Borough River Center",
    "https://www.kpb.us/local-governance-and-permitting/land-use/streams-rivers-lakes/river-center/contact-river-center"]],
  ["soldotna_creek_park", soldotna],
  ["visitor_center_boardwalk", ["Soldotna Chamber contacts", "https://visitsoldotna.com/chamber/contact/staff/"]],
  ["centennial_park", soldotna],
  ["big_eddy", ["Big Eddy Day Use Area", "https://dnr.alaska.gov/parks/aspunits/kenai/bigeddysrs.htm"]],
  ["pillars_launch", stateParks],
  ["cunningham_park", ["City of Kenai park information", "https://www.kenai.city/parksrec/page/cunningham-park"]]
])

function arrival(place, activity) {
  const facility = place.kind === "navigation_only"
  const source = facility && arrivalSources.get(place.id)
  find("#arrivalTitle").textContent = place.name
  const check = find("#facilityCheck")
  check.replaceChildren()
  if (source) {
    const agency = element("a", source[0]+" ↗")
    agency.href = source[1]
    check.append(agency)
  }
  const checks = []
  if (facility) {
    checks.push(["Parking", "Check spaces for your vehicle or trailer."],
      ["Crowds", "Check crowding where you plan to fish."])
    if (activity === "boat" || ["izaak_walton","centennial_park","pillars_launch"].includes(place.id))
      checks.push(["Launch", "Confirm a usable ramp and wait times in and out."])
  }
  checks.push(["Roads", "Look for delays in both directions."])
  find("#arrival dl").replaceChildren(...checks.map(([name,action])=>{
    const row = element("div")
    row.append(element("dt",name),element("dd",action))
    return row
  }))
  const note = facility
    ? "Facility status and arrival conditions unknown. Check for dated updates before leaving."
    : "Road delay unknown. Select a facility to check parking and access for this river reach."
  find("#arrivalNote").textContent = note
  return ["Arrival checks · " + note, ...checks.map(([name,action])=>name+" · "+action)]
}

export function scope(record, place, water) {
  const {context:c,planning:p} = record
  for (const button of document.querySelectorAll("[data-pin]"))
    button.setAttribute("aria-pressed",button.dataset.pin === place.id)
  const pin = p.conditions.navigation[place.id]
  const point = c.point_checks[place.id]
  const w = c.waters.find(row=>row.place_id === place.id && row.water_id === water)
  const ref = c.access_references.find(row=>row.place_id === place.id && row.water_id === water)
  const weather = (point?.notices ?? []).map(n=>[
    n.title,label(n.status),n.area,n.effective && "From "+n.effective,
    n.expires && "Until "+n.expires,n.reason
  ].filter(Boolean).join(" · "))
  const local = find("#localWarnings")
  local.hidden = !weather.length
  local.replaceChildren()
  if (weather.length) {
    const review = element("a","Check the selected location and water")
    review.href = "#access"
    local.append(element("b","Weather notices · "+place.name),...weather.map(paragraph),review)
  }
  const lines = [
    pin ? "Navigation only · " + pin.lat + ", " + pin.lon : "Reach only · No facility pin",
    "Point weather · " + (point?.verified ? "Checked" : "Unverified") +
      " · " + (point?.checked_at ? savedTime(point.checked_at) : "No check time"),
    ...weather,
    ...(w ? ["Order check · " + label(w.orders_check_status) + " · Checked " +
      (savedTime(w.checked_at)) + " · Unmatched notices " + w.unmatched,
      ...w.orders.map(o=>[orderTitle(o,record.official),o.summary].filter(Boolean).join(" · "))] :
      [water ? "Order check unavailable for this water." : "No exact water check selected."]),
    ...(ref ? [ref.guide_year + " guide · " + ref.documented.join(", ") +
      ". Recheck " + ref.needs_field_check.join(", ")] : [])
  ]
  const panel = find("#checks")
  panel.replaceChildren(...lines.map(paragraph))
  if (w?.source) panel.append(link("Rulebook reference",w.source))
  for (const order of w?.orders ?? []) if (order.source_url)
    panel.append(" · ",link("Check order ↗",order.source_url))
  if (ref) panel.append(" · ",link("Official map",ref.official_map)," · ",link("Visitor guide",ref.visitor_guide))
  record.scope = [...lines,...arrival(place,record.trip.activity)]
}

// Only the dates and historical passage criteria go to the same loopback engine.
const reservedDates = new Set()
function setupDates(record) {
  const form = find("#windows")
  const fields = form.elements
  const status = find("#windowStatus")
  const results = find("#windowResults")
  const bookings = find("#bookings")
  const year = Number(record.data.alaska_date.slice(0,4))
  const tripDates = [year,record.trip.start,record.trip.end].join("/")
  const draft = form.dataset.trip === tripDates ? new FormData(form) : null
  if (!draft) reservedDates.clear()
  form.dataset.trip = tripDates
  find("#windowLimit").textContent = "Choose up to 62 days within " + year + " or " + (year+1) +
    ". The engine checks each possible start. Only the comparison dates, excluded days and thresholds go to the engine."
  form.reset()
  for (const field of [fields.start,fields.end]) {
    field.min = year+"-01-01"
    field.max = (year+1)+"-12-31"
  }
  fields.start.value = draft?.get("start") ?? record.trip.start
  fields.end.value = draft?.get("end") ?? (record.trip.end || record.trip.start)
  let revision = 0
  const span = () => 1 + (fields.end.valueAsNumber-fields.start.valueAsNumber)/86400000
  function datesChanged(preserveLength = false) {
    const days = span()
    fields.end.min = fields.start.value || year+"-01-01"
    bookings.replaceChildren()
    if (!(days>=1 && days<=62) || fields.start.value.slice(0,4)!==fields.end.value.slice(0,4)) {
      status.textContent = "Choose 1–62 days in a single calendar year."
      return
    }
    fields.length_days.max = Math.min(days,31)
    if (!preserveLength) fields.length_days.value = Math.min(days,31)
    for (let i=0;i<days;i++) {
      const date = new Date(fields.start.valueAsNumber+i*86400000).toISOString().slice(0,10)
      const label = element("label")
      const input = element("input")
      input.type = "checkbox"
      input.name = "unavailable"
      input.value = date
      input.checked = reservedDates.has(date)
      label.append(input,date)
      bookings.append(label)
    }
  }
  status.textContent = draft && results.childElementCount ? "Readings updated. Compare dates again." : ""
  results.replaceChildren()
  datesChanged()
  if (draft) {
    for (const name of ["minimum_count","minimum_days","length_days"])
      fields[name].value = draft.get(name)
  }
  form.oninput = event => {
    revision++
    results.replaceChildren()
    status.textContent = ""
    if (event.target.name==="unavailable") {
      if (event.target.checked) reservedDates.add(event.target.value)
      else reservedDates.delete(event.target.value)
    }
    if ([fields.start,fields.end].includes(event.target)) datesChanged(true)
  }
  form.onsubmit = async function submit(event) {
    event.preventDefault()
    const id = ++revision
    results.replaceChildren()
    if (!bookings.childElementCount || +fields.minimum_days.value > +fields.length_days.value) {
      status.textContent = "Check the date range and the number of fishing days needed."
      return
    }
    const request = {
      start:fields.start.value,end:fields.end.value,length_days:+fields.length_days.value,
      minimum_days:+fields.minimum_days.value, minimum_count:+fields.minimum_count.value,
      unavailable:new FormData(form).getAll("unavailable")
    }
    status.textContent = "Checking historical records…"
    try {
      const vacation = await compareDates(record,request)
      if (id !== revision || form.onsubmit !== submit) return
      renderVacation(vacation,record.data.stations,record.trip)
      status.textContent = "Historical station passage · " + vacation.prior_years.join(", ")
    } catch {
      if (id === revision && form.onsubmit === submit)
        status.textContent = "No verified comparison. Refresh the readings and check your dates."
    }
  }
}

export function weatherScene(summary) {
  if (/thunder|lightning/i.test(summary)) return "storm"
  const snow = /snow|flurr|blizzard/i.test(summary)
  const rain = /rain|drizzle/i.test(summary)
  if ((snow && rain) || /sleet|ice pellets|wintry mix/i.test(summary)) return "mixed"
  if (snow) return "snow"
  if (rain || /shower/i.test(summary)) return "rain"
  if (/fog|mist|haze/i.test(summary)) return "fog"
  if (/partly (sunny|cloudy)/i.test(summary)) return "partly"
  if (/cloudy|overcast/i.test(summary)) return "cloud"
  if (/sunny|sunshine|clear/i.test(summary)) return "sun"
  return null
}

const cloud = "M10 28a7 7 0 0 1 0-14 10 10 0 0 1 19 2 6 6 0 0 1 0 12Z"
const sun = "M20 10a10 10 0 1 0 .01 0Z M20 2v4m0 28v4M2 20h4m28 0h4M7 7l3 3m20 20 3 3M7 33l3-3m20-20 3-3"
const flake = "M20 2v36M4.4 11l31.2 18M4.4 29l31.2-18M15 6l5 5 5-5M15 34l5-5 5 5M5 17l7-1-2-7M30 31l-2-7 7-1M5 23l7 1-2 7M30 9l-2 7 7 1"
const scenes = {
  sun, cloud, snow:flake,
  partly:"M20 15a8 8 0 1 1 13 7M27 2v3m10 1-2 3M12 16h3m2-10 2 3 M10 35a6 6 0 0 1 0-12 9 9 0 0 1 17 1 5.5 5.5 0 0 1 0 11Z",
  rain:cloud+"M12 31l-3 6m11-6-3 6m11-6-3 6",
  mixed:cloud+"M12 31l-3 6m11-7v8m-4-6 8 4m-8 0 8-4m6-1-3 6",
  storm:cloud+"M21 21l-6 10h7l-3 8 9-12h-8",
  fog:"M5 12h21M14 18h22M3 24h26M12 30h21"
}

export function addWeatherArt(card, summary) {
  const scene = weatherScene(summary)
  if (!scene) return
  const svg = document.createElementNS("http://www.w3.org/2000/svg","svg")
  svg.setAttribute("viewBox","0 0 40 40")
  svg.setAttribute("aria-hidden","true")
  const path = document.createElementNS(svg.namespaceURI,"path")
  path.setAttribute("d",scenes[scene])
  svg.append(path)
  card.dataset.weather = scene
  card.append(svg)
}
