import {sites,roads,stays} from "./access.mjs"
import {activities} from "../src/activities.mjs"
import {parks,parkRoads} from "./parks.mjs"
import {fishingWaters,waterFor} from "./waters.mjs"
import {waysides} from "./waysides.mjs"

const catalog = new Map([...activities,...waysides,...parks,...fishingWaters].map(a => [a.id,a]))
export const item = id => catalog.get(id)
export function location(stop) {
  const activity = item(stop.id)
  if (activity?.park || activity?.code) {
    return stop.access ? parkRoads.get(stop.access) ?? sites[stop.access] : activity.accessPoint
  }
  if (activity?.amenities) return activity
  return sites[stop.access || activity.id] ?? sites[activity.place]
}

const graph = new Map()
for (const [from,to,miles,minutes,points] of roads) {
  if (!graph.has(from)) graph.set(from,[])
  graph.get(from).push({to,miles,minutes,points})
}
const cache = new Map()
export function drive(from,to) {
  if (!from || !to) return null
  const key = from.node+"/"+to.node
  if (cache.has(key)) return cache.get(key)
  const queue = [{node:from.node,miles:0,minutes:0}]
  const seen = new Set()
  while (queue.length) {
    queue.sort((a,b) => b.minutes-a.minutes)
    const step = queue.pop()
    if (step.node === to.node) {
      const sections = []
      for (let s=step;s.edge;s=s.previous) sections.push(s.edge.points)
      const leg = {miles:step.miles,minutes:Math.ceil(step.minutes),points:sections.reverse().flat()}
      cache.set(key,leg)
      return leg
    }
    if (seen.has(step.node)) continue
    seen.add(step.node)
    for (const edge of graph.get(step.node) || []) {
      if (!seen.has(edge.to)) queue.push({node:edge.to,previous:step,edge,
        miles:step.miles+edge.miles,minutes:step.minutes+edge.minutes})
    }
  }
  return null
}

export function duration(minutes) {
  if (minutes === null) return "Unknown"
  const hours = Math.floor(minutes/60)
  const rest = minutes%60
  return [hours && hours+"h",(rest || !hours) && rest+"m"].filter(Boolean).join(" ")
}
function clock(time) {
  const [hours,minutes] = time.split(":").map(Number)
  return hours*60+minutes
}

export function schedule(days,firstStay) {
  let previous
  return days.map((day,index) => {
    const departure = stays[index ? days[index-1].stay : firstStay]
    const arrival = stays[day.stay]
    if (departure) previous = {site:departure}
    const start = clock(day.begin || "08:00")
    const end = clock(day.finish || "18:00")
    let cursor = start
    let driving = 0
    let planned = 0
    let incomplete = false
    function travel(site) {
      const origin = previous
      const leg = origin && drive(origin.site,site)
      if (leg === null) incomplete = true
      const minutes = leg?.minutes ?? 0
      driving += minutes
      cursor += minutes
      previous = {site}
      return {site,leg,from:origin?.site}
    }
    const stops = day.activities.map((stop,i) => {
      const segment = travel(location(stop))
      const feature = item(stop.id)
      segment.water = waterFor(feature)
      if (segment.water && !segment.site) incomplete = true
      if (feature.park) {
        segment.park = feature
        if (!segment.site) incomplete = true
      }
      const requested = stop.startTime ? clock(stop.startTime) : cursor
      const late = Math.max(0,cursor-requested)
      const visit = stop.visit ?? 60
      planned += visit
      cursor = Math.max(cursor,requested)+visit
      return {...segment,visit,late,transfer:i===0 && !departure && !!segment.from}
    })
    const home = arrival && travel(arrival)
    const route = [...stops]
    if (departure) route.unshift({site:departure})
    if (home) route.push(home)
    const available = end-start-driving
    return {stops,route,departure,home,driving,planned,incomplete,window:end-start,
      available:incomplete ? null : Math.max(0,available),
      remaining:incomplete ? null : Math.max(0,available-planned),
      over:Math.max(0,cursor-end)}
  })
}

// Illustrative USD amounts only. A rate covers the whole party for one night.
export const sampleCosts = {
  mpg:25, gallon:4,
  rates:{
    w459549097:235, n3010723643:160, n4225977438:185, n1724835729:225,
    w160519015:175, w217484816:165, w438919229:190, w1224773746:155,
    w264694676:170, n4359195215:165, n6654377098:150, n4204636007:210,
    n4360863599:175, w440888930:250, w353963597:180, w431425857:145
  }
}

export function fuelCost(plan,prices) {
  if (plan.incomplete) return null
  const miles = plan.route.reduce((sum,s) => sum+(s.leg?.miles ?? 0),0)
  return {miles,fuel:Math.round(miles*prices.gallon*100/prices.mpg)}
}

export function dailyCost(plan,key,prices) {
  if (plan.incomplete) return null
  const {miles,fuel} = fuelCost(plan,prices)
  const lodging = Math.round(prices.rates[key]*100)
  return {miles,lodging,fuel,cents:lodging+fuel}
}

export function compareStays(trip,byCost=false) {
  const prices = trip.costs ?? sampleCosts
  const {days,firstStay} = trip
  if (!days.some(day => day.activities.length)) return {message:"Add an activity to compare stays."}
  const missing = days.findIndex(day => day.activities.some(stop => !location(stop)))
  if (missing >= 0) return {message:"Choose road access for each activity on day "+(missing+1)+" to compare stays."}

  const keys = Object.keys(stays)
  function option(nights,name) {
    const plans = schedule(days.map((day,i) => ({...day,stay:nights[i+1]})),nights[0])
    if (plans.some(plan => plan.incomplete)) return null
    const minutes = plans.map(plan => plan.driving)
    const conflicts = plans.filter(plan => plan.over || plan.stops.some(s => s.late)).length
    const daily = plans.map((plan,i) => dailyCost(plan,nights[i+1],prices))
    const sum = field => daily.reduce((total,day) => total+day[field],0)
    return {name,nights,minutes,conflicts,daily,miles:sum("miles"),lodging:sum("lodging"),
      fuel:sum("fuel"),cents:sum("cents"),total:minutes.reduce((sum,m) => sum+m,0)}
  }
  const current = [firstStay,...days.map(d => d.stay)]
  const baseline = current.every(key => stays[key]) ? option(current,"Current plan") : null
  const ranked = keys.map(key => option(Array(days.length+1).fill(key),
    stays[key].town+" · "+stays[key].name)).filter(Boolean).sort((a,b) => byCost ? a.cents-b.cents : a.total-b.total)
  if (!ranked.length) return {message:"No complete driving route for these activities."}

  // In cost mode, compare actual changes between paid nights with single bases.
  // Keep the best changed and unchanged paths separately, even if changing costs more.
  const order = (a,b) => a.score-b.score || a.changes-b.changes
  let paths = keys.map(key => ({key,nights:[key],score:0,changes:0}))
  for (const day of days) {
    const next = []
    for (const key of keys) {
      const best = new Map()
      const overnight = {...day,stay:key}
      for (const prev of paths) {
        // A single-base cost comparison starts at the first night's accommodation.
        if (byCost && prev.nights.length === 1 && prev.key !== key) continue
        const [plan] = schedule([overnight],prev.key)
        if (plan.incomplete) continue
        const score = prev.score+(byCost ? dailyCost(plan,key,prices).cents : plan.driving)
        const changes = prev.changes+Number(key !== prev.key)
        const state = byCost && changes > 0
        const candidate = {key,score,changes,nights:[...prev.nights,key]}
        if (!best.has(state) || order(candidate,best.get(state)) < 0) best.set(state,candidate)
      }
      next.push(...best.values())
    }
    paths = next
  }
  const winner = paths.sort(order).find(p => !byCost || p.changes)
  const mixed = winner?.changes ? option(winner.nights,"Change stays") : null
  return {baseline,ranked,mixed}
}

// Use the same daily rounding and trip endpoints as the itinerary editor.
export function tripTotals(trip) {
  const plans = schedule(trip.days,trip.firstStay)
  const prices = trip.costs ?? sampleCosts
  const sum = fn => plans.reduce((n,p,i)=>n+fn(p,i),0)
  const routed = plans.every(p=>!p.incomplete)
  const overnight = trip.days.every(d=>stays[d.stay])
  const fuel = routed ? sum(p=>fuelCost(p,prices).fuel) : null
  const lodging = overnight ? sum((p,i)=>Math.round(prices.rates[trip.days[i].stay]*100)) : null
  return {
    stops:sum(p=>p.stops.length),
    driving:routed ? sum(p=>p.driving) : null,
    free:routed ? sum(p=>p.remaining) : null,
    conflicts:sum(p=>Number(p.over>0 || p.stops.some(s=>s.late))),
    lodging,fuel,total:routed && overnight && trip.firstStay ? lodging+fuel : null
  }
}

// Use the same local projection as access.mjs (600 units per degree latitude).
// Proximity suggests an insertion slot. Actual drive estimates use the road graph.
export function nearbyStops(plan) {
  const matches = new Map()
  let order = 0
  const segments = plan.home ? [...plan.stops,plan.home] : plan.stops
  segments.forEach(({leg},slot) => {
    if (!leg) return
    for (let i=1;i<leg.points.length;i++) {
      const [x,y] = leg.points[i-1]
      const dx = leg.points[i][0]-x
      const dy = leg.points[i][1]-y
      const length = dx*dx+dy*dy
      if (!length) continue
      for (const stop of waysides) {
        const a = (stop.lon+152)*300-x
        const b = (61-stop.lat)*600-y
        const t = Math.max(0,Math.min(1,(a*dx+b*dy)/length))
        const miles = Math.hypot(a-t*dx,b-t*dy)*69.17/600
        if (miles > .25) continue
        const prior = matches.get(stop.id)
        if (!prior || (prior.slot === slot && prior.miles > miles)) {
          matches.set(stop.id,{slot,miles,order:order+t})
        }
      }
      order++
    }
  })
  return matches
}
