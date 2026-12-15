import {fields} from "./transfer-fields.mjs"
import {element} from "./pilot.mjs"
import {independent,lockDay,compareDay,revisionText,tideReference} from "./day-plan.mjs"

const panel = document.querySelector("#dayPlan")
const find = selector=>panel.querySelector(selector)
const original = find("fieldset")
const choices = find(".choices")
const result = find(".dayResult")
const get = (group,key)=>group.querySelector("[data-key="+key+"]")
const read = group=>Object.fromEntries([...group.querySelectorAll("[data-key]")].map(
  f=>[f.dataset.key,f.type==="checkbox" ? f.checked : f.value]))
const cancellation = [
  ["lost","Canceled booking"],["dependent","Dependent transfers to remove or none"],
  ["reason","Disruption",["Weather","Closure","Transport","Operator cancellation","Other"]],
  ["excluded","Affected listing, if known",[]],
  ["sunk","Nonrefundable · $","number"],["refund","Possible refund · $","number"],
  ["confirmed","I or the provider confirmed cancellation","checkbox"]
]
fields(original,[
  ["mode","Plan",["Resident","Visitor","My trip was canceled"]],["town","Current town",[]],
  ["interest","Preferred activity",[]],["transport","Transport",["No car","Car available"]],
  ["start","Available from · Alaska","datetime-local"],["next","Next booking or return point"],
  ["end","Must be there by","datetime-local"],["budget","Remaining party budget · $","number"],
  ["access","Step-free required","checkbox"],["family","Family or climbing restrictions","checkbox"],
  ...cancellation
],{})
const town = get(original,"town")
const mode = get(original,"mode")
let catalog = [], plan, tide, expiry, validThrough
const drafts = new Map()

function updateTide() {
  const box = find(".shore")
  const events = tideReference(town.value,tide,expiry,Date.now())
  box.replaceChildren(element("strong","Shore photography and beach visits"))
  if (events.length) box.append(element("p","Kenai City Pier · NOAA predictions today"),...events.map(line=>element("p",line)))
  else box.append(element("p","No applicable station events here. Use the port references below."))
  box.append(element("p","Changing water levels affect the shoreline in photographs. Check manager rules, closures and daylight. Predictions cannot establish a crossing or collecting permission."))
}
export function setPier(pier,expires) {
  tide = pier
  expiry = expires
  updateTide()
}
function options(select,rows,first) {
  const old = select.value
  select.replaceChildren(new Option(first,""),...rows.map(([label,id])=>new Option(label,id)))
  if (rows.some(([,id])=>id===old)) select.value = old
}
const local = ()=>catalog.filter(i=>i.hub===town.value && i.level==="Verified")
function settings() {
  const cancel = mode.value==="My trip was canceled"
  for (const [key] of cancellation) get(original,key).parentElement.hidden = !cancel
  const items = local()
  options(get(original,"interest"),[...new Set(items.map(i=>i.category))].sort().map(v=>[v,v]),"Any")
  options(get(original,"excluded"),[["Outside directory","outside"],...items.map(i=>[i.name,i.id])],"Choose affected listing")
  find(".hint").textContent = mode.value==="Resident" ?
    "Allow for parking and a return drive. Check access before leaving. Live space and crowd estimates are unavailable." :
    "Include check-in, luggage and all transfers. For a split party, check each group separately."
  updateTide()
  indoorIdea()
}
function indoorIdea() {
  const area = find(".indoorIdea")
  if (!plan && mode.value==="My trip was canceled") { area.replaceChildren(); return }
  const idea = local().find(item=>item.indoor && (!plan || independent(plan,item)))
  area.replaceChildren()
  if (!idea) return
  const source = element("a","Indoor idea · "+idea.name+" at "+idea.place+" ↗")
  source.href = idea.source
  source.target = "_blank"
  source.rel = "noopener noreferrer"
  area.append(source,element("p","Confirm opening and an independent approach before changing plans."))
}
function clearResult() {
  result.replaceChildren()
  validThrough = null
}
function undo() {
  plan = null
  drafts.clear()
  original.disabled = false
  indoorIdea()
  find(".before").textContent = ""
  find(".revision").hidden = true
  find(".lock").hidden = false
  choices.replaceChildren()
  clearResult()
}
export function setCatalog(items) {
  if (plan) {
    undo()
    result.textContent = "Directory changed. Review your original entries and check again."
  }
  catalog = items
  options(town,[...new Set(items.map(i=>i.hub))].sort().map(v=>[v,v]),"Choose town")
  settings()
}
function add(item) {
  if (drafts.has(item.id)) return drafts.get(item.id).group.scrollIntoView()
  const group = element("fieldset")
  group.append(element("legend",item.name+" · "+item.place))
  const source = element("a","Check with "+item.publisher+" ↗")
  source.href = item.source
  source.target = "_blank"
  source.rel = "noopener noreferrer"
  group.append(source,element("p",item.detail))
  const checks = [
    ["opens","Earliest confirmed visit","datetime-local"],["closes","Must finish by","datetime-local"],
    ["out","Travel there · max min","number"],["visit","Full visit · min","number"],
    ["back","Travel to commitment · max min","number"],["cost","Total extra party cost · $","number"],
    ["service","Opening, exceptions and any reservations confirmed","checkbox"],
    ["travel","Both transfers and return pickup confirmed with buffers","checkbox"],
    ["conditions","Access, closures, weather, daylight and any tide limits checked","checkbox"]
  ]
  if (plan.canceled) checks.push(["independent","Different activity, unaffected by the disruption, including routes and weather","checkbox"])
  if (plan.transport==="No car") checks.push(["noCar","Both legs work without a car","checkbox"])
  if (plan.access) checks.push(["access","Step-free throughout","checkbox"])
  if (plan.family) checks.push(["family","Age and climbing requirements met for everyone","checkbox"])
  fields(group,checks,{})
  const remove = element("button","Remove")
  remove.type = "button"
  remove.onclick = ()=>{ drafts.delete(item.id); group.remove(); clearResult() }
  group.append(remove)
  group.oninput = event=>{
    clearResult()
    if (event.target.type!=="checkbox")
      for (const box of group.querySelectorAll("[type=checkbox]")) box.checked = false
  }
  drafts.set(item.id,{item,group})
  choices.append(group)
  clearResult()
  get(group,"opens").focus()
}
function lock() {
  clearResult()
  try { plan = lockDay(read(original),Date.now(),catalog) }
  catch (error) { result.textContent = error.message; return }
  original.disabled = true
  indoorIdea()
  find(".before").textContent = plan.before
  find(".lock").hidden = true
  find(".revision").hidden = false
  const available = local().filter(i=>independent(plan,i))
  available.sort((a,b)=>Number(b.category===plan.interest)-Number(a.category===plan.interest))
  const picker = find(".candidate")
  options(picker,available.map(i=>[i.name+" · "+i.place+(i.indoor ? " · Indoor" : ""),i.id]),"Choose an idea")
  find(".addIdea").onclick = ()=>{
    const item = available.find(i=>i.id===picker.value)
    if (item) add(item)
  }
  find(".ideas").textContent = available.length ?
    "Check one or more ideas. Directory details do not confirm availability." :
    "No independent listing here. Check another town or contact your operator. No verified local desk available."
}
function evaluate() {
  clearResult()
  const now = Date.now()
  const {options,problems,expires} = compareDay(plan,[...drafts.values()].map(({item,group})=>({item,checks:read(group)})),now)
  if (!options.length) result.append(element("p","No verified fit. Check another visit or ask the operator. Use the source links above."))
  for (const issue of problems) result.append(element("p",issue))
  for (const option of options) {
    const text = revisionText(plan,option,now)
    const box = element("article")
    const print = element("button","Print revised plan")
    print.type = "button"
    print.onclick = ()=>{
      if (Date.now()>=validThrough) return expire()
      const target = document.querySelector("#printout")
      const previous = target.textContent
      target.textContent = text
      try { window.print() } finally { target.textContent = previous }
    }
    box.append(element("pre",text),print)
    result.append(box)
  }
  validThrough = options.length ? expires : null
  result.focus()
}
function expire() {
  if (validThrough && Date.now()>=validThrough) {
    clearResult()
    result.textContent = "Time has moved on. Recheck the remaining window."
  }
  updateTide()
}
original.oninput = event=>{
  clearResult()
  if (event.target.dataset.key!=="confirmed") get(original,"confirmed").checked = false
}
town.onchange = mode.onchange = settings
find(".lock").onclick = lock
find(".undo").onclick = undo
find(".compare").onclick = evaluate
setInterval(expire,15000)
window.addEventListener("pageshow",expire)
document.addEventListener("visibilitychange",expire)
panel.hidden = false
if (["#today","#dayPlan"].includes(location.hash)) panel.open = true
