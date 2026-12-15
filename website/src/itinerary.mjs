import {alaskaInstant,packingEstimate} from "./trip.mjs"

export const groups = [
  ["Charter", [
    ["port","Departure port",["Homer","Seward","Kenai","Other"]],
    ["operator","Operator and meeting point"],
    ["state","Booking status",["Proposed","Booked","Delayed","Canceled","Rerouted"]],
    ["checkin","Check-in","datetime-local"],
    ["sailing","Booked departure","datetime-local"],
    ["return","Booked return","datetime-local"],
    ["revised","Revised return","datetime-local"],
    ["terms","Cancellation or rebooking terms"]
  ]],
  ["Processor", [
    ["processor","Processor and location"],
    ["transfer","Unload and drive · min","number"],
    ["intake","Drop-off opens","datetime-local"],
    ["cutoff","Last drop-off","datetime-local"],
    ["freeze","Processing and freezing · min","number"],
    ["collection","Pickup opens","datetime-local"],
    ["pickup","Planned pickup","datetime-local"],
    ["close","Last pickup","datetime-local"]
  ]],
  ["Travel home", [
    ["carrier","Carrier or transport"],
    ["drive","Pickup, drive and buffer · min","number"],
    ["carrierCutoff","Carrier acceptance deadline","datetime-local"],
    ["storage","Storage or shipping backup"]
  ]],
  ["If the charter falls through", [
    ["alternate","Independent activity and location"],
    ["access","Access and transport checks"],
    ["available","Free from","datetime-local"],
    ["outbound","Travel there · min","number"],
    ["start","Activity starts","datetime-local"],
    ["end","Activity ends","datetime-local"],
    ["back","Return travel and buffer · min","number"],
    ["fixed","Next fixed commitment","datetime-local"]
  ]]
]

const labels = Object.fromEntries(groups.flatMap(([,fields])=>fields.map(([key,label])=>[key,label])))
const clock = new Intl.DateTimeFormat("en-US",{timeZone:"America/Anchorage",month:"short",
  day:"numeric",year:"numeric",hour:"numeric",minute:"2-digit",timeZoneName:"short"})

function time(value) {
  if (!/^\d{4}-\d\d-\d\dT\d\d:\d\d$/.test(value)) return null
  return alaskaInstant(...value.split("T"))
}

function minutes(value) {
  return /^\d{1,5}$/.test(value) && +value<=43200 ? +value*60000 : null
}

export function itinerary(plan) {
  const primary = [], backup = []
  const changed = ["Delayed","Rerouted"].includes(plan.state)
  const canceled = plan.state==="Canceled"
  const timing = {}
  const missing = []
  for (const [,fields] of groups) for (const [key,label,type] of fields) {
    const value = plan[key]
    if (Array.isArray(type) && !type.includes(value)) throw Error("Unknown selection")
    if (type==="datetime-local" || type==="number") {
      timing[key] = type==="number" ? minutes(value) : time(value)
      if (value && timing[key]===null) throw Error("Check "+label+". Use valid minutes and unambiguous Alaska times.")
    }
    if (value && (typeof value!=="string" || value.length>120 || /[\r\n]/.test(value)))
      throw Error("Check "+label)
  }
  function check(lines,name,arrival,limit) {
    const margin = (limit-arrival)/60000
    lines.push(name+" · "+clock.format(arrival)+" · "+(margin<0 ?
      "Missed by "+(-margin)+" min" : margin+" min spare"))
    return margin>=0
  }
  const t = timing
  let status
  if (canceled) {
    status = "Charter canceled"
    primary.push("No catch handoff assumed. Contact the operator, processor and carrier about changes.")
  } else {
    const keys = ["operator","checkin","sailing","return","processor","transfer","intake","cutoff","freeze","collection","pickup","close","carrier","drive","carrierCutoff"]
    if (changed) keys.push("revised")
    for (const key of keys) if (!plan[key]?.trim()) missing.push(labels[key])
    if (missing.length) {
      status = "Timing incomplete"
      primary.push("Still needed · "+missing.join(", "))
    } else {
      const finish = changed ? t.revised : t.return
      if (t.checkin>t.sailing || t.sailing>=t.return || finish<=t.sailing ||
          (plan.state==="Delayed" && finish<t.return)) {
        status = "Check charter times"
        primary.push("Check in before departure. Preserve the booked return and enter any delay separately.")
      } else if (t.intake>t.cutoff || t.collection>t.close || t.freeze===0) {
        status = "Check processor windows"
        primary.push("Enter opening times before closing and a positive processing duration.")
      } else {
        const arrival = finish+t.transfer
        const ready = arrival+t.freeze
        let fits = arrival>=t.intake
        if (!fits) primary.push("Arrival before intake opens. Confirm a later handoff and cold storage.")
        if (fits) fits = check(primary,"Processor arrival",arrival,t.cutoff)
        if (fits) fits = check(primary,"Earliest frozen order vs pickup",ready,t.pickup)
        if (fits && t.pickup<t.collection) {
          primary.push("Pickup before the processor opens.")
          fits = false
        }
        if (fits) fits = check(primary,"Pickup",t.pickup,t.close)
        if (fits) fits = check(primary,"Carrier arrival",t.pickup+t.drive,t.carrierCutoff)
        status = fits ? "Entered times fit" : "Handoff blocked"
        if (!fits) primary.push("Keep fixed bookings. Ask about storage, later pickup or shipping before relying on this plan.")
      }
    }
  }
  if (!plan.alternate?.trim() || ["available","outbound","start","end","back","fixed"].some(k=>t[k]===null)) {
    backup.push("Backup incomplete. Check access, hours, transport and reservations.")
  } else if (t.end<=t.start) {
    backup.push("Backup blocked · End time must follow start.")
  } else {
    const limit = t.carrierCutoff===null ? t.fixed : Math.min(t.carrierCutoff,t.fixed)
    const there = check(backup,"Activity arrival",t.available+t.outbound,t.start)
    const home = check(backup,"Return",t.end+t.back,limit)
    backup.push(there && home ? "Backup times fit only if released from the charter. Reconfirm access and transport." :
      "Backup blocked · Keep the earlier fixed commitment.")
  }
  return {status,primary,backup}
}

export function itineraryText(plan,weights,result = itinerary(plan)) {
  const {status,primary,backup} = result
  const box = weights && packingEstimate(weights)
  if (weights && (!box || !["lb","kg"].includes(weights.unit))) throw Error("Check the box estimate before attaching it.")
  const lines = ["KENAI SCOUT · CHARTER ITINERARY", "Your entries · Alaska time · No reservations or availability verified.",
    status,...primary,"","Backup",...backup,"", "Packing"]
  if (box) lines.push(box.boxes+(box.boxes===1?" box":" boxes")+" · Up to "+box.payload+" "+weights.unit+" of fish per box",
    "Finished "+weights.finished+" · capacity "+weights.payload+" · gross limit "+weights.gross+
    " · tare "+weights.tare+" · coolant "+weights.coolant+" ("+weights.unit+")")
  else lines.push("No box estimate attached.")
  for (const [name,fields] of groups) {
    lines.push("",name)
    for (const [key,label] of fields) {
      if (key==="revised" && !["Delayed","Rerouted"].includes(plan.state)) continue
      const value = plan[key]?.trim()
      lines.push(label+" · "+(value && time(value)!==null ? clock.format(time(value)) : value || "Unconfirmed"))
    }
  }
  lines.push("","Recheck marine notices and weather, operator terms, processing hours, freezer capacity and carrier acceptance.")
  return lines.join("\n")
}

export {clock as alaskaClock, time as alaskaTime}
