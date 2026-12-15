import assert from "node:assert/strict"
import test from "node:test"
import {changes, shareURL} from "../src/brief.mjs"
import {budget, describeTrip, week} from "../src/trip.mjs"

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

test("calendar keeps missing and zero distinct across year boundary", () => {
  const days = week("2026-12-31", [{observation:null},{observation:{day:"2027-01-01",daily_count:0}}])
  assert.equal(days.length, 7)
  assert.deepEqual(days[1], ["2027-01-01","—",0])
  assert.deepEqual(days[6], ["2027-01-06","—","—"])
})

test("public preview uses an allowlist and comparison shows only changed rows", () => {
  const url = shareURL("https://example.org/?access=private#saved",
    {...trip, origin:"private", deadline:"private", travel:"private", cost:"private"}, "winter")
  assert.doesNotMatch(url, /private|saved/)
  assert.match(url, /example=winter/)
  assert.deepEqual(changes(["zero","missing"],["zero","failed"]), ["missing → failed"])
})
