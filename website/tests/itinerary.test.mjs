import assert from "node:assert/strict"
import test from "node:test"
import {itinerary,itineraryText} from "../src/itinerary.mjs"
import {shareURL} from "../src/brief.mjs"

const day = "2027-07-01T", next = "2027-07-02T"
const trip = {
  port:"Homer",operator:"Example charter",state:"Booked",checkin:day+"06:30",sailing:day+"07:00",
  return:day+"15:00",processor:"Example processor",transfer:"30",intake:day+"14:00",collection:next+"07:30",cutoff:day+"15:30",
  freeze:"960",pickup:next+"08:00",close:next+"09:00",carrier:"Example airline",
  drive:"90",carrierCutoff:next+"09:30",alternate:"Town visit",available:day+"08:00",
  outbound:"15",start:day+"08:15",end:day+"12:00",back:"25",fixed:day+"12:25"
}

test("overnight processing and exact boundaries keep every fixed time",()=>{
  const result=itinerary(trip)
  assert.equal(result.status,"Entered times fit")
  assert.match(result.primary[1],/30 min spare/)
  assert.match(result.primary.at(-1),/0 min spare/)
  for (const edit of [{intake:day+"15:31",cutoff:day+"17:00"},{collection:next+"08:01"},{transfer:"31"},{freeze:"991"},{close:next+"07:59"},{drive:"91"}])
    assert.equal(itinerary({...trip,...edit}).status,"Handoff blocked")
  assert.equal(itinerary({...trip,drive:""}).status,"Timing incomplete")
})

test("disruption leaves original booking intact and checks backup independently",()=>{
  for (const state of ["Delayed","Rerouted"]) {
    assert.equal(itinerary({...trip,state}).status,"Timing incomplete")
    const plan={...trip,state,revised:day+"15:10"}
    assert.match(itineraryText(plan),/Missed by 10 min/)
    assert.equal(plan.return,day+"15:00")
  }
  const plan={...trip,state:"Canceled"}
  assert.equal(itinerary(plan).status,"Charter canceled")
  assert.doesNotMatch(itinerary(plan).primary.join(" "),/Processor arrival/)
  assert.match(itinerary(plan).backup.at(-1),/times fit/)
  for (const edit of [{back:"26"},{outbound:"16"},{carrierCutoff:day+"12:24"}])
    assert.match(itinerary({...plan,...edit}).backup.at(-1),/blocked/)
})

test("reject ambiguous or skipped Alaska times and impossible dates",()=>{
  for (const pickup of ["2027-03-14T02:10","2027-11-07T01:10","2027-02-29T12:00"])
    assert.throws(()=>itinerary({...trip,pickup}),/Alaska/)
})

test("packing is opt in and private fields stay off links",()=>{
  const weights={unit:"lb",finished:"40.001",payload:"25",tare:"2",coolant:"1",gross:"23"}
  assert.doesNotMatch(itineraryText(trip),/40\.001/)
  assert.match(itineraryText(trip,weights),/3 boxes/)
  assert.throws(()=>itineraryText(trip,{...weights,gross:"3"}))
  assert.doesNotMatch(shareURL("https://example.org/",{journey:trip,weights}),/charter|operator|40\.001/)
})
