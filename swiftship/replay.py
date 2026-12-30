import json
import sqlite3
from collections import Counter

from .ingest import KEYS, InvalidField, normalize
from .reconcile import AS_OF, utc


def pending(db):
    rows = []
    counts = Counter()
    for number, source, raw, reason in db.execute("SELECT * FROM quarantine ORDER BY id"):
        item = dict(id=number, source=source, reason=reason)
        rows.append(item)
        original = json.loads(raw)
        if not isinstance(original, dict):
            continue
        key = KEYS[source]
        record_id = original.get(key)
        if not isinstance(record_id, str) or not 1 <= len(record_id.strip()) <= 100:
            continue
        record_id = record_id.strip()
        counts[record_id] += 1
        item.update(original=original, record_id=record_id)
        try:
            normalize(source, original)
        except InvalidField as error:
            if error.field != key and str(error) == reason:
                item["field"] = error.field

    # A saved correction must identify exactly one rejected row.
    for item in rows:
        if counts[item.get("record_id")] > 1:
            item.pop("field", None)
            item["reason"] += ". Multiple rejected records share this ID"
    return rows


def replay(db, record_id, correction):
    row = next((item for item in pending(db) if item.get("record_id") == record_id), None)
    if not row or not record_id or "field" not in row:
        raise ValueError("Record is no longer pending. Refresh the queue.")
    if not isinstance(correction, str) or not 1 <= len(correction.strip()) <= 32:
        raise ValueError("Enter a corrected value.")

    source = row["source"]
    corrected = row["original"].copy()
    corrected[row["field"]] = correction.strip()
    values = normalize(source, corrected)
    if row["field"] == "carrier" and values[1] not in ("Atlas", "Beacon", "Cobalt"):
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
