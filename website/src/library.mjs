import {mountBay} from "./bay.mjs"
import {groups,itinerary,itineraryText} from "./itinerary.mjs"
import {backupLines} from "./backup.mjs"
import {reminder} from "./trip.mjs"
import {brief, knownSelection, readings, reviewChanges, savedDifference, savedTime, shareURL} from "./brief.mjs"

const find = selector => document.querySelector(selector)
const prefix = "kenai.fishing.v1."
const message = find("#message")
let current

function snapshot() {
  const place = current.data.places.find(p => p.id === find("#place").value)
  const links = [...document.querySelectorAll("aside a, #cards a[href^=https], #checks a, #arrival a[href^=https], #tide a")].map(a => a.textContent + " " + a.href)
  return brief(current, place, links) + "\nWater to recheck · " +
    (find("#water").value ? find("#water").selectedOptions[0].text : "Unresolved") +
    (current.backup===undefined ? "" : "\n\nDated backup check · Reopen online to verify closures and access.\n" +
    [...backupLines(current.backup),...current.backup?.alternative?.sources ?? []].join("\n"))
}

function offlineFile() {
  return new Blob([snapshot()], {type:"text/plain;charset=utf-8"})
}

export function updateBrief(record, reopen) {
  if (current?.trip.start !== record.trip.start || current?.trip.departure !== record.trip.departure) {
    find("#recheck").reset()
    find("#recheck p").textContent = ""
    find("#recheck input").max = record.trip.start+"T23:59"
  }
  current = {...record,reopen}
  find("#link").hidden = true
  find("#reference").textContent = [record.release,
    find("#place").value, find("#water").value || "unresolved water",
    "stations 40 and 41 · run 420"].join(" · ")
  find("#copied").textContent = ""
  find("#download").textContent = "Download offline · " + Math.ceil(offlineFile().size/1024) + " KB"
  find("#printout").textContent = snapshot()
  library()
}

function button(text, action) {
  const node = document.createElement("button")
  node.textContent = text
  node.onclick = action
  return node
}

function library() {
  const root = find("#library")
  const expanded = new Set([...root.querySelectorAll("details[open]")].map(node=>node.dataset.key))
  root.replaceChildren()
  try {
    for (const key of Object.keys(localStorage).filter(key => key.startsWith(prefix)).sort().reverse()) {
      const item = document.createElement("details")
      item.dataset.key = key
      item.open = expanded.has(key)
      const title = document.createElement("summary")
      item.append(title)
      try {
        const row = JSON.parse(localStorage.getItem(key))
        if (row.kind==="charter-v1") {
          const text = itineraryText(row.journey,row.weights)
          title.textContent = "Charter · "+row.journey.port+" · "+row.date+" · Saved "+savedTime(row.saved)
          const copy = document.createElement("pre")
          copy.textContent = text
          item.append(button("Edit a copy",()=>openJourney(row)),copy)
        } else {
          if (typeof row.text !== "string" || !Array.isArray(row.readings) ||
              !row.readings.every(value=>typeof value==="string")) throw Error()
          title.textContent = "Fishing · " + row.date + " · Saved " + savedTime(row.saved)
          if (!(Date.now() < Date.parse(row.expires))) title.textContent += " · Expired readings"
          const copy = document.createElement("pre")
          copy.textContent = row.text
          if (row.backupId) title.textContent += Date.now()<row.backupExpires ? " · Recheck backup online" : " · Expired backup"
          const diff = document.createElement("p")
          if (current) {
            diff.textContent = savedDifference(row,current)
            if (current.delta?.previous_release_id === row.release && reviewChanges(row,current).length)
              title.textContent += " · Changes to review"
          } else diff.textContent = "No verified comparison available."
          item.append(diff)
          if (current && row.plan?.version === 1 && knownSelection(row.plan,current.data)) {
            item.append(button("Reopen in planner", () => current.reopen(row)))
          } else if (current) {
            item.append(row.plan ? "Saved location or format unavailable. Recheck the original brief." :
              "Earlier text-only copy. Enter the trip again to edit it.")
          }
          item.append(copy)
        }
      } catch {
        title.textContent = "Unreadable local copy"
      }
      item.append(button("Delete local copy", () => {
        try {
          localStorage.removeItem(key)
          library()
          message.textContent = "Local copy deleted."
        } catch { message.textContent = "Unable to delete this copy." }
      }))
      root.append(item)
    }
    if (!root.childElementCount) root.textContent = "No trips saved in this browser."
  } catch { root.textContent = "Browser storage unavailable. Download a brief instead." }
}

export function clearBrief() {
  current = null
  find("#printout").textContent = ""
  message.textContent = ""
  library()
}

find("#save").onclick = () => {
  const saved = new Date().toISOString()
  try {
    localStorage.setItem(prefix + saved + crypto.randomUUID(), JSON.stringify({
      backupId:current.backup?.alternative?.activity_id, backupExpires:current.backup?.expires,
      text:snapshot(), date:current.trip.start, saved,
      issued:current.data.issued_at, expires:current.expires,
      plan:{version:1,trip:current.trip,place:find("#place").value,water:find("#water").value},
      release:current.release, readings:readings(current.data)
    }))
    library()
    message.textContent = "Saved a dated fishing brief in this browser."
  } catch { message.textContent = "Save failed. Check browser storage or download a brief." }
}
find("#share").onclick = () => {
  find("#link").hidden = false
  const input = find("#link input")
  input.value = shareURL(location.href, current.trip)
  input.select()
}
function download(file,name) {
  const anchor = document.createElement("a")
  anchor.download = name
  anchor.href = URL.createObjectURL(file)
  anchor.click()
  setTimeout(() => URL.revokeObjectURL(anchor.href), 10000)
}
find("#download").onclick = () => download(offlineFile(),"kenai-fishing-" + current.trip.start + ".txt")
find("#recheck").onsubmit = event => {
  event.preventDefault()
  const status = find("#recheck p")
  try {
    const contents = reminder(current.trip,find("#recheck input").value)
    download(new Blob([contents],{type:"text/calendar;charset=utf-8"}),"trip-recheck.ics")
    status.textContent = "Import the file in your calendar and verify the alert time."
  } catch (error) {
    status.textContent = error.message
  }
}
find("#print").onclick = () => window.print()

find("#offline").onclick = async () => {
  try {
    const registration = await navigator.serviceWorker.register("./offline.js", {scope:"./"})
    const worker = registration.active || registration.installing || registration.waiting
    if (worker.state !== "activated") await new Promise((resolve, reject) => {
      worker.onstatechange = () => {
        if (worker.state === "activated") resolve()
        if (worker.state === "redundant") reject()
      }
    })
    message.textContent = "Offline reader ready. Reopen this page to read saved copies without a connection."
  } catch {
    message.textContent = "Offline reader unavailable. Download a text brief instead."
  }
}

find("#copy").onclick = async () => {
  try {
    await navigator.clipboard.writeText(find("#reference").textContent)
    find("#copied").textContent = " Reference copied."
  } catch {
    find("#copied").textContent = " Select the public reference above to copy it manually."
  }
}

const journeyPanel = find("#itinerary")
const journeyForm = journeyPanel.querySelector("form")
const journeyStatus = find("#journeyStatus")
const journeyResult = find("#journeyResult")
const packingForm = find("#packing")
const attach = find("#attachBoxes")
const journeyFields = new Map()
for (const [name,fields] of groups) {
  const section = document.createElement("fieldset")
  const title = document.createElement("legend")
  title.textContent = name
  const grid = document.createElement("div")
  grid.className = "fields"
  for (const [key,label,type] of fields) {
    const node = document.createElement("label")
    node.textContent = label
    const field = document.createElement(Array.isArray(type) ? "select" : "input")
    if (Array.isArray(type)) for (const option of type) field.add(new Option(option,option))
    else {
      field.type = type || "text"
      field.maxLength = 120
      if (type==="number") {field.min="0"; field.max="43200"; field.inputMode="numeric"}
    }
    field.dataset.journey = key
    journeyFields.set(key,field)
    node.append(field)
    grid.append(node)
  }
  section.append(title,grid)
  find("#legs").append(section)
}

function invalidateJourney() {
  journeyResult.hidden = true
  journeyResult.textContent = ""
  journeyStatus.textContent = ""
  const changed = ["Delayed","Rerouted"].includes(journeyFields.get("state").value)
  const revised = journeyFields.get("revised")
  revised.disabled = !changed
  revised.parentElement.hidden = !changed
}

function openJourney(row) {
  journeyForm.reset()
  for (const [key,field] of journeyFields) field.value = row.journey[key] ?? ""
  attach.checked = Boolean(row.weights)
  if (row.weights) {
    for (const field of packingForm.elements) if (field.name) field.value = row.weights[field.name]
    packingForm.requestSubmit()
  }
  invalidateJourney()
  journeyPanel.open = true
  journeyPanel.scrollIntoView()
  journeyPanel.querySelector("summary").focus()
  journeyStatus.textContent = "Editing a copy. Check every time and confirm the booking again."
}

function reviewJourney(action) {
  invalidateJourney()
  if (!journeyForm.reportValidity()) return
  if (attach.checked && !packingForm.checkValidity()) {
    find("#charters").open = true
    packingForm.reportValidity()
    journeyStatus.textContent = "Complete the packing fields above or remove the attachment."
    return
  }
  const journey = {}
  for (const [key,field] of journeyFields) if (!field.disabled) journey[key] = field.value
  const weights = attach.checked ? Object.fromEntries(new FormData(packingForm)) : null
  let text
  try {
    const result = itinerary(journey)
    text = itineraryText(journey,weights,result)
    journeyStatus.textContent = result.status
  }
  catch (error) { journeyStatus.textContent = error.message; return }
  journeyResult.textContent = text
  journeyResult.hidden = false
  const date = journey.checkin.slice(0,10) || "Undated"
  if (action==="save") {
    const saved = new Date().toISOString()
    try {
      localStorage.setItem(prefix+saved+crypto.randomUUID(),
        JSON.stringify({kind:"charter-v1",journey,weights,date,saved,text}))
      library()
      journeyStatus.textContent += " · Itinerary saved on this device. Original copies are unchanged."
    } catch {journeyStatus.textContent = "Could not save. Download a copy instead."}
  } else if (action==="download") {
    download(new Blob([text],{type:"text/plain;charset=utf-8"}),"charter-"+date+".txt")
  } else if (action==="print") {
    const previous = find("#printout").textContent
    find("#printout").textContent = text
    try { window.print() } finally { find("#printout").textContent = previous }
  } else journeyResult.scrollIntoView({block:"nearest"})
}

journeyForm.oninput = invalidateJourney
packingForm.addEventListener("input",()=>{ if (attach.checked) invalidateJourney() })
journeyForm.onsubmit = event=>{event.preventDefault();reviewJourney("check")}
for (const action of ["save","download","print"])
  find("#"+action+"Journey").onclick = ()=>reviewJourney(action)
journeyPanel.hidden = false
if (location.hash==="#itinerary") journeyPanel.open = true
invalidateJourney()

mountBay(find("#bay"),download)
