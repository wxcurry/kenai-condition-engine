import test from "node:test"
import assert from "node:assert/strict"
import {estimate} from "../src/economics.mjs"

const peak = {customers:"3", receipts:"14.97", refunds:"4.99", fees:"1", hosting:"0.1",
  support:"2", data:"0.50", messaging:"0.38", fixed:"10"}

test("subtract all servicing costs and round break-even up only once", () => {
  assert.deepEqual(estimate(peak), {contribution:600n, net:-400n, required:5n})
  assert.equal(estimate({...peak,fixed:"10.01"}).required,6n)
  assert.equal(estimate({...peak,support:"7.99",fixed:"999999999"}).required,299999999700n)
})

test("refunds, support and no demand can each prevent break-even", () => {
  for (const edit of [{refunds:"14.97"},{support:"8"},{customers:"0",receipts:"0",refunds:"0"}])
    assert.equal(estimate({...peak,...edit}).required,null)
})

test("accept fractional dollar entry and identify the field that needs attention", () => {
  assert.deepEqual(estimate({...peak,data:".50"}),estimate(peak))
  assert.throws(() => estimate({...peak,messaging:""}),/Messaging/)
  assert.throws(() => estimate({...peak,fees:"."}),/Payment fees/)
})

test("unknown or impossible inputs never produce a projection", () => {
  for (const edit of [{fees:""},{support:"-1"},{fixed:"1e3"},{data:"0.003"},{hosting:undefined},
    {refunds:"15"},{customers:"0"},{customers:"1.2"}])
    assert.throws(() => estimate({...peak,...edit}))
})
