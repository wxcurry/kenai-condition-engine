import {test} from "node:test"
import assert from "node:assert/strict"
import {validateSample} from "../cloudflare/sample.mjs"

test("sample comparison must match the requested dates, stations and version",()=>{
  const dates = {start:"2027-07-13",end:"2027-07-15",minimum_days:2}
  const release = "a".repeat(64)
  const windows = ["40","41"].map(station_id=>({...dates,station_id,run_id:"420"}))
  const vacation = {mode:"synthetic",schema_version:"1.0.0",windows,request:dates}
  const verify = changes=>validateSample({release,vacation:{...vacation,...changes}},{release,dates})
  verify({})
  assert.throws(()=>verify({schema_version:"2.0.0"}))
  assert.throws(()=>verify({request:{...dates,minimum_days:1}}))
  assert.throws(()=>verify({windows:[windows[0],windows[0]]}))
})
