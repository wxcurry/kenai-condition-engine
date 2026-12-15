import test from "node:test"
import {existsSync,readFileSync} from "node:fs"
import assert from "node:assert/strict"
import {fishingInputs,backupInputs,backupLines,validateBackup,checkBackup,checkFishing} from "../src/backup.mjs"

const trip = {start:"2027-07-17",origin:"Soldotna",activity:"bank",destination:"both",
  departure:"12:00",deadline:"16:00",hours:"4",budget:"0",travel40:"31"}
const {available:decision,closed_entrance:closed} = JSON.parse(readFileSync(
  new URL("../../tests/fixtures/p30_backup_v1.json",import.meta.url),"utf8"))
const {issued_at} = decision

test("backup keeps zero budget, omits private river estimates and blocks unsupported disruptions",async()=>{
  const {travel40,budget,...inputs} = trip
  assert.deepEqual(backupInputs(trip),{...inputs,hours:4,budget_cents:0})
  const blocked = await checkBackup({}, {...trip,routes:"separate",exclude40:"Access"})
  assert.equal(blocked.blocked,true)
  assert.match(backupLines(blocked).join(" "),/16:00/)
})

test("dated backup expires at last departure and refuses unsafe or overdue evidence",()=>{
  const now = Date.parse(issued_at)
  const result = validateBackup(decision,trip,now)
  assert.match(backupLines(result).join(" "),/13:40.*\$0.00.*Shelter unverified/)
  assert.throws(()=>validateBackup(decision,trip,Date.parse("2027-07-17T21:41:00Z")))
  for (const change of [{sources:["javascript:void(0)"]},{next_check:trip.start},{return_minutes:null}])
    assert.throws(()=>validateBackup({...decision,alternative:{...decision.alternative,...change}},trip,now))
})

test("closure preserves deadline and cannot carry an earlier match",()=>{
  assert.throws(()=>validateBackup({...closed,alternative:decision.alternative},trip,Date.parse(issued_at)))
  const lines = backupLines(validateBackup(closed,trip,Date.parse(issued_at)))
  assert.match(lines.join(" "),/No verified backup.*16:00.*is closed/)
})

test("drive costs and confirmation are scoped to the selected backup",()=>{
  const drive = {activity:"old_town_kenai_history",cost:"0",confirmed:true}
  assert.equal(backupInputs(trip,drive).round_trip_cents,0)
  assert.equal(backupInputs(trip,drive).confirmed_activity,drive.activity)
  assert.equal(backupInputs(trip,{...drive,cost:"12.34"}).round_trip_cents,1234)
  assert.equal(backupInputs(trip,{...drive,cost:""}).round_trip_cents,undefined)
  assert.deepEqual(backupInputs(trip,{...drive,confirmed:false}),backupInputs(trip))
  assert.deepEqual(backupInputs(trip,{...drive,activity:""}),backupInputs(trip))
})

const inventory = new URL("../../data/config/activities/day_visits.json",import.meta.url)
const menuHtml = readFileSync(new URL("../index.html",import.meta.url),"utf8")

test("the drive selector offers each reviewed visit once",async t=>{
  const menu = menuHtml.split('id="backupVisit">')[1].split("</select>")[0]
  const pairs = Array.from(menu.matchAll(/<option value="([^"]+)"(?: data-wildlife hidden disabled)? data-scope="([^"]+)"(?: data-admission="([^"]+)")?/g))
  const options = pairs.map(m=>m[1])
  assert.ok(options.length > 0)
  assert.equal(new Set(options).size,options.length)
  await t.test("matches the private visit inventory",{skip:!existsSync(inventory)},()=>{
    const plans = JSON.parse(readFileSync(inventory,"utf8"))
    for (const [,id,scope,mode] of pairs) {
      const plan = plans.find(p=>p.approved && p.visit_minutes[id])
      assert.equal(scope,plan.scope)
      assert.equal(mode || "included",plan.admission || "included")
    }
    const visits = plans.filter(p=>p.approved && !p.fishery).flatMap(p=>Object.keys(p.visit_minutes))
    assert.deepEqual(options.sort(),[...new Set(visits)].sort())
  })
})

test("a booking needs explicit confirmation and complete timing before transmission",()=>{
  const drive = {activity:"museum_schoolhouse",confirmed:true,quote:"0",cost:"21.45",
    booked:true,start:"11:30",end:"13:00",lead:"0"}
  const fields = backupInputs(trip,drive)
  assert.equal(fields.party_quote_cents,0)
  assert.equal(fields.check_in_lead,0)
  assert.equal(fields.booked_start,"11:30")
  assert.equal(fields.booked_end,"13:00")
  for (const change of [{booked:false},{start:""},{lead:""},{end:""},{confirmed:false}])
    assert.equal(backupInputs(trip,{...drive,...change}).booking_confirmed,undefined)
})

test("overnight dates, offline confirmation and transfer inputs are scoped to the booking",()=>{
  const overnight = {...trip,end:"2027-07-18"}
  const drive = {activity:"johnson_lake_camping",confirmed:true,booked:true,
    cost:"20",quote:"35",start:"14:30",end:"09:00",lead:"20",offlineReady:true,returnConfirmed:true}
  const fields = backupInputs(overnight,drive)
  assert.ok(fields.return_confirmed && fields.offline_plan_confirmed)
  assert.equal(backupInputs(overnight,{...drive,booked:false}).offline_plan_confirmed,undefined)
  const sailing = backupInputs(trip,{...drive,shoreArrival:"12:30",pickup:"14:00",pickupLead:"15"})
  assert.equal(sailing.pickup_lead,15)
  const now = Date.parse(issued_at)
  assert.throws(()=>validateBackup({...decision,alternative:{...decision.alternative,next_check:overnight.end}},overnight,now))
  const result = validateBackup({...decision,alternative:{...decision.alternative,
    next_check:"2027-07-19",visit_minutes:1110}},overnight,now)
  assert.match(backupLines(result).join(" "),/2027-07-17 to 2027-07-18.*18 hr 30 min/)
})

test("fishing is separate from backups and respects route exclusions",async t=>{
  const drive = {confirmed:true,activity:"johnson_lake_fishing",cost:"0",
    fishery:"johnson_lake_rainbow_bank",rules:true,bank:true}
  assert.deepEqual(await checkFishing({trip:{...trip,exclude40:"Rules"}},drive),{blocked:true})
  assert.equal(await checkFishing({trip},{...drive,rules:false}),null)
  assert.equal(await checkFishing({trip},{...drive,bank:false}),null)
  const menu = menuHtml.split('id="fishVisit">')[1].split("</select>")[0]
  const entries = Array.from(menu.matchAll(/<option value="([^"]+)" data-fishery="([^"]+)" data-scope="([^"]+)"/g))
  assert.ok(entries.length > 0)
  assert.equal(new Set(entries.map(m=>m[1])).size,entries.length)
  await t.test("matches the private visit inventory",{skip:!existsSync(inventory)},()=>{
    const plans = JSON.parse(readFileSync(inventory,"utf8"))
    assert.deepEqual(entries.map(m=>m.slice(1)),plans.filter(p=>p.approved && p.fishery)
      .map(p=>[Object.keys(p.visit_minutes)[0],p.fishery,p.scope]))
  })
  assert.equal(backupInputs(trip,{...drive,trail:true}).trail_confirmed,true)
  assert.equal(backupInputs(trip,{...drive,trail:true,confirmed:false}).trail_confirmed,undefined)
})

test("hosted planners reject personal outing projections before fetch", async () => {
  const {projection} = await import("../src/contract.mjs")
  const record = {data:{mode:"public"}}
  for (const path of ["backup","fishing"]) {
    const original = globalThis.fetch
    let sent = false
    try {
      globalThis.fetch = () => { sent = true }
      await assert.rejects(projection(record,path,{}))
      assert.equal(sent,false)
    } finally {
      globalThis.fetch = original
    }
  }
})
test("ice and charter checks cannot reuse bank consent",()=>{
  const ice = {confirmed:true,activity:"stormy_lake_fishing_visit",fishery:"stormy_rainbow_ice",
    cost:"40",rules:true,bank:true}
  assert.equal(fishingInputs(trip,ice),null)
  const request = fishingInputs(trip,{...ice,ice:true,icePlan:true})
  assert.equal(request.ice_checked_on,trip.start)
  assert.equal(request.bank_confirmed,undefined)
  const boat = {...ice,activity:"homer_spit_fishing_charter",fishery:"homer_halibut_offshore",
    booked:true,guide:true,quote:"550",start:"10:00",end:"16:00",lead:"60",
    returnConfirmed:true,offlineReady:true}
  assert.equal(fishingInputs(trip,boat),null)
  const charter = fishingInputs(trip,{...boat,marine:true})
  assert.equal(charter.marine_confirmed,true)
  assert.equal(charter.party_quote_cents,55000)
  assert.equal(charter.bank_confirmed,undefined)
  assert.equal(fishingInputs(trip,{...boat,marine:true,returnConfirmed:false}),null)
  const river = fishingInputs(trip,{...boat,fishery:"upper_kenai_rainbow_guided"})
  assert.equal(river.guide_confirmed,true)
  assert.equal(river.marine_confirmed,undefined)
})
