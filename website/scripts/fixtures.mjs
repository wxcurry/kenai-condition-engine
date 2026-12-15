// Test-only reader. The live server does not serve this file or the fixtures.
import {pins} from "../src/pins.mjs"
import {check,checkEvidence,decode,digest,validate} from "../src/contract.mjs"

export async function readEvidence(manifest, bytes, scenario, trusted = pins) {
  const fail = () => { throw new Error("Unverified example. Load a complete Phase 1 fixture.") }
  if (manifest?.schema_version !== "1.0.0" || manifest.mode !== "synthetic" ||
      manifest.policy !== "peninsula-phase0-v1" || manifest.file !== "evidence.json" ||
      !/^[a-f0-9]{64}$/.test(manifest.release_id) || manifest.bytes !== bytes.byteLength) fail()
  const metadata = new TextEncoder().encode(JSON.stringify(manifest))
  if (!Object.hasOwn(trusted, scenario) || trusted[scenario] !== await digest(metadata) ||
      manifest.sha256 !== await digest(bytes)) fail()
  const body = JSON.parse(new TextDecoder("utf-8", {fatal:true}).decode(bytes))
  check(body.mode === manifest.mode && body.schema_version === manifest.schema_version &&
    Date.parse(body.issued_at) === Date.parse(manifest.issued_at) &&
    Date.parse(body.expires_at) === Date.parse(manifest.expires_at))
  return checkEvidence(body)
}

export const scenarios = ["summer","winter","outage","advisory"]
const shards = ["evidence","context","planning"]
const schemas = [...shards,"changes","trip-request","trip-decision","vacation-request",
  "vacation-comparison","practice-log"].map(key => key + ".schema.json")
const deltaFile = "summer-to-advisory.json"
const expected = [...schemas,deltaFile,...scenarios.flatMap(key =>
  ["manifest",...shards].map(name => key + "/" + name + ".json"))]

export async function readPilot(scenario, fetchBytes, trusted = pins, all = false) {
  check(scenarios.includes(scenario))
  const raw = await fetchBytes("pilot.json")
  check(await digest(raw) === trusted.index)
  const index = decode(raw)
  check(index.mode === "synthetic" && index.schema_version === "1.0.0" &&
    Object.keys(index.files).length === expected.length && expected.every(f => Object.hasOwn(index.files,f)))
  async function file(path) {
    const bytes = await fetchBytes(path)
    const entry = index.files[path]
    check(entry.bytes === bytes.byteLength && entry.sha256 === await digest(bytes))
    return bytes
  }
  if (all) await Promise.all(schemas.map(async path => {
    const schema = decode(await file(path))
    check(schema.type === "object" && schema.properties && schema.title)
  }))
  const folder = scenario + "/"
  const manifest = decode(await file(folder + "manifest.json"))
  check(trusted[scenario] === await digest(new TextEncoder().encode(JSON.stringify(manifest))))
  const [bytes,context,planning] = await Promise.all(shards.map(async key => {
    const descriptor = key === "evidence" ? manifest : manifest[key]
    check(descriptor.file === key + ".json" && descriptor.schema_version === "1.0.0")
    const raw = await file(folder + descriptor.file)
    check(descriptor.bytes === raw.byteLength && descriptor.sha256 === index.files[folder+descriptor.file].sha256)
    return key === "evidence" ? raw : decode(raw)
  }))
  const data = await readEvidence(manifest,bytes,scenario,trusted)
  validate(data,context,planning,manifest)
  let delta = null
  if (scenario === "advisory") {
    delta = decode(await file(deltaFile))
    const prior = decode(await file("summer/manifest.json"))
    check(delta.mode === "synthetic" && delta.schema_version === "1.0.0" &&
      delta.previous_release_id === prior.release_id && delta.release_id === manifest.release_id &&
      Date.parse(delta.expires_at) === Date.parse(data.expires_at) &&
      Date.parse(delta.previous_expires_at) === Date.parse(prior.expires_at) &&
      Date.parse(delta.issued_at) === Date.parse(data.issued_at) &&
      Date.parse(delta.previous_issued_at) === Date.parse(prior.issued_at))
  }
  return {data, context, planning, delta, release:manifest.release_id, scenario}
}
