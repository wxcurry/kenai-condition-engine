import {readEvidence} from "./contract.mjs"

const menu = document.querySelector("select")
const cards = document.querySelector("#cards")
const status = document.querySelector("#status")
let revision = 0

async function load() {
  const request = ++revision
  cards.replaceChildren()
  status.textContent = "Checking example…"
  const path = "./fixtures/" + menu.value + "/"
  try {
    const [manifest, evidence] = await Promise.all(
      ["manifest.json","evidence.json"].map(file => fetch(path + file, {cache:"no-store"})))
    if (!manifest.ok || !evidence.ok) throw new Error()
    const data = await readEvidence(await manifest.json(), await evidence.arrayBuffer(), menu.value)
    if (request !== revision) return
    for (const row of data.stations) {
      const card = document.createElement("article")
      const labels = [
        ["small", row.reach.toUpperCase()],
        ["h2", row.river],
        ["strong", row.observation ? row.observation.daily_count + " fish" :
          ({off_season:"Outside monitoring season", failed:"Source check failed"}[row.state] ?? "Unavailable")],
        ["p", row.observation?.day ?? "No count available"]
      ]
      for (const [tag, text] of labels) {
        const line = document.createElement(tag)
        line.textContent = text
        card.append(line)
      }
      cards.append(card)
    }
    status.textContent = "Verified example · " + data.places.length + " locations · Rules and current access unverified"
  } catch {
    if (request !== revision) return
    cards.replaceChildren()
    status.textContent = "Example unavailable. Check the files and local server."
  }
}
menu.addEventListener("change", load)
load()
