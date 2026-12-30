import sqlite3

from .reconcile import BILL, usd

STATUS = {
    "Approve Dispute": "Approved",
    "Escalate": "Escalated",
    "Mark Resolved": "Resolved",
}


def case_key(row):
    return row["order_id"], row["kind"], row["source_id"]


def apply_history(report, events):
    grouped = {}
    for event in events:
        event["status"] = STATUS[event["action"]]
        event["amount"] = usd(event["cents"])
        grouped.setdefault(case_key(event), []).append(event)

    for item in report["queue"]:
        entries = grouped.get(case_key(item), [])
        entries.sort(key=lambda event: event["version"], reverse=True)
        item["status"] = entries[0]["status"] if entries else "Open"
        item["version"] = len(entries)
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


def decision(report, request):
    expected = {"order_id", "kind", "source_id", "version", "action", "note"}
    if set(request) != expected:
        raise ValueError("Expected a case, version, action and note.")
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
    return dict(order_id=item["order_id"], kind=item["kind"], source_id=item["source_id"],
                version=item["version"] + 1, action=request["action"], previous_status=item["status"],
                cents=item["cents"], note=note.strip())


def local_actions(db, workspace, entry):
    db.execute("CREATE TABLE IF NOT EXISTS exception_actions ("
               "workspace TEXT, order_id TEXT, kind TEXT, source_id TEXT, version INTEGER, "
               "action TEXT, previous_status TEXT, note TEXT, cents INTEGER, "
               "created_at TEXT DEFAULT CURRENT_TIMESTAMP, "
               "PRIMARY KEY(workspace, order_id, kind, source_id, version), "
               "UNIQUE(workspace, order_id, kind, source_id, action))")
    if entry:
        try:
            with db:
                db.execute("INSERT INTO exception_actions "
                           "(workspace, order_id, kind, source_id, version, action, previous_status, note, cents) "
                           "VALUES (:workspace, :order_id, :kind, :source_id, :version, :action, "
                           ":previous_status, :note, :cents)", dict(entry, workspace=workspace))
        except sqlite3.IntegrityError:
            raise ValueError("This case has changed. Refresh before acting.") from None
    rows = db.execute("SELECT order_id, kind, source_id, version, action, previous_status, note, "
                      "cents, created_at FROM exception_actions WHERE workspace=? ORDER BY rowid DESC",
                      (workspace,))
    return [dict(row) for row in rows]
