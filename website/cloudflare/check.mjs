import {validateSample} from "./sample.mjs"
import {check, decode, digest} from "./contract.mjs"

const find = selector => document.querySelector(selector)
let dates
const names = {"40":"Kenai", "41":"Kasilof"}
let release

async function checkRoute(route) {
  find("#refresh").disabled = find("#compare").disabled = true
  find("#result").textContent = ""
  find("#status").textContent = "Checking…"
  try {
    const options = {cache:"no-store"}
    if (route !== "readings") options.method = "POST"
    if (route === "vacation") {
      options.headers = {"Content-Type":"application/json", "X-Kenai-Release":release}
      options.body = JSON.stringify(dates)
    }
    const response = await fetch("/api/v1/" + route, options)
    check(response.ok)
    const bytes = await response.arrayBuffer()
    check(await digest(bytes) === response.headers.get("X-Kenai-SHA256"))
    const record = decode(bytes)
    if (route === "vacation") {
      const {vacation} = record
      validateSample(record, {release, dates})
      find("#result").textContent = vacation.windows.map(row =>
        names[row.station_id] + " · " + (row.state === "supported" ?
          row.matched_years + " of " + row.complete_years + " complete years" : "Unavailable")
      ).join("\n")
    } else {
      validateSample(record)
      dates = record.criteria
      release = record.release
      find("#readings").textContent = record.data.stations.map(row =>
        names[row.station_id] + " · " + row.daily_count + " fish · " + row.day
      ).join("\n")
    }
    find("#status").textContent = "Verified test release " + release.slice(0, 12)
  } catch {
    release = null
    find("#readings").textContent = "Sample unavailable"
    find("#status").textContent = "The test may have expired or changed. Recheck the sample."
  } finally {
    find("#refresh").disabled = false
    find("#compare").disabled = !release
  }
}

find("#refresh").onclick = () => checkRoute("refresh")
find("#compare").onclick = () => checkRoute("vacation")
checkRoute("readings")
