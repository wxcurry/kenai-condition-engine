import assert from "node:assert/strict"
import {readFile} from "node:fs/promises"
import test from "node:test"
import scheduler from "../cloudflare/scheduler.mjs"

const config = JSON.parse(await readFile(new URL("../cloudflare/scheduler.jsonc",import.meta.url)))
const event = {cron:config.triggers.crons[0]}
const env = {PLANNER_DISPATCH_TOKEN:"github_pat_" + crypto.randomUUID()}

test("a route-free hourly trigger can only dispatch the main planner workflow",async t=>{
  assert.equal(config.workers_dev,false)
  assert.equal(config.preview_urls,false)
  assert.equal(config.routes,undefined)
  assert.equal(scheduler.fetch,undefined)
  assert.deepEqual(config.triggers.crons,["29 * * * *"])
  const send = t.mock.method(globalThis,"fetch",async (url,request)=>{
    assert.equal(url,"https://api.github.com/repos/wxcurry/kenai-condition-engine/actions/workflows/publish-planner.yml/dispatches")
    assert.equal(request.method,"POST")
    assert.equal(new Request(url,request).redirect,"manual")
    assert.ok(request.headers.Authorization==="Bearer "+env.PLANNER_DISPATCH_TOKEN)
    assert.equal(request.headers["X-GitHub-Api-Version"],"2026-03-10")
    assert.deepEqual(JSON.parse(request.body),{ref:"main",inputs:{cloudflare_hourly:true}})
    return Response.json({workflow_run_id:42})
  })
  await assert.rejects(scheduler.scheduled(event,{}),/fine-grained/)
  await assert.rejects(scheduler.scheduled({cron:"* * * * *"},env),/schedule/)
  assert.equal(send.mock.callCount(),0)
  await scheduler.scheduled(event,env)
  assert.equal(send.mock.callCount(),1)
})

test("a rejected or ambiguous dispatch fails without retries or logging response data",async t=>{
  const send = t.mock.method(globalThis,"fetch",async ()=>assert.fail("Unexpected retry"))
  const statuses = [301,302,307,308,401,403,422,429,503,204,200]
  for (const status of statuses) {
    send.mock.mockImplementationOnce(async ()=>status===200
      ? Response.json({workflow_run_id:null})
      : new Response(null,{status}))
    await assert.rejects(scheduler.scheduled(event,env),status===200 ? /run ID/ : new RegExp("HTTP "+status))
  }
  assert.equal(send.mock.callCount(),statuses.length)
})
