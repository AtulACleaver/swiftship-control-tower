const byId = id => document.getElementById(id)
const dialog = document.querySelector("dialog")
const kindClass = {
  "SLA breach": "k-sla",
  "Billing overcharge": "k-bill",
  "Orphan or conflict": "k-orphan",
  "Stalled shipment": "k-stall"
}
let report
let selectedStatus = "All"
let page = 0
let request
const pageSize = 10

function clean(value) {
  const node = document.createElement("span")
  node.textContent = value
  return node.innerHTML
}

function options(id, values) {
  const select = byId(id)
  const selected = select.value
  select.length = 1
  for (const value of values) select.add(new Option(value, value))
  if (values.includes(selected)) select.value = selected
}

function when(value, year = false) {
  const options = {day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", timeZone: "UTC"}
  if (year) options.year = "numeric"
  return new Date(value).toLocaleString("en-GB", options)
}

function readable(text) {
  return text.replace(/\d{4}-\d\d-\d\dT[\d:]+(?:Z|\+00:00)/g, value => when(value))
}

function duration(milliseconds) {
  const hours = Math.floor(milliseconds / 3600000)
  if (hours < 1) return "under an hour"
  if (hours < 48) return hours + (hours === 1 ? " hour" : " hours")
  return Math.floor(hours / 24) + " days"
}

function cutoff() {
  return Date.parse(report.snapshot.replace(",", ""))
}

// Lateness follows Part B: active orders only, first delivery against the promise.
function delivery(item) {
  const scan = item.events.filter(event => event.status === "Delivered")
    .sort((a, b) => a.occurred_at.localeCompare(b.occurred_at))[0]
  const end = scan ? Date.parse(scan.occurred_at) : cutoff()
  const overrun = item.order?.status === "Active" ? end - Date.parse(item.order.promised_at) : 0
  return {scan, overrun: Math.max(overrun, 0)}
}

function headline(item) {
  if (item.kind === "SLA breach") {
    const {scan, overrun} = delivery(item)
    return scan ? `Delivered ${duration(overrun)} late` : `${duration(overrun)} overdue, not delivered`
  }
  if (item.kind === "Stalled shipment" && item.events.length) {
    const last = Math.max(...item.events.map(event => Date.parse(event.occurred_at)))
    return "No scan for " + duration(cutoff() - last)
  }
  return readable(item.reason)
}

function toggle(id, value) {
  byId(id).value = byId(id).value === value ? "" : value
  refresh()
}

function stat(id, value, extra, note, pressed) {
  byId(id).innerHTML = `<b>${value}${extra ? `<small>${extra}</small>` : ""}</b><span>${note}</span>`
  if (pressed !== undefined) byId(id).setAttribute("aria-pressed", pressed)
}

// Keep the same elements between updates so lengths animate to their new values.
function filterButton(parent, name, id) {
  let button = [...parent.children].find(node => node.dataset.name === name)
  if (!button) {
    button = document.createElement("button")
    button.dataset.name = name
    button.onclick = () => toggle(id, name)
    parent.append(button)
  }
  button.setAttribute("aria-pressed", byId(id).value === name)
  return button
}

// One order can have several exceptions, so count distinct order IDs.
function overview() {
  const data = report
  byId("offline").hidden = !data.read_only
  const lanes = [...data.carrier_options]
  options("carrier", data.carriers)
  options("tier", data.tiers)
  options("kind", data.kinds)
  const [carrier, tier, kind] = ["carrier", "tier", "kind"].map(id => byId(id).value)
  byId("date").textContent = "As of " + data.snapshot
  byId("summary").textContent = `${data.total} at risk, ${data.count} exceptions, SLA breach rate ${data.rate}`
  byId("total").textContent = data.total
  byId("money").hidden = Boolean(data.read_only)
  byId("statuses").hidden = Boolean(data.read_only)
  if (data.read_only) selectedStatus = "All"
  for (const key of ["outstanding", "recovered", "prevented"]) {
    byId(key).textContent = data[key] || ""
  }
  stat("statSla", data.rate, `${data.breaches} of ${data.active}`, "active orders breached SLA", kind === "SLA breach")
  stat("statBill", data.bills, data.disputed, "billing overcharges", kind === "Billing overcharge")
  stat("statData", data.quarantine.length, "", "records to correct")

  const convoy = byId("convoy")
  const legend = byId("legend")
  convoy.classList.toggle("picked", Boolean(kind))
  convoy.classList.toggle("blank", !data.count)
  for (const name of Object.keys(kindClass)) {
    const row = data.by_kind.find(item => item.name === name) || {cents: 0, count: 0, amount: "$0.00"}
    const orders = plural(row.orders || 0, "order")
    const amount = row.cents ? row.amount : ""
    const note = row.cents ? "" : row.count ? "No added cost" : "None in this view"
    const label = [name, orders, [amount, note].filter(Boolean).join(" ")].filter(Boolean).join(", ")
    const piece = filterButton(convoy, name, "kind")
    piece.className = kindClass[name] + (row.cents ? "" : row.count ? " hollow" : " none")
    piece.style.flexGrow = row.cents
    piece.title = label
    piece.setAttribute("aria-label", label)
    piece.innerHTML ||= "<i></i>"
    const entry = filterButton(legend, name, "kind")
    entry.className = kindClass[name]
    entry.innerHTML = `<i class="key"></i><span>${name}</span><small>${orders}</small>
      <p>${amount ? `<b>${amount}</b>` : ""}${note ? `<small>${note}</small>` : ""}</p>`
    entry.title = label
  }

  // A carrier with no exposure in this tier still shows, so its filter can be cleared here.
  if (carrier && !lanes.some(row => row.name === carrier)) lanes.push({name: carrier, cents: 0, amount: "$0.00"})
  const box = byId("lanes")
  for (const node of [...box.children]) {
    if (!lanes.some(row => row.name === node.dataset.name)) node.remove()
  }
  for (const row of lanes) {
    const lane = filterButton(box, row.name, "carrier")
    lane.innerHTML = `<span>${clean(row.name)}</span><small>${plural(row.orders || 0, "order")}</small>
      <p>${row.cents ? `<b>${row.amount}</b>` : "<small>No added cost</small>"}</p>`
    box.append(lane)
  }
  byId("resetCarrier").hidden = !carrier
  byId("resetKind").hidden = !kind
}

function candidates() {
  const term = byId("search").value.trim().toUpperCase()
  const kind = byId("kind").value
  return report.queue.filter(item => (!kind || item.kind === kind) && item.order_id.toUpperCase().includes(term))
}

function plural(count, word) {
  return `${count} ${word}${count === 1 ? "" : "s"}`
}

function matchesStatus(item, status) {
  if (status === "All") return true
  if (status === "Unresolved") return item.status !== "Resolved"
  return item.status === status
}

function visibleRows() {
  return candidates().filter(item => matchesStatus(item, selectedStatus))
}

function updateStatuses() {
  const rows = candidates()
  for (const button of byId("statuses").children) {
    const status = button.dataset.status
    const count = rows.filter(item => matchesStatus(item, status)).length
    button.querySelector("b").textContent = count
    button.setAttribute("aria-pressed", status === selectedStatus)
  }
}

for (const name of ["All", "Unresolved", "Open", "Approved", "Escalated", "Resolved"]) {
  const button = document.createElement("button")
  button.dataset.status = name
  button.innerHTML = name + " <b>0</b>"
  button.onclick = () => {
    selectedStatus = name
    updateQueue()
  }
  byId("statuses").append(button)
}

function orderSort(a, b) {
  const sort = byId("sort").value
  const tie = a.id.localeCompare(b.id)
  if (sort === "id") return tie
  if (sort === "high") return b.cents - a.cents || tie
  if (sort === "low") return a.cents - b.cents || tie
  // Orders with no decisions follow the dated orders in both directions.
  if (!a.updated || !b.updated) return Boolean(b.updated) - Boolean(a.updated) || tie
  if (sort === "old") return a.updated - b.updated || tie
  return b.updated - a.updated || tie
}

function decisionTime(item) {
  if (!item.updated_at) return 0
  let stamp = item.updated_at
  if (stamp.includes(" ")) stamp = stamp.replace(" ", "T") + "Z"
  return Date.parse(stamp)
}

function queueRows(matches) {
  if (selectedStatus !== "All") {
    const cases = matches.map(item => ({
      id: item.order_id, items: [item], cents: item.cents, amount: item.amount, updated: decisionTime(item)
    }))
    return cases.sort(orderSort)
  }
  const orders = []
  for (const id of new Set(matches.map(item => item.order_id))) {
    const matching = matches.filter(item => item.order_id === id)
    const items = report.queue.filter(item => item.order_id === id)
    const updated = Math.max(...matching.map(decisionTime))
    orders.push({id, items, updated, cents: items[0].order_total_cents, amount: items[0].order_total})
  }
  return orders.sort(orderSort)
}

function lines(items, cell) {
  return items.map(item => `<div>${cell(item)}</div>`).join("")
}

function queue() {
  const matches = visibleRows()
  const orders = queueRows(matches)
  const byCase = selectedStatus !== "All"
  const orderCount = new Set(matches.map(item => item.order_id)).size
  byId("amountHeading").textContent = byCase ? "Case exposure" : "Order exposure"
  byId("scope").textContent = byCase
    ? "One row per matching exception. Open an order to see all its cases."
    : "Rows show full orders. CSV exports only matching exceptions. Queue filters leave the overview unchanged."
  updateStatuses()
  const filtered = selectedStatus !== "All" || byId("kind").value || byId("search").value.trim()
  byId("clear").hidden = !filtered && !byId("carrier").value && !byId("tier").value
  page = Math.min(page, Math.max(0, Math.ceil(orders.length / pageSize) - 1))
  const start = page * pageSize
  const end = Math.min(start + pageSize, orders.length)
  const label = filtered ? "matching exception" : "exception"
  byId("scope").hidden = !filtered
  byId("count").textContent = `${plural(orderCount, "order")}, ${plural(matches.length, label)}`
  byId("rows").replaceChildren()
  for (const {id, items, cents, amount, updated} of orders.slice(start, end)) {
    const row = document.createElement("tr")
    const {carrier, tier} = items[0]
    row.innerHTML = `<td><button>${clean(id)}</button><span class="sub">${clean(carrier)}, ${clean(tier)}</span></td>
      <td>${clean(carrier)}</td><td>${clean(tier)}</td>
      <td>${lines(items, item => kindBadge(item.kind))}</td>
      <td>${lines(items, item => clean(headline(item)))}</td>
      <td>${lines(items, item => item.fix)}</td>
      <td>${lines(items, item => statusBadge(item.status))}</td>
      <td class="${cents ? "" : "zero"}">${amount}</td>`
    if (["recent", "old"].includes(byId("sort").value)) {
      const date = document.createElement("small")
      date.className = "updated"
      date.textContent = updated ? when(updated) + " UTC" : "No decisions"
      row.cells[0].append(date)
    }
    row.onclick = () => showOrder(id, byCase ? items[0] : null)
    byId("rows").append(row)
  }
  byId("empty").hidden = orders.length > 0
  byId("range").textContent = orders.length ? `${start + 1} to ${end} of ${plural(orders.length, byCase ? "case" : "order")}` : "0 results"
  byId("prev").disabled = page === 0
  byId("next").disabled = end >= orders.length
  byId("export").disabled = !orders.length
}

function field(label, value, className = "") {
  return `<p class="${className}">${label}<b>${clean(value)}</b></p>`
}

function orderRecord(order) {
  if (!order) return "<p>No matching record in the ERP feed.</p>"
  return `<div class="record">${field("Order ID", order.order_id)}${field("Carrier", order.carrier)}
    ${field("Tier", order.tier)}${field("Status", order.status)}
    ${field("Promised by", when(order.promised_at, true) + " UTC")}
    ${field("Order value", order.order)}${field("Contracted rate", order.rate)}</div>`
}

function billingRecord(item) {
  if (!item.invoices.length) return "<p>No matching record in the billing feed.</p>"
  let html = ""
  for (const invoice of item.invoices) {
    html += `<div class="record">${field("Invoice ID", invoice.invoice_id)}${field("Billed", invoice.amount)}
      ${invoice.above_rate ? field("Above contracted rate", invoice.above_rate, "over") : ""}</div>`
  }
  return html
}

const scanNames = {PickedUp: "Picked up", InTransit: "In transit", OutForDelivery: "Out for delivery"}

function journey(item) {
  const {scan, overrun} = delivery(item)
  const active = item.order?.status === "Active"
  const promised = item.order ? Date.parse(item.order.promised_at) : Infinity
  const stops = item.events.map(event => ({
    time: Date.parse(event.occurred_at),
    name: scanNames[event.status] || event.status,
    detail: event.event_id,
    late: event === scan && overrun > 0
  }))
  if (item.order) stops.push({time: promised, name: "Promised delivery", className: "promise", order: 1})
  if (active && !scan) {
    const last = Math.max(...stops.filter(stop => stop.detail).map(stop => stop.time))
    stops.push({
      time: cutoff(), name: "Not delivered", className: "now", late: overrun > 0, order: 2,
      detail: Number.isFinite(last) ? `No scan for ${duration(cutoff() - last)}` : "No scans received"
    })
  }
  stops.sort((a, b) => a.time - b.time || (a.order || 0) - (b.order || 0))
  const finish = scan ? Date.parse(scan.occurred_at) : cutoff()
  let html = ""
  for (const stop of stops) {
    const names = [stop.className, stop.late && "late"]
    if (overrun && stop.time >= promised && stop.time < finish) names.push("overrun")
    const tag = stop.late ? `<em>${duration(overrun)} ${scan ? "late" : "overdue"}</em>` : ""
    html += `<li class="${names.filter(Boolean).join(" ")}"><b>${clean(stop.name)}${tag}</b>
      <small>${when(stop.time)}${stop.detail ? ", " + clean(stop.detail) : ""}</small></li>`
  }
  return item.events.length ? `<ol class="journey">${html}</ol>` : "<p>No matching record in the tracking feed.</p>"
}

function kindBadge(kind) {
  return `<span class="badge ${kindClass[kind]}">${kind}</span>`
}

function sameCase(left, right) {
  return left.order_id === right.order_id && left.kind === right.kind && left.source_id === right.source_id
}

function statusBadge(status) {
  return `<span class="case-status ${status}">${status}</span>`
}

function resolutionText(item) {
  if (item.status !== "Resolved") return ""
  if (!item.outcome) return "Outcome not recorded"
  if (report.financial_outcomes.includes(item.outcome)) return item.outcome + " · " + item.outcome_amount
  return item.outcome
}

function auditTrail(events) {
  if (report.read_only) return "<p>Saved decisions are unavailable.</p>"
  if (!events.length) return "<p>No decisions recorded yet.</p>"
  let html = ""
  for (const event of events) {
    const timestamp = event.created_at.slice(0, 19).replace("T", " ")
    html += `<section class="entry">
      <div class="heading"><strong>${event.action}</strong><small>${timestamp} UTC</small></div>
      <p>${clean(event.order_id)} · ${clean(event.source_id)} · ${event.kind} · ${event.amount}</p>
      <p>${event.previous_status} → ${event.status} · Demo operator</p>
      ${event.status === "Resolved" ? "<strong>" + clean(resolutionText(event)) + "</strong>" : ""}
      ${event.note ? "<div class='note'>" + clean(event.note) + "</div>" : ""}
    </section>`
  }
  return html
}

byId("audit").onclick = () => {
  byId("details").innerHTML = `<h2 id="dialogTitle">Audit log</h2>
    <p>All decisions in this browser’s workspace, newest first.</p>
    ${auditTrail(report.audit)}`
  dialog.showModal()
  dialog.scrollTop = 0
}

function showOrder(id, saved, message = "") {
  const items = report.queue.filter(item => item.order_id === id)
  if (selectedStatus !== "All" && saved) {
    items.sort((a, b) => Number(sameCase(b, saved)) - Number(sameCase(a, saved)))
  }
  const events = report.audit.filter(event => items.some(item => sameCase(item, event)))
  const [first] = items
  const details = byId("details")
  details.innerHTML = `<h2 id="dialogTitle">${clean(id)}, ${first.order_total} original exposure</h2>
    <p>${plural(items.length, "exception")} on this order${items.length > 1 ? ". Each one is decided separately." : ""}</p>
    <div id="cases"></div>
    <p>Decisions record what happened. They don’t send emails or issue refunds.</p>
    <div class="sources">
      <section><h3>Tracking history</h3><p>All times in UTC</p>${journey(first)}</section>
      <div class="records">
        <section><h3>ERP order</h3>${orderRecord(first.order)}</section>
        <section><h3>Billing</h3>${billingRecord(first)}</section>
      </div>
    </div>
    <h3>Case history</h3>${auditTrail(events)}`
  for (const item of items) byId("cases").append(casePanel(item, saved && sameCase(item, saved) ? message : ""))
  if (!dialog.open) dialog.showModal()
  dialog.scrollTop = 0
}

function casePanel(item, message) {
  const panel = document.createElement("section")
  panel.className = "decision"
  const reason = headline(item) === readable(item.reason) ? "" : readable(item.reason)
  panel.innerHTML = `<div class="tags">${kindBadge(item.kind)}${statusBadge(item.status)}
      <b>${item.cents ? item.amount : "No added cost"}</b></div>
    <strong>${clean(headline(item))}</strong>
    <p>${clean([item.fix, reason, "Source " + item.source_id].filter(Boolean).join(". "))}.</p>
    <p class="success" role="status">${clean(message || resolutionText(item))}</p>
    <div class="actions"></div>
    <p role="alert"></p>`
  if (item.choices.length) {
    const actions = panel.querySelector(".actions")
    actions.innerHTML = `<input class="decision-note" aria-label="Note for ${item.kind}" maxlength="200"
      placeholder="Optional note for the audit log">`
    for (const action of item.choices) {
      const button = document.createElement("button")
      button.textContent = action
      if (action === "Approve Dispute") button.className = "dark"
      button.onclick = () => {
        if (action === "Mark Resolved") openResolution(item, panel, button)
        else saveAction(item, action, panel)
      }
      actions.append(button)
    }
  }
  return panel
}

function openResolution(item, panel, trigger) {
  const actions = panel.querySelector(".actions")
  const note = panel.querySelector(".decision-note")
  const form = document.createElement("form")
  form.className = "resolution"
  form.innerHTML = `
    <label>Resolution outcome
      <select name="outcome" required><option value="">Select an outcome</option></select>
    </label>
    <label hidden><span></span>
      <input name="amount" inputmode="decimal" pattern="[0-9]+([.][0-9]{1,2})?" placeholder="0.00">
    </label>
    <label class="wide">Resolution note
      <input name="note" maxlength="200" placeholder="Optional context">
    </label>
    <p class="wide">This closes the entire ${item.amount} case. Only refunds and credits received count as recovered.</p>
    <div class="wide"><button type="button">Cancel</button><button class="dark">Confirm resolution</button></div>`
  const fields = form.elements
  fields.note.value = note.value
  for (const value of item.outcomes) fields.outcome.add(new Option(value, value))
  fields.outcome.onchange = () => {
    const value = fields.outcome.value
    const monetary = report.financial_outcomes.includes(value)
    fields.amount.parentElement.hidden = !monetary
    fields.amount.required = monetary
    fields.note.required = monetary
    fields.note.placeholder = monetary ? "Payment or credit reference required" : "Optional context"
    const label = value === "Payment prevented" ? "Amount prevented" : "Amount recovered"
    form.querySelector("span").textContent = label + " (USD)"
    fields.amount.value = ""
  }
  const problem = panel.querySelector('[role="alert"]')
  problem.textContent = ""
  form.querySelector("button").onclick = () => {
    form.remove()
    actions.hidden = false
    problem.textContent = ""
    trigger.focus()
  }
  form.onsubmit = event => {
    event.preventDefault()
    const outcome = fields.outcome.value
    const amount_usd = fields.amount.required ? fields.amount.value.trim() : "0"
    saveAction(item, "Mark Resolved", panel, {outcome, amount_usd, note: fields.note.value})
  }
  actions.hidden = true
  actions.after(form)
  fields.outcome.focus()
}

async function saveAction(item, action, panel, resolution = {}) {
  const {order_id, kind, source_id, version} = item
  const note = panel.querySelector(".decision-note").value
  const status = panel.querySelector('[role="status"]')
  const problem = panel.querySelector('[role="alert"]')
  const buttons = dialog.querySelectorAll("button, input, select")
  for (const button of buttons) button.disabled = true
  dialog.oncancel = event => event.preventDefault()
  problem.textContent = ""
  status.textContent = "Saving decision..."
  try {
    const response = await fetch(reportUrl(), {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({order_id, kind, source_id, version, action, note, ...resolution})
    })
    const data = await response.json()
    if (!response.ok) {
      status.textContent = ""
      problem.textContent = data.error
      return
    }
    report = data
    queue()
    overview()
    const saved = data.queue.find(row => sameCase(row, item))
    showOrder(order_id, item, resolutionText(saved) || action + " saved to the audit log.")
  } catch (error) {
    status.textContent = ""
    problem.textContent = "Could not confirm the decision. Reload and check the audit log. " + error.message
  } finally {
    dialog.oncancel = null
    for (const button of buttons) button.disabled = false
  }
}

function reportUrl() {
  const filters = new URLSearchParams()
  // The drawer lets operators act on every finding for a matching order.
  for (const id of ["carrier", "tier"]) filters.set(id, byId(id).value)
  return "/api/dashboard?" + filters
}

async function refresh() {
  byId("audit").disabled = true
  byId("quality").disabled = byId("statData").disabled = true
  for (const id of ["rows", "prev", "next", "statuses", "sort"]) byId(id).inert = true
  byId("export").disabled = true
  byId("date").textContent = "Updating report..."
  request?.abort()
  request = new AbortController()
  byId("error").hidden = true
  try {
    const {signal} = request
    const response = await fetch(reportUrl(), {signal})
    if (!response.ok) throw Error(response.status)
    const data = await response.json()
    if (signal.aborted) return
    report = data
    document.body.classList.remove("loading", "failed")
    overview()
    page = 0
    queue()
    for (const id of ["rows", "prev", "next", "statuses", "sort"]) byId(id).inert = false
    byId("audit").disabled = Boolean(data.read_only)
    byId("quality").disabled = byId("statData").disabled = false
  } catch (error) {
    if (error.name === "AbortError") return
    document.body.classList.remove("loading")
    document.body.classList.toggle("failed", !report)
    byId("date").textContent = report ? "Update failed. Previous results may be out of date." : "No report loaded"
    byId("error").hidden = false
  }
}

const fieldNames = {
  carrier: "Carrier",
  tier: "Service tier",
  status: "Status",
  order_id: "Order ID",
  promised_at: "Delivery promise (UTC)",
  order_usd: "Order value (USD)",
  rate_usd: "Contracted rate (USD)",
  occurred_at: "Scan time (UTC)",
  amount_usd: "Invoice total (USD)"
}

function qualityPanel(message = "") {
  const details = byId("details")
  details.innerHTML = `<h2 id="dialogTitle">Data quality</h2>
    <p>${report.read_only ? "Read only. Saved corrections are unavailable." :
      "Correct one rejected field and replay the record in this browser’s demo."}</p>
    <p class="success" role="status">${clean(message)}</p>
    <h3>Pending · ${report.quarantine.length}</h3>`

  for (const item of report.quarantine) {
    const panel = document.createElement("section")
    panel.className = "repair"
    details.append(panel)
    if (report.read_only) {
      panel.textContent = item.source + " · " + item.reason
      continue
    }
    if (!fieldNames[item.field]) {
      panel.textContent = item.reason + ". Review the source file."
      continue
    }
    const original = item.original[item.field] || "Missing"
    const timeField = ["occurred_at", "promised_at"].includes(item.field)
    const choices = {
      carrier: ["Atlas", "Beacon", "Cobalt"],
      tier: ["Standard", "Enterprise"],
      status: item.source === "orders" ? ["Active", "Cancelled"] :
        ["PickedUp", "InTransit", "Delayed", "OutForDelivery", "Delivered"]
    }
    let input = '<input name="value" required maxlength="32" autocomplete="off">'
    if (choices[item.field]) {
      const options = choices[item.field].map(value => `<option>${value}</option>`)
      input = `<select name="value" required><option value="">Choose a value</option>${options.join("")}</select>`
    }
    if (timeField) {
      input = '<input name="value" type="datetime-local" step="1" required>'
    }
    panel.innerHTML = `<div class="repair-title"><strong>${clean(item.record_id)}</strong>
      <span>${clean(item.source)}</span></div>
      <p>${clean(item.reason)}</p>
      <details><summary>Original record</summary><pre></pre></details>
      <form class="repair-form">
        <label>${fieldNames[item.field]} · was ${clean(original)}${input}</label>
        <button class="dark">Validate and replay</button>
      </form>
      <p role="alert"></p>`
    panel.querySelector("pre").textContent = JSON.stringify(item.original, null, 2)
    panel.querySelector("form").onsubmit = event => {
      event.preventDefault()
      let correction = event.target.elements.value.value.trim()
      if (timeField) {
        correction = new Date(correction + "Z").toISOString().replace(".000Z", "Z")
      }
      submitCorrection(item.record_id, correction, panel)
    }
  }
  if (!report.quarantine.length) {
    details.insertAdjacentHTML("beforeend", "<p>No records are waiting for review.</p>")
  }
  if (report.history.length) {
    details.insertAdjacentHTML("beforeend", "<h3>Replay history</h3>")
    for (const row of report.history) {
      details.insertAdjacentHTML("beforeend", `<div class="history"><strong>${clean(row.record_id)}</strong>
        <span>${clean(row.correction)}</span><small>${clean(row.replayed_at.slice(0, 19).replace("T", " "))} UTC</small></div>`)
    }
  }
  if (!dialog.open) dialog.showModal()
  dialog.scrollTop = 0
}

async function submitCorrection(record_id, correction, panel) {
  const buttons = document.querySelectorAll(".repair-form button")
  for (const button of buttons) button.disabled = true
  const status = panel.querySelector('[role="alert"]')
  status.textContent = "Validating and replaying..."
  const before = report.total
  try {
    const response = await fetch(reportUrl(), {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({record_id, correction})
    })
    const data = await response.json()
    if (!response.ok) {
      status.textContent = data.error
      return
    }
    report = data
    overview()
    page = 0
    queue()
    if (dialog.open) {
      qualityPanel(`${record_id} replayed. Filtered exposure changed from ${before} to ${data.total}.`)
    }
  } catch {
    status.textContent = "Unable to confirm the save. Reload before trying again."
  } finally {
    for (const button of buttons) button.disabled = false
  }
}

byId("statSla").onclick = () => toggle("kind", "SLA breach")
byId("statBill").onclick = () => toggle("kind", "Billing overcharge")
byId("statData").onclick = byId("quality").onclick = () => qualityPanel()
byId("export").onclick = () => {
  const output = ["Order,Carrier,Tier,Exception,Source,Action,Status,Exposure USD,Last decision UTC,Outcome,Outcome amount USD"]
  const matches = visibleRows()
  const rows = queueRows(matches).flatMap(row => row.items.filter(item => matches.includes(item)))
  for (const item of rows) {
    const fields = [item.order_id, item.carrier, item.tier, item.kind, item.source_id, item.fix, item.status, item.amount,
      item.updated_at || "", item.outcome || "", item.outcome_amount || ""]
    const cells = fields.map(value => '"' + value.replace(/^[=+@-]/, "'$&").replaceAll('"', '""') + '"')
    output.push(cells.join(","))
  }
  const link = document.createElement("a")
  link.href = URL.createObjectURL(new Blob([output.join("\r\n")], {type:"text/csv"}))
  link.download = "swiftship-exceptions.csv"
  link.click()
  URL.revokeObjectURL(link.href)
}

for (const id of ["carrier", "tier", "kind"]) byId(id).onchange = refresh
byId("prev").onclick = () => { page--; queue() }
byId("next").onclick = () => { page++; queue() }
byId("search").oninput = updateQueue
byId("sort").onchange = updateQueue
function updateQueue() {
  page = 0
  if (report && !byId("rows").inert) queue()
}
for (const [button, id, group] of [["resetCarrier", "carrier", "lanes"], ["resetKind", "kind", "legend"]]) {
  byId(button).onclick = () => {
    byId(id).value = ""
    byId(group).querySelector("button")?.focus({preventScroll: true})
    refresh()
  }
}
byId("reset").onclick = byId("clear").onclick = () => {
  selectedStatus = "All"
  for (const id of ["carrier", "tier", "kind", "search"]) byId(id).value = ""
  refresh()
}

dialog.onclick = event => {
  // Clicking the dimmed page closes the panel, except while a decision is saving.
  if (event.target === dialog && event.clientX < dialog.getBoundingClientRect().left && !dialog.oncancel) dialog.close()
}

function navigation() {
  const atEnd = scrollY > 0 && innerHeight + scrollY >= document.documentElement.scrollHeight - 4
  const inQueue = atEnd || byId("exceptions").getBoundingClientRect().top < 140
  for (const link of document.querySelectorAll("nav a")) {
    const current = link.hash === (inQueue ? "#exceptions" : "#overview")
    link.classList.toggle("active", current)
    if (current) link.setAttribute("aria-current", "location")
    else link.removeAttribute("aria-current")
  }
}
addEventListener("scroll", navigation, {passive: true})
addEventListener("resize", navigation)
navigation()
byId("rows").innerHTML = `<tr class="skeleton">${"<td></td>".repeat(8)}</tr>`.repeat(pageSize)
byId("quality").disabled = true
byId("export").disabled = true
refresh()
