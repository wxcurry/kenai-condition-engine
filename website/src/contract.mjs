import {pins} from "./pins.mjs"
async function digest(bytes) {
  const hash = await crypto.subtle.digest("SHA-256", bytes)
  return Array.from(new Uint8Array(hash), n => n.toString(16).padStart(2,"0")).join("")
}

// Phase 0 is a closed set of synthetic examples. Live data requires a new review.
export async function readEvidence(manifest, bytes, scenario) {
  const fail = () => { throw new Error("Unverified example. Load a complete Phase 0 fixture.") }
  if (manifest?.schema_version !== "1.0.0" || manifest.mode !== "synthetic" ||
      manifest.policy !== "peninsula-phase0-v1" || manifest.file !== "evidence.json" ||
      !/^[a-f0-9]{64}$/.test(manifest.release_id) || manifest.bytes !== bytes.byteLength) fail()
  const metadata = new TextEncoder().encode(JSON.stringify(manifest))
  if (!Object.hasOwn(pins, scenario) || pins[scenario] !== await digest(metadata) ||
      manifest.sha256 !== await digest(bytes)) fail()
  const body = JSON.parse(new TextDecoder("utf-8", {fatal:true}).decode(bytes))
  if (body.mode !== manifest.mode || body.schema_version !== manifest.schema_version ||
      body.decision !== "information_only" || body.ranking !== null || body.catch_prediction !== null ||
      Date.parse(body.issued_at) !== Date.parse(manifest.issued_at) ||
      Date.parse(body.expires_at) !== Date.parse(manifest.expires_at) ||
      Date.parse(body.issued_at) >= Date.parse(body.expires_at) ||
      !Array.isArray(body.stations) || body.stations.length !== 2) fail()
  for (const [index, s] of body.stations.entries()) {
    if (s.station_id !== ["40","41"][index] || s.run_id !== "420" ||
        !["observed","off_season","unsupported","missing","failed","stale","conflicting","unverified"].includes(s.state)) fail()
    if (s.state === "observed") {
      const o = s.observation
      if (!Number.isSafeInteger(o?.daily_count) || o.daily_count < 0 ||
          !/^\d{4}-\d{2}-\d{2}$/.test(o.day) || o.day > body.alaska_date) fail()
    } else if (s.observation !== null) fail()
  }
  if (!Array.isArray(body.places) || body.places.some(p =>
    p.current_access !== "unknown" || p.fishing_permission !== "not_verified")) fail()
  return body
}
