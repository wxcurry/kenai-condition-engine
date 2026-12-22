import test from "node:test"
import assert from "node:assert/strict"
import {sites} from "../itinerary/access.mjs"
import {winter} from "../itinerary/winter-data.mjs"
import {nearProject,rankedStations} from "../itinerary/winter.mjs"

const exit = sites["Exit Glacier Nature Center and trails"]

test("station comparisons use only the selected day's mapped points",()=>{
  const stations = rankedStations([{site:exit},{}])
  assert.equal(stations.length,10)
  assert.equal(stations[0].station.id,"1092")
  assert.ok(stations[0].distance<0.2)
  assert.equal(stations[0].closest,exit.name)
  assert.ok(rankedStations([{}]).every(row=>!row.closest))
  for (const {station} of stations) {
    assert.ok(Object.keys(station.days).every(day=>day<winter.asOf))
  }
})

test("Sterling notice distinguishes nearby stops and route geometry from regional context",()=>{
  const site = Object.values(sites).find(s=>s.name==="Cooper Landing Museum")
  assert.equal(nearProject([{site}]),true)
  assert.equal(nearProject([{site:exit,leg:{points:[site.point]}}]),true)
  assert.equal(nearProject([{site:exit},{}]),false)
  assert.equal(nearProject([]),false)
})
