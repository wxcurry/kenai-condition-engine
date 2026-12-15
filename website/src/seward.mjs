import {alaskaInstant} from "./trip.mjs"

const minute = 60000
const clock = new Intl.DateTimeFormat("en-GB",{timeZone:"America/Anchorage",hour:"2-digit",minute:"2-digit"})
function at(time) {
  const value = clock.format(time)
  // A derived deadline may land in the repeated hour even with unambiguous inputs.
  if (clock.format(time-3600000)===value || clock.format(time+3600000)===value)
    return new Intl.DateTimeFormat("en-GB",{timeZone:"America/Anchorage",hour:"2-digit",
      minute:"2-digit",timeZoneName:"shortOffset"}).format(time)
  return value
}
const money = cents => "$"+(cents/100).toFixed(2)
const modes = ["Walk","City shuttle","Glacier shuttle","Taxi","Private car","Operator transfer"]
function requireValue(ok,message) {
  if (!ok) throw new Error(message)
}
function minutes(raw,label,minimum=0) {
  requireValue(/^\d{1,4}$/.test(raw) && +raw>=minimum && +raw<=1440,"Check minutes for "+label+".")
  return Number(raw)
}
function cents(raw) {
  requireValue(/^\d{1,7}(\.\d{1,2})?$/.test(raw),"Enter each party cost in dollars, including zero.")
  return Math.round(Number(raw)*100)
}

// Each excursion starts and finishes at the same transfer point. Only an explicit
// return to that point permits chaining two independently confirmed services.
export function solve(day,stops) {
  const time = value => {
    const instant = alaskaInstant(day.date,value)
    requireValue(instant!==null,"Check Alaska dates and times. Avoid skipped or repeated hours.")
    return instant
  }
  const leg = (row,key) => {
    const mode = row[key]
    requireValue(modes.includes(mode),"Choose each transfer mode.")
    requireValue(!day.noCar || mode!=="Private car","Private car conflicts with no-car travel.")
    const ride = minutes(row[key+"Ride"],mode,1)
    const wait = minutes(row[key+"Wait"],mode,mode.includes("shuttle") ? 1 : 0)
    return (ride+wait)*minute
  }
  const start = time(day.ready)
  const train = time(day.train)
  const checkin = train-minutes(day.lead,"train check-in",1)*minute
  const buffer = minutes(day.buffer,"contingency")*minute
  const final = leg(day,"final")
  const collect = day.bags==="Store" ? minutes(day.collect,"bag collection",1)*minute : 0
  const close = collect ? time(day.close) : Infinity
  const cutoff = Math.min(checkin-final-buffer,close)-collect
  const fixed = cents(day.fixed)
  const budget = day.budget ? cents(day.budget) : Infinity
  requireValue(day.hub?.trim() && day.source?.trim(),"Identify the transfer point and rail or transfer source.")
  requireValue(["None","Carry","Store"].includes(day.bags),"Choose a luggage plan.")
  requireValue(day.bags==="None" || day.bagOK,"Confirm baggage acceptance and any storage arrangements.")
  requireValue(!day.access || day.step,"Confirm step-free access through the depot and final transfer.")
  requireValue(day.confirm,"Verify the rail booking and final transfer for this date.")
  requireValue(start<=cutoff,"Even a direct trip misses the collection or rail deadline. Arrange an earlier transfer.")
  requireValue(fixed<=budget,"The fixed costs already exceed your budget.")
  requireValue(stops.length>0 && stops.length<=4,"Enter one to four outings.")
  const options = stops.map((row,index)=>{
    const name = row.name?.trim() || "Outing "+(index+1)
    try {
      requireValue(row.name?.trim() && row.source?.trim(),"Enter the outing and source.")
      const out = leg(row,"out"), back = leg(row,"back")
      const report = time(row.report)
      const early = time(row.early), late = time(row.late)
      requireValue(report<early && early<=late && late<=train,"Check the meeting and return window.")
      const depart = report-out
      requireValue(depart>=start,"Too late to reach check-in. Allow "+(out/minute)+" minutes before "+row.report+".")
      const returnBy = cutoff-back
      requireValue(returnBy>=report,"The return transfer alone leaves no visit time.")
      const slack = (returnBy-late)/minute
      const timing = "Leave by "+at(depart)+" · outing must finish by "+at(returnBy)
      requireValue(slack>=0,timing+" · short by "+(-slack)+" min. Check an earlier return or a town visit.")
      requireValue(!day.access || row.step,"Confirm step-free access both ways and at the activity.")
      requireValue(day.bags!=="Carry" || row.bagOK,"Confirm bags on both transfers and at the activity.")
      requireValue(row.confirm,"Confirm both directions, waits and the visit for this date.")
      const cost = cents(row.cost)
      requireValue(cost+fixed<=budget,"Over budget.")
      return {name,index,depart,finish:late+back,cost,slack,back,
        description:name+" · "+row.out+" ("+(out/minute)+" min) by "+at(depart)+" for "+at(report)+
          " · finish "+at(early)+"–"+at(late)+" · "+row.back+" ("+(back/minute)+" min) to "+day.hub+" by "+at(late+back)+
          " · "+money(cost)+" · "+row.source}
    } catch (error) {
      return {name,index,problem:name+" · "+error.message}
    }
  })
  const routes = []
  // At most four stops, so enumerate every chronological subset without moving bookings.
  function visit(i,selected,ready,total) {
    if (i===options.length) {
      if (!selected.length) return
      const slack = Math.min((cutoff-ready)/minute,...selected.map((opt,j)=>
        (opt.depart-(j ? selected[j-1].finish : start))/minute))
      const lines = selected.map((opt,j)=>{
        const latest = (selected[j+1]?.depart ?? cutoff)-opt.back
        return opt.description+" · finish by "+at(latest)
      })
      routes.push({lines,total,slack,count:selected.length})
      return
    }
    const opt = options[i]
    if (!stops[i].locked) visit(i+1,selected,ready,total)
    if (!opt.problem && ready<=opt.depart && total+opt.cost<=budget)
      visit(i+1,[...selected,opt],opt.finish,total+opt.cost)
  }
  visit(0,[],start,fixed)
  routes.sort((a,b)=>day.priority==="Lowest cost" ? a.total-b.total || b.slack-a.slack :
    day.priority==="Most spare time" ? b.slack-a.slack || a.total-b.total :
      b.count-a.count || b.slack-a.slack || a.total-b.total)
  const summary = [day.date+" · Alaska time","Return to "+day.hub+" by "+at(cutoff),
    ...(collect ? ["Collect bags by "+at(cutoff+collect)] : []),
    day.final+" ("+(final/minute)+" min) by "+at(checkin-final-buffer)+" · rail check-in by "+at(checkin)+
    " · train "+at(train)+" · "+day.buffer+" min contingency · "+money(fixed)+" fixed · "+day.source]
  return {routes,summary,problems:options.filter(o=>o.problem).map(o=>o.problem)}
}

const transfer = (key,title) => [
  [key,title,modes],[key+"Ride",title+" · max travel min","number"],
  [key+"Wait",title+" · max wait min","number"]
]
const common = [
  ["date","Alaska travel date","date"],["hub","Shared meeting point or bag storage"],
  ["ready","Ready here after arrival and bag drop","time"],["train","Last booked train","time"],
  ["lead","Rail check-in lead · min","number"],["buffer","Extra contingency · min","number"],
  ...transfer("final","To depot"),["fixed","Rail, storage and final transfer · $","number"],
  ["budget","Party budget · $ (optional)","number"],["source","Rail and transfer sources"],
  ["bags","Luggage",["None","Carry","Store"]],["collect","Time to collect bags · min","number"],
  ["close","Storage closes","time"],["priority","Prefer",["Most stops","Most spare time","Lowest cost"]],
  ["noCar","No private car","checkbox"],["access","Need step-free access","checkbox"],
  ["bagOK","Bags accepted on rail and final transfer. Storage and hours confirmed if used.","checkbox"],
  ["step","Step-free final route and boarding confirmed","checkbox"],
  ["confirm","Rail booking, pickup, service date, exceptions and maximum wait checked","checkbox"]
]
const outing = [
  ["name","Visit and meeting location"],["report","Be there by · include check-in","time"],
  ["early","Earliest finish","time"],["late","Latest finish","time"],
  ...transfer("out","Outbound"),...transfer("back","Return"),
  ["cost","Visit and both transfers · $","number"],["source","Operator and route sources"],
  ["locked","Required booking · enter times first, then lock them in every plan","checkbox"],
  ["step","Step-free route and visit checked","checkbox"],
  ["bagOK","Carry-on bags accepted throughout","checkbox"],
  ["confirm","Visit, stops, dates, exceptions, reservations and maximum waits confirmed both ways","checkbox"]
]

function mount(panel) {
  const form = panel.querySelector("form")
  const list = panel.querySelector(".excursions")
  const result = panel.querySelector("output")
  const undo = panel.querySelector(".undo")
  const add = panel.querySelector(".add")
  const values = group => Object.fromEntries([...group.querySelectorAll("input,select")].map(
    field=>[field.dataset.key,field.type==="checkbox" ? field.checked : field.value]))
  let previous
  function fields(group,definitions,data) {
    const grid = document.createElement("div")
    grid.className = "fields"
    for (const [key,title,type] of definitions) {
      const label = document.createElement("label")
      const input = document.createElement(Array.isArray(type) ? "select" : "input")
      if (Array.isArray(type)) {
        input.add(new Option("Choose…",""))
        for (const value of type) input.add(new Option(value,value))
      } else input.type = type || "text"
      input.dataset.key = key
      if (type==="checkbox") {
        label.className = "attach"
        input.checked = Boolean(data[key])
        label.append(input,title)
      } else {
        if (type==="number") {
          input.min = 0
          input.step = title.includes("$") ? "0.01" : "1"
        }
        input.value = data[key] ?? ""
        label.append(title,input)
      }
      grid.append(label)
    }
    group.append(grid)
  }
  const base = form.querySelector("fieldset")
  fields(base,common,{noCar:true,priority:"Most stops"})
  function visibility() {
    const {bags,access} = values(base)
    for (const name of ["collect","close","step","bagOK"]) {
      for (const field of form.querySelectorAll('[data-key="'+name+'"]')) {
        const show = name==="step" ? access : name==="bagOK" ?
          bags==="Carry" || (bags==="Store" && base.contains(field)) : bags==="Store"
        field.parentElement.hidden = !show
        field.disabled = !show
      }
    }
  }
  function invalidate() {
    result.textContent = ""
    result.hidden = true
  }
  function protectTimes(group) {
    const lock = group.querySelector("[data-key=locked]")
    const times = [...group.querySelectorAll("input[type=time]")]
    lock.disabled = times.some(field=>!field.value)
    for (const field of times) field.readOnly = lock.checked
    group.lastElementChild.disabled = lock.checked || list.children.length===1
  }
  function draw(rows,focus) {
    invalidate()
    list.replaceChildren()
    rows.forEach((row,index)=>{
      const group = document.createElement("fieldset")
      const legend = document.createElement("legend")
      legend.textContent = "Outing "+(index+1)
      group.append(legend)
      fields(group,outing,row)
      for (const [text,step] of [["Move earlier",-1],["Move later",1],["Remove",0]]) {
        const button = document.createElement("button")
        button.type = "button"
        button.textContent = text
        button.disabled = step ? !rows[index+step] : rows.length===1 || row.locked
        button.onclick = () => {
          const next = snapshot()
          const [entry] = next.splice(index,1)
          if (step) next.splice(index+step,0,entry)
          draw(next,Math.min(index+step,next.length-1))
        }
        group.append(button)
      }
      list.append(group)
    })
    for (const group of list.children) protectTimes(group)
    add.disabled = rows.length>=4
    undo.disabled = !previous
    visibility()
    if (focus!==undefined) list.children[focus].querySelector("input").focus()
  }
  function snapshot() {
    previous = [...list.children].map(values)
    return previous.slice()
  }
  add.onclick = () => {
    const rows = snapshot()
    draw([...rows,{}],rows.length)
  }
  undo.onclick = () => {
    const rows = previous
    previous = null
    draw(rows,0)
  }
  form.oninput = event => {
    invalidate()
    previous = null
    undo.disabled = true
    const field = event.target
    if (list.contains(field)) protectTimes(field.closest("fieldset"))
    if (!["confirm","step","bagOK","locked","priority","budget"].includes(field.dataset.key)) {
      const scope = base.contains(field) ? form : field.closest("fieldset")
      for (const input of scope.querySelectorAll('[data-key=confirm],[data-key=step],[data-key=bagOK]'))
        input.checked = false
    }
    visibility()
  }
  form.onsubmit = event => {
    event.preventDefault()
    result.hidden = false
    try {
      const {summary,routes,problems} = solve(values(base),[...list.children].map(values))
      const lines = [routes.length ? "Fits the entered times" : "No plan fits · check required stops, order and budget",
        ...summary,...problems]
      for (const [index,route] of routes.entries()) {
        lines.push("",(index===0 ? "First choice" : "Option "+(index+1))+" · "+money(route.total)+
          " · "+route.slack+" min minimum spare time"+(route.slack<15 ? " · Tight connection" : ""),...route.lines)
      }
      result.textContent = lines.join("\n")
    } catch (error) {
      result.textContent = error.message
    }
    result.focus()
  }
  draw([{}])
  panel.hidden = false
  if (location.hash==="#seward") panel.open = true
}

if (typeof document!=="undefined") mount(document.querySelector("#seward"))
