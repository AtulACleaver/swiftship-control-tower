const byId = id => document.getElementById(id)
const dialog = document.querySelector("dialog")
const kindClass = {
  "SLA breach": "k-sla",
  "Billing overcharge": "k-bill",
  "Orphan or conflict": "k-orphan",
  "Stalled shipment": "k-stall"
}
let report
let lanes = []
let wideQueue = null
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
function orderCount(field, name) {
  if (!wideQueue) return ""
  const carrier = byId("carrier").value
  const matches = wideQueue.filter(item => item[field] === name && (field === "carrier" || !carrier || item.carrier === carrier))
  const count = new Set(matches.map(item => item.order_id)).size
  return plural(count, "order")
}

function overview() {
  const data = report
  options("carrier", data.carriers)
  options("tier", data.tiers)
  options("kind", data.kinds)
  const [carrier, tier, kind] = ["carrier", "tier", "kind"].map(id => byId(id).value)
  byId("date").textContent = "As of " + data.snapshot
  byId("totalNote").textContent = `at risk across ${plural(data.count, "exception")}`
  byId("summary").textContent = `${data.total} at risk, ${data.count} exceptions, SLA breach rate ${data.rate}`
  byId("total").textContent = data.total
  stat("statSla", data.rate, `${data.breaches} of ${data.active}`, "active orders breached SLA", kind === "SLA breach")
  stat("statBill", data.bills, data.disputed, "billing overcharges", kind === "Billing overcharge")
  stat("statData", data.quarantine.length, "", "records to correct")

  const convoy = byId("convoy")
  const legend = byId("legend")
  convoy.classList.toggle("picked", Boolean(kind))
  convoy.classList.toggle("blank", !data.count)
  for (const name of Object.keys(kindClass)) {
    const row = data.by_kind.find(item => item.name === name) || {cents: 0, count: 0, amount: "$0.00"}
    const orders = orderCount("kind", name)
    const amount = row.cents ? row.amount : ""
    const note = row.cents ? (100 * row.cents / data.total_cents).toFixed(1) + "% of total"
      : row.count ? "No added cost" : "None in this view"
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
      <p>${amount ? `<b>${amount}</b>` : ""}<small>${note}</small></p>`
    entry.title = label
  }

  // A carrier with no exposure in this tier still shows, so its filter can be cleared here.
  if (carrier && !lanes.some(row => row.name === carrier)) lanes.push({name: carrier, cents: 0, amount: "$0.00"})
  const maximum = Math.max(...lanes.map(row => row.cents), 1)
  const box = byId("lanes")
  box.classList.toggle("picked", Boolean(carrier))
  for (const node of [...box.children]) {
    if (!lanes.some(row => row.name === node.dataset.name)) node.remove()
  }
  for (const row of lanes) {
    const lane = filterButton(box, row.name, "carrier")
    if (!lane.children.length) lane.innerHTML = "<span></span><b></b><i></i>"
    lane.children[0].innerHTML = `${clean(row.name)} <small>${orderCount("carrier", row.name)}</small>`
    lane.children[1].textContent = row.amount
    lane.children[2].style.setProperty("--w", row.cents / maximum)
    box.append(lane)
  }
  byId("resetCarrier").hidden = !carrier
  byId("resetKind").hidden = !kind
  byId("clear").hidden = !(carrier || tier || kind || byId("search").value)
}

function visibleRows() {
  const term = byId("search").value.trim().toUpperCase()
  const kind = byId("kind").value
  return report.queue.filter(item => (!kind || item.kind === kind) && item.order_id.toUpperCase().includes(term))
}

function plural(count, word) {
  return `${count} ${word}${count === 1 ? "" : "s"}`
}

// One row per order. Filters choose the orders, and each order shows all of its exceptions.
function groupOrders(matches) {
  const everything = report.queue
  const orders = []
  for (const id of new Set(matches.map(item => item.order_id))) {
    const items = everything.filter(item => item.order_id === id)
    orders.push({id, items, cents: items[0].order_total_cents})
  }
  return orders.sort((a, b) => b.cents - a.cents || a.id.localeCompare(b.id))
}

function lines(items, cell) {
  return items.map(item => `<div>${cell(item)}</div>`).join("")
}

function queue() {
  const matches = visibleRows()
  const orders = groupOrders(matches)
  const start = page * pageSize
  const end = Math.min(start + pageSize, orders.length)
  const label = byId("kind").value ? "matching exception" : "exception"
  byId("count").textContent = `${plural(orders.length, "order")}, ${plural(matches.length, label)}`
  byId("rows").replaceChildren()
  for (const {id, items, cents} of orders.slice(start, end)) {
    const row = document.createElement("tr")
    const {carrier, tier} = items[0]
    row.innerHTML = `<td><button>${clean(id)}</button></td>
      <td>${clean(carrier)}</td><td>${clean(tier)}</td>
      <td>${lines(items, item => kindBadge(item.kind))}</td>
      <td>${lines(items, item => clean(headline(item)))}</td>
      <td>${lines(items, item => item.fix)}</td>
      <td>${lines(items, item => statusBadge(item.status))}</td>
      <td class="${cents ? "" : "zero"}">${items[0].order_total}</td>`
    row.onclick = () => showOrder(id)
    byId("rows").append(row)
  }
  byId("empty").hidden = orders.length > 0
  byId("range").textContent = orders.length ? `${start + 1} to ${end} of ${plural(orders.length, "order")}` : "0 results"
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

function auditTrail(events) {
  if (!events.length) return "<p>No decisions recorded yet.</p>"
  let html = ""
  for (const event of events) {
    const timestamp = event.created_at.slice(0, 19).replace("T", " ")
    html += `<section class="entry">
      <div class="heading"><strong>${event.action}</strong><small>${timestamp} UTC</small></div>
      <p>${clean(event.order_id)} · ${clean(event.source_id)} · ${event.kind} · ${event.amount}</p>
      <p>${event.previous_status} → ${event.status} · Demo operator</p>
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
  const events = report.audit.filter(event => items.some(item => sameCase(item, event)))
  const [first] = items
  const details = byId("details")
  details.innerHTML = `<h2 id="dialogTitle">${clean(id)}, ${first.order_total} at risk</h2>
    <p>${plural(items.length, "exception")} on this order${items.length > 1 ? ". Each one is decided separately." : ""}</p>
    <div id="cases"></div>
    <p>Internal decisions only. No email is sent and no refund is recorded.</p>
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
    <p class="success" role="status">${clean(message)}</p>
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
      button.onclick = () => saveAction(item, action, panel)
      actions.append(button)
    }
  }
  return panel
}

async function saveAction(item, action, panel) {
  const {order_id, kind, source_id, version} = item
  const note = panel.querySelector(".decision-note").value
  const status = panel.querySelector('[role="status"]')
  const problem = panel.querySelector('[role="alert"]')
  const buttons = dialog.querySelectorAll("button")
  for (const button of buttons) button.disabled = true
  dialog.oncancel = event => event.preventDefault()
  problem.textContent = ""
  status.textContent = "Saving decision..."
  try {
    const response = await fetch(reportUrl(), {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({order_id, kind, source_id, version, action, note})
    })
    const data = await response.json()
    if (!response.ok) throw Error(data.error)
    report = data
    setWide(await loadWide())
    queue()
    overview()
    showOrder(order_id, item, action + " saved to the audit log.")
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

// Filters narrow the report. Fetch the same tier unfiltered so totals and order counts stay complete.
async function loadWide(signal) {
  if (!byId("carrier").value) return null
  try {
    const url = new URL(reportUrl(), location)
    url.searchParams.set("carrier", "")
    const response = await fetch(url, {signal})
    return response.ok ? await response.json() : null
  } catch {
    return null
  }
}

function setWide(data) {
  lanes = data ? data.by_carrier : report.by_carrier
  wideQueue = data ? data.queue : report.queue
}

async function refresh() {
  byId("audit").disabled = true
  byId("quality").disabled = byId("statData").disabled = true
  for (const id of ["rows", "prev", "next"]) byId(id).inert = true
  byId("export").disabled = true
  byId("date").textContent = "Updating report..."
  request?.abort()
  request = new AbortController()
  byId("error").hidden = true
  try {
    const {signal} = request
    const [response, others] = await Promise.all([fetch(reportUrl(), {signal}), loadWide(signal)])
    if (!response.ok) throw Error(response.status)
    const data = await response.json()
    if (signal.aborted) return
    report = data
    setWide(others)
    document.body.classList.remove("loading", "failed")
    overview()
    page = 0
    queue()
    for (const id of ["rows", "prev", "next"]) byId(id).inert = false
    byId("audit").disabled = false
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
    <p>Correct one rejected field, then replay that record. Changes stay in this browser’s demo.</p>
    <p class="success" role="status">${clean(message)}</p>
    <h3>Pending · ${report.quarantine.length}</h3>`

  for (const item of report.quarantine) {
    const panel = document.createElement("section")
    panel.className = "repair"
    details.append(panel)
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
    setWide(await loadWide())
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
  const output = ["Order,Carrier,Tier,Exception,Source,Action,Status,Exposure USD"]
  for (const item of visibleRows()) {
    const fields = [item.order_id, item.carrier, item.tier, item.kind, item.source_id, item.fix, item.status, item.amount]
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
byId("search").oninput = () => {
  page = 0
  byId("clear").hidden = !["carrier", "tier", "kind", "search"].some(id => byId(id).value)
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
