import {check, projection} from "./contract.mjs"
import {alaskaInstant} from "./trip.mjs"
import {savedTime} from "./brief.mjs"
import {element} from "./pilot.mjs"

export function backupInputs(trip, drive) {
  const {start,destination,activity} = trip
  const request = {start,destination,activity,hours:Number(trip.hours)}
  for (const key of ["origin","access","end","departure","deadline"])
    if (trip[key]) request[key] = trip[key]
  if (trip.budget) request.budget_cents = Math.round(Number(trip.budget)*100)
  if (drive?.confirmed && drive.activity) {
    request.confirmed_activity = drive.activity
    if (drive.trail) request.trail_confirmed = true
    if (drive.quote) request.party_quote_cents = Math.round(Number(drive.quote)*100)
    if (drive.booked && drive.start && drive.end && drive.lead) {
      request.booking_confirmed = true
      if (drive.shoreArrival && drive.pickup && drive.pickupLead) {
        request.shore_arrival = drive.shoreArrival
        request.pickup = drive.pickup
        request.pickup_lead = Number(drive.pickupLead)
      }
      if (drive.returnConfirmed) request.return_confirmed = true
      if (drive.offlineReady) request.offline_plan_confirmed = true
      request.booked_start = drive.start
      request.booked_end = drive.end
      request.check_in_lead = Number(drive.lead)
    }
    if (drive.cost !== "") request.round_trip_cents = Math.round(Number(drive.cost)*100)
  }
  return request
}

const words = text => typeof text==="string" && text.trim().length>0
const list = values => Array.isArray(values) && values.every(words)
const amount = n => Number.isSafeInteger(n) && n>=0

export function validateBackup(b,trip,now) {
  check(b.schema_version==="1.0.0" && b.day===trip.start && b.deadline===(trip.deadline||null) &&
    Date.parse(b.issued_at)<=now && list(b.checks))
  const a = b.alternative
  if (b.state==="no_match") {
    check(a===null && b.checks.length)
    return {...b,returnDay:trip.end || b.day}
  }
  check(b.state==="match" && [a.place,a.activity,a.entrance,a.reason,a.activity_id,a.place_id,a.entrance_id].every(words) &&
    list(a.unknowns) && list(a.sources) && a.sources.length && a.sources.every(value=>{
      const url = new URL(value)
      return url.protocol==="https:" && !url.username && !url.password
    }) && [a.outbound_minutes,a.parking_minutes,a.visit_minutes,a.return_minutes,a.contingency_minutes,
      a.cost_cents,a.cost_max_cents].every(amount) && a.cost_max_cents>=a.cost_cents)
  if (trip.end && trip.end!==trip.start) check(a.next_check>trip.end)
  const latest = alaskaInstant(b.day,a.latest_departure)
  const review = alaskaInstant(a.next_check,"00:00")
  check(latest!==null && review!==null && latest>=now && review>latest)
  return {...b,returnDay:trip.end || b.day,expires:Math.min(latest+1,review)}
}

export async function checkBackup(record,trip,drive,savedId) {
  if (trip.routes==="separate" && ["40","41"].some(id=>
    (trip.destination==="both" || trip.destination===id) &&
    ["Road","Weather","Access","Cancellation"].includes(trip["exclude"+id])))
    return {blocked:true,deadline:trip.deadline}
  try {
    const inputs = backupInputs(trip,savedId ? undefined : drive)
    if (savedId) inputs.recheck_activity = savedId
    const result = await projection(record,"backup",inputs,AbortSignal.timeout(5000))
    const checked = validateBackup(result,trip,Date.now())
    const target = savedId || drive?.activity
    check(!target || !checked.alternative || checked.alternative.activity_id===target)
    return checked
  } catch {
    return null
  }
}

export function fishingInputs(trip,drive) {
  const request = backupInputs(trip,drive)
  delete request.destination
  delete request.activity
  if (!request.confirmed_activity || !drive.fishery || !drive.rules || drive.cost==="") return null
  const method = drive.fishery.split("_").at(-1)
  if (method==="bank" && drive.bank) request.bank_confirmed = true
  else if (method==="ice" && drive.ice && drive.icePlan && trip.start) {
    request.ice_checked_on = trip.start
    request.ice_plan_confirmed = true
  } else if (["guided","offshore"].includes(method) && drive.guide && request.booking_confirmed &&
             request.return_confirmed && request.offline_plan_confirmed && request.party_quote_cents>0) {
    request.guide_confirmed = true
    if (method==="offshore") {
      if (!drive.marine) return null
      request.marine_confirmed = true
    }
  } else return null
  return {...request,fishery:drive.fishery,rules_confirmed:true}
}

export async function checkFishing(record,drive) {
  const {trip} = record
  if (trip.exclude40 || trip.exclude41) return {blocked:true}
  const request = fishingInputs(trip,drive)
  if (!request) return null
  try {
    const result = await projection(record,"fishing",request,AbortSignal.timeout(5000))
    const checked = validateBackup(result,trip,Date.now())
    check(!checked.alternative || checked.alternative.activity_id===drive.activity)
    return checked
  } catch {
    return null
  }
}

const price = cents => "$"+(cents/100).toFixed(2)

export function backupLines(backup) {
  if (backup?.blocked) return ["No verified backup","Confirm an independent route and entrance for the disruption before leaving.","Return by "+(backup.deadline || "time not set")]
  if (!backup) return ["Backup unavailable · Retry the check."]
  const {day,deadline,checks,alternative:a} = backup
  const overnight = backup.returnDay && backup.returnDay!==day
  return [
    a ? "Recommended backup · "+a.activity+" at "+a.place : "No verified backup",
    day+(overnight ? " to "+backup.returnDay : "")+" · "+(deadline ? "Return by "+deadline+" Alaska time" : "No return time set"),
    ...(a ? [
      "Entrance · "+a.entrance, a.reason,
      "Leave by "+a.latest_departure+" Alaska time",
      overnight
        ? "Stay · "+Math.floor(a.visit_minutes/60)+" hr "+a.visit_minutes%60+" min. Drives · "+
          a.outbound_minutes+" min out, "+a.return_minutes+" min back. Parking and check-in · "+
          a.parking_minutes+" min. Buffer · "+a.contingency_minutes+" min."
        : "Minutes · "+a.outbound_minutes+" out + "+a.parking_minutes+" parking and check-in + "+
        a.visit_minutes+" visit + "+a.return_minutes+" back + "+a.contingency_minutes+" buffer",
      "Party cost · "+price(a.cost_cents)+(a.cost_cents===a.cost_max_cents?"":"–"+price(a.cost_max_cents)),
      ...a.unknowns.map(text=>"Unknown · "+text),
      "Recheck before "+a.next_check+" and before leaving."
    ] : []),
    ...checks, "Checked "+savedTime(backup.issued_at)
  ]
}

export function renderBackup(backup) {
  const panel = document.querySelector(".backup")
  const [title,...lines] = backupLines(backup)
  panel.querySelector("summary").textContent = backup===undefined ? "Find a backup activity" : title
  panel.querySelector("button").disabled = false
  panel.querySelector("a[href='#brief']").hidden = !backup
  const body = panel.querySelector("div")
  renderOuting(body,lines,backup)
  panel.hidden = false
}

export function renderOuting(body,lines,backup) {
  body.replaceChildren(...lines.map(line=>element("p",line)))
  for (const source of backup?.alternative?.sources ?? []) {
    const anchor = element("a","Source · "+new URL(source).hostname)
    anchor.href = source
    body.append(anchor)
  }
}
