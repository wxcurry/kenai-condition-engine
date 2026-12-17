// This Worker has no user-facing routes, collection credentials or access to local archives.
import {check, digest, validUntil, validatePublished} from "../src/contract.mjs"

function fields(value, keys) {
  check(Object.keys(value).sort().join(" ") === keys.split(" ").sort().join(" "))
}

export function validatePair(pair, now) {
  fields(pair,"release issued deadline readings series")
  const body = validatePublished(pair.readings,now)
  fields(body,"release schema_version data planning context delta" +
    (Object.hasOwn(body,"official") ? " official" : ""))
  fields(body.data,"schema_version mode issued_at expires_at alaska_date stations places notice_count unresolved_orders rule_check decision ranking catch_prediction")
  fields(body.context,"schema_version mode issued_at expires_at release_id priority_notices alerts warnings emergency_orders unresolved_orders reviewed_notices orders_url waters point_checks sources access_references decision")
  fields(body.planning,"schema_version mode issued_at expires_at release_id alaska_date history_checks methods decision conditions calendar presets vacation_example")
  check(pair.release===body.release && Math.trunc(pair.issued*1000)===Date.parse(body.data.issued_at) &&
    Math.trunc(pair.deadline*1000)===validUntil(body) && pair.deadline-pair.issued<=21600)
  fields(pair.series,"40 41")
  for (const rows of Object.values(pair.series)) {
    check(Object.keys(rows).length<=1461)
    for (const [day,count] of Object.entries(rows)) {
      check(/^\d{4}-\d\d-\d\d$/.test(day) && new Date(day).toISOString().slice(0,10)===day &&
        body.planning.calendar.prior_years.includes(Number(day.slice(0,4))) &&
        (count===null || (Number.isSafeInteger(count) && count>=0)))
    }
  }
}

function reply(status) {
  return new Response(null,{status,headers:{"Cache-Control":"no-store"}})
}

export default {
  async fetch(request,env) {
    if (!["PUT","HEAD"].includes(request.method) || request.url!==env.UPLOAD_URL) return reply(404)
    const secret = env.PUBLISH_TOKEN
    const sent = new TextEncoder().encode(request.headers.get("Authorization") || "")
    const expected = new TextEncoder().encode("Bearer "+secret)
    if (!secret || secret.length<40 || sent.length!==expected.length ||
        !crypto.subtle.timingSafeEqual(sent,expected)) return reply(403)
    // Confirm propagation without exposing the release or the pilot login to the caller.
    if (request.method==="HEAD") {
      const wanted = request.headers.get("If-Match") || ""
      if (!/^"[0-9a-f]{64}"$/.test(wanted)) return reply(400)
      const {value,metadata} = await env.RELEASES.getWithMetadata("current")
      if (!value || !Number.isFinite(metadata?.deadline) || metadata.deadline*1000<=Date.now()) return reply(503)
      const actual = await digest(new TextEncoder().encode(value))
      if (metadata.sha256!==actual) return reply(503)
      return reply(wanted==='"'+actual+'"' ? 204 : 412)
    }
    const size = Number(request.headers.get("Content-Length"))
    if (!(size>0 && size<=2000000)) return reply(413)
    const raw = await request.text()
    let pair
    const now = Date.now()
    try {
      pair = JSON.parse(raw)
      validatePair(pair,now)
      check(pair.deadline*1000>now+65000)
    } catch {
      return reply(422)
    }
    // One serialized GitHub job is the only writer. Keep a compatible previous issue
    // for operator review. Never fall back to it automatically.
    const current = await env.RELEASES.getWithMetadata("current")
    const hash = await digest(new TextEncoder().encode(raw))
    if (current.value) {
      if (current.metadata?.sha256===hash && current.value===raw) return reply(204)
      if (!current.metadata?.issued || current.metadata.issued>=pair.issued) return reply(409)
      if (current.metadata.deadline*1000>now+65000 &&
          current.metadata.sha256===await digest(new TextEncoder().encode(current.value))) {
        await env.RELEASES.put("previous",current.value,{
          metadata:current.metadata,expiration:Math.ceil(current.metadata.deadline)
        })
      }
    }
    const metadata = {issued:pair.issued,deadline:pair.deadline,sha256:hash}
    await env.RELEASES.put("current",raw,{metadata,expiration:Math.ceil(pair.deadline)})
    return reply(204)
  }
}
