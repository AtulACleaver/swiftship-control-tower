"""Normalize rows, preserve evidence, and make repeat imports safe."""
import csv
import json
import re
import sqlite3
from collections import Counter
from datetime import datetime

from .seed import DATA

SCHEMA = """
CREATE TABLE IF NOT EXISTS orders (
 order_id TEXT PRIMARY KEY, carrier TEXT, tier TEXT, promised_at TEXT,
 status TEXT, order_cents INTEGER, rate_cents INTEGER, raw TEXT
);
CREATE TABLE IF NOT EXISTS events (
 event_id TEXT PRIMARY KEY, order_id TEXT, status TEXT, occurred_at TEXT, raw TEXT
);
CREATE TABLE IF NOT EXISTS invoices (
 invoice_id TEXT PRIMARY KEY, order_id TEXT, amount_cents INTEGER, raw TEXT
);
CREATE TABLE IF NOT EXISTS quarantine (
 id INTEGER PRIMARY KEY, source TEXT, raw TEXT, reason TEXT, UNIQUE(source, raw)
);
"""
STATUSES = {"PickedUp", "InTransit", "Delayed", "OutForDelivery", "Delivered"}


def required(row, field, choices=None):
    value = row.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Missing or invalid {field}")
    value = value.strip()
    if choices and value not in choices:
        raise ValueError(f"Unknown {field}: {value}")
    return value


def timestamp(row, field):
    value = required(row, field)
    for pattern in ("%Y-%m-%dT%H:%M:%SZ", "%d/%m/%Y %H:%M"):
        try:
            return datetime.strptime(value, pattern).strftime("%Y-%m-%dT%H:%M:%SZ")
        except ValueError:
            continue
    raise ValueError(f"Invalid {field}: {value}")


def cents(row, field):
    value = required(row, field)
    if not re.fullmatch(r"[0-9]{1,16}(\.[0-9]{1,2})?", value):
        raise ValueError(f"Invalid {field}: {value}")
    dollars, _, fraction = value.partition(".")
    return int(dollars)*100 + int(fraction.ljust(2, "0"))


def normalize(source, row):
    if not isinstance(row, dict) or None in row:
        raise ValueError("Expected a record with named fields")
    order = required(row, "order_id")
    if source == "orders":
        return (order, required(row, "carrier"), required(row, "tier", {"Standard", "Enterprise"}),
                timestamp(row, "promised_at"), required(row, "status", {"Active", "Cancelled"}),
                cents(row, "order_usd"), cents(row, "rate_usd"))
    if source == "events":
        return (required(row, "event_id"), order, required(row, "status", STATUSES),
                timestamp(row, "occurred_at"))
    return (required(row, "invoice_id"), order, cents(row, "amount_usd"))


def batches(folder):
    for source, name in (("orders", "orders.csv"), ("events", "tracking.json"),
                         ("invoices", "invoices.csv")):
        with (folder / name).open(encoding="utf-8-sig", newline="") as file:
            if source != "events":
                yield source, csv.DictReader(file), None
                continue
            try:
                rows = json.load(file)
            except json.JSONDecodeError as error:
                file.seek(0)
                yield source, [file.read()], f"Invalid tracking JSON: {error}"
                continue
            if isinstance(rows, list):
                yield source, rows, None
            else:
                yield source, [rows], "Expected a JSON array of tracking events"


def ingest(db, folder=DATA):
    db.executescript(SCHEMA)
    stats = Counter()
    # Only internal table and column names enter SQL. Row values are parameters.
    keys = {"orders": "order_id", "events": "event_id", "invoices": "invoice_id"}
    with db:
        for source, rows, parse_error in batches(folder):
            for row in rows:
                raw = json.dumps(row, sort_keys=True)
                try:
                    if parse_error:
                        raise ValueError(parse_error)
                    values = normalize(source, row)
                    old = db.execute(f"SELECT * FROM {source} WHERE {keys[source]}=?",
                                     (values[0],)).fetchone()
                    if old:
                        if tuple(old)[:-1] != values:
                            raise ValueError(f"Conflicting {keys[source]}: {values[0]}")
                        stats["duplicates"] += 1
                        continue
                    params = (*values, raw)
                    placeholders = ",".join("?" for _ in params)
                    db.execute(f"INSERT INTO {source} VALUES ({placeholders})", params)
                    stats[source] += 1
                except ValueError as error:
                    result = db.execute("INSERT INTO quarantine(source, raw, reason) VALUES (?,?,?) "
                                        "ON CONFLICT(source,raw) DO NOTHING",
                                        (source, raw, str(error)))
                    stats["quarantined" if result.rowcount else "already quarantined"] += 1
    return dict(stats)


if __name__ == "__main__":
    connection = sqlite3.connect(DATA / "swiftship.sqlite")
    print(ingest(connection))
    for source, reason in connection.execute("SELECT source, reason FROM quarantine"):
        print(source, reason)
    connection.close()
