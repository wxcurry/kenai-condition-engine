import assert from "node:assert/strict"
import {randomBytes,timingSafeEqual} from "node:crypto"
import test from "node:test"
import publisher from "../cloudflare/publish.mjs"
import {digest} from "../src/contract.mjs"

test("publisher confirms only a current, matching and intact value without returning its data",async t=>{
  // Workers provides this constant-time operation directly on Web Crypto.
  Object.defineProperty(crypto.subtle,"timingSafeEqual",{configurable:true,value:timingSafeEqual})
  t.after(()=>delete crypto.subtle.timingSafeEqual)
  const value = "approved release"
  const sha256 = await digest(new TextEncoder().encode(value))
  const metadata = {deadline:Date.now()/1000+120,sha256}
  let current = {value,metadata}, reads = 0
  const env = {
    UPLOAD_URL:"https://publisher.invalid/current",
    PUBLISH_TOKEN:randomBytes(32).toString("hex"),
    RELEASES:{async getWithMetadata(key){reads++;assert.equal(key,"current");return current}}
  }
  async function verify(status,expected=sha256,token=env.PUBLISH_TOKEN) {
    const result = await publisher.fetch(new Request(env.UPLOAD_URL,{
      method:"HEAD",headers:{"Authorization":"Bearer "+token,"If-Match":'"'+expected+'"'}
    }),env)
    assert.equal(result.status,status)
    assert.equal(result.headers.get("Cache-Control"),"no-store")
    assert.equal(await result.text(),"")
  }
  await verify(403,sha256,"")
  await verify(400,"bad")
  assert.equal(reads,0)
  await verify(204)
  await verify(412,"0".repeat(64))
  current = {value:value+" ",metadata}
  await verify(503)
  current = {value,metadata:{...metadata,deadline:0}}
  await verify(503)
  current = {value,metadata:{sha256}}
  await verify(503)
  current = {value:null,metadata:null}
  await verify(503)
})
