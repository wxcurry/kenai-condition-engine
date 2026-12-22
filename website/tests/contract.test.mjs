import {routeEstimates,passageWeek} from "../src/trip.mjs"
import assert from "node:assert/strict"
import {readFile} from "node:fs/promises"
import test from "node:test"

import {readEvidence,readPilot,scenarios} from "../scripts/fixtures.mjs"
import {validate,validateEvents,validateLive,validateWindows,validUntil} from "../src/contract.mjs"
import {lastSuccess,noticeGroups,notices,vacationPeriods} from "../src/pilot.mjs"
import {knownSelection,passageComparison,readings,savedDifference,savedTime} from "../src/brief.mjs"

async function fixture(name) {
  const path = new URL("../fixtures/" + name + "/", import.meta.url)
  return [JSON.parse(await readFile(new URL("manifest.json", path))),
          await readFile(new URL("evidence.json", path)), name]
}

test("separate dated counters, including zero, and navigation-only facilities", async () => {
  const data = await readEvidence(...await fixture("summer"))
  const [kenai, kasilof] = data.stations
  assert.notEqual(kenai.observation.day, kasilof.observation.day)
  assert.equal(kasilof.observation.daily_count, 0)
  assert.equal(data.places.filter(p => p.kind === "navigation_only").length, 10)
  assert.equal(Object.keys(data.places.find(p => p.id === "izaak_walton").waters).length, 2)
})

test("winter never becomes a zero", async () => {
  const data = await readEvidence(...await fixture("winter"))
  assert.ok(data.stations.every(s => s.state === "off_season" && s.observation === null))
})

test("the first gauge or pier deadline ends the current view and saved brief", async () => {
  const record = await readPilot("winter",read)
  const issue = Date.parse(record.data.issued_at)
  const {lower_kenai_pier:pier,stages} = record.planning.conditions
  stages[0].expires_at = new Date(issue + 60000).toISOString()
  assert.equal(validUntil(record),issue + 60000)
  pier.next_high.predicted_at = new Date(issue + 30000).toISOString()
  assert.equal(validUntil(record),issue + 30000)
})

test("failed Kasilof source does not blank Kenai", async () => {
  const data = await readEvidence(...await fixture("outage"))
  assert.deepEqual(data.stations.map(s => s.state), ["observed","failed"])
})

test("reject incompatible, mixed, private or damaged examples", async () => {
  const [m, bytes] = await fixture("summer")
  for (const patch of [{mode:"local_research"},{schema_version:"2.0.0"},{file:"../input.json"},
                       {issued_at:"invalid"},{sha256:"0".repeat(64)}]) {
    await assert.rejects(readEvidence({...m,...patch},bytes,"summer"))
  }
  await assert.rejects(readEvidence(m,(await fixture("winter"))[1],"summer"))
  bytes[0] ^= 1
  await assert.rejects(readEvidence(m,bytes,"summer"))
})

test("reject swapped complete pairs and changed release identities", async () => {
  const [m, bytes] = await fixture("summer")
  await assert.rejects(readEvidence(m, bytes, "winter"))
  await assert.rejects(readEvidence({...m, release_id:"0".repeat(64)}, bytes, "summer"))
})

const read = path => readFile(new URL("../fixtures/" + path,import.meta.url))
test("different observation dates use the last shared day, preserving a measured zero", async () => {
  const {data,planning,context,release} = await readPilot("summer",read)
  const calendar = planning.calendar
  calendar.stations.reverse()
  const check = () => validate(data,context,planning,{release_id:release})
  check()
  const lines = passageComparison(data,calendar)
  assert.match(lines[0],/different dates/)
  assert.match(lines[1],/2026-07-16.*Kenai River 140.*Kasilof River 0/)
  assert.doesNotMatch(lines[1],/150/)
  calendar.latest_shared_day = "2026-07-17"
  assert.throws(check)
  calendar.latest_shared_day = null
  assert.throws(check)
  calendar.latest_shared_day = "2026-07-16"
  calendar.latest_observations = "same_date"
  assert.throws(check)
  const kenai = calendar.stations.find(s=>s.station_id==="40")
  Object.assign(kenai.days.find(d=>d.day==="2026-07-17"), {state:"gap",daily_count:null})
  data.stations[0].observation = {day:"2026-07-16",daily_count:140}
  check()
  assert.match(passageComparison(data,calendar)[0],/same date/)
  const latest = kenai.days.findIndex(d=>d.day==="2026-07-16")
  kenai.days.splice(latest,0,{day:"2026-07-16",state:"gap",daily_count:null})
  assert.throws(check)
})

test("winter and a failed source explain why there is no paired count", async () => {
  for (const scenario of ["winter","outage"]) {
    const {data,planning} = await readPilot(scenario,read)
    const lines = passageComparison(data,planning.calendar)
    assert.match(lines[0],/No shared/)
    assert.match(lines[1],scenario==="winter" ? /Outside monitoring season/ : /Kasilof River.*Source check failed/)
    assert.doesNotMatch(lines[1],/0 fish/)
  }
})

test("four complete releases include historical windows, ten pins and withheld methods", async () => {
  for (const scenario of scenarios) {
    const {planning:p} = await readPilot(scenario,read,undefined,true)
    assert.equal(Object.keys(p.conditions.navigation).length,10)
    assert.equal(p.vacation_example.windows.length,10)
    assert.ok(p.methods.every(m=>m.forecast==="withheld"))
    assert.equal(p.calendar.stations[0].forecast.length,7)
    if (scenario==="winter") assert.ok(p.conditions.stages.every(s=>s.observed_at))
  }
})

test("vacation windows pair exact dates and runs without ranking or filling gaps", async () => {
  const {data,planning} = await readPilot("winter",read)
  const vacation = planning.vacation_example
  vacation.windows.reverse()
  const periods = () => vacationPeriods(vacation,data.stations)
  const rows = periods()
  assert.equal(rows.length,5)
  assert.deepEqual(rows[0].stations.map(s=>s.matched_years),[0,1])
  assert.equal(rows[1].start,"2027-07-14")
  assert.equal(rows[1].stations[0].qualifying_days_by_year[2024],null)
  assert.equal(rows[1].stations[0].qualifying_days_by_year[2022],0)
  vacation.windows[0].run_id = "999"
  assert.throws(periods)
  vacation.windows[0].run_id = "420"
  vacation.windows[0].end = "2027-07-18"
  assert.throws(periods)
})

test("reject mixed or damaged index, companions and notices", async () => {
  for (const bad of ["pilot.json","advisory/planning.json","advisory/context.json","summer-to-advisory.json"]) {
    await assert.rejects(readPilot("advisory",path=>path===bad?Buffer.from("{}"):read(path)))
  }
  await assert.rejects(readPilot("summer",path=>read(path.replace("summer/context","winter/context"))))
  const {data,context,planning,release} = await readPilot("advisory",read)
  const check = () => validate(data,context,planning,{release_id:release})
  planning.presets[1].release_id = "0".repeat(64)
  assert.throws(check)
  planning.presets[1].release_id = release
  context.priority_notices.pop()
  assert.throws(check)
})

test("changes in notices surface when summer and advisory readings match", async () => {
  const prior = await readPilot("summer",read)
  const record = await readPilot("advisory",read)
  record.cautions = notices(record.context)
  assert.deepEqual(readings(prior.data),readings(record.data))
  const row = {release:prior.release,readings:readings(prior.data)}
  const diff = savedDifference(row,record)
  assert.match(diff,/Example weather warning/)
  assert.match(diff,/Recheck official orders/)
  assert.match(savedDifference({...row,release:"older"},record),/No verified change list/)
})

test("saved changes follow the exact place and water, while regional warnings remain visible", async () => {
  const prior = await readPilot("summer",read)
  const record = await readPilot("advisory",read)
  record.cautions = notices(record.context)
  const plan = {version:1,place:"russian_river_confluence",water:"area_b"}
  assert.equal(knownSelection(plan,record.data),true)
  assert.equal(knownSelection({...plan,place:"soldotna_creek_park"},record.data),false)
  assert.equal(knownSelection({...plan,water:"retired"},record.data),false)
  const row = {plan,release:prior.release,readings:readings(prior.data),issued:prior.data.issued_at}
  const change = {...record.delta.events[0],event_id:"water",action:"Check Area B",
    waters:[{place_id:plan.place,water_id:plan.water}]}
  record.delta.events.push(change,change)
  const diff = savedDifference(row,record)
  assert.match(diff,/Example weather warning.*Recheck official orders/s)
  assert.ok(diff.includes(savedTime(row.issued)) && diff.includes(savedTime(record.data.issued_at)))
  assert.match(savedTime("2026-07-18T00:00:00Z"),/Jul 17, 2026.*4:00 PM/)
  assert.equal(savedTime("invalid"),"unknown")
  assert.doesNotMatch(diff,/Recheck point weather coverage/)
  assert.equal(diff.match(/Check Area B/g).length,1)
  plan.water = "area_a"
  assert.doesNotMatch(savedDifference(row,record),/Check Area B/)
  plan.water = ""
  assert.match(savedDifference(row,record),/Check Area B/)
  plan.place = "soldotna_creek_park"
  assert.match(savedDifference(row,record),/Recheck point weather coverage/)
  plan.place = "retired"
  assert.match(savedDifference(row,record),/Recheck point weather coverage/)
})

test("fictional costs and times remain confined to the test handoff", async () => {
  const record = await readPilot("summer",read)
  assert.deepEqual(record.planning.presets[1].options.map(o=>o.usable_minutes),[190,150])
  assert.equal(record.planning.presets[0].options[1].state,"blocked")
  assert.throws(()=>validateLive({...record,schema_version:"1.0.0"},Date.parse(record.data.issued_at)))
})

test("browser time limits and blockers agree with all engine outing presets",async()=>{
  const {planning,data} = await readPilot("summer",read)
  for (const {request,options} of planning.presets) {
    const trip = {...request,routes:"separate",budget:String(request.budget_cents/100)}
    for (const row of request.estimates) {
      trip["travel"+row.station_id] = String(row.travel_minutes)
      trip["cost"+row.station_id] = String(row.cost_cents/100)
    }
    const results = routeEstimates(trip,data)
    assert.deepEqual(results.map(r=>r.low), options.map(o=>o.usable_minutes))
    assert.deepEqual(results.map(r=>r.state==="Blocked"),options.map(o=>o.state==="blocked"))
  }
})

test("station weeks keep measured zero, gaps and future history distinct",async()=>{
  const {planning:{calendar},data} = await readPilot("summer",read)
  const river = data.stations[1]
  const rows = passageWeek(calendar,river,"2026-07-16")
  assert.equal(rows.length,7)
  assert.equal(rows[0].observed,0)
  assert.equal(rows[1].observed,null)
  const next = passageWeek(calendar,river,"2027-07-16")
  assert.equal(next[0].observed,null)
  assert.ok(rows[0].median>0)
  assert.equal(next[0].median,rows[0].median)
  assert.equal(passageWeek(calendar,river,"2028-07-16")[0].median,null)
})

test("reject invalid history samples and unverified forecast intervals",async()=>{
  const {data,planning,context,release} = await readPilot("summer",read)
  for (const corrupt of [
    s=>s.forecast[0].day=s.forecast[1].day,
    s=>s.forecast[0].state="observed",
    s=>s.days.find(d=>d.history).history.median=-1,
    s=>s.days.find(d=>d.history).history.years.fill(2023),
    s=>s.days.find(d=>d.history).history.sample_size=0
  ]) {
    const edited = structuredClone(planning)
    corrupt(edited.calendar.stations[0])
    assert.throws(()=>validate(data,context,edited,{release_id:release}))
  }
})

test("change notices identify the station, run and source and reject broken scopes",async()=>{
  const current = await readPilot("advisory",read)
  current.cautions = notices(current.context)
  const events = current.delta.events
  const event = {...events[0],event_id:"a".repeat(64),reason:"count_revised",action:"Check revision",
    station_id:"41",run_id:"420"}
  events.push(event,{...events[0],event_id:"b".repeat(64),reason:"stage_changed",
    sources:["kasilof_usgs"],action:"Review gauge"})
  validateEvents(events,current.data)
  const diff = savedDifference({release:current.delta.previous_release_id,
    readings:readings(current.data)},current)
  assert.match(diff,/Kasilof River · Station 41 · Run 420 · Check revision/)
  assert.match(diff,/KASILOF USGS · Review gauge/)
  assert.throws(()=>validateEvents([...events,event],current.data))
  assert.throws(()=>validateEvents([{...event,run_id:"419"}],current.data))
  assert.throws(()=>validateEvents([{...event,station_id:null}],current.data))
})

test("history rejects shifted, duplicated and unsupported date results", async () => {
  const {data,planning} = await readPilot("winter",read)
  const original = planning.vacation_example
  validateWindows(original,data.stations)
  for (const mutate of [
    v=>v.windows[0].start="2027-07-12",
    v=>v.windows[0].end="2027-07-16",
    v=>v.windows[0]=v.windows[1],
    v=>v.windows[0].complete_years--,
    v=>v.windows[0].matched_years++,
    v=>v.windows[0].qualifying_days_by_year["2022"]=12,
    v=>v.windows[0].historical_fraction=1,
    v=>v.request.unavailable.push(v.request.start)
  ]) {
    const v = structuredClone(original)
    mutate(v)
    assert.throws(()=>validateWindows(v,data.stations))
  }
})

test("identical missing-feed messages retain each agency and stay in the right group",()=>{
  const c = {priority_notices:[],unresolved_orders:null,alerts:[],emergency_orders:[],
    sources:[],point_checks:{},warnings:["adfg_emergency_orders","nws","usgs_statistics"]
      .map(source=>({source,user_message:"Required source data is missing from the latest report."}))}
  const [[,rules],[,weather]] = noticeGroups(c,{weather:{status:"ok"}})
  assert.match(rules.join(),/ADF&G emergency orders/)
  assert.equal(weather.length,2)
  assert.match(weather.join(),/NWS weather and alerts/)
  assert.match(weather.join(),/USGS historical river flow/)
  assert.doesNotMatch(weather.join(),/ADF&G/)
})

test("a failed fetch never replaces the last successful timestamp",()=>{
  const storage = new Map()
  const browser = {localStorage:{getItem:key=>storage.get(key),setItem:(key,value)=>storage.set(key,value)}}
  const receipt = {source:"nws",status:"ok",fetched_at:"2026-12-22T18:00:00Z"}
  const first = lastSuccess(receipt,browser)
  assert.notEqual(first,"unknown")
  const failed = {...receipt,status:"error",fetched_at:"2026-12-22T19:00:00Z"}
  assert.ok(lastSuccess(failed,browser).startsWith(first))
  assert.equal(lastSuccess({...failed,source:"usgs"},browser),"unknown")
})

test("only pending species advisories are filtered, including for general fishing",async()=>{
  const {relevantNotices} = await import("../src/pilot.mjs")
  const others = ["active","unresolved","information","reviewed"].map(classification=>({classification,species:[]}))
  const c = {reviewed_notices:[...others,{classification:"pending",species:["king","lingcod","rockfish"]}]}
  for (const species of ["general","king","lingcod","rockfish"])
    assert.deepEqual(relevantNotices(c,species),c.reviewed_notices)
  for (const species of ["sockeye","silver","trout"])
    assert.deepEqual(relevantNotices(c,species),others)
})
