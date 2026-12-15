// This Worker has no HTTP route, storage bindings or access to the planner login.
const endpoint = "https://api.github.com/repos/wxcurry/kenai-condition-engine/actions/workflows/publish-planner.yml/dispatches"

export default {
  async scheduled(event, env) {
    if (event.cron !== "29 * * * *") throw new Error("Unexpected planner schedule")
    const token = env.PLANNER_DISPATCH_TOKEN
    if (!token?.startsWith("github_pat_")) throw new Error("Missing fine-grained dispatch token")

    // A timeout can follow a successful dispatch. Do not repeat the write.
    const response = await fetch(endpoint, {
      method: "POST",
      // Workers returns the redirect itself in manual mode. Only HTTP 200 is accepted.
      redirect: "manual",
      signal: AbortSignal.timeout(15000),
      headers: {
        "User-Agent": "kenai-scout-scheduler",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2026-03-10",
        "Content-Type": "application/json",
        "Authorization": "Bearer " + token
      },
      body: JSON.stringify({ref:"main",inputs:{cloudflare_hourly:true}})
    })
    if (response.status !== 200) throw new Error("Planner dispatch HTTP " + response.status)
    const {workflow_run_id} = await response.json()
    if (!Number.isSafeInteger(workflow_run_id) || workflow_run_id <= 0) {
      throw new Error("Missing planner run ID")
    }
  }
}
