const {chromium} = require("playwright")
const assert = require("node:assert/strict")

async function check(page) {
  page.setDefaultTimeout(4000)
  await page.goto(process.argv[2] || "http://127.0.0.1:8766")
  const menu = page.getByRole("combobox", {name:"Example", exact:true})
  for (const [scenario, expected] of [
    ["summer", ["150 fish","0 fish"]],
    ["winter", ["Outside monitoring season","Outside monitoring season"]],
    ["outage", ["150 fish","Source check failed"]]
  ]) {
    await menu.selectOption(scenario)
    await page.getByText(expected[1], {exact:true}).first().waitFor()
    assert.deepEqual(await page.locator("#cards strong").allTextContents(), expected)
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
  }
  await menu.selectOption("summer")
  await page.locator("#cards article").first().waitFor()
  assert.equal(await page.locator("#cards a[href^='https://www.adfg.alaska.gov/']").count(), 2)
  await menu.focus()
  await page.keyboard.press("Tab")
  assert.equal(await page.evaluate(() => document.activeElement.name), "destination")
  await page.locator("[name=destination]").selectOption("41")
  await page.locator("[name=deadline]").fill("14:30")
  await page.locator("[name=access]").selectOption("Step-free route")
  await page.locator("[name=end]").fill("2026-07-16")
  assert.equal(await page.locator("form").evaluate(form => form.checkValidity()), false)
  await page.locator("[name=end]").fill("2026-07-18")
  await page.locator("button").press("Enter")
  await page.getByText(/No confirmed match/).waitFor()
  assert.equal(await page.evaluate(() => document.activeElement.id), "heading")
  assert.doesNotMatch(page.url(), /deadline|access|origin/)
  await page.getByRole("link", {name:"Access",exact:true}).click()
  assert.equal(await page.evaluate(() => document.activeElement.id), "access")
  await page.reload()
  await page.getByText(/Return by 14:30/).waitFor()
  await page.locator("[name=deadline]").fill("16:00")
  await page.locator("button").click()
  await page.getByText(/Return by 16:00/).waitFor()
  await page.goBack()
  await page.getByText(/Return by 14:30/).waitFor()
  await menu.selectOption("winter")
  await page.getByText(/No trip-specific/).waitFor()
  assert.equal(await page.locator("[name=start]").inputValue(), "2026-07-17")
  await page.route("**/summer/evidence.json", route => route.fulfill({body:"{}"}))
  await menu.selectOption("summer")
  await page.getByText(/Example unavailable/).waitFor()
  assert.equal(await page.locator("#cards article").count(), 0)
}

async function main() {
  const browser = await chromium.launch({channel:"chrome", args:["--mute-audio"]})
  try {
    for (const width of [320, 768, 1440]) {
      const page = await browser.newPage({viewport:{width,height:850}})
      await check(page)
      await page.close()
      console.log("Passed at", width)
    }
  } finally {
    await browser.close()
  }
}
main().catch(error => { console.error(error); process.exitCode = 1 })
