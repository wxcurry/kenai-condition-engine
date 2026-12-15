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
