"""Part B. Read a normalized SQLite snapshot and explain each exposure in cents."""
import sqlite3
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from .seed import AS_OF, DATA

# Illustrative contract terms, to be confirmed with SwiftShip.
CREDIT_PERCENT = {"Enterprise": 10, "Standard": 5}
TOLERANCE_CENTS = 100
SLA = "SLA breach"
BILL = "Billing overcharge"
STALL = "Stalled shipment"
CONFLICT = "Orphan or conflict"


@dataclass(frozen=True)
class Finding:
    order_id: str
    carrier: str
    tier: str
    kind: str
    cents: int
    fix: str
    reason: str
    source_id: str


def utc(stamp):
    return datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def shipping(order, events, as_of, add):
    """Events are oldest first. A delivery is terminal, even if a later scan conflicts."""
    if order["status"] == "Cancelled":
        if events:
            add(CONFLICT, 0, "Verify cancellations", "Tracking on cancelled order",
                events[0]["event_id"])
        return

    delivered = next((e for e in events if e["status"] == "Delivered"), None)
    if delivered:
        for event in events:
            if event["occurred_at"] >= delivered["occurred_at"] and event["status"] != "Delivered":
                add(CONFLICT, 0, "Verify delivery scans", "Non-delivered status at or after delivery",
                    event["event_id"])
    elif events and as_of - utc(events[-1]["occurred_at"]) > timedelta(hours=48):
        add(STALL, 0, "Request carrier update", f"Last scan {events[-1]['occurred_at']}",
            events[-1]["event_id"])

    end = utc(delivered["occurred_at"]) if delivered else as_of
    if end > utc(order["promised_at"]):
        percent = CREDIT_PERCENT[order["tier"]]
        credit = (order["order_cents"] * percent + 50) // 100  # half cent rounds up
        evidence = f"Delivered {delivered['occurred_at']}" if delivered else f"Open at {as_of.isoformat()}"
        add(SLA, credit, "Prevent late deliveries" if delivered else "Escalate overdue orders",
            f"{evidence}, promised {order['promised_at']}, modeled credit {percent}%",
            delivered["event_id"] if delivered else order["order_id"])


def billing(order, invoices, add):
    if not invoices:
        return
    rate = order["rate_cents"]
    # One shipment per order. No invoice issue time, so prefer the closest rate.
    primary = min(invoices, key=lambda i: (abs(i["amount_cents"] - rate), i["invoice_id"]))
    for invoice in invoices:
        amount, ref = invoice["amount_cents"], invoice["invoice_id"]
        if order["status"] == "Cancelled":
            add(BILL, amount, "Block cancelled charges", "Cancelled order billed", ref)
        elif ref != primary["invoice_id"]:
            add(BILL, amount, "Block duplicate bills", f"Extra bill alongside {primary['invoice_id']}", ref)
        elif amount - rate > TOLERANCE_CENTS:
            add(BILL, amount - rate, "Enforce contracted rates",
                f"Billed {usd(amount)} vs contracted {usd(rate)}", ref)


def reconcile(db, as_of=AS_OF):
    """Compute fresh results without modifying the imported source tables."""
    cursor = db.cursor()
    cursor.row_factory = sqlite3.Row
    orders = {o["order_id"]: o for o in cursor.execute("SELECT * FROM orders")}
    tracking, bills = defaultdict(list), defaultdict(list)
    for event in cursor.execute("SELECT * FROM events ORDER BY occurred_at, event_id"):
        if utc(event["occurred_at"]) <= as_of:
            tracking[event["order_id"]].append(event)
    for invoice in cursor.execute("SELECT * FROM invoices ORDER BY invoice_id"):
        bills[invoice["order_id"]].append(invoice)

    results = []
    for key in sorted(orders.keys() | tracking.keys() | bills.keys()):
        order = orders.get(key)
        carrier = order["carrier"] if order else "Unknown"
        tier = order["tier"] if order else "Unknown"

        def add(kind, cents, fix, reason, source_id):
            results.append(Finding(key, carrier, tier, kind, cents, fix, reason, source_id))

        if not order:
            for event in tracking[key]:
                add(CONFLICT, 0, "Match missing orders", "Tracking without ERP order", event["event_id"])
            for invoice in bills[key]:
                add(CONFLICT, invoice["amount_cents"], "Match missing orders",
                    "Hold unmatched invoice for review", invoice["invoice_id"])
            continue
        shipping(order, tracking[key], as_of, add)
        billing(order, bills[key], add)
    return sorted(results, key=lambda f: (-f.cents, f.order_id, f.kind, f.source_id))


def summarize(findings, field):
    groups = defaultdict(list)
    for item in findings:
        groups[getattr(item, field)].append(item.cents)
    totals = [(name, len(values), sum(values)) for name, values in groups.items()]
    return sorted(totals, key=lambda row: (-row[2], row[0]))


def usd(cents):
    return f"${cents // 100:,}.{cents % 100:02d}"


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--order", help="Explain an order, for example ORD-1042")
    args = parser.parse_args()
    db = sqlite3.connect((DATA / "swiftship.sqlite").as_uri() + "?mode=ro", uri=True)
    try:
        findings = reconcile(db)
    finally:
        db.close()
    print(f"Snapshot {AS_OF.isoformat()}")
    if args.order:
        findings = [f for f in findings if f.order_id == args.order]
    print(f"{len(findings)} exceptions across {len({f.order_id for f in findings})} orders"
          f" | Exposure {usd(sum(f.cents for f in findings))}")
    if args.order:
        for f in findings:
            print(f"{f.order_id} {f.carrier} {f.tier} | {f.kind} {usd(f.cents)} | {f.source_id} | {f.reason}")
        return
    for field, title in (("kind", "Exception type"), ("carrier", "Carrier"), ("fix", "Top 3 fixes")):
        rows = summarize(findings, field)
        print(f"\n{title:30} {'Flags':>5} {'Exposure':>12}")
        for name, count, cents in (rows[:3] if field == "fix" else rows):
            print(f"{name:30} {count:5} {usd(cents):>12}")


if __name__ == "__main__":
    main()
