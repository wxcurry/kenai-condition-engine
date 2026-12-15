const {chromium} = require("playwright")
const assert = require("node:assert/strict")

const {createHash} = require("node:crypto")
const base = new URL(process.argv[2] || "http://127.0.0.1:8766/")
assert.ok(["127.0.0.1","localhost"].includes(base.hostname))
const readings = "**/api/v1/readings"
const submit = "#plan [type=submit]"

async function checkWindows(page,record) {
  const year = Number(record.data.alaska_date.slice(0,4)) + 1
  const form = page.locator("#windows")
  const start = await page.locator("#dates [name=start]").inputValue()
  await page.locator("#vacation > summary").click()
  await form.locator("[name=start]").fill(year+"-07-13")
  await form.locator("[name=end]").fill(year+"-07-19")
  await form.locator("[name=length_days]").fill("3")
  await form.locator("[name=minimum_count]").fill("10000")
  await form.locator("[name=minimum_days]").fill("2")
  await form.locator("summary").click()
  await form.locator("input[type=checkbox]").nth(2).check()
  const done = page.waitForResponse(r=>r.url().endsWith("/api/v1/vacation"))
  await form.locator("button").click()
  const response = await done
  assert.equal(response.status(),200)
  assert.deepEqual(response.request().postDataJSON(),{
    start:year+"-07-13",end:year+"-07-19",length_days:3,minimum_count:10000,
    minimum_days:2,unavailable:[year+"-07-15"]
  })
  const {vacation,release} = await response.json()
  assert.equal(release,record.release)
  const windows = page.locator("#windowResults tbody").first().locator("tr")
  await windows.first().waitFor()
  assert.equal(await windows.count(),5)
  const pair = vacation.windows.filter(w=>w.start===year+"-07-14")
  assert.ok(pair.every(w=>w.available_days===2))
  await windows.nth(1).getByRole("button").press("Enter")
  assert.equal(await windows.nth(1).getByRole("button").getAttribute("aria-pressed"),"true")
  assert.deepEqual(await windows.nth(1).locator("td").allTextContents(),pair.map(w=>
    w.state==="supported" ? w.matched_years+" of "+w.complete_years : w.state.replaceAll("_"," ")))
  for (const [i,prior] of vacation.prior_years.entries()) {
    assert.deepEqual(await page.locator("#yearBreakdown tbody tr").nth(i).locator("td").allTextContents(),
      pair.map(w=>String(w.qualifying_days_by_year[prior] ?? "Missing")))
  }
  assert.equal(await page.locator("#dates [name=start]").inputValue(),start)
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
  await form.locator("[name=minimum_days]").fill("4")
  await form.locator("button").click()
  assert.equal(await page.locator("#windowResults table").count(),0)
  assert.match(await page.locator("#windowStatus").innerText(),/Check the date/)
  await page.locator("#vacation > summary").click()
}

async function checkReopen(page) {
  const entry = page.locator("#library details").first()
  const original = await entry.locator("pre").textContent()
  await page.locator("[name=origin]").selectOption("Anchorage")
  await page.locator("[name=access]").selectOption("")
  await page.locator("[name=deadline]").fill("18:00")
  await page.locator(submit).click()
  await page.locator("#summary").getByText(/Return by 18:00/).waitFor()
  await page.locator("#place").selectOption("soldotna_creek_park")
  await entry.locator("summary").click()
  await entry.getByRole("button",{name:"Reopen in planner"}).press("Enter")
  await page.locator("#reopened").waitFor()
  assert.match(await page.locator("#reopened").innerText(), /latest readings/)
  assert.equal(await page.locator("[name=origin]").inputValue(), "Soldotna")
  assert.equal(await page.locator("[name=access]").inputValue(), "Step-free route")
  assert.equal(await page.locator("[name=deadline]").inputValue(), "14:30")
  assert.equal(await page.locator("#water").inputValue(), "area_b")
  assert.doesNotMatch(page.url(), /area_b|russian|Soldotna|access|deadline|departure|travel|cost|budget/)
  assert.equal(await entry.locator("pre").textContent(), original)
  assert.equal(await page.locator("#library details").count(), 1)
  await page.reload()
  await page.locator("#waters h3").getByText("Russian River Confluence").waitFor()
  assert.equal(await page.locator("#water").inputValue(),"area_b")
  await page.goBack()
  await page.locator("#summary").getByText(/Return by 18:00/).waitFor()
  assert.equal(await page.locator("#place").inputValue(),"soldotna_creek_park")
  await page.goForward()
  await page.locator("#summary").getByText(/Return by 14:30/).waitFor()
  assert.equal(await page.locator("#water").inputValue(),"area_b")
}

async function checkAlaskaTime(page) {
  await page.goto(base.href)
  await page.locator("#cards article").first().waitFor()
  await page.locator("#drive summary").click()
  await page.locator("[name=hours]").fill("6")
  await page.locator("[name=departure]").fill("00:00")
  await page.locator("[name=deadline]").fill("04:00")
  await page.locator("[name=travel]").fill("60")
  for (const [day,minutes] of [["2026-03-08",120],["2026-11-01",240]]) {
    await page.locator("#dates summary").click()
    await page.locator("#dates [name=start]").fill(day)
    await page.locator("#applyDates").click()
    await page.locator(submit).click()
    await page.locator("#summary").getByText(minutes+" minutes left",{exact:false}).waitFor()
    assert.ok((await page.locator("#printout").textContent()).includes(minutes+" minutes left"))
  }
  await page.locator("[name=deadline]").fill("01:30")
  await page.locator(submit).click()
  await page.locator("#summary").getByText(/different return time/).waitFor()
  assert.doesNotMatch(await page.locator("#printout").textContent(), /minutes left/)
}

async function checkTripHistory(page) {
  const response = await page.request.get(new URL("/api/v1/readings",base).href)
  const {planning:{calendar}} = await response.json()
  const date = (Number(calendar.alaska_date.slice(0,4))+1)+"-07-15"
  await page.goto(base.href+"?start="+date)
  await page.locator("#tabs").getByText("History").click()
  assert.ok((await page.locator("#tabText").innerText()).includes(date))
  for (const station of calendar.stations) {
    const expected = station.days.find(d=>d.day.endsWith("-07-15")).history
    const card = page.locator("#rivers a[href='#station-"+station.station_id+"']")
    if (expected?.median != null) {
      const text = "Median "+expected.median.toLocaleString("en-US")+" fish"
      assert.ok((await card.innerText()).includes(text))
      assert.ok((await page.locator("#printout").textContent()).includes(text))
    } else assert.doesNotMatch(await card.innerText(),/Median/)
  }
  await page.locator("#tabText a").click()
  assert.equal(await page.locator("#windows [name=start]").inputValue(),date)
  await page.locator("#windows [name=minimum_count]").fill("10000")
  await page.locator("#windows summary").click()
  await page.locator("#bookings input").check()
  await page.locator(submit).click()
  await page.locator("#cards article").first().waitFor()
  assert.equal(await page.locator("#windows [name=minimum_count]").inputValue(),"10000")
  assert.ok(await page.locator("#bookings input").isChecked())
}

async function checkRecovery(page) {
  await page.goto(base.href)
  await page.locator("#save").click()
  await page.evaluate(() => {
    const key = Object.keys(localStorage).find(k=>k.startsWith("kenai.fishing.v1."))
    const row = JSON.parse(localStorage.getItem(key))
    const {plan} = row
    localStorage.setItem("kenai.example.v1.summer",JSON.stringify(row))
    for (const [scenario,change] of Object.entries({
      legacy:undefined, retired:{...plan,water:"retired"},
      invalid:{...plan,trip:{...plan.trip,access:"invalid",hours:"50"}}
    })) localStorage.setItem(key + scenario,JSON.stringify({...row,plan:change,date:scenario,expires:"2000-01-01T00:00:00Z"}))
  })
  await page.reload()
  await page.locator("#cards article").first().waitFor()
  const entry = name => page.locator("#library details").filter({
    has:page.locator("summary",{hasText:"· " + name + " ·"})
  })
  for (const name of ["legacy","retired","invalid"]) {
    const item = entry(name)
    await item.locator("summary").click()
    assert.match(await item.locator("summary").innerText(),/Expired readings/)
    assert.match(await item.locator("pre").innerText(),/DATED FISHING BRIEF/)
    if (name !== "invalid") assert.equal(await item.getByText("Reopen in planner").count(),0)
  }
  const url = page.url()
  await entry("invalid").getByText("Reopen in planner").click()
  await page.locator("#message").getByText(/incompatible/).waitFor()
  assert.equal(page.url(),url)
  assert.equal(await page.locator("[name=hours]").inputValue(),"4")
  const live = page.locator("#library details").filter({has:page.locator("summary",{hasText:/Fishing · [0-9]/})})
  await live.locator("summary").click()
  await page.route(readings,route=>route.fulfill({body:"{}"}))
  await live.getByText("Reopen in planner").click()
  await page.locator("#retry").waitFor()
  assert.equal(await page.locator("#reopened").isVisible(),false)
  assert.equal(await page.locator("#library pre").count(),4)
  assert.equal(await page.locator("#cards article").count(),0)
  await page.unroute(readings)
  await page.locator("#retry").click()
  await page.locator("#cards article").first().waitFor()
  assert.match(await live.locator("pre").textContent(),/DATED FISHING BRIEF/)
}

async function check(page) {
  page.setDefaultTimeout(8000)
  const requests = []
  page.on("request", r=>requests.push(r.url()))
  const loaded = page.waitForResponse(r=>r.url().endsWith("/api/v1/readings"), {timeout:120000})
  await page.goto(base.href+"?example=summer")
  const record = await (await loaded).json()
  const {data,planning} = record
  assert.equal(data.mode,"local_research")
  await page.locator("#cards article").first().waitFor()
  assert.equal(await page.locator("#scenario").count(),0)
  assert.equal(await page.locator("#dates [name=start]").inputValue(),data.alaska_date)
  assert.match(await page.locator("#expiry").innerText(),/AK[DS]T/)
  for (const [i,s] of data.stations.entries()) {
    const card = page.locator("#cards article").nth(i)
    const stage = planning.conditions.stages.find(g=>g.station_id===s.station_id)
    const text = await card.innerText()
    assert.ok(text.includes(s.river) && text.includes(stage.gauge_id))
    if (stage.state==="observed") assert.ok(text.includes(stage.feet+" ft"))
    if (s.observation) assert.ok(text.includes(s.observation.day) && text.includes(s.observation.daily_count+" fish"))
    else assert.doesNotMatch(await card.locator("strong").innerText(),/^[0-9]+ fish/)
    assert.equal(await card.locator("a[href^='https://waterdata.usgs.gov/']").count(),1)
  }
  assert.equal(await page.locator("#cards a[href^='https://www.adfg.alaska.gov/']").count(),2)
  for (const order of record.context.unresolved_orders ?? []) {
    assert.ok((await page.locator("#alerts").innerText()).includes(order.title))
  }
  if (await page.locator("#urgent").isVisible()) {
    await page.locator("#urgent").click()
    assert.equal(await page.evaluate(() => document.activeElement.id), "alerts")
  }
  await checkWindows(page,record)
  await page.locator("#dates summary").click()
  await page.locator("#applyDates").click()
  assert.equal(await page.locator("#dates").evaluate(node => node.open), false)
  await page.locator("#tabs").getByText("Observed").click()
  assert.match(await page.locator("#tabText").innerText(),/Station observations/)
  await page.locator("#tabs").getByText("History").click()
  assert.match(await page.locator("#tabText").innerText(), /Historical passage/)
  await page.locator("#tabs").getByText("Forecast").click()
  assert.match(await page.locator("#tabText").innerText(), /Forecast unavailable/)
  await page.locator("[data-idea=Hiking]").click()
  assert.equal(await page.locator("#idea h2").innerText(), "Hiking")
  await page.locator("#idea button").click()
  await page.locator("nav a[href='#explore']").click()
  assert.equal(await page.locator("nav [aria-current]").getAttribute("href"), "#explore")
  await page.locator("#facilities summary").click()
  assert.equal(await page.locator("#map button").count(),10)
  await page.locator("#legend [data-pin=izaak_walton]").press("Enter")
  assert.equal(await page.locator("#water option").count(),3)
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
  await page.locator("#feed").focus()
  await page.keyboard.press("Tab")
  assert.equal(await page.evaluate(() => document.activeElement.hash), "#today")
  await page.locator("[name=origin]").selectOption("Soldotna")
  await page.locator("#drive summary").click()
  await page.locator("#preset").selectOption("2")
  await page.locator("[name=departure]").fill("12:00")
  await page.locator("[name=travel]").fill("30")
  await page.locator("[name=deadline]").fill("14:30")
  await page.locator(submit).click()
  await page.locator("#summary").getByText(/90 minutes left/).waitFor()
  assert.doesNotMatch(page.url(), /departure|travel/)
  await page.locator("#cards a[href='#station-41']").click()
  assert.ok(await page.locator("#station-41").evaluate(node => node.open))
  await page.locator("[name=destination]").selectOption("41")
  await page.locator("[name=deadline]").fill("14:30")
  await page.locator("[name=access]").selectOption("Step-free route")
  await page.locator("#dates summary").click()
  await page.locator("#dates [name=start]").fill("2026-07-17")
  await page.locator("#dates [name=end]").fill("2026-07-16")
  assert.equal(await page.locator("#plan form").evaluate(form => form.checkValidity()), false)
  await page.locator("#dates [name=end]").fill("2026-07-18")
  await page.locator(submit).press("Enter")
  await page.locator("#summary").getByText(/No confirmed match/).waitFor()
  assert.equal(await page.evaluate(() => document.activeElement.id), "heading")
  assert.doesNotMatch(page.url(), /deadline|access|origin/)
  await page.getByRole("link", {name:"Access",exact:true}).click()
  assert.equal(await page.evaluate(() => document.activeElement.id), "access")
  await page.reload()
  await page.locator("#summary").getByText(/Return by 14:30/).waitFor()
  await page.locator("[name=deadline]").fill("16:00")
  await page.locator(submit).click()
  await page.locator("#summary").getByText(/Return by 16:00/).waitFor()
  await page.goBack()
  await page.locator("#summary").getByText(/Return by 14:30/).waitFor()
  await page.locator("#place").selectOption("russian_river_confluence")
  assert.equal(await page.locator("#waters p").count(), 4)
  assert.equal(await page.locator("#water").inputValue(), "")
  await page.locator("#water").selectOption("area_b")
  await page.locator("#share").click()
  assert.doesNotMatch(await page.locator("#link input").inputValue(), /origin|access|deadline/)
  await page.locator("#save").click()
  await page.locator("#library summary").click()
  assert.match(await page.locator("#library pre").textContent(), /Russian River Confluence/)
  assert.ok((await page.locator("#library pre").textContent()).includes(record.release))
  const downloaded = page.waitForEvent("download")
  await page.locator("#download").click()
  const file = await downloaded
  assert.match(require("node:fs").readFileSync(await file.path(),"utf8"), /DATED FISHING BRIEF/)
  await page.emulateMedia({media:"print"})
  assert.ok(await page.locator("#printout").isVisible())
  await page.emulateMedia({media:"screen"})
  await checkReopen(page)
  await page.evaluate(() => {
    Storage.prototype.setItem = () => { throw new DOMException("Storage full", "QuotaExceededError") }
  })
  await page.locator("#save").click()
  await page.getByText(/Save failed/).waitFor()
  assert.equal(await page.locator("#library pre").count(), 1)
  await page.route(readings, route=>route.fulfill({status:200,contentType:"application/json",body:"{}"}))
  await page.reload()
  await page.locator("#retry").waitFor()
  assert.equal(await page.locator("#alerts").textContent(), "")
  assert.equal(await page.locator("#urgent").isVisible(), false)
  assert.equal(await page.locator("#tabs button:disabled").count(), 3)
  assert.equal(await page.locator("#cards article").count(), 0)
  assert.equal(await page.locator("#library pre").count(), 1)
  await page.unroute(readings)
  for (const mutate of [
    o=>{ o.data.mode = "synthetic" },
    o=>{ o.context.release_id="0".repeat(64) },
    o=>{ o.planning.conditions.stages[0].source="other" },
    o=>{ o.data.expires_at=o.data.issued_at }
  ]) {
    const invalid = structuredClone(record)
    mutate(invalid)
    const body = JSON.stringify(invalid)
    await page.route(readings, route=>route.fulfill({contentType:"application/json", body,
      headers:{"X-Kenai-SHA256":createHash("sha256").update(body).digest("hex")}}))
    await page.locator("#retry").click()
    await page.locator("#retry").waitFor()
    assert.equal(await page.locator("#cards article").count(),0)
    await page.unroute(readings)
  }
  await page.locator("#retry").click()
  await page.locator("#cards article").first().waitFor()
  let resume, started
  const paused = new Promise(resolve => {started = resolve})
  const pending = new Promise(resolve => {resume = resolve})
  await page.route(readings,async route=>{started(); await pending; await route.continue()},{times:1})
  await page.locator(submit).click()
  await paused
  await page.locator("[name=destination]").selectOption("40")
  const response = page.waitForResponse(r=>r.url().endsWith("/api/v1/readings"))
  resume()
  await response
  await page.locator("#status").getByText(/Trip changed/).waitFor()
  assert.equal(await page.locator("#cards article").count(),0)
  await page.locator(submit).click()
  await page.locator("#cards article").first().waitFor()
  assert.ok(requests.every(u=>!u.includes("/fixtures/") && !u.includes("practice.json") && !u.includes("pins.mjs")))
  await page.locator("#save").click()
  assert.equal(await page.locator("#library pre").count(), 2)
  await page.locator("#offline").click()
  await page.getByText(/Offline reader ready/).waitFor()
  await page.reload()
  await page.context().setOffline(true)
  await page.reload()
  await page.getByText(/Saved trips · Offline/).first().waitFor()
  await page.locator("summary").first().click()
  assert.match(await page.locator("pre").first().textContent(), /DATED FISHING BRIEF/)
  await page.locator("button").first().click()
  await page.locator("summary").click()
  assert.match(await page.locator("pre").textContent(), /DATED FISHING BRIEF/)
  await page.locator("button").click()
  assert.equal(await page.locator("details").count(), 0)
  await page.context().setOffline(false)
}

async function main() {
  const browser = await chromium.launch({channel:"chrome", args:["--mute-audio"]})
  try {
    for (const width of [320, 390, 768, 1440]) {
      const page = await browser.newPage({viewport:{width,height:850}})
      await check(page)
      await page.close()
      console.log("Passed at", width)
    }
    const recovery = await browser.newPage({viewport:{width:390,height:850},timezoneId:"Asia/Tokyo"})
    recovery.setDefaultTimeout(4000)
    await checkTripHistory(recovery)
    console.log("Trip-date history and booking recovery passed")
    await checkAlaskaTime(recovery)
    console.log("Alaska time from another timezone passed")
    await checkRecovery(recovery)
    await recovery.close()
    console.log("Saved trip recovery passed")
  } finally {
    await browser.close()
  }
}
main().catch(error => { console.error(error); process.exitCode = 1 })
