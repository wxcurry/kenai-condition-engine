import test from "node:test"
import assert from "node:assert/strict"
import {fishingWaters,waterMatches,monitored,waterFor,unitNames} from "../itinerary/waters.mjs"
import {item,location,schedule} from "../itinerary/route.mjs"

test("water IDs, habitat filters and lake surveys survive catalog loading",()=>{
  assert.equal(new Set(fishingWaters.map(w=>w.id)).size,783)
  assert.equal(waterMatches("","Stream").length,654)
  assert.equal(waterMatches("","Lake").length,129)
  assert.equal(fishingWaters.filter(w=>w.contours?.length).length,4)
  assert.equal(waterMatches("","","Sockeye").length,224)
  for (const w of fishingWaters) {
    assert.equal(item(w.id),w)
    assert.ok(unitNames(w).every(Boolean))
  }
})

test("station associations stay on reviewed waters and omit conflicting pins",()=>{
  assert.equal(waterMatches("","","",true).length,7)
  assert.equal(fishingWaters.filter(w=>w.gauges?.length).length,8)
  assert.deepEqual(fishingWaters.filter(monitored).map(monitored).sort(),["40","41"])
  assert.equal(monitored(waterFor({id:"kenai_lower_fishing"})),"40")
  assert.equal(monitored(waterMatches("Kasilof 15242000")[0]),"41")
  const counters = fishingWaters.flatMap(w=>w.counters || [])
  assert.equal(counters.length,10)
  assert.deepEqual(counters.filter(c=>!c.point).map(c=>c.id).sort(),["72","75"])
})

test("an unmapped first fishing stop requires a meeting point for trip timing",()=>{
  const [lake] = waterMatches("First Lake","Lake")
  const stop = {id:lake.id}
  assert.equal(location(stop),undefined)
  const day = () => schedule([{activities:[stop]}])[0]
  assert.equal(day().remaining,null)
  stop.access = "Seward Waterfront Park"
  assert.ok(location(stop))
  assert.equal(day().incomplete,false)
})
