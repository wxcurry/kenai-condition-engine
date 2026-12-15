// The installed worker is the offline reader. No trip or feed enters Cache Storage.
const root = new URL(self.registration.scope)
self.addEventListener("fetch", event => {
  const request = event.request
  const url = new URL(request.url)
  if (request.mode !== "navigate" || request.method !== "GET" || url.origin !== root.origin ||
      ![root.pathname, root.pathname + "index.html"].includes(url.pathname)) return
  event.respondWith(fetch(request).catch(() => new Response(`<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Saved trips · Kenai Peninsula</title>
<style>body{max-width:46rem;margin:auto;padding:5%;font:17px/1.5 system-ui;color:#123c39}
pre{white-space:pre-wrap;overflow-wrap:anywhere;font:inherit}button,summary{padding:12px;font:inherit}</style>
<main><h1>Saved trips · Offline</h1>
<p>Saved itineraries and dated fishing briefs only. No live weather, access or fishing checks. Reconnect and refresh before planning.</p>
<a href="">Retry online</a>
<p id="status" role="status">No saved copies available.</p><div id="list"></div></main>
<script>
try {
  const list = document.querySelector("#list")
  const status = document.querySelector("#status")
  for (const key of Object.keys(localStorage).filter(k => k.startsWith("kenai.fishing.v1.")).sort().reverse()) {
    const row = document.createElement("details")
    const title = document.createElement("summary")
    const body = document.createElement("pre")
    const remove = document.createElement("button")
    try {
      const copy = JSON.parse(localStorage.getItem(key))
      if (typeof copy.text !== "string") throw Error()
      title.textContent = (copy.kind==="charter-v1" ? "Charter · " : "Fishing · ") + copy.date + " · Saved " + copy.saved
      if (copy.kind!=="charter-v1" && !(Date.now() < Date.parse(copy.expires))) title.textContent += " · Expired readings"
      if (copy.backupId) {
        if (!(Date.now()<copy.backupExpires)) title.textContent += " · Expired backup"
        const age = Math.floor((Date.now()-Date.parse(copy.saved))/60000)
        title.textContent += " · Backup saved " + (age >= 0 ? age + " min ago" : "at unknown time") +
          " · Reconnect to check closures"
      }
      body.textContent = copy.text
    } catch { title.textContent = "Unreadable copy" }
    remove.textContent = "Delete local copy"
    remove.onclick = () => {
      try {
        localStorage.removeItem(key)
        row.remove()
        status.textContent = list.childElementCount ? "Local copy deleted." : "No saved copies available."
      } catch { status.textContent = "Unable to delete this copy." }
    }
    row.append(title, body, remove)
    list.append(row)
  }
  if (list.childElementCount) status.textContent = ""
} catch { document.querySelector("#status").textContent = "Browser storage unavailable." }
</script>`, {headers:{"Content-Type":"text/html; charset=utf-8","Cache-Control":"no-store"}})))
})
