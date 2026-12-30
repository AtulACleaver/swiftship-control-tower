"""Generate Part C from the current SQLite snapshot, without sending emails."""
import argparse
import sqlite3
from dataclasses import dataclass

from .reconcile import AS_OF, BILL, DATA, SLA, CREDIT_PERCENT, Finding, reconcile, usd, utc

REPORT = DATA.parent / "PART_C.md"


@dataclass
class Case:
    finding: Finding
    order: sqlite3.Row | None
    events: list[sqlite3.Row]
    invoices: list[sqlite3.Row]

    def scan(self, status):
        return next((e for e in self.events if e["status"] == status), None)


def evidence(db, finding):
    cursor = db.cursor()
    cursor.row_factory = sqlite3.Row
    key = (finding.order_id,)
    order = cursor.execute("SELECT * FROM orders WHERE order_id=?", key).fetchone()
    events = cursor.execute("SELECT * FROM events WHERE order_id=? AND occurred_at<=? "
                            "ORDER BY occurred_at, event_id",
                            (*key, AS_OF.strftime("%Y-%m-%dT%H:%M:%SZ"))).fetchall()
    invoices = cursor.execute("SELECT * FROM invoices WHERE order_id=? ORDER BY invoice_id", key).fetchall()
    return Case(finding, order, events, invoices)


def stamp(value):
    return utc(value).strftime("%d %b %Y at %H:%M:%S UTC")


def elapsed(delta):
    seconds = int(delta.total_seconds())
    hours, remainder = divmod(seconds, 3600)
    return f"{hours} hours" if not remainder else str(delta)


def diagnosis(case):
    f, order = case.finding, case.order
    delivered = case.scan("Delivered")
    delayed = case.scan("Delayed")
    lines = [f"**{f.order_id} · {f.carrier} · {f.tier} · {f.kind} · {usd(f.cents)}**"]
    if order:
        lines.append(f"The ERP shows {order['status'].lower()} status and a delivery promise of "
                     f"{stamp(order['promised_at'])}.")
    if delayed:
        lines.append(f"{f.carrier} reported a delay on {stamp(delayed['occurred_at'])} "
                     f"({delayed['event_id']}).")
        index = case.events.index(delayed)
        if index + 1 < len(case.events):
            following = case.events[index + 1]
            interval = utc(following["occurred_at"]) - utc(delayed["occurred_at"])
            if following["status"] == "OutForDelivery":
                lines.append(f"The next scan, out for delivery ({following['event_id']}), came "
                             f"{elapsed(interval)} later on {stamp(following['occurred_at'])}.")
    if delivered:
        lines.append(f"The first delivery confirmation was on {stamp(delivered['occurred_at'])} "
                     f"({delivered['event_id']}).")
    elif case.events:
        last = case.events[-1]
        lines.append(f"Last scan was {last['status']} on {stamp(last['occurred_at'])} "
                     f"({last['event_id']}).")
    else:
        lines.append("No tracking scans were available.")
    bills = ", ".join(f"{i['invoice_id']} billed {usd(i['amount_cents'])}" for i in case.invoices)
    rate = usd(order["rate_cents"]) if order else "unavailable"
    lines.append(f"{bills or 'No invoice found'}. Contracted shipping rate: {rate}.")
    if f.kind == SLA:
        if delivered:
            gap = utc(delivered["occurred_at"]) - utc(order["promised_at"])
            cause = f"Delivery missed the promise by {elapsed(gap)}. The scans give no reason for the delay."
            action = f"Ask {f.carrier} for the delay reason and check the customer’s credit terms."
        else:
            cause = "The deadline passed without delivery confirmation."
            action = f"Request a current location and delivery estimate from {f.carrier}."
        lines.append(f"{cause} The modeled credit is {CREDIT_PERCENT[f.tier]}% of "
                     f"{usd(order['order_cents'])}, or {usd(f.cents)}. Any invoice difference is separate.")
    elif f.kind == BILL and order["status"] == "Cancelled":
        lines.append("The charge conflicts with the ERP cancellation. Our policy assumes no charge "
                     "for cancelled shipments. The ERP has no cancellation timestamp, so we cannot "
                     "establish whether cancellation preceded shipment.")
        action = "Hold this bill and compare the cancellation history with the carrier’s authorization and delivery records."
    else:
        lines.append(f.reason + ".")
        action = f.fix + "."
    return "\n\n".join([lines[0], " ".join(lines[1:]), "**Next step** " + action])


def dispute(case):
    f = case.finding
    invoice = next(i for i in case.invoices if i["invoice_id"] == f.source_id)
    delivered = case.scan("Delivered")
    if case.order["status"] == "Cancelled":
        detail = "Our order system marks this shipment as cancelled."
        if delivered:
            detail += f" Your tracking shows delivery on {stamp(delivered['occurred_at'])}."
        request = ("Please send the dispatch authorization and any proof of delivery so we can "
                   "check them against our cancellation history. If the charge is unsupported, "
                   "please issue a credit note.")
    else:
        detail = f.reason + "."
        request = "Please provide supporting records for the charge or issue a credit note for the disputed amount."
    return f"""Subject: Invoice dispute for {f.source_id} / {f.order_id}

Hello {f.carrier} billing team,

We’re disputing {usd(f.cents)} on invoice {f.source_id} for order {f.order_id}. The invoice total is {usd(invoice['amount_cents'])} and the contracted shipping rate is {usd(case.order['rate_cents'])}.

{detail}

{request}

Thank you,
SwiftShip Logistics | Operations"""


def update(case):
    f = case.finding
    delivered = case.scan("Delivered")
    promise = stamp(case.order["promised_at"])
    if delivered:
        detail = (f"We promised delivery by {promise}. {f.carrier} confirmed delivery on "
                  f"{stamp(delivered['occurred_at'])}.")
        action = "We’ll ask the carrier what caused the delay and check whether a service credit applies."
    else:
        detail = f"We promised delivery by {promise} and have yet to receive delivery confirmation."
        action = f"We’ll contact {f.carrier} for the shipment’s location and an updated delivery estimate."
    return f"""Subject: Delivery update for {f.order_id}

Hello,

I’m sorry we missed the delivery commitment for your order {f.order_id}. {detail}

{action} We’ll follow up within one business day, even if we’re still waiting for the carrier.

SwiftShip Logistics | Customer Operations"""


def render(db):
    findings = reconcile(db)
    sections = ["# SwiftShip exception review", f"Snapshot as of {AS_OF.isoformat()}. "
                "Amounts are exposure under the sample policies, not confirmed losses."]
    for rank, finding in enumerate(findings[:3], 1):
        sections.append(f"## {rank}. " + diagnosis(evidence(db, finding)))
    for kind, title, template in [(BILL, "Carrier dispute", dispute), (SLA, "Customer update", update)]:
        finding = next((f for f in findings if f.kind == kind), None)
        draft = template(evidence(db, finding)) if finding else "No eligible case."
        sections.append(f"## {title}\n\n```text\n{draft}\n```")
    return "\n\n".join(sections) + "\n"


def verify(db, report):
    if report != render(db):
        raise ValueError("Report differs from the database-backed templates. Review before use.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Verify existing report without writing")
    args = parser.parse_args()
    db = sqlite3.connect((DATA / "swiftship.sqlite").as_uri() + "?mode=ro", uri=True)
    try:
        db.execute("BEGIN")
        if not args.check:
            REPORT.write_text(render(db), encoding="utf-8")
        verify(db, REPORT.read_text(encoding="utf-8"))
        print(f"Verified {REPORT.name} against SQLite")
    finally:
        db.close()


if __name__ == "__main__":
    main()
