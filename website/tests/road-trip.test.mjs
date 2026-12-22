import test from "node:test"
import {nearbyStops,item,location,tripTotals,sampleCosts,dailyCost,compareStays,drive,duration,schedule} from "../itinerary/route.mjs"
import {waysides} from "../itinerary/waysides.mjs"
import {parks,parkMatches} from "../itinerary/parks.mjs"
import {sites,stays} from "../itinerary/access.mjs"
import assert from "node:assert/strict"
import {key,readLibrary,activeTrip,copyTrip,saveTrip,manageTrip,generateDaysFromDates,sortActivitiesByTime,moveStop} from "../itinerary/model.mjs"

test("date edits preserve shared days across clock changes", () => {
  const day = {date:"2027-03-14",activities:[{id:"outing"}]}
  const trip = {startDate:"2027-03-13",endDate:"2027-03-15",days:[day]}
  const days = generateDaysFromDates(trip)
  assert.equal(days.length,3)
  assert.equal(days[1],day)
  assert.throws(() => generateDaysFromDates({...trip,endDate:"2027-03-12"}))
  assert.throws(() => generateDaysFromDates({...trip,endDate:"2027-04-15"}))
})

test("timed stops come first and flexible stops retain their order", () => {
  const stops = [{id:1},{id:2,startTime:"14:00"},{id:3},{id:4,startTime:"09:00"}]
  sortActivitiesByTime(stops)
  assert.deepEqual(stops.map(s => s.id),[4,2,1,3])
})

test("same-town venues, return visits and next-day transfers use road times", () => {
  const harbor = {id:"resurrection_bay_wildlife"}
  const aquarium = {id:"alaska_sealife_aquarium",visit:90}
  const [first,next] = schedule([{activities:[harbor,aquarium,harbor]},{
    begin:"09:00",finish:"10:00",activities:[{id:"creek_fish_walk",startTime:"09:00"}]
  }])
  assert.ok(first.driving > 0)
  assert.equal(first.stops[0].leg,undefined)
  assert.ok(first.stops[2].leg.points.length)
  assert.equal(first.available,600-first.driving)
  assert.equal(first.remaining,first.available-210)
  assert.ok(next.stops[0].transfer)
  assert.ok(next.driving > 60)
  assert.equal(next.stops[0].late,next.driving)
  assert.equal(next.over,next.driving)
  assert.equal(next.remaining,0)
})

test("unknown drives withhold totals until an access point is selected", () => {
  const stops = [{id:"creek_fish_walk"},{id:"sixmile_creek_rafting"}]
  const plan = () => schedule([{activities:stops}])[0]
  assert.equal(plan().available,null)
  assert.equal(plan().remaining,null)
  stops[1].access = "Soldotna Creek Park"
  assert.equal(plan().driving,0)
  assert.equal(plan().remaining,480)
  assert.equal(duration(0),"0m")
})

test("all configured road access points connect in both directions", () => {
  const start = sites["Alaska SeaLife Center"]
  for (const site of [...Object.values(sites),...Object.values(stays)]) {
    assert.ok(drive(start,site),site.name)
    assert.ok(drive(site,start),site.name)
  }
})

test("reorder by slot and move across days with notes and time intact", () => {
  const days = [{activities:[{id:1,startTime:"08:00"},{id:2,startTime:"12:00",notes:"lunch"}]},
    {activities:[{id:3,startTime:"09:00"}]}]
  moveStop(days,0,1,0,0)
  assert.deepEqual(days[0].activities.map(s => s.startTime),["08:00","12:00"])
  moveStop(days,0,0,1)
  assert.deepEqual(days[1].activities.map(s => s.id),[2,3])
  assert.equal(days[1].activities[0].notes,"lunch")
})

test("lodging drives consume time at both ends without adding visit time", () => {
  const stay = "n4204636007"
  const [plan] = schedule([{stay,finish:"09:00",activities:[
    {id:"resurrection_bay_wildlife",startTime:"08:00"}
  ]}],stay)
  const outbound = drive(stays[stay],plan.stops[0].site).minutes
  const inbound = drive(plan.stops[0].site,stays[stay]).minutes
  assert.ok(outbound && inbound)
  assert.equal(plan.driving,outbound+inbound)
  assert.equal(plan.stops[0].late,outbound)
  assert.equal(plan.over,plan.driving)
  assert.equal(plan.planned,60)
  assert.equal(plan.available,60-plan.driving)
  assert.equal(plan.route.length,3)
})

test("changing lodging on an open day counts the transfer once", () => {
  const [transfer,next] = schedule([
    {stay:"w353963597",activities:[]},
    {stay:"w353963597",activities:[{id:"creek_fish_walk"}]}
  ],"n4204636007")
  assert.ok(transfer.driving > 60)
  assert.equal(next.departure,transfer.home.site)
  assert.equal(next.stops[0].from,next.departure)
  assert.ok(next.driving < 20)
})

test("unmapped activity makes both lodging drives unknown", () => {
  const [plan] = schedule([{stay:"n4204636007",activities:[{id:"sixmile_creek_rafting"}]}],"n4204636007")
  assert.equal(plan.stops[0].leg,null)
  assert.equal(plan.home.leg,null)
  assert.equal(plan.remaining,null)
})

test("stay rankings match exhaustive overnight combinations and leave the trip untouched", () => {
  const trip = {
    firstStay:"n4204636007",
    days:[
      {activities:[{id:"alaska_sealife_aquarium"}],stay:"n4204636007"},
      {activities:[{id:"homer_spit_food"}],stay:"n1724835729"}
    ]
  }
  const original = structuredClone(trip)
  const {baseline,ranked,mixed} = compareStays(trip)
  assert.deepEqual(trip,original)
  const keys = Object.keys(stays)
  const total = (a,b,c) => schedule([{...trip.days[0],stay:b},{...trip.days[1],stay:c}],a)
    .reduce((sum,plan) => sum+plan.driving,0)
  assert.equal(baseline.total,total(trip.firstStay,...trip.days.map(day => day.stay)))
  assert.deepEqual(ranked.map(r => r.total),keys.map(k => total(k,k,k)).sort((a,b) => a-b))
  let minimum = Infinity
  for (const a of keys) for (const b of keys) for (const c of keys) {
    minimum = Math.min(minimum,total(a,b,c))
  }
  assert.equal(mixed.total,minimum)
  assert.equal(total(...mixed.nights),minimum)
})

test("stay comparisons require activities and known routes, and never use partial lodging as a baseline", () => {
  assert.match(compareStays({days:[{activities:[]}]}).message,/Add an activity/)
  assert.match(compareStays({days:[{activities:[{id:"sixmile_creek_rafting"}]}]}).message,/road access/)
  const result = compareStays({days:[{activities:[]},{activities:[{id:"creek_fish_walk"}]}]})
  assert.equal(result.baseline,null)
  assert.ok(result.ranked.every(o => o.minutes[0] === 0))
})

test("daily fuel uses all road miles, rounds once and excludes the initial lodging charge", () => {
  const prices = {rates:{a:120.50},gallon:3.999,mpg:25}
  const route = [{},{leg:{miles:10}},{leg:{miles:5}},{leg:{miles:10}}]
  assert.deepEqual(dailyCost({route},"a",prices),{lodging:12050,miles:25,fuel:400,cents:12450})
  assert.equal(dailyCost({incomplete:true},"a",prices),null)
})

test("cheapest single and changing stays match all two-night options, including paid open days", () => {
  const days = [{activities:[{id:"alaska_sealife_aquarium"}]},{activities:[]}]
  const costs = {...sampleCosts,mpg:18,gallon:5.19}
  const {ranked,mixed} = compareStays({days,costs},true)
  const singles = []
  let change = Infinity
  for (const a of Object.keys(stays)) {
    for (const b of Object.keys(stays)) {
      const plans = schedule([{...days[0],stay:a},{...days[1],stay:b}],a)
      const sum = dailyCost(plans[0],a,costs).cents+dailyCost(plans[1],b,costs).cents
      if (a === b) singles.push(sum)
      else change = Math.min(change,sum)
    }
  }
  assert.deepEqual(ranked.map(o=>o.cents),singles.sort((a,b)=>a-b))
  assert.equal(mixed.cents,change)
  assert.equal(mixed.nights[0],mixed.nights[1])
  assert.notEqual(mixed.nights[1],mixed.nights[2])
})

test("zero-cost inputs are retained and changing stays needs two charged nights", () => {
  const costs = {...sampleCosts,gallon:0,rates:{...sampleCosts.rates,n4204636007:0}}
  const days = [{activities:[{id:"homer_spit_food"}],stay:"n4204636007"}]
  const result = compareStays({days,costs,firstStay:"w353963597"},true)
  assert.equal(result.baseline.cents,0)
  assert.equal(result.ranked[0].cents,0)
  assert.equal(result.mixed,null)
})

function legacyStorage() {
  const trip = {id:"itinerary",name:"Original",firstStay:"n4204636007",
    days:[{stay:"n4204636007",date:"2028-06-01",activities:[{id:"alaska_sealife_aquarium",notes:"Bring lunch"}]}]}
  const legacy = JSON.stringify({activeTripId:trip.id,trips:[trip]})
  const store = new Map([["kenai-scout.easyItinerary.v1",legacy]])
  const storage = {getItem:k=>store.get(k) ?? null,setItem:(k,v)=>store.set(k,v)}
  return {trip,storage,legacy}
}

test("adding and editing a copy preserves the old save and all sibling trips",()=>{
  const {trip,storage,legacy} = legacyStorage()
  const source = activeTrip(readLibrary(storage))
  const copy = copyTrip(source,"Alternate")
  copy.days[0].activities[0].notes = "Bring snacks"
  saveTrip(copy,undefined,storage)
  assert.equal(storage.getItem("kenai-scout.easyItinerary.v1"),legacy)
  assert.deepEqual(readLibrary(storage).trips,[trip,copy])
  assert.deepEqual(activeTrip(manageTrip(trip.id,"open",storage)),trip)
  assert.deepEqual(activeTrip(manageTrip(trip.id,"archive",storage)),copy)
  assert.equal(activeTrip(manageTrip(copy.id,"archive",storage)),undefined)
  assert.equal(activeTrip(manageTrip(trip.id,"restore",storage)).name,"Original")
  assert.equal(readLibrary(storage).trips.length,2)
})

test("stale tabs fork edits and cannot erase another tab's changes",()=>{
  const {trip,storage} = legacyStorage()
  saveTrip({...trip,name:"First tab"},trip,storage)
  const {conflict,saved} = saveTrip({...trip,name:"Second tab"},trip,storage)
  assert.ok(conflict)
  assert.notEqual(saved.id,trip.id)
  assert.deepEqual(readLibrary(storage).trips.map(t=>t.name),["First tab","Second tab (tab copy)"])
})

test("failed writes and damaged libraries preserve the last stored data",()=>{
  const {trip,storage} = legacyStorage()
  assert.throws(()=>saveTrip(trip,trip,{...storage,setItem(){throw Error("quota")}}))
  assert.deepEqual(activeTrip(readLibrary(storage)),trip)
  storage.setItem(key,"broken")
  assert.throws(()=>saveTrip(trip,trip,storage))
  assert.equal(storage.getItem(key),"broken")
})

test("library totals use daily costs and withhold incomplete comparisons",()=>{
  const {trip} = legacyStorage()
  const totals = tripTotals(trip)
  const [day] = schedule(trip.days,trip.firstStay)
  assert.equal(totals.total,dailyCost(day,trip.days[0].stay,sampleCosts).cents)
  assert.equal(totals.free,day.remaining)
  assert.equal(totals.driving,day.driving)
  assert.equal(tripTotals({...trip,firstStay:""}).total,null)
  delete trip.days[0].stay
  assert.equal(tripTotals(trip).total,null)
})

test("borough waysides have stable IDs, positive flags and connected road access", () => {
  assert.equal(waysides.length,149)
  assert.equal(new Set(waysides.map(s=>s.id)).size,149)
  assert.equal(new Set(waysides.map(s=>s.hub)).size,10)
  for (const [amenity,count] of [["Restrooms",24],["Parking",131],["Trail access",44],
    ["Scenic view",41],["Boat launch",10],["Drinking water",3],["Picnic area",7]]) {
    assert.equal(waysides.filter(s=>s.amenities.includes(amenity)).length,count,amenity)
  }
  const start = sites["Alaska SeaLife Center"]
  for (const s of waysides) {
    assert.match(s.id,/^wayside-[a-f0-9-]{36}$/)
    assert.equal(location({id:s.id}),s)
    assert.ok(drive(start,s) && drive(s,start),s.name)
    assert.ok(Math.hypot(s.point[0]-(s.lon+152)*300,s.point[1]-(61-s.lat)*600)*69.17/600 < .075,s.name)
  }
})

test("nearby breaks include lodging drives and use their own route position and time", () => {
  const day = {activities:[],stay:"n1724835729"}
  const start = "w353963597"
  const [before] = schedule([day],start)
  const matches = nearbyStops(before)
  assert.ok(matches.size > 0 && matches.size < waysides.length)
  assert.equal(nearbyStops(schedule([day])[0]).size,0)
  const [id,match] = matches.entries().next().value
  assert.equal(match.slot,0)
  assert.ok(match.miles <= .25)
  const stop = {id,visit:15,startTime:""}
  day.activities.push(stop)
  const [after] = schedule([day],start)
  assert.equal(after.planned,15)
  assert.equal(after.remaining,after.window-after.driving-15)
  assert.equal(after.stops[0].site,item(id))
  assert.equal(after.home.from,item(id))
  assert.equal(after.incomplete,false)
  const order = [{id:"later",startTime:"12:00"},stop,{id:"first",startTime:"10:00"}]
  sortActivitiesByTime(order)
  assert.deepEqual(order.map(s=>s.id),["first",id,"later"])
})

test("DNR park features have unique IDs, valid map data and grouped roads", () => {
  assert.equal(new Set(parks.map(p=>p.id)).size,147)
  assert.equal(parks.length,147)
  assert.equal(parkMatches("","Park","").length,31)
  assert.equal(parkMatches("","Trail","").length,48)
  assert.equal(parkMatches("","Cabin","").length,11)
  const roads = parkMatches("","Access road","")
  assert.equal(roads.length,57)
  assert.equal(roads.reduce((n,r)=>n+r.segments,0),95)
  assert.equal(parkMatches("Johnson Lake State Recreation Area","Trail","campground").length,1)
  const start = sites["Alaska SeaLife Center"]
  for (const feature of parks) {
    assert.equal(item(feature.id),feature)
    assert.ok(feature.lines.length)
    for (const line of feature.lines) {
      assert.ok(line.length)
      assert.ok(line.every(([x,y])=>Number.isFinite(x)&&Number.isFinite(y)))
    }
    const site = location({id:feature.id})
    if (!site) continue
    assert.ok(drive(start,site) && drive(site,start),feature.name)
  }
})

test("remote trips stop at a gateway and unmapped areas need explicit road access", () => {
  const [ridge] = parkMatches("Kachemak Bay State Park","Trail","RIDGE Grace")
  assert.equal(location(ridge),sites["Kachemak Bay State Park"])
  assert.match(ridge.warning,/boat/)
  const [cabin] = parkMatches("Caines Head State Recreation Area","Cabin","Tonsina")
  assert.equal(location(cabin),sites["Lowell Point State Recreation Site"])
  assert.match(cabin.warning,/tides/)
  const [area] = parkMatches("","Park","Kenai River Special")
  const [landing] = parkMatches(area.park,"Access road","bings")
  const day = {activities:[{id:area.id}]}
  assert.equal(schedule([day])[0].incomplete,true)
  day.activities[0].access = landing.id
  const [plan] = schedule([day],"w353963597")
  assert.equal(plan.incomplete,false)
  assert.equal(plan.stops[0].site.node,landing.node)
  assert.equal(plan.stops[0].park,area)
  assert.ok(plan.driving>0)
})
