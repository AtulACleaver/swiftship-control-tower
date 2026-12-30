import sqlite3

from .ingest import cents
from .reconcile import BILL, CONFLICT, usd

STATUS = {
    "Approve Dispute": "Approved",
    "Escalate": "Escalated",
    "Mark Resolved": "Resolved",
}


RECOVERIES = ("Refund received", "Credit note received")
PREVENTED = "Payment prevented"
FINANCIAL = (*RECOVERIES, PREVENTED)


def outcomes(item):
    options = ["Operational issue resolved"]
    if item["cents"]:
        options.append("Loss accepted")
        if item["kind"] in (BILL, CONFLICT):
            options.extend([*FINANCIAL, "Valid charge confirmed"])
    return options


def case_key(row):
    return row["order_id"], row["kind"], row["source_id"]


def apply_history(report, events):
    grouped = {}
    recovered = prevented = outstanding = 0
    for event in events:
        event["status"] = STATUS[event["action"]]
        event["amount"] = usd(event["cents"])
        event["outcome"] = event.get("outcome") or ""
        event["amount_cents"] = event.get("amount_cents") or 0
        event["outcome_amount"] = usd(event["amount_cents"])
        grouped.setdefault(case_key(event), []).append(event)

    for item in report["queue"]:
        entries = grouped.get(case_key(item), [])
        entries.sort(key=lambda event: event["version"], reverse=True)
        item["status"] = entries[0]["status"] if entries else "Open"
        latest = entries[0] if entries else {}
        item["version"] = latest.get("version", 0)
        item["updated_at"] = latest.get("created_at")
        item["outcome"] = latest.get("outcome", "")
        item["outcome_amount"] = latest.get("outcome_amount", "$0.00")
        item["outcomes"] = outcomes(item)
        if item["status"] != "Resolved":
            outstanding += item["cents"]
        elif item["outcome"] in RECOVERIES:
            recovered += latest["amount_cents"]
        elif item["outcome"] == PREVENTED:
            prevented += latest["amount_cents"]
        used = {entry["action"] for entry in entries}
        choices = []
        if item["status"] != "Resolved":
            if item["kind"] == BILL and "Approve Dispute" not in used:
                choices.append("Approve Dispute")
            if "Escalate" not in used:
                choices.append("Escalate")
            choices.append("Mark Resolved")
        item["choices"] = choices
    report["audit"] = events
    report["financial_outcomes"] = list(FINANCIAL)
    report["outstanding"] = usd(outstanding)
    report["recovered"] = usd(recovered)
    report["prevented"] = usd(prevented)


def decision(report, request):
    expected = {"order_id", "kind", "source_id", "version", "action", "note"}
    resolving = request.get("action") == "Mark Resolved"
    if resolving:
        expected.update({"outcome", "amount_usd"})
    if set(request) != expected:
        raise ValueError("Check the decision fields. A resolution needs an outcome and amount.")
    item = next((row for row in report["queue"] if case_key(row) == case_key(request)), None)
    if not item:
        raise ValueError("This exception is not in the current queue.")
    if type(request["version"]) is not int or request["version"] != item["version"]:
        raise ValueError("This case has changed. Refresh before acting.")
    if request["action"] not in item["choices"]:
        raise ValueError("This action is unavailable for the current status.")
    note = request["note"]
    if not isinstance(note, str) or len(note) > 200:
        raise ValueError("Notes must be 200 characters or fewer.")
    outcome = ""
    amount = 0
    if resolving:
        outcome = request["outcome"]
        if outcome not in outcomes(item):
            raise ValueError("Choose a valid outcome for this exception.")
        amount = cents(request, "amount_usd")
        if outcome in FINANCIAL:
            if not 0 < amount <= item["cents"]:
                raise ValueError(f"Enter an amount between $0.01 and {item['amount']}.")
            if not note.strip():
                raise ValueError("Add the payment or credit reference to the note.")
        elif amount:
            raise ValueError("This outcome cannot record a financial amount.")
    return dict(order_id=item["order_id"], kind=item["kind"], source_id=item["source_id"],
                version=item["version"] + 1, action=request["action"], previous_status=item["status"],
                cents=item["cents"], note=note.strip(), outcome=outcome, amount_cents=amount)


def local_actions(db, workspace, entry):
    db.execute("CREATE TABLE IF NOT EXISTS exception_actions ("
               "workspace TEXT, order_id TEXT, kind TEXT, source_id TEXT, version INTEGER, "
               "action TEXT, previous_status TEXT, note TEXT, cents INTEGER, "
               "created_at TEXT DEFAULT CURRENT_TIMESTAMP, "
               "PRIMARY KEY(workspace, order_id, kind, source_id, version), "
               "UNIQUE(workspace, order_id, kind, source_id, action))")
    # Older demo workspaces have decisions without recorded outcomes.
    columns = {row[1] for row in db.execute("PRAGMA table_info(exception_actions)")}
    if "outcome" not in columns:
        db.execute("ALTER TABLE exception_actions ADD COLUMN outcome TEXT NOT NULL DEFAULT ''")
    if "amount_cents" not in columns:
        db.execute("ALTER TABLE exception_actions ADD COLUMN amount_cents INTEGER NOT NULL DEFAULT 0")
    if entry:
        try:
            with db:
                db.execute("INSERT INTO exception_actions "
                           "(workspace, order_id, kind, source_id, version, action, previous_status, note, cents, "
                           "outcome, amount_cents, created_at) "
                           "VALUES (:workspace, :order_id, :kind, :source_id, :version, :action, "
                           ":previous_status, :note, :cents, :outcome, :amount_cents, "
                           "strftime('%Y-%m-%dT%H:%M:%fZ','now'))", dict(entry, workspace=workspace))
        except sqlite3.IntegrityError:
            raise ValueError("This case has changed. Refresh before acting.") from None
    rows = db.execute("SELECT order_id, kind, source_id, version, action, previous_status, note, "
                      "cents, outcome, amount_cents, created_at FROM exception_actions WHERE workspace=? ORDER BY rowid DESC",
                      (workspace,))
    return [dict(row) for row in rows]
