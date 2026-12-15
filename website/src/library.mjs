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
    (find("#water").value ? find("#water").selectedOptions[0].text : "Unresolved")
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
        if (typeof row.text !== "string" || !Array.isArray(row.readings) ||
            !row.readings.every(value=>typeof value==="string")) throw Error()
        title.textContent = "Fishing · " + row.date + " · Saved " + savedTime(row.saved)
        if (!(Date.now() < Date.parse(row.expires))) title.textContent += " · Expired readings"
        const copy = document.createElement("pre")
        copy.textContent = row.text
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
