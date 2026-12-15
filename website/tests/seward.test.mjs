import test from "node:test"
import assert from "node:assert/strict"
import {solve} from "../src/seward.mjs"

const day = {date:"2027-06-12",hub:"Harbor",source:"Test ticket",ready:"08:00",train:"18:00",
  lead:"45",buffer:"0",final:"Taxi",finalRide:"25",finalWait:"0",bags:"Store",collect:"20",
  close:"18:00",bagOK:true,fixed:"35",confirm:true,noCar:true}
const stop = {name:"Bay",report:"10:00",early:"16:10",late:"16:45",cost:"20.50",source:"Test",
  out:"Walk",outRide:"10",outWait:"0",back:"Walk",backRide:"5",backWait:"0",confirm:true}
const town = {...stop,name:"Town",report:"09:00",early:"09:15",late:"09:30",cost:"10"}
const earlier = {...stop,late:"16:25"}

test("last train uses the latest possible return and reserves collection time",()=>{
  const result = solve(day,[stop,town])
  assert.match(result.summary[1],/16:30/)
  assert.match(result.problems[0],/short by 20/)
  assert.equal(result.routes.length,1)
  assert.match(result.routes[0].lines[0],/Town/)
  assert.equal(solve(day,[earlier]).routes[0].slack,0)
  for (const edit of [{buffer:"1"},{close:"16:49"},{finalWait:"1"}])
    assert.equal(solve({...day,...edit},[earlier]).routes.length,0)
})

test("unverified transfers, storage, access and no-car conflicts block a match",()=>{
  for (const edit of [{bagOK:false},{access:true},{final:"Private car"},{confirm:false},
    {final:"City shuttle"},{close:"08:10"},{lead:""},{buffer:"-1"}])
    assert.throws(()=>solve({...day,...edit},[town]))
  for (const edit of [{out:"Private car"},{back:"Private car"},{confirm:false},{back:"City shuttle"},
    {late:"09:00"},{cost:"-2"},{source:""}])
    assert.equal(solve(day,[{...town,...edit}]).routes.length,0)
  const accessible = {...day,access:true,step:true,bags:"Carry"}
  assert.equal(solve(accessible,[town]).routes.length,0)
  assert.equal(solve(accessible,[{...town,step:true,bagOK:true}]).routes.length,1)
})

test("fixed bookings survive subset search, budget and reorder",()=>{
  const fixed = {...earlier,locked:true}
  const routes = solve(day,[town,fixed]).routes
  assert.equal(routes.length,2)
  assert.equal(routes[0].total,6550)
  assert.equal(routes[0].count,2)
  assert.equal(solve({...day,budget:"65.49"},[town,fixed]).routes[0].count,1)
  assert.equal(solve({...day,priority:"Lowest cost"},[town,fixed]).routes[0].count,1)
  assert.equal(solve(day,[fixed,town]).routes[0].count,1)
  assert.equal(solve(day,[fixed,{...town,locked:true}]).routes.length,0)
  assert.equal(solve({...day,ready:"09:51"},[fixed]).routes.length,0)
})

test("Alaska clocks reject skipped and repeated times",()=>{
  for (const [date,ready] of [["2027-03-14","02:15"],["2027-11-07","01:15"]])
    assert.throws(()=>solve({...day,date,ready},[town]),/Alaska/)
})

test("a tight intermediate transfer counts even with hours left before the train",()=>{
  const next = {...town,name:"Second",report:"09:46",early:"10:15",late:"10:20"}
  const {routes} = solve(day,[town,next])
  assert.equal(routes[0].slack,1)
  assert.equal(solve(day,[town,{...next,report:"09:44"}]).routes[0].count,1)
})

test("derived deadlines in the repeated hour include the offset",()=>{
  const result = solve({...day,date:"2027-11-07",ready:"00:01",train:"03:00"},
    [{...town,report:"00:30",early:"00:50",late:"00:55"}])
  assert.match(result.summary[1],/01:30 GMT-9/)
})
