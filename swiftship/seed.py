"""Generate a repeatable, fictional December batch. Never use the wall clock."""
import csv
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

AS_OF = datetime(2026, 12, 30, 12, tzinfo=timezone.utc)
DATA = Path(__file__).resolve().parents[1] / "data"


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def generate(folder=DATA):
    folder.mkdir(parents=True, exist_ok=True)
    orders, events, invoices = [], [], []
    for i in range(1, 61):
        order = f"ORD-{1000+i}"
        carrier = ["Atlas", "Beacon", "Cobalt"][i % 3]
        promised = AS_OF.replace(day=2 + i % 24, hour=18)
        if i == 42:
            promised = promised.replace(day=20)
        date_format = "%d/%m/%Y %H:%M" if i % 2 else "%Y-%m-%dT%H:%M:%SZ"
        rate = 80 + (i % 8) * 10
        cancelled = i in (11, 37)
        orders.append(dict(order_id=order, carrier=carrier,
                           tier="Enterprise" if i % 2 == 0 else "Standard",
                           promised_at=promised.strftime(date_format),
                           status="Cancelled" if cancelled else "Active",
                           order_usd=f"{500+i*25}.00", rate_usd=f"{rate}.00"))

        # Cancelled shipments normally have no tracking. One contradicts the ERP.
        if not cancelled or i == 37:
            timeline = [("PickedUp", -48), ("InTransit", -24)]
            if i not in (5, 19, 28, 53):
                late = i % 7 == 0 or i == 37
                if late:
                    timeline.append(("Delayed", -2))
                timeline.extend([("OutForDelivery", 66 if late else -6),
                                 ("Delivered", 72 if late else -1)])
            for step, (status, hours) in enumerate(timeline):
                stamp = promised + timedelta(hours=hours)
                events.append(dict(event_id=f"EV-{1000+i}-{step}", order_id=order,
                                   status=status, occurred_at=stamp.strftime("%Y-%m-%dT%H:%M:%SZ")))

        charge = rate + (50 if i == 42 else 25 if i % 8 == 0 else 0)
        invoices.append(dict(invoice_id=f"INV-{1000+i}", order_id=order,
                             amount_usd=f"{charge}.00"))

    events[0], events[1] = events[1], events[0]
    events.extend([events[0].copy(), dict(events[0], event_id="EV-X", order_id="ORD-9999"),
                   dict(events[0], event_id="EV-BAD", occurred_at="yesterday")])
    orders.extend([orders[0].copy(), dict(orders[1], order_id="ORD-1061", carrier="")])
    invoices.extend([dict(invoices[3], invoice_id="INV-REISSUE"),
                     dict(invoices[0], invoice_id="INV-X", order_id="ORD-9999"),
                     dict(invoices[0], invoice_id="INV-BAD", amount_usd="unknown")])
    write_csv(folder / "orders.csv", orders)
    write_csv(folder / "invoices.csv", invoices)
    (folder / "tracking.json").write_text(json.dumps(events, indent=2)+"\n", encoding="utf-8")
    print(f"Raw rows: {len(orders)} orders, {len(events)} events, {len(invoices)} invoices")


if __name__ == "__main__":
    generate()
