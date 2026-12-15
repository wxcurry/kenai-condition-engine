import assert from "node:assert/strict"
import test from "node:test"
import {changes, shareURL} from "../src/brief.mjs"
import {budget, packingEstimate, reminder, routeEstimates, compareRoutes, describeTrip, passageHistory, week} from "../src/trip.mjs"

const data = {alaska_date:"2026-07-17"}
const trip = {activity:"bank", start:data.alaska_date, origin:"Soldotna", hours:"4"}

test("report date needs a return time and gives an alternative", () => {
  const text = describeTrip(trip, data).join(" ")
  assert.match(text, /Soldotna · 4 h/)
  assert.match(text, /Add a return time/)
  assert.match(text, /Backup plan/)
  assert.doesNotMatch(text, /No trip-specific/)
})

test("unsupported methods, access and dates remain unresolved", () => {
  const text = describeTrip({...trip, activity:"personal", end:"2026-07-19",
    deadline:"16:00", access:"Step-free route"}, data).join(" ")
  for (const phrase of ["Only sport", "No trip-specific", "No confirmed match",
    "16:00 Alaska time", "cannot be verified"]) assert.ok(text.includes(phrase))
})


test("return deadline and available hours both cap time, including zero costs", () => {
  const plan = {...trip, departure:"10:00", deadline:"13:00", travel:"60", minimum:"120"}
  const result = patch => budget({...plan,...patch}).join(" ")
  assert.match(result({}), /120 minutes/)
  assert.match(result({deadline:"17:00"}), /180 minutes/)
  assert.match(result({minimum:"121"}), /Not enough/)
  assert.match(result({deadline:"09:00"}), /must be after/)
  assert.match(result({travel:""}), /Add round-trip/)
  assert.match(result({budget:"0", cost:"1"}), /exceeded/)
  assert.match(result({budget:"0", cost:"0"}), /within limit/)
  assert.match(result({end:"2026-07-19"}), /Choose one date/)
})

test("custom trips match the engine's Alaska clock-change cases", () => {
  const plan = {...trip,hours:"6",departure:"00:00",deadline:"04:00",travel:"60"}
  for (const [start,expected,invalid] of [["2026-03-08",120,"02:30"],["2026-11-01",240,"01:30"]]) {
    const result = patch => budget({...plan,start,...patch}).join(" ")
    assert.match(result({}),new RegExp(expected + " minutes left"))
    assert.match(result({minimum:String(expected+1)}),/Not enough time/)
    assert.match(result({hours:"2"}),/60 minutes left/)
    for (const key of ["departure","deadline"]) {
      const unclear = result({[key]:invalid})
      assert.match(unclear,/Alaska clock change/)
      assert.doesNotMatch(unclear,/minutes left/)
    }
  }
  assert.match(budget({...plan,start:"2026-03-09",departure:"02:30"}).join(" "),/30 minutes left/)
})

test("calendar keeps missing and zero distinct across year boundary", () => {
  const days = week("2026-12-31", [{days:[]},{days:[{day:"2027-01-01",daily_count:0}]}])
  assert.equal(days.length, 7)
  assert.deepEqual(days[1], ["2027-01-01","—",0])
  assert.deepEqual(days[6], ["2027-01-06","—","—"])
})

test("trip history follows the chosen month and day without carrying observations into next year", () => {
  const series = {station_id:"40",run_id:"420",days:[
    {day:"2026-07-14",daily_count:25,history:null},
    {day:"2026-07-15",daily_count:100,history:{
      minimum:0,median:10,maximum:2200,years:[2022,2023,2025]
    }},
    {day:"2026-07-16",history:{median:null,years:[2024]}}
  ]}
  const sample = date => passageHistory({...data,stations:[series]},series,date)
  assert.equal(sample("2027-07-15"),"Median 10 fish · Range 0–2,200 · 2022, 2023, 2025")
  assert.equal(sample("2027-07-14"),"No historical sample")
  assert.match(sample("2026-07-16"),/Insufficient history/)
  assert.equal(sample("2026-12-14"),"Outside monitoring season")
  assert.equal(sample("2028-07-15"),"Outside date coverage")
  assert.deepEqual(week("2027-07-15",[series])[0],["2027-07-15","—"])
})

test("public preview uses an allowlist and comparison shows only changed rows", () => {
  const base = new URL("https://example.org/?access=private#saved")
  base.username = "private"
  base.password = crypto.randomUUID()
  const url = shareURL(base,
    {...trip, origin:"private", deadline:"private", travel:"private", cost:"private"}, "winter")
  assert.doesNotMatch(url, /private|saved|@/)
  assert.doesNotMatch(url, /example=|winter/)
  assert.deepEqual(changes(["zero","missing"],["zero","failed"]), ["missing → failed"])
})

const rivers = {...data,stations:[{station_id:"40",river:"Kenai"},{station_id:"41",river:"Kasilof"}]}
const separate = {...trip,routes:"separate",destination:"both",departure:"12:00",deadline:"16:00",
  minimum:"90",travel40:"60",longest40:"180",outbound40:"25",cost40:"0",upper40:"25",budget:"20"}

test("missing route assumptions never borrow another river or the quick estimate",()=>{
  const [kenai,kasilof] = routeEstimates({...separate,travel:"10",cost:"45"},rivers)
  assert.deepEqual([kenai.low,kenai.high],[60,180])
  assert.match(kenai.checks.join(" "),/Upper cost.*Delays/)
  assert.doesNotMatch(kenai.facts.join(" "),/window/)
  assert.equal(kasilof.low,null)
  assert.match(kasilof.checks.join(" "),/Cost unknown/)
  assert.equal(kasilof.state,"Planning only")
})

test("delayed return caps the fishing window and exclusions suppress it",()=>{
  const options = patch=>routeEstimates({...separate,longest40:"90",destination:"40",...patch},rivers)
  assert.equal(options().length,1)
  assert.match(options()[0].facts.join(" "),/12:25 PM AKDT to 2:55 PM AKDT/)
  for (const patch of [{exclude40:"Road"},{minimum:"181"},{cost40:"21"},{deadline:"10:00"}]) {
    const result = options(patch)[0]
    assert.equal(result.state,"Blocked")
    assert.doesNotMatch(result.facts.join(" "),/window/)
  }
  assert.equal(options({activity:"boat"})[0].state,"Unavailable")
  assert.equal(options({end:"2026-07-19"})[0].low,null)
})

test("private calendar rechecks convert Alaska times without sharing itinerary details",()=>{
  const now = Date.parse("2026-01-01T12:00Z")
  const plan = {...separate,start:"2026-12-14",access:"Toilets"}
  const file = reminder(plan,"2026-07-17T20:45",now)
  assert.match(file,/DTSTART:20260718T044500Z\r\n/)
  assert.match(file,/TRIGGER:PT0M/)
  assert.doesNotMatch(file,/Soldotna|Toilets|20261214|travel40|budget|bank/)
  assert.ok(file.split("\r\n").every(line=>line.length<=75))
  assert.match(reminder(plan,"2026-12-14T09:30",now),/DTSTART:20261214T183000Z/)
  for (const value of ["2025-12-31T12:00","2026-12-15T12:00","2026-12-14T12:00",
    "2026-03-08T02:15","2026-11-01T01:15","bad"]) assert.throws(()=>reminder(plan,value,now))
})

test("a same-day reminder respects the return deadline even without a departure",()=>{
  const now = Date.parse("2026-01-01T00:00Z")
  const plan = {...trip,departure:"",deadline:"13:00"}
  assert.match(reminder(plan,trip.start+"T12:59",now),/BEGIN:VEVENT/)
  for (const time of ["13:00","14:00"]) {
    assert.throws(()=>reminder(plan,trip.start+"T"+time,now),/return/)
  }
  assert.throws(()=>reminder({...plan,departure:"15:00"},trip.start+"T14:00",now),/return/)
  assert.throws(()=>reminder(plan,"2026-02-30T10:00",now))
})

const preferences = {...separate, travel40:"50", longest40:"70", cost40:"26.01",upper40:"",
  travel41:"100", longest41:"120", cost41:"10", upper41:"15", budget:"",minimum:"45"}
function compare(priority,patch={}) {
  const plan = {...preferences,priority,...patch}
  return compareRoutes(plan,routeEstimates(plan,rivers)).join(" ")
}

test("changing priorities compares only that measure and preserves both ranges",()=>{
  assert.equal(compare(""),"")
  assert.match(compare("travel"),/Kenai · 30–70 min less travel/)
  assert.match(compare("time"),/Kenai · 30–70 min more fishing time/)
  assert.match(compare("cost"),/Kasilof · \$11.01–\$16.01 lower party cost/)
  assert.match(compare("cost",{cost40:"0",cost41:"0",upper41:""}),/equal/)
  assert.match(compare("travel",{travel41:"70"}),/Similar options/)
  assert.match(compare("travel",{travel41:"60"}),/Similar options/)
  assert.match(compare("time",{departure:""}),/Add valid departure/)
  assert.match(compare("cost",{cost41:"",upper41:""}),/Enter both party costs/)
  assert.match(compare("travel",{origin:""}),/starting town/)
  assert.match(compare("time",{destination:"41"}),/Choose both/)
  assert.match(compare("time",{activity:"boat"}),/Compare one day/)
  assert.match(compare("time",{end:"2026-07-18"}),/Compare one day/)
})

test("hard constraints block comparisons, preferred limits only explain",()=>{
  for (const patch of [{travelLimit:"0"},{budget:"26"},{exclude40:"Road"},{minimum:"150"}])
    assert.match(compare("cost",patch),/withheld/)
  const [a,b]=routeEstimates({...preferences,preferred:"55",travelLimit:"60"},rivers)
  assert.match(a.checks.join(" "),/could exceed.*longer than preferred/)
  assert.equal(b.state,"Blocked")
  assert.doesNotMatch(b.facts.join(" "),/window/)
  assert.match(compare("travel",{preferred:"0"}),/Kenai · 30–70/)
  assert.match(compare("quiet",{travelLimit:"105",quietExtra:"70"}),/Check your travel limit.*fits your allowance/)
  assert.match(compare("travel",{budget:"27",upper40:"30"}),/Confirm both party totals/)
  assert.match(compare("cost",{minimum:"130"}),/minimum fishing time is unconfirmed/)
})

test("a quiet preference tests the travel allowance without claiming crowd knowledge",()=>{
  for (const [quietExtra,expected] of [["0",/exceeds/],["30",/over your allowance/],
    ["45",/over your allowance/],["70",/fits your allowance/]]) {
    const text=compare("quiet",{quietExtra})
    assert.match(text,/Crowd levels are unknown/)
    assert.match(text,expected)
  }
  assert.match(compare("quiet",{travel41:"65",quietExtra:"0"}),/overlap/)
  assert.doesNotMatch(compare("quiet",{quietExtra:"",travelLimit:"100"}),/fits your allowance/)
})

test("an ambiguous Alaska clock cannot erase a known hours violation",()=>{
  for (const [start,departure] of [["2026-03-08","02:15"],["2026-11-01","01:15"]]) {
    const limits = {start,departure,hours:"1",minimum:"10",travel40:"80",longest40:"90",travel41:"20",longest41:"30"}
    const [kenai,kasilof] = routeEstimates({...preferences,...limits},rivers)
    assert.equal(kenai.state,"Blocked")
    assert.match(kenai.checks.join(" "),/clock change/)
    assert.equal(kasilof.state,"Planning only")
    assert.match(compare("cost",limits),/withheld/)
  }
})

test("packing uses net payload and respects exact weight boundaries",()=>{
  const boxes = patch=>packingEstimate({finished:"40",payload:"25",gross:"23",tare:"2",coolant:"1",...patch})
  assert.deepEqual(boxes(),{boxes:2,payload:20})
  assert.equal(boxes({finished:"40.001"}).boxes,3)
  assert.equal(boxes({payload:"10"}).boxes,4)
  assert.equal(boxes({finished:"0.3",gross:"0.3",tare:"0.1",coolant:"0.1"}).boxes,3)
  for (const patch of [{coolant:""},{finished:"0"},{gross:"3"},{tare:"-1"}]) assert.equal(boxes(patch),null)
})
