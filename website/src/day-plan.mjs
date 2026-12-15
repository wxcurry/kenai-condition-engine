import {alaskaTime,alaskaClock} from "./itinerary.mjs"

const minute = 60000
const dollars = cents => "$"+(cents/100).toFixed(2)
const amount = raw => /^\d{1,7}(\.\d{1,2})?$/.test(raw) ? Math.round(Number(raw)*100) : null
const minutes = raw => /^\d{1,4}$/.test(raw) && +raw<=1440 ? Number(raw) : null
const alaskaDate = new Intl.DateTimeFormat("sv-SE",{timeZone:"America/Anchorage"})
export const localDay = stamp => alaskaDate.format(stamp)

export function tideReference(hub,pier,expires,now) {
  if (hub!=="Kenai" || pier?.station_id!=="9455742" || pier.datum!=="MLLW" || !(expires>now)) return []
  return [pier.next_high,pier.next_low].filter(event=>event && event.station_id===pier.station_id &&
    Date.parse(event.predicted_at)>now && localDay(Date.parse(event.predicted_at))===localDay(now))
    .sort((a,b)=>Date.parse(a.predicted_at)-Date.parse(b.predicted_at))
    .map(event=>(event.tide_type==="H" ? "High" : "Low")+" · "+alaskaClock.format(Date.parse(event.predicted_at))+
      " · "+event.height_ft+" ft MLLW")
}

export function lockDay(input,now,catalog=[]) {
  const start = alaskaTime(input.start), end = alaskaTime(input.end)
  const budget = amount(input.budget)
  const canceled = input.mode==="My trip was canceled"
  if (!input.town || !input.transport || !input.next?.trim() || !input.mode)
    throw Error("Choose a town, plan and transport. Name the next commitment or return point.")
  if (start===null || end===null || localDay(start)!==localDay(now) || end<=Math.max(start,now))
    throw Error("Start today in Alaska and enter a later return with both dates. Avoid ambiguous times.")
  if (budget===null) throw Error("Enter the remaining party budget, including zero.")
  if (canceled && (!input.excluded || !input.confirmed || !input.lost?.trim() || !input.dependent?.trim() || !input.reason))
    throw Error("Confirm the cancellation and identify the lost booking, dependent legs and disruption. Weather alone cannot cancel a booking.")
  if (canceled && (amount(input.sunk)===null || amount(input.refund)===null))
    throw Error("Separate sunk cost and possible refund. Enter zero where appropriate.")
  const affected = catalog.find(i=>i.id===input.excluded && i.hub===input.town)
  if (canceled && input.excluded!=="outside" && !affected)
    throw Error("Select the affected listing again or choose outside directory.")
  const before = [input.mode+" · "+input.town+" · "+input.transport,
    "Available "+alaskaClock.format(start)+" · budget "+dollars(budget),
    "Keep · "+input.next+" by "+alaskaClock.format(end)]
  if (canceled) before.push("Canceled · "+input.lost+" · "+input.reason,"Remove dependent legs · "+input.dependent,
    "Affected location · "+(affected?.place || "Outside directory"),
    "Remove any superseded reminders from your calendar.",
    "Sunk "+dollars(amount(input.sunk))+" · possible refund "+dollars(amount(input.refund))+
    (amount(input.refund)>0 ? " · Follow up with the provider. Excluded from available funds." : ""))
  return Object.freeze({...input,blockedPlace:affected?.place,canceled,start,end,budget,before:before.join("\n")})
}

export function independent(plan,item) {
  if (!plan.canceled) return true
  const original = plan.lost.trim().toLowerCase()
  return item.id!==plan.excluded && item.place!==plan.blockedPlace &&
    ![item.name,item.place].some(value=>value.trim().toLowerCase()===original) &&
    (plan.reason!=="Weather" || item.indoor===true)
}

// Only compare traveler-confirmed intervals. A directory detail never establishes availability.
export function compareDay(plan,choices,now) {
  const problems = [], feasible = []
  const start = Math.max(plan.start,Math.ceil(now/minute)*minute)
  for (const {item,checks:c} of choices) {
    const reject = reason=>problems.push(item.name+" · "+reason)
    if (item.hub!==plan.town || item.level!=="Verified" || !item.review_by ||
        item.review_by<=localDay(start) || localDay(plan.start)!==localDay(now)) {
      reject("Refresh this listing for today.")
      continue
    }
    if (plan.canceled && (!c.independent || !independent(plan,item))) {
      reject("Choose an independent visit and route outside the disruption.")
      continue
    }
    if (!c.service || !c.travel || !c.conditions || (plan.access && !c.access) ||
        (plan.family && !c.family) || (plan.transport==="No car" && !c.noCar)) {
      reject("Verify opening, both transfers, conditions and party needs.")
      continue
    }
    const opens = alaskaTime(c.opens), closes = alaskaTime(c.closes)
    const out = minutes(c.out), back = minutes(c.back), visit = minutes(c.visit)
    const cost = amount(c.cost)
    if ([opens,closes,out,back,visit,cost].includes(null) || !visit || closes<=opens) {
      reject("Enter the verified window, both travel times, visit duration and party cost.")
      continue
    }
    const arrival = Math.max(start+out*minute,opens)
    const finish = arrival+visit*minute
    const returned = finish+back*minute
    const eventEnd = item.event_end ? Date.parse(item.event_end) : Infinity
    if (item.event_end && (!Number.isFinite(eventEnd) || localDay(arrival)!==localDay(eventEnd))) {
      reject("Choose a visit on the listed event date.")
      continue
    }
    const last = Math.min(closes,plan.end-back*minute,eventEnd)
    if (cost>plan.budget) reject("Above the available budget. Try a free option.")
    else if (finish>last) reject("Too late for the visit or return. Try a closer stop.")
    else if (localDay(returned)>=item.review_by) reject("Review expires before return.")
    else feasible.push({item,cost,arrival,finish,returned,slack:(plan.end-returned)/minute,
      preferred:item.category===plan.interest,depart:arrival-out*minute,leaveBy:last-visit*minute-out*minute})
  }
  feasible.sort((a,b)=>Number(b.preferred)-Number(a.preferred) || b.slack-a.slack || a.cost-b.cost)
  const seen = new Set()
  const options = feasible.filter(({item})=>{
    if (seen.has(item.place)) return false
    seen.add(item.place)
    return true
  }).slice(0,3)
  // A plan starting later stays current until its first departure. For an
  // immediate trip the rounded departure is the last valid instant.
  return {options,problems,expires:Math.min(plan.end,...options.map(o=>o.depart+1))}
}

export function revisionText(plan,option,now) {
  return ["Checked "+alaskaClock.format(now),"Original",plan.before,"","Revised · "+option.item.name+
    " at "+option.item.place,"Leave "+alaskaClock.format(option.depart)+" · latest "+alaskaClock.format(option.leaveBy),
    "Visit "+alaskaClock.format(option.arrival)+" – "+alaskaClock.format(option.finish),
    "Return "+alaskaClock.format(option.returned)+" · "+option.slack+" min spare",
    "Additional "+dollars(option.cost)+" · remaining "+dollars(plan.budget-option.cost),
    "Keep · "+plan.next+" by "+alaskaClock.format(plan.end),option.item.source,
    "Based on your confirmations. Recheck before leaving. No booking or reminder changed."].join("\n")
}
