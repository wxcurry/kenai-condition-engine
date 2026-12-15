import assert from "node:assert/strict"
import test from "node:test"
import {describeTrip} from "../src/trip.mjs"

const data = {alaska_date:"2026-07-17"}
const trip = {activity:"bank", start:data.alaska_date, origin:"Soldotna", hours:"4"}

test("fixed pilot date needs a return time and gives an alternative", () => {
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
