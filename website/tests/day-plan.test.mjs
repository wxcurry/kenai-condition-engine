import test from "node:test"
import assert from "node:assert/strict"
import {lockDay,compareDay,tideReference,revisionText} from "../src/day-plan.mjs"

const now = Date.parse("2026-12-15T20:20:00Z")
const day = "2026-12-15T"
const input = {town:"Homer",mode:"My trip was canceled",transport:"No car",access:true,family:true,
  start:day+"11:00",end:day+"13:00",next:"Rail pickup",budget:"0",lost:"Sailing",dependent:"Shuttle",
  reason:"Weather",confirmed:true,sunk:"20",refund:"60",excluded:"outside",interest:"Art"}
const plan = lockDay(input,now)
const item = {name:"Gallery",place:"Museum",id:"art",category:"Art",indoor:true,hub:"Homer",
  level:"Verified",review_by:"2026-12-17",source:"https://example.org"}
const checks = {service:true,travel:true,conditions:true,access:true,family:true,noCar:true,
  independent:true,out:"20",back:"20",visit:"60",opens:day+"10:00",closes:day+"12:40",cost:"0"}
const check = (c={},i={},p=plan,t=now)=>compareDay(p,[{item:{...item,...i},checks:{...checks,...c}}],t).options

test("cancellation is explicit and the replacement cannot change a commitment or spend a refund",()=>{
  assert.throws(()=>lockDay({...input,confirmed:false},now))
  assert.throws(()=>{plan.end=Infinity})
  assert.equal(check({cost:"0.01"}).length,0)
  const [option] = check()
  assert.equal(option.slack,0)
  assert.equal(option.returned,plan.end)
  const text = revisionText(plan,option,now)
  for (const value of ["Rail pickup","Sailing","Shuttle","$60.00","$20.00","$0.00"]) assert.ok(text.includes(value))
})

test("reject same disruption, unconfirmed pickup, expired season, inaccessible or delayed trips",()=>{
  for (const key of ["independent","travel","conditions","noCar","access","family","service"])
    assert.equal(check({[key]:false}).length,0)
  for (const edit of [{indoor:false},{name:"Sailing"},{review_by:"2026-12-14"},{level:"Listed"}])
    assert.equal(check({},edit).length,0)
  assert.equal(check({back:"21"}).length,0)
  assert.equal(check({},{},plan,now+1).length,0)
})

test("rank interests and return at most three different venues",()=>{
  const choices = ["A","B","A","C","D"].map((place,i)=>({item:{...item,place,category:i===3?"Art":"Walk"},checks}))
  assert.deepEqual(compareDay(plan,choices,now).options.map(o=>o.item.place),["C","A","B"])
})

test("overnight gaps require evidence through the return date",()=>{
  const p = lockDay({...input,mode:"Resident",start:day+"23:30",end:"2026-12-16T01:30"},now)
  const c = {closes:"2026-12-16T01:00"}
  assert.equal(check(c,{},p).length,1)
  assert.equal(check(c,{review_by:"2026-12-16"},p).length,0)
})

test("only unexpired Kenai pier events for the current Alaska day appear",()=>{
  const pier = {station_id:"9455742",datum:"MLLW",next_low:{station_id:"9455742",height_ft:-1.5,
    tide_type:"L",predicted_at:"2026-12-15T21:00:00Z"}}
  const events = (hub="Kenai",p=pier,expiry=now+100)=>tideReference(hub,p,expiry,now)
  assert.match(events()[0],/-1.5 ft MLLW/)
  assert.deepEqual(events("Homer"),[])
  assert.deepEqual(events("Kenai",{...pier,datum:"Other"}),[])
  assert.deepEqual(events("Kenai",pier,now),[])
  assert.deepEqual(events("Kenai",{...pier,next_low:{...pier.next_low,predicted_at:"2026-12-16T10:00:00Z"}}),[])
})

test("another activity at the canceled venue is ineligible even with a different listing ID",()=>{
  const closed = lockDay({...input,excluded:"lost",reason:"Closure"},now,[{...item,id:"lost"}])
  assert.equal(check({},{},closed).length,0)
  assert.equal(check({},{place:"Elsewhere"},closed).length,1)
  assert.throws(()=>lockDay({...input,excluded:"lost"},now))
})

test("a later opening preserves a valid departure and never extends its deadline",()=>{
  const later = {...checks,opens:day+"12:30",closes:day+"14:00"}
  const locked = lockDay({...input,end:day+"15:00"},now)
  const result = compareDay(locked,[{item,checks:later}],now)
  assert.equal(result.expires,Date.parse(day+"12:10:00-09:00")+1)
})

test("a dated event must match the visit day and end no earlier than the visit",()=>{
  const event = end=>check({},{event_end:end,category:"Event"})
  assert.equal(event("2026-12-16T12:40:00-09:00").length,0)
  assert.equal(event("2026-12-15T12:39:00-09:00").length,0)
  assert.equal(event("2026-12-15T12:40:00-09:00").length,1)
})
