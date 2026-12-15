import {pins} from "./pins.mjs"
async function digest(bytes) {
  const hash = await crypto.subtle.digest("SHA-256", bytes)
  return Array.from(new Uint8Array(hash), n => n.toString(16).padStart(2,"0")).join("")
}

// Phase 1 is a closed set of synthetic examples. Live data requires a new review.
export async function readEvidence(manifest, bytes, scenario, trusted = pins) {
  const fail = () => { throw new Error("Unverified example. Load a complete Phase 1 fixture.") }
  if (manifest?.schema_version !== "1.0.0" || manifest.mode !== "synthetic" ||
      manifest.policy !== "peninsula-phase0-v1" || manifest.file !== "evidence.json" ||
      !/^[a-f0-9]{64}$/.test(manifest.release_id) || manifest.bytes !== bytes.byteLength) fail()
  const metadata = new TextEncoder().encode(JSON.stringify(manifest))
  if (!Object.hasOwn(trusted, scenario) || trusted[scenario] !== await digest(metadata) ||
      manifest.sha256 !== await digest(bytes)) fail()
  const body = JSON.parse(new TextDecoder("utf-8", {fatal:true}).decode(bytes))
  if (body.mode !== manifest.mode || body.schema_version !== manifest.schema_version ||
      body.decision !== "information_only" || body.ranking !== null || body.catch_prediction !== null ||
      Date.parse(body.issued_at) !== Date.parse(manifest.issued_at) ||
      Date.parse(body.expires_at) !== Date.parse(manifest.expires_at) ||
      Date.parse(body.issued_at) >= Date.parse(body.expires_at) ||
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

export const scenarios = ["summer","winter","outage","advisory"]
const shards = ["evidence","context","planning"]
const schemas = [...shards,"changes","trip-request","trip-decision","vacation-request",
  "vacation-comparison","practice-log"].map(key => key + ".schema.json")
const deltaFile = "summer-to-advisory.json"
const expected = [...schemas,deltaFile,...scenarios.flatMap(key =>
  ["manifest",...shards].map(name => key + "/" + name + ".json"))]

function check(value) {
  if (!value) throw Error("Invalid Phase 1 release")
}

function decode(bytes) {
  return JSON.parse(new TextDecoder("utf-8",{fatal:true}).decode(bytes))
}

export function validate(data, context, planning, manifest) {
  for (const item of [context, planning, ...planning.presets]) {
    check(item.mode === "synthetic" && item.schema_version === "1.0.0" &&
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
    planning.vacation_example.mode===data.mode && planning.vacation_example.alaska_date===data.alaska_date &&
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
  check(!waters.size && Object.keys(context.point_checks).length === data.places.length)
  for (const [key,pin] of Object.entries(planning.conditions.navigation)) {
    check(facilities.delete(key) && pin.purpose === "facility_navigation" &&
      Math.abs(pin.lat)<=90 && Math.abs(pin.lon)<=180)
  }
  check(!facilities.size && Object.keys(planning.conditions.navigation).length === 10)
  const calendar = planning.calendar
  const observedDays = []
  for (const s of data.stations) {
    const rows = calendar.stations.filter(r => r.station_id === s.station_id && r.run_id === s.run_id)
    check(rows.length === 1 && rows[0].forecast.length === 7 &&
      rows[0].forecast.every(d => d.predicted_count === null))
    const days = rows[0].days
    check(days.every((d,i) => (!i || d.day > days[i-1].day) &&
      (d.state === "observed" ? Number.isSafeInteger(d.daily_count) && d.daily_count >= 0 &&
        d.day <= data.alaska_date : d.daily_count === null)))
    const observed = days.filter(d => d.daily_count !== null)
    observedDays.push(observed.map(d=>d.day))
    const latest = observed.at(-1)
    check(latest?.day === s.observation?.day && latest?.daily_count === s.observation?.daily_count)
    const stages = planning.conditions.stages.filter(g => g.station_id === s.station_id)
    check(stages.length === 1)
    const g = stages[0]
    check(g.gauge_id === (s.station_id==="40" ? "15266300" : "15242000"))
    if (g.state === "observed") check(Number.isFinite(g.feet) &&
      Date.parse(g.observed_at) <= Date.parse(data.issued_at) &&
      Date.parse(g.expires_at) > Date.parse(data.issued_at) &&
      Date.parse(g.expires_at) <= Date.parse(data.expires_at))
    else check(g.feet === null)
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

export async function readPilot(scenario, fetchBytes, trusted = pins, all = false) {
  check(scenarios.includes(scenario))
  const raw = await fetchBytes("pilot.json")
  check(await digest(raw) === trusted.index)
  const index = decode(raw)
  check(index.mode === "synthetic" && index.schema_version === "1.0.0" &&
    Object.keys(index.files).length === expected.length && expected.every(f => Object.hasOwn(index.files,f)))
  async function file(path) {
    const bytes = await fetchBytes(path)
    const entry = index.files[path]
    check(entry.bytes === bytes.byteLength && entry.sha256 === await digest(bytes))
    return bytes
  }
  if (all) await Promise.all(schemas.map(async path => {
    const schema = decode(await file(path))
    check(schema.type === "object" && schema.properties && schema.title)
  }))
  const folder = scenario + "/"
  const manifest = decode(await file(folder + "manifest.json"))
  check(trusted[scenario] === await digest(new TextEncoder().encode(JSON.stringify(manifest))))
  const [bytes,context,planning] = await Promise.all(shards.map(async key => {
    const descriptor = key === "evidence" ? manifest : manifest[key]
    check(descriptor.file === key + ".json" && descriptor.schema_version === "1.0.0")
    const raw = await file(folder + descriptor.file)
    check(descriptor.bytes === raw.byteLength && descriptor.sha256 === index.files[folder+descriptor.file].sha256)
    return key === "evidence" ? raw : decode(raw)
  }))
  const data = await readEvidence(manifest,bytes,scenario,trusted)
  validate(data,context,planning,manifest)
  let delta = null
  if (scenario === "advisory") {
    delta = decode(await file(deltaFile))
    const prior = decode(await file("summer/manifest.json"))
    check(delta.mode === "synthetic" && delta.schema_version === "1.0.0" &&
      delta.previous_release_id === prior.release_id && delta.release_id === manifest.release_id &&
      Date.parse(delta.expires_at) === Date.parse(data.expires_at) &&
      Date.parse(delta.previous_expires_at) === Date.parse(prior.expires_at) &&
      Date.parse(delta.issued_at) === Date.parse(data.issued_at) &&
      Date.parse(delta.previous_issued_at) === Date.parse(prior.issued_at))
  }
  return {data, context, planning, delta, release:manifest.release_id, scenario}
}
