import {drawHistory,tripSeason} from "../src/wildlife.mjs"
import {readDirectory} from "../src/contract.mjs"
import {tripTotals,sampleCosts,compareStays,schedule,duration,location,item,nearbyStops} from "./route.mjs"
import {showWinter} from "./winter.mjs"
import {waterBrowser,waterDetails} from "./water-view.mjs"
import {waterFor,unitNames} from "./waters.mjs"
import {parks,parkMatches} from "./parks.mjs"
import {waysides} from "./waysides.mjs"
import {sites,stays} from "./access.mjs"
import {updateMap} from "./map.mjs"
import {activities,photos} from "/src/activities.mjs"
import {moveStop,generateDaysFromDates,readLibrary,activeTrip,manageTrip,copyTrip,saveTrip,sortActivitiesByTime} from "./model.mjs"

const $ = selector => document.querySelector(selector)
const node = (tag,text) => Object.assign(document.createElement(tag),{textContent:text})

const label = (date,format="short") => new Date(date).toLocaleDateString("en-US",{
  weekday:format,month:format,day:"numeric",timeZone:"UTC"
})
function example() {
  const trip = {id:crypto.randomUUID(),name:"My Kenai Peninsula Adventure",startDate:"2027-07-12",endDate:"2027-07-15",days:[]}
  trip.days = generateDaysFromDates(trip)
  const stops = [
    ["resurrection_bay_wildlife","alaska_sealife_aquarium","seward_waterfront_picnic"],
    ["upper_kenai_float_fishing","cooper_museum_history"],
    ["creek_fish_walk","visitor_salmon"],
    ["homer_spit_walking","homer_spit_food"]
  ]
  trip.days.forEach((day,i) => day.activities = stops[i].map((id,j) => ({
    id,startTime:["08:00","14:00","17:00"][j],notes:""
  })))
  trip.firstStay = "n4204636007"
  const nights = [trip.firstStay,"w459549097","w353963597","n1724835729"]
  trip.days.forEach((day,i) => { day.stay = nights[i] })
  return trip
}

let trip, previous, hasTrip, dirty = false
const library = $("#tripLibrary")
function useTrip(saved) {
  previous = saved
  trip = saved ? structuredClone(saved) : example()
  hasTrip = Boolean(saved)
  dirty = false
  $("#copyTrip").textContent = saved ? "Duplicate" : "Save example"
  $("#status").textContent = saved ? "Saved in this browser" : "Example itinerary · Edit or start a new trip"
}
try {
  const saved = activeTrip(readLibrary())
  if (saved && !usable(saved)) throw Error("Missing activity")
  useTrip(saved)
} catch {
  useTrip()
  $("#status").textContent = "Example · Could not open your saved trip"
}
let available = []
let wildlifeDirectory
function showWildlife() {
  const season = tripSeason(day().date)
  $("#wildDay").textContent = day().date+" · "+season+" · Choose an activity to add to this day."
  if (!wildlifeDirectory || !$("#wildlife").open) return
  drawHistory($("#wildHistory"),wildlifeDirectory.history,wildlifeDirectory.items,{
    area:$("#wildArea").value,topic:$("#wildTopic").value,season:$("#wildAll").checked ? "" : season
  },id=>openStop(item(id)))
}
$("#wildlife").ontoggle = showWildlife
$("#wildlife").onchange = showWildlife
let current = 0
const day = () => trip.days[current]
const places = d => d.activities.map(a => item(a.id).hub).filter((h,i,list) => h !== list[i-1]).join(" → ")

function usable(plan) {
  return plan.days.every(d=>Array.isArray(d.activities) && d.activities.every(stop=>item(stop.id)))
}
function persist(plan,base) {
  try {
    const {saved,conflict} = saveTrip(plan,base)
    useTrip(saved)
    if (conflict) $("#status").textContent = "Changed in another tab · Saved your version as a separate copy"
    return true
  } catch {
    $("#status").textContent = "Could not save · Check browser storage. Earlier saves are unchanged."
    return false
  }
}
function save() {
  dirty = !persist(trip,previous)
  if (dirty) $("#status").textContent = "Save failed · Changes only in this tab"
  render()
}
function canLeave() {
  if (dirty) dirty = !persist(trip,previous)
  return !dirty
}
function duplicate(plan) {
  if (!canLeave()) return
  const name = prompt("Name this copy",plan.name.slice(0,58)+" (copy)")?.trim()
  if (!name) return
  if (name.length>65) return alert("Use up to 65 characters.")
  if (!persist(copyTrip(plan,name))) return alert("Could not save a copy. Check browser storage.")
  library.close()
  current = 0
  render()
}
$("#copyTrip").onclick = () => {
  if (hasTrip) return duplicate(trip)
  save()
}

function showLibrary() {
  if (!library.open) library.showModal()
  $("#libraryNotice").textContent = ""
  $("#tripList").replaceChildren()
  $("#archivedTrips").replaceChildren()
  $("#archive").hidden = true
  try {
    const {trips} = readLibrary()
    const visible = trips.filter(t=>!t.archived)
    const archived = trips.filter(t=>t.archived)
    visible.sort((a,b)=>Number(b.id===trip.id)-Number(a.id===trip.id))
    if (!visible.length) $("#libraryNotice").textContent = "No saved trips yet. Save the example or create a new trip."
    const reference = visible.find(t=>t.id===trip.id)
    const base = reference && usable(reference) ? tripTotals(reference) : null
    for (const t of visible) $("#tripList").append(tripCard(t,base))
    $("#archive").hidden = !archived.length
    $("#archive summary").textContent = "Archived trips ("+archived.length+")"
    for (const t of archived) $("#archivedTrips").append(tripCard(t))
  } catch {
    $("#libraryNotice").textContent = "Could not read the trip library. Check browser storage."
  }
}
function manage(plan,action) {
  if (!canLeave()) {
    $("#libraryNotice").textContent = "Save failed. Your unsaved changes are still open."
    return
  }
  try {
    const data = manageTrip(plan.id,action)
    if (action==="open" || (action==="archive" && plan.id===trip.id) || !hasTrip) {
      useTrip(activeTrip(data))
      current = 0
      render()
    }
    if (action==="open") library.close()
    else showLibrary()
  } catch {
    $("#libraryNotice").textContent = "Could not update your library. Check storage and reopen My trips."
  }
}
function tripCard(plan,base) {
  const card = node("article","")
  const currentPlan = plan.id===trip.id
  card.className = "trip-card"+(currentPlan ? " current" : "")
  card.append(node("small",plan.archived ? "Archived" : currentPlan ? "Current trip" : "Saved trip"),
    node("h4",plan.name),node("p",plan.startDate+" – "+plan.endDate))
  const actions = node("div","")
  actions.className = "row"
  function action(text,run) {
    const button = node("button",text)
    button.onclick = run
    if (actions.childElementCount) button.className = "secondary"
    actions.append(button)
  }
  if (plan.archived) {
    action("Restore",()=>manage(plan,"restore"))
  } else if (usable(plan)) {
    const totals = tripTotals(plan)
    const cost = value => value===null ? "Incomplete" : money(value)
    const metrics = node("dl","")
    for (const [name,value] of [
      ["Days",plan.days.length],["Activities",totals.stops],
      ["Driving",duration(totals.driving)],["Unscheduled",duration(totals.free)],
      ["Days with conflicts",totals.conflicts],["Lodging",cost(totals.lodging)],
      ["Fuel",cost(totals.fuel)],["Estimated total",cost(totals.total)]
    ]) {
      const row = node("div","")
      row.append(node("dt",name),node("dd",value))
      metrics.append(row)
    }
    const towns = plan.days.map(d=>stays[d.stay]?.town || "No stay")
    const hubs = [...new Set(plan.days.flatMap(d=>d.activities.map(a=>item(a.id).hub)))]
    const summary = node("p",hubs.join(" · ") || "No activities scheduled")
    summary.className = "trip-hubs"
    card.append(summary)
    card.append(metrics,node("p",(plan.costs ? "Edited estimates" : "Sample prices")+" · "+
      towns.filter((town,i)=>town!==towns[i-1]).join(" → ")))
    if (base && !currentPlan) {
      const changes = []
      if (base.driving!==null && totals.driving!==null) {
        const delta = totals.driving-base.driving
        changes.push(delta ? duration(Math.abs(delta))+(delta<0 ? " less driving" : " more driving") : "Same driving time")
      }
      if (base.total!==null && totals.total!==null) {
        const delta = totals.total-base.total
        changes.push(delta ? money(Math.abs(delta))+(delta<0 ? " cheaper" : " more expensive") : "Same cost")
      }
      if (changes.length) {
        const comparison = node("p",changes.join(" · ")+" vs. current trip")
        comparison.className = "trip-difference"
        card.append(comparison)
      }
    }
    if (!plan.firstStay) card.append(node("p","Choose a first departure to include the initial drive and total."))
    action("Open",()=>manage(plan,"open"))
    action("Duplicate",()=>duplicate(plan))
    action("Archive",()=>manage(plan,"archive"))
  } else card.append(node("p","A saved activity is unavailable. The original trip has been kept."))
  card.append(actions)
  return card
}
$("#myTrips").onclick = showLibrary
window.addEventListener("beforeunload",event=>{
  if (dirty) {
    event.preventDefault()
    event.returnValue = true
  }
})

function card(activity,stop) {
  const button = node("button","")
  if (activity.photo) {
    const image = new Image()
    image.draggable = false
    image.loading = "lazy"
    image.alt = ""
    image.src = "/src/images/activities/"+activity.photo+".webp"
    button.append(image)
  }
  const body = node("span","")
  const caption = activity.category==="Park" ? "State park area" : activity.hub+" · "+activity.category
  body.append(node("small",caption),node("strong",activity.name))
  if (activity.code) {
    body.append(node("span",activity.detail))
    if (activity.gauges) body.append(node("span",activity.counters.length ? "Fish counters · USGS references" : "USGS reference"))
    if (!activity.accessPoint && !stop?.access) body.append(node("small","Road access unknown"))
  }
  if (activity.park) {
    body.append(node("span",activity.detail))
    if (activity.warning) body.append(node("small",stop ? activity.warning : "Separate transfer or hike"))
    else if (!activity.accessPoint && !stop?.access) body.append(node("small","Choose a road meeting point"))
  }
  if (activity.amenities) body.append(node("span",activity.amenities.join(" · ")))
  if (stop?.notes) body.append(node("span",stop.notes))
  button.append(body,node("b",stop ? "›" : "＋"))
  button.onclick = () => openStop(activity,stop)
  return button
}

function browse() {
  const query = $("#query").value.trim().toLowerCase()
  const results = available.filter(a => ["hub","category"].every(k => !$("#"+k).value || $("#"+k).value === a[k])
    && [a.name,a.place,a.hub,a.category].join(" ").toLowerCase().includes(query))
  $("#results").replaceChildren(node("p",results.length ? results.length+" ideas · Select to add" : "No matches. Try another destination or category."),...results.map(a => card(a)))
}

for (const id of ["begin","finish"]) {
  $("#"+id).onchange = e => {
    if (!e.target.value || $("#begin").value >= $("#finish").value) {
      alert("Choose a start before the end of the same day.")
      render()
      return
    }
    day()[id] = e.target.value
    save()
  }
}

function summary(plan) {
  return (plan.incomplete ? "Partial · " : "")+duration(plan.driving)+" drive · "+
    (plan.incomplete ? "Check route" : duration(plan.available)+" for activities")
}

function budget(plan) {
  $("#begin").value = day().begin || "08:00"
  $("#finish").value = day().finish || "18:00"
  const stats = [["Driving"+(plan.incomplete ? " mapped" : ""),plan.driving],["Activities",plan.planned],["Unscheduled",plan.remaining]]
  $("#breakdown").replaceChildren(...stats.map(([name,value]) => {
    const metric = node("div",name)
    metric.append(node("strong",duration(value)))
    return metric
  }))
  $("#bar").replaceChildren(...stats.map(([,value]) => {
    const part = node("span","")
    part.style.width = (100*value/plan.window)+"%"
    return part
  }))
  $("#bar").hidden = plan.incomplete
  $("#balance").textContent = (plan.incomplete ? "Missing drive times. Choose access points to complete the estimate." :
    duration(plan.available)+" available for activities after driving.")+
    (plan.over ? " Schedule runs "+duration(plan.over)+" past the end of the day." : "")
}

for (const id of ["departure","nightStay"]) {
  const select = $("#"+id)
  select.add(new Option("No lodging selected",""))
  for (const [key,stay] of Object.entries(stays)) {
    select.add(new Option(stay.town+" · "+stay.name,key))
  }
  select.onchange = () => {
    if (id === "nightStay") day().stay = select.value
    else if (current) trip.days[current-1].stay = select.value
    else trip.firstStay = select.value
    save()
  }
}

$("#everyNight").onclick = () => {
  const stay = day().stay || ""
  if (!confirm(stay ? "Use "+stays[stay].name+" for all departures and nights?" : "Clear lodging for the entire trip?")) return
  trip.firstStay = stay
  trip.days.forEach(d => { d.stay = stay })
  save()
}

function difference(reference,minutes) {
  const delta = reference-minutes
  if (!delta) return "Same time"
  return delta > 0 ? "Save "+duration(delta) : duration(-delta)+" more"
}

const money = cents => (cents/100).toLocaleString("en-US",{style:"currency",currency:"USD"})
function savings(reference,cents) {
  const delta = reference-cents
  if (!delta) return "Same cost"
  return delta > 0 ? "Save "+money(delta) : money(-delta)+" more"
}

function fillPrices(prices) {
  const fields = $("#prices").elements
  fields.mpg.value = prices.mpg
  fields.gallon.value = prices.gallon
  $("#rates").replaceChildren(...Object.entries(stays).map(([key,stay]) => {
    const label = node("label",stay.town+" · "+stay.name)
    const input = document.createElement("input")
    Object.assign(input,{type:"number",name:key,min:"0",max:"100000",step:"0.01",required:true,value:prices.rates[key]})
    label.append(input)
    return label
  }))
}
$("#resetPrices").onclick = () => fillPrices(sampleCosts)
$("#prices").onsubmit = e => {
  e.preventDefault()
  const fields = e.target.elements
  const rates = Object.fromEntries(Object.keys(stays).map(key => [key,fields[key].valueAsNumber]))
  trip.costs = {mpg:fields.mpg.valueAsNumber,gallon:fields.gallon.valueAsNumber,rates}
  save()
  $("#costEditor").open = false
  showComparison()
}
$("#compareStays").onclick = () => {
  fillPrices(trip.costs ?? sampleCosts)
  $("#costEditor").open = false
  $("#comparison").showModal()
  showComparison()
}
$("#metric").onchange = showComparison

function showComparison() {
  const dialog = $("#comparison")
  const byCost = $("#metric").value === "cost"
  const {message,baseline,ranked,mixed} = compareStays(trip,byCost)
  $("#options").hidden = !!message
  $("#recommendation").textContent = message || ""
  if (message) return
  const prices = trip.costs ?? sampleCosts
  $("#priceNote").textContent = (trip.costs ? "Saved estimates" : "Sample prices")+" · $"+prices.gallon+
    "/gal at "+prices.mpg+" mpg."
  const stayLabel = key => stays[key].town+" · "+stays[key].name
  const best = ranked[0]
  const choices = mixed ? [mixed,...ranked] : [...ranked]
  if (byCost) choices.sort((a,b) => a.cents-b.cents || Number(a===mixed)-Number(b===mixed))
  const references = baseline ? [baseline,...choices] : choices
  const reference = $("#reference")
  reference.replaceChildren(...references.map((o,i) => new Option(o.name+" · "+money(o.cents)+" · "+duration(o.total),i)))
  let selected = choices[0]
  function refresh() {
    const against = references[Number(reference.value)]
    const single = best.name+" is the cheapest single base at "+money(best.cents)+". "
    const mix = mixed ? "Changing stays costs "+money(mixed.cents)+" ("+savings(best.cents,mixed.cents).toLowerCase()+"). " : ""
    $("#recommendation").textContent = (byCost ? single+mix+"Each option starts at its first night’s lodging. " :
      best.name+" has the least driving from one base ("+duration(best.total)+"). "+
      (mixed ? "Changing stays cuts that by "+duration(best.total-mixed.total)+". " : "")+"The first departure can vary. ")+
      (baseline ? "" : "Set every night and first departure to compare your current plan.")
    $("#ranking").replaceChildren(...choices.map(o => {
      const button = node("button","")
      button.append(node("span",o.name+" · "+duration(o.total)),node("strong",money(o.cents)),
        node("span",byCost ? savings(against.cents,o.cents) : difference(against.total,o.total)))
      button.setAttribute("aria-pressed",o === selected)
      button.onclick = () => {
        selected = o
        refresh()
        $("#ranking [aria-pressed=true]").focus({preventScroll:true})
      }
      return button
    }))
    $("#selection").textContent = selected.name+" · "+duration(selected.total)+" driving"
    $("#costSummary").replaceChildren(...[["Selected",selected],["Reference",against]].map(([title,o]) => {
      const text = node("p",title+" · "+money(o.lodging)+" lodging + "+money(o.fuel)+" fuel ("+o.miles.toFixed(1)+" mi) = ")
      text.append(node("strong",money(o.cents)))
      return text
    }),node("strong",savings(against.cents,selected.cents)+" · "+difference(against.total,selected.total)))
    $("#nightList").replaceChildren(node("p","First departure · "+stayLabel(selected.nights[0])),
      ...trip.days.map((day,i) => {
        const row = node("div","")
        row.append(node("span",label(day.date)+" · "+stayLabel(selected.nights[i+1])+" · "+duration(selected.minutes[i])),
          node("strong",money(selected.daily[i].cents)),node("span",byCost ?
            savings(against.daily[i].cents,selected.daily[i].cents) : difference(against.minutes[i],selected.minutes[i])))
        return row
      }))
    $("#conflicts").textContent = selected.conflicts ?
      "Check timing on "+selected.conflicts+(selected.conflicts === 1 ? " day" : " days")+
      ". Driving may delay a start or push the return past your end time." : "Fits your scheduled times."
    $("#usePlan").disabled = !!baseline && selected.nights.every((key,i) => baseline.nights[i] === key)
  }
  reference.onchange = refresh
  $("#usePlan").onclick = () => {
    if (!confirm("Replace the first departure and every overnight stay with this plan?")) return
    trip.firstStay = selected.nights[0]
    trip.days.forEach((day,i) => { day.stay = selected.nights[i+1] })
    dialog.close()
    save()
  }
  refresh()
  $("#ranking").scrollTop = 0
  dialog.scrollTop = 0
}

function commute(plan) {
  const parts = []
  const estimate = leg => leg ? duration(leg.minutes) : "unknown"
  if (plan.departure && plan.stops.length) parts.push("To first activity "+estimate(plan.stops[0].leg))
  if (plan.stops.length > 1 && (plan.departure || plan.home)) {
    const legs = plan.stops.slice(1).map(s => s.leg)
    parts.push("Between stops "+(legs.includes(null) ? "unknown" : duration(legs.reduce((m,leg) => m+leg.minutes,0))))
  }
  if (plan.home && plan.home.leg !== undefined) {
    const label = plan.departure === plan.home.site ? "Return" : "To tonight’s stay"
    parts.push(label+" "+estimate(plan.home.leg))
  }
  return parts.join(" · ")
}

const intent = new URLSearchParams(window.location.hash.slice(1))
const station = intent.get("station")
waterBrowser(card,station)
const parkPanel = $("#parks")
for (const park of [...new Set(parks.map(p=>p.park))].sort()) {
  $("#parkArea").add(new Option(park,park))
}
function browseParks() {
  if (!parkPanel.open) return
  const matches = parkMatches($("#parkArea").value,$("#parkKind").value,$("#parkSearch").value)
  $("#parkCount").textContent = matches.length ?
    matches.length+(matches.length===1 ? " match" : " matches")+" · Select a feature to plan a visit" : "No matches. Try another area or clear the search."
  $("#parkList").replaceChildren(...matches.map(a=>card(a)))
  $("#parkList").scrollTop = 0
}
parkPanel.ontoggle = browseParks
parkPanel.oninput = browseParks

const roadside = $("#roadside")
for (const [id,values] of [["road",waysides.map(s=>s.hub)],["amenity",waysides.flatMap(s=>s.amenities)]]) {
  for (const value of [...new Set(values)].sort()) $("#"+id).add(new Option(value,value))
}
let mappedDay
function browseStops() {
  if (!roadside.open) return
  const along = $("#nearRoute").checked
  const nearby = along && nearbyStops(mappedDay)
  const matches = waysides.filter(s => (!along || nearby.has(s.id)) &&
    (!$("#road").value || s.hub === $("#road").value) &&
    (!$("#amenity").value || s.amenities.includes($("#amenity").value)))
  matches.sort((a,b) => along ? nearby.get(a.id).order-nearby.get(b.id).order :
    a.hub.localeCompare(b.hub) || a.name.localeCompare(b.name,"en",{numeric:true}))
  $("#stopCount").textContent = matches.length ?
    matches.length+" of "+waysides.length+" stops · "+(along ? "In drive order. Detours may be longer." : "By road and name") :
    "No matches. Change filters or show all roads and uncheck the drive filter."
  $("#waysideList").replaceChildren(...matches.map(s => {
    const button = card(s)
    if (day().activities.some(a=>a.id===s.id)) button.querySelector("small").append(" · Added today")
    return button
  }))
}
roadside.ontoggle = browseStops
roadside.onchange = browseStops

function render() {
  const plans = schedule(trip.days,trip.firstStay)
  const plan = plans[current]
  $("#departure").value = (current ? trip.days[current-1].stay : trip.firstStay) || ""
  $("#nightStay").value = day().stay || ""
  $("#everyNight").textContent = day().stay ? "Use tonight’s stay for entire trip" : "Clear all stays"
  $("#everyNight").hidden = !day().stay && !trip.firstStay && !trip.days.some(d => d.stay)
  $("#commute").textContent = commute(plan)
  budget(plan)
  mappedDay = plan
  showWinter($("#winter"),plan,day().date)
  showWildlife()
  browseStops()
  $("#title").textContent = trip.name
  $("#days").replaceChildren(...trip.days.map((d,i) => {
    const button = node("button",label(d.date))
    button.append(node("span",places(d) || "Open day"))
    button.setAttribute("aria-pressed",i === current)
    button.append(node("span",summary(plans[i])))
    button.dataset.day = i
    button.onclick = () => { current = i; render() }
    return button
  }))
  const selected = $("#days").querySelector("[aria-pressed=true]")
  const strip = $("#days")
  const offset = selected.getBoundingClientRect().left - strip.getBoundingClientRect().left
  if (offset < 0 || offset + selected.offsetWidth > strip.clientWidth) strip.scrollLeft += offset
  $("#date").textContent = "Day "+(current+1)+" · "+label(day().date,"long")+" "+day().date.slice(0,4)
  $("#route").textContent = places(day()) || "Plan your day"
  updateMap(plans,current,i => {
    current = i
    render()
    $("#date").scrollIntoView({block:"nearest"})
  })
  $("#timeline").replaceChildren(...day().activities.map((stop,index) => {
    const row = node("div","")
    row.dataset.slot = index
    const handle = node("span","⠿")
    handle.className = "grip"
    const button = card(item(stop.id),stop)
    const {site,leg,visit,late,transfer} = plan.stops[index]
    const info = button.querySelector("span")
    const drive = leg === null ? "Drive unknown" : leg ? (transfer ? "Transfer " : "Drive ")+duration(leg.minutes) : "Start"
    info.append(node("span",drive+" · "+duration(visit)+" visit"),node("span",site?.name || "Choose road access"))
    if (late) info.append(node("small","Starts at least "+duration(late)+" late"))
    row.append(handle,node("time",stop.startTime || "Anytime"),button)
    return row
  }))
}

// Pointer capture keeps the drag active when crossing cards or scrolling.
const timeline = $("#timeline")
let drag
timeline.onpointerdown = e => {
  const row = e.target.closest("[data-slot]")
  if (!row || e.button || !e.isPrimary || (e.pointerType !== "mouse" && !e.target.closest(".grip"))) return
  drag = {index:Number(row.dataset.slot),x:e.clientX,y:e.clientY,id:e.pointerId}
}
function dropTarget(x,y) {
  return document.elementFromPoint(x,y)?.closest("[data-slot],[data-day]")
}
function track() {
  if (!drag?.active) return
  const {left,top} = drag
  if (top < 46 || top > innerHeight-46) window.scrollBy(0,top < 46 ? -10 : 10)
  const strip = $("#days").getBoundingClientRect()
  if (top >= strip.top && top <= strip.bottom) {
    if (left < strip.left+26) $("#days").scrollLeft -= 6
    if (left > strip.right-26) $("#days").scrollLeft += 6
  }
  const target = dropTarget(left,top)
  if (target !== drag.target) {
    drag.target?.classList.remove("drop")
    target?.classList.add("drop")
    drag.target = target
  }
  drag.frame = requestAnimationFrame(track)
}
window.addEventListener("pointermove",e => {
  if (drag?.id !== e.pointerId) return
  drag.left = e.clientX
  drag.top = e.clientY
  if (!drag.active) {
    if (Math.hypot(drag.x-drag.left,drag.y-drag.top)<6) return
    drag.active = true
    timeline.setPointerCapture(e.pointerId)
    drag.ghost = node("div",item(day().activities[drag.index].id).name)
    drag.ghost.id = "ghost"
    document.body.append(drag.ghost)
    track()
  }
  drag.ghost.style.transform = "translate("+drag.left+"px,"+drag.top+"px)"
})
function finish(e) {
  // Touch transfers implicit capture from the grip to the timeline mid-drag.
  if (e.type === "lostpointercapture" && e.target !== timeline && drag?.active) return
  if (drag?.id !== e.pointerId) return
  const moving = drag
  drag = null
  if (!moving.active) return
  cancelAnimationFrame(moving.frame)
  moving.target?.classList.remove("drop")
  moving.ghost.remove()
  if (e.type !== "pointerup") return
  const target = dropTarget(e.clientX,e.clientY)
  if (!target) return
  const to = Number(target.dataset.day ?? current)
  if (to === current && target.dataset.slot === undefined) return
  moveStop(trip.days,current,moving.index,to,Number(target.dataset.slot))
  current = to
  save()
}
for (const event of ["pointerup","pointercancel","lostpointercapture"]) window.addEventListener(event,finish)

function openStop(activity,stop) {
  const dialog = $("#stop")
  const form = dialog.querySelector("form")
  const fields = form.elements
  dialog.querySelector("h3").textContent = activity.name
  const wayside = activity.amenities
  fields.position.parentElement.hidden = !wayside
  fields.access.parentElement.hidden = !!wayside
  waterDetails($("#waterDetails"),activity)
  if (activity.code) {
    $("#credit").replaceChildren()
  } else if (activity.park) {
    const link = node("a","Alaska State Parks ↗")
    link.href = activity.source
    const context = activity.category==="Park" ? activity.detail : activity.park+" · "+activity.detail
    $("#credit").replaceChildren(context,node("br",""),link,
      node("p",activity.warning || "Road endpoints are estimates. Confirm entrances, parking and seasonal restrictions."),
      node("p","Set the visit length to cover your outing and any transfers. Cabins require separate arrangements."))
  } else if (wayside) {
    const map = node("a","View DOT point on OpenStreetMap ↗")
    map.href = "https://www.openstreetmap.org/?mlat="+activity.lat+"&mlon="+activity.lon+"#map=17/"+activity.lat+"/"+activity.lon
    $("#credit").replaceChildren(activity.hub,node("br",""),wayside.join(" · "),node("br",""),map,
      node("p","Estimated road access only. Check entrances, seasonal closures and facilities before leaving."))
  } else {
    const photo = photos[activity.photo]
    const source = node("a",activity.place+" ↗")
    const credit = node("a",photo.title)
    const terms = node(photo.terms ? "a" : "span",photo.license)
    source.href = activity.source
    credit.href = photo.source
    if (photo.terms) terms.href = photo.terms
    $("#credit").replaceChildren(source,node("br",""),activity.scope+" · "+photo.caption+" · ",credit," by "+photo.author+" · ",terms," · WebP, cropped to fit")
  }
  for (const link of $("#credit").querySelectorAll("a")) link.target = "_blank"
  fields.day.replaceChildren(...trip.days.map((d,i) => new Option(label(d.date),i)))
  fields.day.value = current
  fields.day.onchange = () => {
    if (!wayside) return
    const index = Number(fields.day.value)
    const entries = trip.days[index].activities.filter(s=>s!==stop)
    const slot = index === current && stop ? day().activities.indexOf(stop) :
      nearbyStops(index === current ? mappedDay : schedule(trip.days,trip.firstStay)[index]).get(activity.id)?.slot
    fields.position.replaceChildren(...entries.map((s,i)=>new Option("Before "+item(s.id).name,i)),
      new Option("After all activities",entries.length))
    fields.position.value = Math.min(slot ?? entries.length,entries.length)
  }
  fields.day.onchange()
  fields.time.value = stop?.startTime || ""
  fields.visit.value = stop?.visit ?? (wayside ? 15 : activity.warning ? "" : 60)
  const defaultSite = location(activity)
  fields.access.replaceChildren(new Option(defaultSite?.name || "Unknown — choose a meeting point",""))
  if (activity.park) {
    for (const road of parks.filter(p=>p.park===activity.park && p.node!=null && p!==activity)) {
      fields.access.add(new Option("Park road · "+road.name,road.id))
    }
  }
  for (const [key,site] of Object.entries(sites).sort((a,b) => a[1].name.localeCompare(b[1].name))) {
    if (site !== defaultSite || key === stop?.access) fields.access.add(new Option(site.name,key))
  }
  fields.access.value = stop?.access || ""
  const conditions = $("#accessConditions")
  fields.access.onchange = () => {
    const site = location({id:activity.id,access:fields.access.value})
    conditions.replaceChildren()
    conditions.hidden = !site || !(activity.code || activity.category==="Fishing")
    if (conditions.hidden) return
    const [x,y] = site.point
    const weather = node("a","NWS forecast at the road point ↗")
    weather.href = "https://forecast.weather.gov/MapClick.php?lat="+(61-y/600).toFixed(4)+"&lon="+(x/300-152).toFixed(4)
    weather.target = "_blank"
    conditions.append(weather)
    const port = site===sites["Lower Kenai River"] ? ["Kenai", "9455742"] :
      activity.hub==="Homer" && !fields.access.value ? ["Homer", "9455558"] : null
    if (port) {
      const tide = node("a",port[0]+" port tides · NOAA "+port[1]+" ↗")
      tide.href = "https://tidesandcurrents.noaa.gov/noaatidepredictions.html?id="+port[1]
      tide.target = "_blank"
      conditions.append(node("br",""),tide," · Port reference only")
    }
  }
  fields.access.onchange()
  fields.notes.value = stop?.notes || ""
  $("#submitStop").textContent = stop ? "Save changes" : "Add to day"
  $("#remove").hidden = !stop
  const detach = () => { day().activities = day().activities.filter(s => s !== stop) }
  $("#remove").onclick = () => {
    detach()
    dialog.close()
    save()
  }
  form.onsubmit = event => {
    event.preventDefault()
    const target = Number(fields.day.value)
    const changes = {
      id:activity.id,startTime:fields.time.value,notes:fields.notes.value,
      visit:Number(fields.visit.value),access:fields.access.value
    }
    if (wayside) {
      if (stop) detach()
      current = target
      day().activities.splice(Number(fields.position.value),0,changes)
    } else if (stop && target === current && stop.startTime === changes.startTime) {
      Object.assign(stop,changes)
    } else {
      if (stop) detach()
      current = target
      day().activities.push(changes)
      sortActivitiesByTime(day().activities)
    }
    dialog.close()
    save()
    $("#date").scrollIntoView({block:"nearest"})
  }
  dialog.showModal()
}

let creating = false
function settings(fresh,start,end) {
  creating = fresh
  const form = $("#settings form").elements
  $("#settings h3").textContent = fresh ? "New trip" : "Edit trip"
  $("#settings p").textContent = fresh ? "Up to 31 days. Your other trips stay saved." : "Up to 31 days. Stops stay on their original dates."
  form.title.value = fresh ? "My Kenai Peninsula Trip" : trip.name
  form.start.value = start
  form.end.value = end
  $("#settings").showModal()
}
$("#edit").onclick = () => settings(false,trip.startDate,trip.endDate)
$("#newTrip").onclick = () => settings(true,"","")
$("#settings form").onsubmit = event => {
  event.preventDefault()
  const {title,start,end} = event.target.elements
  if (creating && !canLeave()) return alert("Could not save your current changes. Check browser storage.")
  const base = creating ? {id:crypto.randomUUID(),days:[]} : trip
  const next = {...base,name:title.value.trim() || trip.name,startDate:start.value,endDate:end.value}
  try { next.days = generateDaysFromDates(next) } catch (error) { return alert(error.message) }
  const removed = creating ? [] : trip.days.filter(d => !next.days.includes(d))
  const first = trip.days.indexOf(next.days[0])
  if (first > 0) next.firstStay = trip.days[first-1].stay
  if (first === -1 && next.days.includes(trip.days[0])) {
    next.days[next.days.indexOf(trip.days[0])-1].stay = trip.firstStay
    next.firstStay = ""
  }
  if (removed.some(d => d.activities.length || d.stay) &&
      !confirm("Remove the stops and lodging outside these dates?")) return
  const selectedDay = Math.max(0,next.days.indexOf(day()))
  if (!persist(next,creating ? undefined : previous)) return alert("Could not save the trip. Your earlier trips are unchanged.")
  current = selectedDay
  $("#settings").close()
  render()
}
for (const button of document.querySelectorAll(".cancel")) button.onclick = () => button.closest("dialog").close()
async function loadIdeas(activityId) {
  try {
    const {items,history} = await readDirectory()
    wildlifeDirectory = {items,history:history.filter(group=>group.activities.every(id=>item(id)))}
    for (const group of wildlifeDirectory.history) $("#wildArea").add(new Option(group.area,group.area))
    showWildlife()
    const ids = new Set(items.map(a => a.id))
    available = activities.filter(a => ids.has(a.id))
  } catch {
    $("#wildHistory").textContent = "Regional records unavailable. Reload to try again."
    $("#catalogStatus").textContent = "Activity directory unavailable. Reload to try again. Your schedule is still editable."
    return
  }
  $("#catalogStatus").textContent = ""
  for (const key of ["hub","category"]) {
    const select = $("#"+key)
    for (const name of [...new Set(available.map(a => a[key]))].sort()) select.add(new Option(name,name))
    select.onchange = browse
  }
  browse()
  if (activityId) {
    const activity = available.find(a => a.id === activityId)
    if (!activity) {
      $("#catalogStatus").textContent = "This activity is unavailable. Choose another idea."
    } else if (hasTrip) {
      openStop(activity)
    } else {
      settings(true,"","")
      $("#settings p").textContent = "Choose up to 31 days for your trip, then add “"+activity.name+"”."
      $("#settings").addEventListener("close",() => {
        if (hasTrip) openStop(activity)
      },{once:true})
    }
  }
}
$("#query").oninput = browse
$("#add").onclick = () => { $("#query").focus(); $("aside").scrollIntoView({block:"nearest"}) }
$("#print").onclick = () => {
  const plans = schedule(trip.days,trip.firstStay)
  $("#paper").replaceChildren(...trip.days.flatMap((d,i) => [
    node("h3",d.date+" · "+places(d)),
    node("p",[plans[i].departure?.name,plans[i].home?.site.name,commute(plans[i])].filter(Boolean).join(" · ")),
    node("p",summary(plans[i])+" · "+duration(plans[i].remaining)+" unscheduled"),
    ...d.activities.map((stop,j) => {
      const activity = item(stop.id)
      const water = waterFor(activity)
      const areas = water && "Area references · "+(unitNames(water).join(" / ") || "Unknown")+" · Recheck rules and orders"
      const access = (activity.park || water) && (plans[i].stops[j].site?.name || "Road access unknown")
      return node("p",[stop.startTime,duration(stop.visit ?? 60),activity.name,
        activity.name !== activity.place && activity.place,activity.amenities?.join(", "),
        activity.detail,areas,access,activity.warning,stop.notes].filter(Boolean).join(" — "))
    })
  ]))
  window.print()
}
// Returning from Explore may restore an older copy of the same itinerary.
window.addEventListener("pageshow",event => {
  if (event.persisted) window.location.reload()
})
render()
const targetPanel = ["40","41"].includes(station) ? "#fishingWaters" : window.location.hash
if (["#wildlife","#winter","#roadside","#parks","#fishingWaters"].includes(targetPanel)) {
  const panel = $(targetPanel)
  panel.open = true
  panel.scrollIntoView()
}
if (window.location.hash==="#trips") {
  history.replaceState(null,"",window.location.pathname)
  showLibrary()
}
if (intent.has("activity") || intent.has("start")) history.replaceState(null,"",window.location.pathname)
if (intent.has("start")) settings(true,intent.get("start"),intent.get("end") || intent.get("start"))
loadIdeas(intent.has("start") ? null : intent.get("activity"))
