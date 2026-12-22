import assert from "node:assert/strict"
import {test} from "node:test"
import {validateOfficial} from "../src/contract.mjs"
import {weatherScene} from "../src/pilot.mjs"

const issued = "2026-12-17T03:00:00Z"
const source = () => ({
  weather:{status:"ok",checked_at:issued,days:[{day:"2026-12-16",high_f:null,low_f:5,summary:"Snow"}]},
  orders:{status:"ok",checked_at:issued,items:[{
    title:"Regional notice",url:"https://www.adfg.alaska.gov/sf/eonr/index.cfm",expires:null
  }]}
})
test("missing periods do not require fake temperatures; unavailable orders carry no entries",()=>{
  const value = source()
  validateOfficial(value,issued)
  value.orders = {status:"unavailable",checked_at:issued,items:[]}
  validateOfficial(value,issued)
})
test("reject stale timestamps, malformed values and untrusted links",()=>{
  for(const change of [
    x=>x.orders.checked_at="2026-12-17T04:00:00Z",
    x=>x.orders.status="unavailable",
    x=>x.orders.items[0].url="https://www.adfg.alaska.gov.example/sf/eonr/",
    x=>x.weather.days[0].low_f=200,
    x=>x.weather.days[0].day="2026-02-31",
    x=>x.weather.days.push(x.weather.days[0]),
  ]) {
    const value=source()
    change(value)
    assert.throws(()=>validateOfficial(value,issued))
  }
})


test("daily artwork follows the summary, prioritizing precipitation",()=>{
  for (const [summary,scene] of [
    ["Light Snow Likely","snow"],["Partly Sunny","partly"],["Mostly Cloudy","cloud"],
    ["Mostly Sunny","sun"],["Cloudy then Rain","rain"],["Snow Showers","snow"],
    ["Rain And Snow","mixed"],["Patchy Fog","fog"],["Showers and Thunderstorms","storm"],
    ["Unavailable",null]
  ]) assert.equal(weatherScene(summary),scene,summary)
})
