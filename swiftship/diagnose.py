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


def stamp(value, brief=False):
    if brief and utc(value).second == 0:
        return utc(value).strftime("%d %b %Y at %H:%M UTC")
    return utc(value).strftime("%d %b %Y at %H:%M:%S UTC")


def elapsed(delta):
    seconds = int(delta.total_seconds())
    hours, remainder = divmod(seconds, 3600)
    return f"{hours} hours" if not remainder else str(delta)


def billing_context(order_id, findings):
    differences = [item for item in findings if item.fix == "Enforce contracted rates"]
    for item in differences:
        if item.order_id != order_id:
            continue
        matches = [bill for bill in differences if bill.cents == item.cents]
        amount = usd(item.cents)
        if len(matches) == 1:
            return (f"Only {item.source_id} exceeds its rate by exactly {amount} in this batch.",
                    f"We also need an itemized breakdown of {item.source_id} before approving the excess.")
        carriers = sorted({bill.carrier for bill in matches})
        carrier_list = ", ".join(carriers[:-1]) + f", and {carriers[-1]}" if len(carriers) > 1 else carriers[0]
        return (f"That same {amount} excess appears on {len(matches)} invoices across {carrier_list}.",
                "I’d also check whether that surcharge is in the carriers’ rate agreements.")
    return "", ""


def diagnosis(case, findings, previous_delays):
    f, order = case.finding, case.order
    delivered = case.scan("Delivered")
    delayed = case.scan("Delayed")
    lines = [f"**{f.order_id} · {f.carrier} · {f.tier} · {f.kind} · {usd(f.cents)}**"]
    if order:
        lines.append(f"We promised delivery by "
                     f"{stamp(order['promised_at'])}.")
    if delayed and f.kind == SLA:
        lines.append(f"{f.carrier} reported a delay on {stamp(delayed['occurred_at'])} "
                     f"({delayed['event_id']}),")
        warning = utc(order["promised_at"]) - utc(delayed["occurred_at"])
        if warning.total_seconds() > 0:
            lines.append(f"which gave us {elapsed(warning)} before the deadline to step in.")
        index = case.events.index(delayed)
        if index + 1 < len(case.events):
            following = case.events[index + 1]
            interval = utc(following["occurred_at"]) - utc(delayed["occurred_at"])
            if following["status"] == "OutForDelivery":
                lines.append(f"The next scan, out for delivery ({following['event_id']}), came "
                             f"{elapsed(interval)} later on {stamp(following['occurred_at'])}.")
    if delivered:
        lines.append(f"{f.carrier} confirmed delivery on {stamp(delivered['occurred_at'])} "
                     f"({delivered['event_id']}).")
    elif case.events:
        last = case.events[-1]
        lines.append(f"Last scan was {last['status']} on {stamp(last['occurred_at'])} "
                     f"({last['event_id']}).")
    else:
        lines.append("No tracking scans were available.")
    bills = ", ".join(f"{i['invoice_id']} billed {usd(i['amount_cents'])}" for i in case.invoices)
    rate = usd(order["rate_cents"]) if order else "unavailable"
    paragraphs = [lines[0], " ".join(lines[1:])]
    billing = f"{bills or 'No invoice found'}. Contracted shipping rate: {rate}."
    if f.kind == SLA:
        if delivered:
            gap = utc(delivered["occurred_at"]) - utc(order["promised_at"])
            cause = f"{f.carrier} delivered this order {elapsed(gap)} late, and the scans don’t say why."
            action = f"I’d ask {f.carrier} for the dispatch log and confirm with Finance what credit the customer qualifies for."
        else:
            cause = "The deadline passed without delivery confirmation."
            action = f"I’d ask {f.carrier} where the shipment is right now and get an updated delivery estimate."
        paragraphs.insert(1, f"{cause} At {CREDIT_PERCENT[f.tier]}% of "
                     f"{usd(order['order_cents'])}, the credit comes to {usd(f.cents)}.")
        context, check = billing_context(f.order_id, findings)
        dispatch = case.scan("OutForDelivery")
        if delivered and dispatch and gap in previous_delays:
            promise = utc(order["promised_at"])
            departure = utc(dispatch["occurred_at"])
            arrival = utc(delivered["occurred_at"])
            if promise < departure < arrival:
                paragraphs[1] = (
                    f"What stood out to me here was the timing. When {f.carrier} first marked this order out for delivery, it was already "
                    f"{elapsed(departure - promise)} late, and it arrived {elapsed(arrival - departure)} "
                    f"later, bringing the total delay to {elapsed(arrival - promise)}. "
                    "The scans give no reason for the holdup."
                )
                timeline = [(promise, "Delivery promised")]
                labels = {"Delayed": "Delay reported", "OutForDelivery": "Out for delivery", "Delivered": "Delivered"}
                for scan in (delayed, dispatch, delivered):
                    if scan:
                        label = labels[scan["status"]]
                        timeline.append((utc(scan["occurred_at"]), f"{label} ({scan['event_id']})"))
                paragraphs[2] = "\n".join(
                    f"- {time:%d %b %Y at %H:%M:%S UTC} | {label}" for time, label in sorted(timeline)
                )
                paragraphs.append(
                    f"We may owe the customer {usd(f.cents)} "
                    f"({CREDIT_PERCENT[f.tier]}% of {usd(order['order_cents'])}), and there’s also a separate issue on the invoice."
                )
                action = f"I’d ask {f.carrier} when this shipment reached the depot and when it left."
        if delivered:
            previous_delays.add(gap)
        if context:
            billing += " " + context
            action += " " + check
    elif f.kind == BILL and order["status"] == "Cancelled":
        paragraphs.insert(1, "The first thing I’d check here is when we cancelled this order. Our rule assumes there’s no charge "
                     "for cancelled orders, and there’s no cancellation timestamp in the ERP, so we can’t "
                     "tell if it had already shipped.")
        action = "I’d hold this bill until we compare our cancellation log with the carrier’s dispatch approval and proof of delivery."
    else:
        paragraphs.insert(1, f.reason + ".")
        action = f.fix + "."
    paragraphs.extend([billing, "**Next step** " + action])
    return "\n\n".join(paragraphs)


def dispute(case):
    f = case.finding
    invoice = next(i for i in case.invoices if i["invoice_id"] == f.source_id)
    delivered = case.scan("Delivered")
    if case.order["status"] == "Cancelled":
        detail = "Our order system marks this shipment as cancelled."
        if delivered:
            detail += f" Your tracking shows delivery on {stamp(delivered['occurred_at'])}."
        request = ("Could you share the dispatch approval and proof of delivery so we can check them against our cancellation log? "
                   "If the charge went through in error, we’re asking for a credit note.")
    else:
        detail = f.reason + "."
        request = "We’re asking for supporting records on the charge or a credit note for the disputed amount."
    if invoice["amount_cents"] == case.order["rate_cents"]:
        pricing = "The amount matches the rate we agreed on."
    else:
        pricing = f"The invoice totals {usd(invoice['amount_cents'])} against a rate of {usd(case.order['rate_cents'])}."
    return "\n\n".join([
        f"Subject: Invoice dispute for {f.source_id} / {f.order_id}",
        f"Hi {f.carrier} team,",
        f"We’re disputing {usd(f.cents)} on invoice {f.source_id} for order {f.order_id}. {pricing}",
        detail,
        request,
        "Thanks,\nSwiftShip Logistics | Operations",
    ])


def update(case):
    f = case.finding
    delivered = case.scan("Delivered")
    promise = stamp(case.order["promised_at"], brief=True)
    if delivered:
        detail = (f"We promised delivery by {promise}, and {f.carrier} confirmed it arrived on "
                  f"{stamp(delivered['occurred_at'], brief=True)}.")
        action = f"I’m following up with {f.carrier} on what caused the delay and checking whether a service credit applies."
    else:
        detail = f"We promised delivery by {promise} and have yet to receive delivery confirmation."
        action = f"I’m following up with {f.carrier} for the shipment’s location and an updated delivery estimate."
    return "\n\n".join([
        f"Subject: Delivery update for {f.order_id}",
        "Hello,",
        f"I’m sorry we missed the delivery date for your order {f.order_id}. {detail}",
        action + " I’ll update you within one business day, even if I’m still waiting on the carrier.",
        "Best,\nSwiftShip Logistics | Customer Operations",
    ])


def render(db):
    findings = reconcile(db)
    sections = ["# SwiftShip exception review", f"These are the three biggest individual issues I found as of {AS_OF:%d %b %Y at %H:%M UTC}. "
                "These amounts show what’s at risk right now, and we still need to confirm what we owe or can recover."]
    previous_delays = set()
    for rank, finding in enumerate(findings[:3], 1):
        sections.append(f"## {rank}. " + diagnosis(evidence(db, finding), findings, previous_delays))
    for kind, title, template in [(BILL, "Carrier dispute", dispute), (SLA, "Customer update", update)]:
        finding = next((f for f in findings if f.kind == kind), None)
        draft = template(evidence(db, finding)) if finding else "No eligible case."
        sections.append(f"## {title}\n\n```text\n{draft}\n```")
    return "\n\n".join(sections) + "\n"


def verify(db, report):
    if report != render(db):
        raise ValueError("Report differs from the database-backed templates. Review before use.")


def main():
    parser = argparse.ArgumentParser(description="Generate or check the exception review.")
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
