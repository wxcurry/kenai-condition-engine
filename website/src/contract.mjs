export async function digest(bytes) {
  const hash = await crypto.subtle.digest("SHA-256", bytes)
  return Array.from(new Uint8Array(hash), n => n.toString(16).padStart(2,"0")).join("")
}

export function checkEvidence(body) {
  const fail = () => { throw Error("Invalid station evidence") }
  if (body.schema_version !== "1.0.0" ||
      body.decision !== "information_only" || body.ranking !== null || body.catch_prediction !== null ||
      !(Date.parse(body.issued_at) < Date.parse(body.expires_at)) ||
      !Array.isArray(body.stations) || body.stations.length !== 2) fail()
  for (const [index, s] of body.stations.entries()) {
    if (s.station_id !== ["40","41"][index] || s.run_id !== "420" ||
        !["observed","off_season","unsupported","missing","failed","stale","conflicting","unverified"].includes(s.state)) fail()
    if (s.state === "observed") {
      const o = s.observation
      if (!Number.isSafeInteger(o?.daily_count) || o.daily_count < 0 ||
          !/^\d{4}-\d{2}-\d{2}$/.test(o.day) || o.day > body.alaska_date) fail()
    } else if (s.observation !== null) fail()
  }
  if (!Array.isArray(body.places) || body.places.some(p =>
    p.current_access !== "unknown" || p.fishing_permission !== "not_verified")) fail()
  return body
}

export function check(value) {
  if (!value) throw Error("Invalid Phase 1 release")
}

export function decode(bytes) {
  return JSON.parse(new TextDecoder("utf-8",{fatal:true}).decode(bytes))
}

function validateHistory(sample,years,minimumYears) {
  if (sample===null) return
  const covered = [...sample.years,...sample.missing_years]
  check(sample.sample_size===sample.years.length && sample.sample_size>0 &&
    covered.length===years.length && years.every(y=>covered.includes(y)))
  const {minimum,median,maximum} = sample
  if (sample.sample_size < minimumYears) {
    check(minimum===null && median===null && maximum===null)
  } else {
    check(Number.isSafeInteger(minimum) && Number.isSafeInteger(maximum) &&
      Number.isFinite(median) && minimum>=0 && minimum<=median && median<=maximum)
  }
}

export function validate(data, context, planning, manifest) {
  for (const item of [context, planning, ...planning.presets]) {
    check(item.mode === data.mode && item.schema_version === "1.0.0" &&
      item.release_id === manifest.release_id &&
      Date.parse(item.issued_at) === Date.parse(data.issued_at) &&
      Date.parse(item.expires_at) === Date.parse(data.expires_at))
  }
  check(context.decision === data.decision && planning.decision === data.decision &&
    planning.alaska_date === data.alaska_date && planning.calendar.alaska_date === data.alaska_date &&
    planning.calendar.mode === data.mode && planning.calendar.ranking === null &&
    context.priority_notices.length === data.notice_count &&
    (context.unresolved_orders?.length ?? null) === data.unresolved_orders)
  check(planning.conditions.stages.length === 2 && planning.calendar.stations.length === 2 &&
    planning.methods.every(m=>m.forecast==="withheld" && m.accuracy===null) &&
    (data.mode !== "synthetic" ? planning.vacation_example === null :
      planning.vacation_example.mode===data.mode && planning.vacation_example.alaska_date===data.alaska_date) &&
    new Set(data.places.map(p=>p.id)).size === data.places.length)
  const waters = new Set()
  const facilities = new Set()
  for (const place of data.places) {
    check(Object.hasOwn(context.point_checks,place.id))
    if (place.kind === "navigation_only") facilities.add(place.id)
    for (const id of Object.keys(place.waters)) waters.add(place.id + "/" + id)
  }
  for (const ref of context.access_references) check(waters.has(ref.place_id + "/" + ref.water_id))
  for (const row of context.waters) {
    check(row.permission === "not_verified" && waters.delete(row.place_id + "/" + row.water_id))
  }
  check((!waters.size || (data.unresolved_orders === null && !context.waters.length)) &&
    Object.keys(context.point_checks).length === data.places.length)
  for (const [key,pin] of Object.entries(planning.conditions.navigation)) {
    check(facilities.delete(key) && pin.purpose === "facility_navigation" &&
      Math.abs(pin.lat)<=90 && Math.abs(pin.lon)<=180)
  }
  check(!facilities.size && Object.keys(planning.conditions.navigation).length === 10)
  const calendar = planning.calendar
  const year = Number(data.alaska_date.slice(0,4))
  check(calendar.minimum_years===3 && calendar.prior_years.length===4 &&
    calendar.prior_years.every((y,i)=>y===year-4+i))
  const observedDays = []
  for (const s of data.stations) {
    const rows = calendar.stations.filter(r => r.station_id === s.station_id && r.run_id === s.run_id)
    check(rows.length === 1 && rows[0].forecast.length === 7 &&
      rows[0].forecast.every((d,i) => d.predicted_count === null &&
        ["off_season","unapproved"].includes(d.state) &&
        Date.parse(d.day)===Date.parse(data.alaska_date)+(i+1)*86400000))
    const days = rows[0].days
    check(days.every((d,i) => (!i || d.day > days[i-1].day) &&
      (d.state === "observed" ? Number.isSafeInteger(d.daily_count) && d.daily_count >= 0 &&
        d.day <= data.alaska_date : d.daily_count === null)))
    for (const d of days) validateHistory(d.history,calendar.prior_years,calendar.minimum_years)
    const observed = days.filter(d => d.daily_count !== null)
    observedDays.push(observed.map(d=>d.day))
    const latest = observed.at(-1)
    check(latest?.day === s.observation?.day && latest?.daily_count === s.observation?.daily_count)
    const stages = planning.conditions.stages.filter(g => g.station_id === s.station_id)
    check(stages.length === 1)
    const g = stages[0]
    check(g.gauge_id === (s.station_id==="40" ? "15266300" : "15242000"))
    check(g.source === (s.station_id==="40" ? "usgs" : "kasilof_usgs"))
    if (g.state === "observed") check(Number.isFinite(g.feet) &&
      Date.parse(g.observed_at) <= Date.parse(data.issued_at) &&
      Date.parse(g.expires_at) > Date.parse(data.issued_at) &&
      Date.parse(g.expires_at) <= Date.parse(data.expires_at))
    else check(["unverified","missing","stale"].includes(g.state) && g.feet === null)
  }
  // Check the producer's alignment against the supplied station days before displaying it.
  const [first,second] = observedDays
  const alignment = !first.length || !second.length ? "unavailable" :
    first.at(-1) === second.at(-1) ? "same_date" : "different_dates"
  const otherDays = new Set(second)
  check(calendar.comparison === "independent_station_counts_only" &&
    calendar.latest_observations === alignment &&
    calendar.latest_shared_day === (first.findLast(day=>otherDays.has(day)) ?? null))
  check(planning.presets.map(p=>p.request.hours).join() === "2,4,8")
  for (const preset of planning.presets) check(preset.ranking === null &&
    preset.request.start === data.alaska_date &&
    preset.options.map(o=>o.station_id).join() === "40,41" &&
    preset.options.every(o=>o.permission === "not_verified"))
}

export function validUntil({data,planning}) {
  const conditions = planning.conditions
  const pier = conditions.lower_kenai_pier
  return Math.min(Date.parse(data.expires_at),
    ...conditions.stages.filter(g=>g.state==="observed").map(g=>Date.parse(g.expires_at)),
    ...[pier?.next_high,pier?.next_low].filter(Boolean).map(t=>Date.parse(t.predicted_at)))
}

export function validateEvents(events, data) {
  const identifier = id=>typeof id==="string" && /^[a-z][a-z0-9_]{0,99}$/.test(id)
  const ids = new Set()
  for (const event of events) {
    check(/^[a-f0-9]{64}$/.test(event.event_id) && !ids.has(event.event_id) &&
      identifier(event.reason) && typeof event.action==="string" && event.action.trim() &&
      event.places.every(identifier) && event.sources.every(identifier) &&
      event.waters.every(w=>identifier(w.place_id) && identifier(w.water_id)))
    ids.add(event.event_id)
    const stationEvent = ["count_revised","count_advanced","count_regressed",
      "station_coverage_changed","trend_changed","history_changed"].includes(event.reason)
    check(stationEvent ? data.stations.some(s=>s.station_id===event.station_id && s.run_id===event.run_id)
      : event.station_id===null && event.run_id===null)
  }
}

export function validateLive(record, now = Date.now()) {
  check(record.schema_version==="1.0.0" && record.data.mode==="local_research")
  return validateCurrent(record,now)
}

export function validateOfficial(official, issuedAt) {
  const keys = (value, expected) => check(Object.keys(value).sort().join(" ") === expected)
  const date = value => typeof value === "string" && /^\d{4}-\d{2}-\d{2}$/.test(value) &&
    Number.isFinite(Date.parse(value)) && new Date(value).toISOString().slice(0,10) === value
  const text = value => typeof value === "string" && value.trim() && value.length <= 160
  const temperature = value => value === null || (Number.isInteger(value) && value >= -100 && value <= 150)
  keys(official,"orders weather")
  const {weather,orders} = official
  keys(weather,"checked_at days status")
  keys(orders,"checked_at items status")
  for (const report of [weather,orders]) {
    const when = Date.parse(report.checked_at)
    const issued = Date.parse(issuedAt)
    check(Number.isFinite(when) && when <= issued && when >= issued-3600000 &&
      ["ok","unavailable"].includes(report.status))
  }
  check(Array.isArray(weather.days) && weather.days.length <= 5 &&
    (weather.status === "ok" ? weather.days.length > 0 : weather.days.length === 0))
  let previous = ""
  for (const day of weather.days) {
    keys(day,"day high_f low_f summary")
    check(date(day.day) && day.day > previous && text(day.summary) &&
      temperature(day.high_f) && temperature(day.low_f) &&
      (day.high_f !== null || day.low_f !== null))
    previous = day.day
  }
  check(Array.isArray(orders.items) && orders.items.length <= 40 &&
    (orders.status === "ok" || !orders.items.length))
  const seen = new Set()
  for (const row of orders.items) {
    keys(row,"expires title url")
    const url = new URL(row.url)
    check(text(row.title) && (row.expires === null || date(row.expires)) &&
      row.url.length <= 500 && url.origin === "https://www.adfg.alaska.gov" &&
      !url.username && !url.password && url.pathname.toLowerCase().startsWith("/sf/eonr/") &&
      !seen.has(row.url))
    seen.add(row.url)
  }
}

function validateOrderChecks(data,c) {
  if (data.rule_check==="unavailable") {
    check(data.unresolved_orders===null && c.unresolved_orders===null && !c.waters.length)
    return
  }
  const regional = c.sources.find(s=>s.source==="adfg_regional_order_check")
  const primary = c.sources.find(s=>s.source==="adfg_emergency_orders")
  check(data.rule_check==="review_required" && c.waters.length && Array.isArray(c.unresolved_orders) &&
    regional?.status==="ok" && primary?.status==="ok" && primary.report_status==="ok" &&
    primary.freshness==="current")
  for (const source of [regional,primary]) {
    const age = Date.parse(data.issued_at)-Date.parse(source.fetched_at)
    check(age>=0 && age<=86400000)
  }
  const links = rows => {
    check(Array.isArray(rows))
    for (const [i,row] of rows.entries()) {
      check(Object.keys(row).length===2 && row.title==="ADF&G notice "+(i+1) &&
        /^https:\/\/www\.adfg\.alaska\.gov\/sf\/eonr\//i.test(row.source_url) &&
        new URL(row.source_url).pathname.toLowerCase().startsWith("/sf/eonr/"))
    }
  }
  links(c.unresolved_orders)
  for (const w of c.waters) {
    check(w.orders_check_status==="current" && w.checked_at===regional.fetched_at &&
      w.attempted_at===w.checked_at && w.unmatched===c.unresolved_orders.length &&
      w.source.startsWith("https://www.adfg.alaska.gov/"))
    links(w.orders)
  }
}

function validateClassifications(context,official) {
  if (context.reviewed_notices==null) return
  const rows = context.reviewed_notices
  const pendingURL = "https://www.adfg.alaska.gov/sf/EONR/index.cfm?ADFG=region.NR&Year=2026&NRID=4044"
  check(Array.isArray(rows) && rows.length<=41 && official?.orders)
  const remaining = new Map(official.orders.items.map(item=>[item.url,item.title]))
  const seen = new Set()
  for (const n of rows) {
    check(Object.keys(n).sort().join(" ")==="classification source_url species title" &&
      !seen.has(n.source_url) && Array.isArray(n.species) &&
      ["active","unresolved","pending","information","reviewed"].includes(n.classification))
    check(remaining.has(n.source_url) ? remaining.get(n.source_url)===n.title :
      n.source_url===pendingURL && n.title==="Statewide fish identification and length rules")
    if (n.source_url===pendingURL) check(["unresolved","pending"].includes(n.classification))
    if (n.classification==="pending") {
      check(n.source_url===pendingURL && JSON.stringify(n.species)==='["king","lingcod","rockfish"]' &&
        !context.unresolved_orders?.some(o=>o.source_url===n.source_url))
    } else check(!n.species.length)
    if (n.classification==="unresolved" && context.unresolved_orders)
      check(context.unresolved_orders.some(o=>o.source_url===n.source_url))
    seen.add(n.source_url)
    remaining.delete(n.source_url)
  }
  check(!remaining.size && seen.has(pendingURL))
}

export function validatePublished(record, now = Date.now()) {
  const {data,context,planning} = record
  check(record.schema_version==="2.0.0" && data.mode==="public" && record.delta===null &&
    !context.access_references.length && !context.emergency_orders.length &&
    !context.alerts.length && Object.values(context.point_checks).every(v=>v===null) &&
    context.priority_notices.every(n=>n.label==="Source needs review" ||
      (n.details==="" && ((n.label==="Weather hazard" && n.title==="Check NWS alert" &&
        /^https:\/\/(api|alerts)\.weather\.gov\//.test(n.official_url)) ||
        (["Order needs review","Active closure or restriction"].includes(n.label) && n.title==="Check ADF&G order" &&
          n.official_url.startsWith("https://www.adfg.alaska.gov/"))))) &&
    context.sources.every(s=>["usgs","kasilof_usgs","noaa_tides","adfg_fish_counts",
      "kasilof_adfg_fish_counts","usgs_statistics","nws","adfg_emergency_orders",
      "adfg_regional_order_check"].includes(s.source)) &&
    planning.presets.every(p=>p.request.origin==="Soldotna" && p.request.access===null))
  validateOrderChecks(data,context)
  if (Object.hasOwn(record,"official")) validateOfficial(record.official,data.issued_at)
  validateClassifications(context,record.official)
  return validateCurrent(record,now)
}

function validateCurrent(record,now) {
  const {release,data,context,planning,delta} = record
  check(/^[a-f0-9]{64}$/.test(release) &&
    Date.parse(data.issued_at) <= now && now < validUntil(record))
  checkEvidence(data)
  validate(data,context,planning,{release_id:release})
  check(planning.presets.every(p=>p.request.estimates.length===0 &&
    p.request.departure===null && p.request.deadline===null && p.request.budget_cents===null))
  const calendar = planning.calendar
  check(calendar.schema_version==="1.0.0" && context.sources.length > 0)
  for (const station of data.stations) {
    if (!station.observation) continue
    const source = station.station_id==="40" ? "adfg_fish_counts" : "kasilof_adfg_fish_counts"
    const receipt = context.sources.find(s=>s.source===source)
    check(receipt?.status==="ok" && receipt.count_audit==="checked")
  }
  for (const stage of planning.conditions.stages) {
    if (stage.state!=="observed") continue
    const receipt = context.sources.find(s=>s.source===stage.source)
    check(receipt?.status==="ok" && Date.parse(stage.observed_at)<=Date.parse(receipt.fetched_at))
  }
  const pier = planning.conditions.lower_kenai_pier
  if (pier) {
    check(pier.station_id==="9455742" && pier.datum==="MLLW" && pier.affects_score===false &&
      context.sources.some(s=>s.source==="noaa_tides" && s.status==="ok"))
    for (const [event,kind] of [[pier.next_high,"H"],[pier.next_low,"L"]])
      if (event) check(event.station_id===pier.station_id && event.tide_type===kind && Number.isFinite(event.height_ft))
  }
  if (delta !== null) {
    validateEvents(delta.events,data)
    check(delta.schema_version==="1.0.0" && delta.mode===data.mode && delta.release_id===release &&
      /^[a-f0-9]{64}$/.test(delta.previous_release_id) && delta.previous_release_id!==release &&
      Date.parse(delta.previous_issued_at) < Date.parse(data.issued_at) &&
      Date.parse(delta.issued_at)===Date.parse(data.issued_at) &&
      Date.parse(delta.expires_at)===Date.parse(data.expires_at) && Array.isArray(delta.events))
  }
  return record
}

async function request(path, options) {
  // Loopback readings may collect sources. Hosted requests only read the current issue.
  const localCollection = globalThis.location?.protocol !== "https:" && path !== "vacation"
  const controller = new AbortController()
  const timer = setTimeout(()=>controller.abort(), localCollection ? 120000 : 15000)
  try {
    const response = await fetch("./api/v1/" + path, {cache:"no-store",signal:controller.signal,...options})
    if (response.status === 503) throw new Error("Release unavailable",{cause:503})
    check(response.ok && response.headers.get("Content-Type")?.startsWith("application/json"))
    const bytes = await response.arrayBuffer()
    check(await digest(bytes) === response.headers.get("X-Kenai-SHA256"))
    return decode(bytes)
  } finally {
    clearTimeout(timer)
  }
}

export async function readPublished(refresh = false) {
  return validatePublished(await request(refresh ? "refresh" : "readings", refresh ? {method:"POST"} : {}))
}

export async function readLive(refresh = false) {
  if (globalThis.location?.protocol === "https:") return readPublished(refresh)
  return validateLive(await request(refresh ? "refresh" : "readings", refresh ? {method:"POST"} : {}))
}

export async function projection(record, path, inputs, signal) {
  check(path === "vacation" || record.data.mode === "local_research")
  const result = await request(path,{
    method:"POST",headers:{"Content-Type":"application/json","X-Kenai-Release":record.release},
    body:JSON.stringify(inputs),signal
  })
  check(result.release===record.release && Date.now()<validUntil(record))
  return result[path]
}

export async function compareDates(record, dates) {
  const v = await projection(record,"vacation",dates)
  const windows = 2 + (Date.parse(dates.end)-Date.parse(dates.start))/86400000 - dates.length_days
  check(v.mode===record.data.mode && v.schema_version==="1.0.0" &&
    v.alaska_date===record.data.alaska_date && windows>0 && v.windows.length===2*windows &&
    JSON.stringify(v.prior_years)===JSON.stringify(record.planning.calendar.prior_years) &&
    Object.entries(dates).every(([key,value])=>JSON.stringify(value)===JSON.stringify(v.request[key])))
  validateWindows(v, record.data.stations)
  return v
}

// Check the response against the trip and its year-by-year evidence before displaying it.
export function validateWindows(v, stations) {
  const {start,end,length_days,minimum_days,unavailable} = v.request
  const day = (date,offset)=>new Date(Date.parse(date)+offset*86400000).toISOString().slice(0,10)
  const expected = new Map()
  for (let offset=0;day(start,offset+length_days-1)<=end;offset++) {
    const from = day(start,offset)
    const to = day(from,length_days-1)
    const available = length_days-unavailable.filter(d=>from<=d && d<=to).length
    for (const s of stations) expected.set([from,s.station_id,s.run_id].join("/"),{to,available})
  }
  check(v.minimum_years===3 && expected.size===v.windows.length)
  for (const row of v.windows) {
    const key = [row.start,row.station_id,row.run_id].join("/")
    const period = expected.get(key)
    check(expected.delete(key) && row.end===period.to && row.available_days===period.available)
    const counts = row.qualifying_days_by_year
    const skipped = row.state==="off_season" || row.state==="unavailable"
    check((row.state==="unavailable")===(period.available<minimum_days) &&
      Object.keys(counts).length===(skipped ? 0 : v.prior_years.length))
    if (!skipped) for (const year of v.prior_years) {
      const n = counts[year]
      check(n===null || (Number.isInteger(n) && n>=0 && n<=period.available))
    }
    const complete = Object.values(counts).filter(n=>n!==null)
    const supported = complete.length>=v.minimum_years
    check(row.complete_years===complete.length &&
      row.matched_years===complete.filter(n=>n>=minimum_days).length &&
      (skipped || row.state===(supported ? "supported" : "insufficient_history")) &&
      row.historical_fraction===(supported ? row.matched_years/row.complete_years : null))
  }
}

export async function readDirectory() {
  const result = await request("activities")
  check(result.schema_version === "1.0.0" && Array.isArray(result.items))
  for (const item of result.items) {
    check(["name","place","hub","category","publisher"].every(key => typeof item[key] === "string" && item[key]))
    check(new URL(item.source).protocol === "https:")
    if (item.event_end !== undefined) check(item.category==="Event" && item.level==="Verified" &&
      typeof item.event_end==="string" && Date.parse(item.event_end)>Date.now())
    if (item.indoor) check(item.level === "Verified" && new URL(item.indoor_source).protocol === "https:")
    check(item.level === "Listed" && item.detail === null ||
      item.level === "Verified" && typeof item.detail === "string" && item.checked && item.review_by)
  }
  const guide = result.wildlife ?? []
  check(Array.isArray(guide))
  for (const card of guide) {
    check(["title","area","topic","description","publisher","checked","review_by"]
      .every(key=>typeof card[key]==="string" && card[key]))
    const url = new URL(card.source)
    check(url.protocol==="https:" && ["www.nps.gov","www.adfg.alaska.gov","www.fws.gov"].includes(url.host)
      && !url.username && !url.password && Array.isArray(card.seasons) && card.seasons.length>0 &&
      card.seasons.every(s=>["Spring","Summer","Fall","Winter"].includes(s)))
  }
  const history = result.wildlife_history ?? []
  check(Array.isArray(history))
  for (const group of history) {
    check(typeof group.area==="string" && /^\d{4}-\d{2}-\d{2}$/.test(group.review_by) &&
      Array.isArray(group.activities) && group.activities.every(id=>typeof id==="string") &&
      Array.isArray(group.species) && group.species.every(s=>typeof s.name==="string" &&
        ["GBIF","iNaturalist","OBIS"].includes(s.provider) && Array.isArray(s.seasons) &&
        s.seasons.every(season=>["Spring","Summer","Fall","Winter"].includes(season))))
  }
  return {items:result.items,guide,history}
}
