import test from "node:test"
import assert from "node:assert/strict"
import {historyMatches,tripSeason} from "../src/wildlife.mjs"

const day = "2026-12-22"
const records = [{area:"Seward and outer coast",review_by:"2027-01-14",activities:["tour"],species:[
  {provider:"OBIS",name:"Humpback whale",seasons:["Summer","Fall"]},
  {provider:"iNaturalist",name:"Horned puffin",seasons:["Summer"]}
]}]
const tour = {id:"tour",category:"Wildlife",level:"Verified",checked:"2026-12-15",review_by:"2027-02-01"}

test("trip dates use calendar months including both sides of New Year",()=>{
  assert.deepEqual(Array.from({length:12},(_,i)=>tripSeason("2027-"+String(i+1).padStart(2,"0")+"-01")),
    ["Winter","Winter","Spring","Spring","Spring","Summer","Summer","Summer","Fall","Fall","Fall","Winter"])
})

test("area, topic and season narrow historical groups without duplicating outings",()=>{
  const match = filters=>historyMatches(records,[tour],filters,day)
  assert.equal(match({season:"Summer"})[0].outings.length,1)
  assert.equal(match({topic:"Marine life"})[0].species[0].name,"Humpback whale")
  assert.equal(match({topic:"Birds"})[0].species.length,1)
  assert.deepEqual(match({topic:"Birds",season:"Fall"}),[])
  assert.deepEqual(match({area:"Ninilchik coast"}),[])
})

test("expired reviews, closed outlets and downgraded listings cannot suggest a stop",()=>{
  for (const choices of [[],[{...tour,level:"Listed"}],[{...tour,review_by:day}]]) {
    assert.deepEqual(historyMatches(records,choices,{},day),[])
  }
  assert.deepEqual(historyMatches(records,[tour],{},"2027-01-14"),[])
})
