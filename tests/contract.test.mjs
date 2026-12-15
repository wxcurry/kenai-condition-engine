import assert from "node:assert/strict"
import {readFile} from "node:fs/promises"
import test from "node:test"
import {readEvidence} from "../src/contract.mjs"

async function fixture(name) {
  const path = new URL("../fixtures/" + name + "/", import.meta.url)
  return [JSON.parse(await readFile(new URL("manifest.json", path))),
          await readFile(new URL("evidence.json", path)), name]
}

test("separate dated counters, including zero, and navigation-only facilities", async () => {
  const data = await readEvidence(...await fixture("summer"))
  const [kenai, kasilof] = data.stations
  assert.notEqual(kenai.observation.day, kasilof.observation.day)
  assert.equal(kasilof.observation.daily_count, 0)
  assert.equal(data.places.filter(p => p.kind === "navigation_only").length, 10)
  assert.equal(Object.keys(data.places.find(p => p.id === "izaak_walton").waters).length, 2)
})

test("winter never becomes a zero", async () => {
  const data = await readEvidence(...await fixture("winter"))
  assert.ok(data.stations.every(s => s.state === "off_season" && s.observation === null))
})

test("failed Kasilof source does not blank Kenai", async () => {
  const data = await readEvidence(...await fixture("outage"))
  assert.deepEqual(data.stations.map(s => s.state), ["observed","failed"])
})

test("reject incompatible, mixed, private or damaged examples", async () => {
  const [m, bytes] = await fixture("summer")
  for (const patch of [{mode:"local_research"},{schema_version:"2.0.0"},{file:"../input.json"},
                       {issued_at:"invalid"},{sha256:"0".repeat(64)}]) {
    await assert.rejects(readEvidence({...m,...patch},bytes,"summer"))
  }
  await assert.rejects(readEvidence(m,(await fixture("winter"))[1],"summer"))
  bytes[0] ^= 1
  await assert.rejects(readEvidence(m,bytes,"summer"))
})

test("reject swapped complete pairs and changed release identities", async () => {
  const [m, bytes] = await fixture("summer")
  await assert.rejects(readEvidence(m, bytes, "winter"))
  await assert.rejects(readEvidence({...m, release_id:"0".repeat(64)}, bytes, "summer"))
})
