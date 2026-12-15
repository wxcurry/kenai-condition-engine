// Run against the isolated local Worker, never the full planner.
const assert = require("node:assert/strict")
const {chromium} = require("playwright")
const origin = "http://127.0.0.1:18796"
const password = require("node:fs").readFileSync(0,"utf8").trim()
async function run() {
  assert.ok(password.length>=32)
  const browser = await chromium.launch({channel:"chrome",args:["--mute-audio"]})
  try {
    const page = await browser.newPage({viewport:{width:320,height:740},
      httpCredentials:{origin,username:"scout",password}})
    page.setDefaultTimeout(10000)
    const errors = []
    page.on("pageerror",e=>errors.push(e.name))
    await page.addInitScript(()=>localStorage.setItem("kenai.fishing.v1.legacy",
      JSON.stringify({text:"Legacy private brief",kind:"charter-v1"})))
    await page.goto(origin+"/?destination=Homer#saved")
    await page.locator("#cards article").first().waitFor()
    assert.equal(await page.locator("#cards article").count(),2)
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true)
    assert.doesNotMatch(await page.locator("body").innerText(),/Legacy private brief|Homer/)
    assert.equal(await page.evaluate(async()=> (await navigator.serviceWorker.getRegistrations()).length),0)
    for (const path of ["/economics","/economics.html","/offline.js","/src/library.mjs",
      "/api/v1/activities","/api/v1/vacation","/api/v1/backup","/api/v1/fishing","/scope.json"]) {
      const response = await page.request.get(origin+path)
      assert.equal(response.status(),404,path)
    }
    for (const [name,v] of Object.entries({departure:"12:00",deadline:"16:00",
        minimum:"90",budget:"30",travel40:"80",cost40:"25",travel41:"110",cost41:"34"}))
      await page.fill('[name="'+name+'"]',v)
    await page.click("form button")
    assert.match(await page.innerText("#results"),/160 minutes/)
    assert.match(await page.innerText("#results"),/Blocked/)
    await page.click("#refresh")
    await page.locator("#cards article").first().waitFor()
    assert.equal(await page.locator("#results article").count(),0)
    await page.route("**/api/v1/refresh",route=>route.fulfill({status:200,
      contentType:"application/json",body:"{}",headers:{"X-Kenai-SHA256":"0".repeat(64)}}))
    await page.click("#refresh")
    await page.waitForFunction(()=>document.querySelector("#status").textContent.includes("unavailable"))
    assert.equal(await page.locator("#cards article").count(),0)
    await page.unroute("**/api/v1/refresh")
    await page.click("#refresh")
    await page.locator("#cards article").first().waitFor()
    await page.context().setOffline(true)
    await page.click("#refresh")
    await page.waitForFunction(()=>document.querySelector("#status").textContent.includes("unavailable"))
    assert.equal(await page.locator("#cards article").count(),0)
    assert.equal(await page.locator("form").isVisible(),false)
    assert.deepEqual(errors,[])
    console.log("Fishing-only routes, old saves, 320px comparison, hard limits and outage passed")
  } finally { await browser.close() }
}
run().catch(e=>{console.error(e.message);process.exitCode=1})
