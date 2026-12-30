import json
import os
import sqlite3
from contextlib import closing
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from .actions import local_actions
from .ingest import normalize
from .reconcile import AS_OF, utc
from .seed import DATA

ENDPOINT = "https://gkzoeqmaoelnxlapwvdv.supabase.co/functions/v1/replay"
FIELDS = {
    "orders": ("order_id", "carrier"),
    "events": ("event_id", "occurred_at"),
    "invoices": ("invoice_id", "amount_usd"),
}


def pending(db):
    rows = []
    for number, source, raw, reason in db.execute("SELECT * FROM quarantine ORDER BY id"):
        original = json.loads(raw)
        key, field = FIELDS[source]
        if not isinstance(original, dict) or key not in original:
            rows.append(dict(id=number, source=source, reason=reason))
            continue
        rows.append(dict(id=number, source=source, reason=reason, original=original,
                         record_id=original[key], field=field))
    return rows


def replay(db, record_id, correction):
    row = next((item for item in pending(db) if item.get("record_id") == record_id), None)
    if not row or not record_id:
        raise ValueError("Record is no longer pending. Refresh the queue.")
    if not isinstance(correction, str) or not 1 <= len(correction.strip()) <= 32:
        raise ValueError("Enter a corrected value.")

    source = row["source"]
    corrected = row["original"].copy()
    corrected[row["field"]] = correction.strip()
    values = normalize(source, corrected)
    if source == "orders" and values[1] not in ("Atlas", "Beacon", "Cobalt"):
        raise ValueError("Choose a carrier from the sample feed.")
    if source == "events" and utc(values[3]) > AS_OF:
        raise ValueError("The scan must be on or before the dashboard cutoff.")
    if source == "invoices" and values[2] > 100000000:
        raise ValueError("Use a demo invoice of at most $1,000,000.")

    params = (*values, json.dumps(corrected, sort_keys=True))
    placeholders = ",".join("?" for _ in params)
    with db:
        try:
            db.execute(f"INSERT INTO {source} VALUES ({placeholders})", params)
        except sqlite3.IntegrityError:
            raise ValueError("This ID is already in the feed. Review the existing record.") from None
        db.execute("DELETE FROM quarantine WHERE id=?", (row["id"],))


def local_history(workspace, change):
    with closing(sqlite3.connect(DATA / "replays.sqlite")) as db:
        db.row_factory = sqlite3.Row
        if change.get('audit'):
            return local_actions(db, workspace, change.get('decision'))
        db.execute("CREATE TABLE IF NOT EXISTS replays (workspace TEXT, record_id TEXT, "
                   "correction TEXT, replayed_at TEXT DEFAULT CURRENT_TIMESTAMP, "
                   "PRIMARY KEY(workspace, record_id))")
        if change:
            try:
                with db:
                    db.execute("INSERT INTO replays (workspace, record_id, correction) VALUES (?,?,?)",
                               (workspace, change["record_id"], change["correction"]))
            except sqlite3.IntegrityError:
                raise ValueError("Already replayed. Refresh the queue.") from None
        rows = db.execute("SELECT record_id, correction, replayed_at FROM replays "
                          "WHERE workspace=? ORDER BY replayed_at DESC", (workspace,))
        return [dict(row) for row in rows]


def history(workspace, change):
    token = os.getenv("REPLAY_TOKEN")
    if not token and not os.getenv("VERCEL"):
        return local_history(workspace, change)
    if not token:
        raise OSError("Missing replay configuration")
    body = json.dumps(dict(workspace=workspace, **change)).encode()
    headers = {"Authorization": "Bearer " + token, "Content-Type": "application/json"}
    try:
        with urlopen(Request(ENDPOINT, body, headers), timeout=8) as response:
            return json.load(response)
    except HTTPError as error:
        if error.code == 409 and change.get("audit"):
            raise ValueError("This case has changed. Refresh before acting.") from error
        if error.code == 409:
            raise ValueError("Already replayed. Refresh the queue.") from error
        raise
