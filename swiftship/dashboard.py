import sqlite3
from dataclasses import asdict

from .diagnose import evidence
from .replay import pending
from .reconcile import AS_OF, BILL, SLA, TOLERANCE_CENTS, reconcile, summarize, usd


def record(row):
    fields = {}
    for key in row.keys():
        if key == "raw":
            continue
        if key.endswith("_cents"):
            fields[key.removesuffix("_cents")] = usd(row[key])
        else:
            fields[key] = row[key]
    return fields


def breakdown(findings, field):
    rows = []
    for name, count, cents in summarize(findings, field):
        orders = {item.order_id for item in findings if getattr(item, field) == name}
        rows.append(dict(name=name, count=count, orders=len(orders), cents=cents, amount=usd(cents)))
    return rows


def dashboard(db, carrier="", tier="", kind=""):
    db.row_factory = sqlite3.Row
    findings = reconcile(db)
    orders = db.execute("SELECT carrier, tier, status FROM orders").fetchall()
    carriers = set()
    tiers = set()
    active = 0
    for order in orders:
        carriers.add(order["carrier"])
        tiers.add(order["tier"])
        if carrier and carrier != order["carrier"]:
            continue
        if tier and tier != order["tier"]:
            continue
        if order["status"] == "Active":
            active += 1

    # Financial KPIs use the full carrier and tier cohort. Type narrows the queue.
    order_totals = {}
    for finding in findings:
        key = finding.order_id
        order_totals[key] = order_totals.get(key, 0) + finding.cents

    tier_findings = []
    cohort = []
    queue = []
    for finding in findings:
        carriers.add(finding.carrier)
        tiers.add(finding.tier)
        if tier and finding.tier != tier:
            continue
        tier_findings.append(finding)
        if carrier and finding.carrier != carrier:
            continue
        cohort.append(finding)
        if kind and finding.kind != kind:
            continue
        case = evidence(db, finding)
        item = asdict(finding)
        item["amount"] = usd(finding.cents)
        item["order_total_cents"] = order_totals[finding.order_id]
        item["order_total"] = usd(item["order_total_cents"])
        item["order"] = record(case.order) if case.order else None
        item["events"] = [record(event) for event in case.events]
        item["invoices"] = []
        for invoice in case.invoices:
            bill = record(invoice)
            if case.order:
                difference = invoice["amount_cents"] - case.order["rate_cents"]
                if difference > TOLERANCE_CENTS:
                    bill["above_rate"] = usd(difference)
            item["invoices"].append(bill)
        queue.append(item)

    breaches = sum(item.kind == SLA for item in cohort)
    bills = [item for item in cohort if item.kind == BILL]
    total = sum(item.cents for item in cohort)
    return dict(
        snapshot=AS_OF.strftime("%d %b %Y, %H:%M UTC"),
        carriers=sorted(carriers),
        tiers=sorted(tiers),
        kinds=sorted({item.kind for item in findings}),
        total=usd(total),
        total_cents=total,
        count=len(cohort),
        active=active,
        breaches=breaches,
        rate=f"{breaches / active:.1%}" if active else "N/A",
        bills=len(bills),
        disputed=usd(sum(item.cents for item in bills)),
        quarantine=pending(db),
        by_carrier=breakdown(cohort, "carrier"),
        carrier_options=breakdown(tier_findings, "carrier"),
        by_kind=breakdown(cohort, "kind"),
        queue=queue,
    )
