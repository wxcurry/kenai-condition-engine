import {brief, readings, changes, shareURL} from "./brief.mjs"

const find = selector => document.querySelector(selector)
const prefix = "kenai.example.v1."
const message = find("#message")
let current

function snapshot() {
  const place = current.data.places.find(p => p.id === find("#place").value)
  const links = [...document.querySelectorAll("aside a, #cards a")].map(a => a.textContent + " " + a.href)
  return brief(current, place, links) + "\nWater to recheck · " +
    (find("#water").value ? find("#water").selectedOptions[0].text : "Unresolved")
}

function offlineFile() {
  return new Blob([snapshot()], {type:"text/plain;charset=utf-8"})
}

export function updateBrief(record) {
  current = record
  find("#link").hidden = true
  find("#reference").textContent = record.scenario + " · " + record.release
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
  root.replaceChildren()
  try {
    for (const key of Object.keys(localStorage).filter(key => key.startsWith(prefix)).sort().reverse()) {
      const item = document.createElement("details")
      const title = document.createElement("summary")
      item.append(title)
      try {
        const row = JSON.parse(localStorage.getItem(key))
        if (typeof row.text !== "string" || !Array.isArray(row.readings)) throw Error()
        title.textContent = "Synthetic · " + row.date + " · " + row.scenario + " · Saved " + row.saved
        const copy = document.createElement("pre")
        copy.textContent = row.text
        const diff = document.createElement("p")
        if (current) {
          const changed = changes(row.readings, readings(current.data))
          diff.textContent = "Compared with open " + current.scenario + " example · " +
            (row.release === current.release ? "Same release" : "Different release") +
            " · " + (changed.join(" / ") || "Station readings unchanged")
        } else diff.textContent = "No verified comparison available."
        item.append(diff, copy)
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
      text:snapshot(), date:current.trip.start, scenario:current.scenario, saved,
      release:current.release, readings:readings(current.data)
    }))
    library()
    message.textContent = "Saved a synthetic copy in this browser."
  } catch { message.textContent = "Save failed. Check browser storage or download a brief." }
}
find("#share").onclick = () => {
  find("#link").hidden = false
  const input = find("#link input")
  input.value = shareURL(location.href, current.trip, current.scenario)
  input.select()
}
find("#download").onclick = () => {
  const anchor = document.createElement("a")
  anchor.download = "kenai-example-" + current.trip.start + ".txt"
  anchor.href = URL.createObjectURL(offlineFile())
  anchor.click()
  setTimeout(() => URL.revokeObjectURL(anchor.href), 10000)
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
