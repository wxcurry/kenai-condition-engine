import {alaskaTime,alaskaClock} from "./itinerary.mjs"
import {fields} from "./transfer-fields.mjs"

const minute = 60000
const status = ["Unconfirmed","Booked","Delayed","Canceled"]
const destinations = ["Kachemak Bay water taxi","Seldovia water taxi","Seldovia ferry"]
const routes = ["Landing only","Seldovia town transfer","Glacier Lake Trail","Saddle Trail",
  "Glacier Lake and Saddle connection","Grewingk hand tram","Emerald Lake Loop","Other or disputed"]
const groups = [
  ["Homer departure",[
    ["trip","Transfer",destinations],["outbound","Outbound status",status],
    ["operator","Outbound operator and contact"],["dock","Homer meeting point"],
    ["ready","Arrival at check-in","datetime-local"],["depart","Booked departure","datetime-local"],
    ["lead","Required lead · min","number"],["landing","Exact drop-off point"],
    ["ashore","Latest arrival ashore","datetime-local"]
  ]],
  ["Shore time",[
    ["route","Route or dependency",routes],["variant","Exact route, trailheads and intersections"],
    ["tram","Route requires a hand tram","checkbox"],
    ["start","Leave for pickup","datetime-local"],["duration","Maximum time to pickup · min","number"],
    ["buffer","Extra pickup buffer · min","number"]
  ]],
  ["Return to Homer",[
    ["inbound","Pickup status",status],["carrier","Return operator and contact"],
    ["pickup","Exact pickup point"],["opens","Earliest pickup","datetime-local"],
    ["closes","Latest pickup","datetime-local"],["advance","Operator pickup lead · min (30 min minimum applied)","number"],
    ["overnight","Camp or lodging and dates"],["stay","Each night and any camping permissions confirmed","checkbox"],
    ["returnDock","Homer return dock"],["home","Latest Homer arrival","datetime-local"],["deadline","Hard return deadline","datetime-local"],
    ["instructions","Operator instructions for delay, cancellation or missed pickup"],
    ["backup","Independent fallback without phone service"]
  ]],
  ["Verify for these dates",[
    ["service","Both operators confirmed dates, locations, transfer windows and cancellation terms","checkbox"],
    ["conditions","Both landings, tides, weather, daylight and access needs checked","checkbox"],
    ["path","Manager and operator agree on the route, junctions, distance, elevation, hazards and timing","checkbox"]
  ]]
]
function overnight(plan) {
  return Boolean(plan.ashore && [plan.opens,plan.closes].some(t=>t && plan.ashore.slice(0,10)!==t.slice(0,10)))
}
function relevant(key,plan) {
  if (["overnight","stay"].includes(key)) return overnight(plan)
  if (key==="tram" || key==="path") return plan.route!==routes[0]
  return true
}

export function assess(plan) {
  const problems = [], lines = [], dates = {}, durations = {}
  for (const [,rows] of groups) {
    for (const [key,label,type] of rows) {
      if (!relevant(key,plan)) continue
      const value = plan[key]
      if (type==="datetime-local") {
        const stamp = alaskaTime(value || "")
        if (stamp===null) problems.push("Check Alaska time · "+label)
        else dates[key] = stamp
      } else if (type==="number") {
        if (!/^\d{1,4}$/.test(value) || +value>1440 || (key==="duration" && +value===0))
          problems.push("Check minutes · "+label)
        else durations[key] = Number(value)*minute
      } else if (type==="checkbox") {
        if (key!=="tram" && value!==true) problems.push("Verify · "+label)
      } else if (type===status) {
        if (value!=="Booked") problems.push(label+" · "+(value || "Unconfirmed")+". Confirm a new window directly.")
      } else if (Array.isArray(type) ? !type.includes(value) : !value?.trim()) problems.push("Add · "+label)
    }
  }
  if (plan.tram || routes.slice(5).includes(plan.route))
    problems.push("Disputed or tram-dependent connection. No through route available.")
  const seldovia = plan.trip==="Seldovia ferry" || plan.trip==="Seldovia water taxi"
  const town = plan.route==="Seldovia town transfer"
  if (plan.trip && plan.route && plan.route!=="Landing only" && seldovia!==town)
    problems.push("Route and destination do not match. Check both endpoints.")
  if (plan.route===routes[0] && plan.landing?.trim().toLowerCase()!==plan.pickup?.trim().toLowerCase())
    problems.push("Different landings need a reviewed connection.")
  const {ready,depart,ashore,start,opens,closes,home,deadline} = dates
  const {lead,duration,buffer,advance} = durations
  if (depart>=ashore || ashore>start || start>opens || opens>closes || closes>=home)
    problems.push("Check the order of sailing, shore time, pickup window and arrival.")
  function margin(label,latest,planned) {
    if (!Number.isFinite(latest) || !Number.isFinite(planned)) return
    const spare = (latest-planned)/minute
    lines.push(label+" · "+alaskaClock.format(latest)+" · "+
      (spare<0 ? "short by "+(-spare) : "spare "+spare)+" min")
    if (spare<0) problems.push(label+" missed. Reconfirm with the operator.")
  }
  margin("Homer check-in by",depart-lead,ready)
  const report = opens-Math.max(30*minute,advance)
  margin("Leave for pickup by",report-buffer-duration,start)
  if (Number.isFinite(report)) lines.push("At pickup by "+alaskaClock.format(report))
  margin("Back in Homer by",deadline,home)
  if (overnight(plan)) lines.push("Overnight · retain both dates and operator instructions offline.")
  return {fits:!problems.length,problems,lines}
}

export function bayText(plan) {
  const {fits,problems,lines} = assess(plan)
  const text = [fits ? "Entered times fit · recheck before departure" : "Hold · unresolved transfer",
    "Checked "+alaskaClock.format(Date.now()),...problems,...lines,"Timing only. No route clearance, availability or booking.",
    "No phone service or replacement pickup assumed. Keep the latest copy offline."]
  for (const [title,rows] of groups) {
    text.push("",title+" · Alaska time")
    for (const [key,label,type] of rows) {
      if (!relevant(key,plan)) continue
      const value = plan[key]
      text.push(label+" · "+(type==="checkbox" ? (value ? "Yes" : "No") : value || "Unknown"))
    }
  }
  return text.join("\n")
}

export function mountBay(panel,download) {
  const form = panel.querySelector("form")
  const output = panel.querySelector("output")
  for (const [title,rows] of groups) {
    const section = document.createElement("fieldset")
    const legend = document.createElement("legend")
    legend.textContent = title
    section.append(legend)
    fields(section,rows,{outbound:"Unconfirmed",inbound:"Unconfirmed"})
    panel.querySelector(".transfers").append(section)
  }
  const inputs = [...form.querySelectorAll("[data-key]")]
  const read = () => Object.fromEntries(inputs.map(f=>[f.dataset.key,f.type==="checkbox" ? f.checked : f.value]))
  function change(event) {
    output.hidden = true
    output.textContent = ""
    if (event?.target.dataset.key==="trip") {
      for (const key of ["outbound","inbound"]) form.querySelector("[data-key="+key+"]").value = "Unconfirmed"
    }
    const plan = read()
    for (const input of inputs) {
      const key = input.dataset.key
      input.parentElement.hidden = !relevant(key,plan)
      if (input.type==="checkbox" && key!=="tram" && !["path","service","conditions","stay"].includes(event?.target.dataset.key))
        input.checked = false
      if (key==="tram" && input.parentElement.hidden) input.checked = false
    }
  }
  form.oninput = change
  function show() {
    const text = bayText(read())
    output.textContent = text
    output.hidden = false
    output.focus()
    return text
  }
  form.onsubmit = event=>{event.preventDefault();show()}
  panel.querySelector(".copy").onclick = () => {
    const text = show()
    const date = read().depart.slice(0,10)
    const label = text.startsWith("Hold") ? "hold" : "plan"
    download(new Blob([text],{type:"text/plain;charset=utf-8"}),"kenai-bay-"+label+"-"+(date || "undated")+".txt")
  }
  change()
  panel.hidden = false
  if (location.hash==="#bay") panel.open = true
}
