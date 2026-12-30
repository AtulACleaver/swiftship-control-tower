const expectedDigest = "e6bd7238d302a89755cd9d181e96498ad73c36bf7ff11b39e0a07f7d79c8a8d1"

Deno.serve(async request => {
  const token = request.headers.get("Authorization") || ""
  const bytes = new TextEncoder().encode(token.replace(/^Bearer /, ""))
  const hash = await crypto.subtle.digest("SHA-256", bytes)
  const digest = Array.from(new Uint8Array(hash), byte => byte.toString(16).padStart(2, "0")).join("")
  if (digest !== expectedDigest) return new Response(null, { status: 401 })

  const { workspace, record_id, correction, audit, decision } = await request.json()
  if (!/^[0-9a-f-]{36}$/.test(workspace)) return new Response(null, { status: 400 })

  const url = new URL("/rest/v1/replays", Deno.env.get("SUPABASE_URL"))
  const key = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!
  const headers = {
    apikey: key,
    Authorization: "Bearer " + key,
    "Content-Type": "application/json"
  }
  if (audit) {
    url.pathname = "/rest/v1/exception_actions"
    if (decision) {
      const body = JSON.stringify({ ...decision, workspace })
      const saved = await fetch(url, { method: "POST", headers, body })
      if (saved.status === 409) return new Response(null, { status: 409 })
      if (!saved.ok) return new Response(null, { status: 502 })
    }
    url.searchParams.set("workspace", "eq." + workspace)
    url.searchParams.set("select", "order_id,kind,source_id,version,action,previous_status,note,cents,outcome,amount_cents,created_at")
    url.searchParams.set("order", "created_at.desc,version.desc")
    const events = await fetch(url, { headers })
    if (!events.ok) return new Response(null, { status: 502 })
    return Response.json(await events.json())
  }
  if (record_id) {
    const body = JSON.stringify({ workspace, record_id, correction })
    const saved = await fetch(url, { method: "POST", headers, body })
    if (saved.status === 409) return new Response(null, { status: 409 })
    if (!saved.ok) return new Response(null, { status: 502 })
  }
  url.searchParams.set("workspace", "eq." + workspace)
  url.searchParams.set("select", "record_id,correction,replayed_at")
  url.searchParams.set("order", "replayed_at.desc")
  const rows = await fetch(url, { headers })
  if (!rows.ok) return new Response(null, { status: 502 })
  return Response.json(await rows.json())
})


