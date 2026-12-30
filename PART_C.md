# swiftship exception review

these are the three biggest individual issues I found as of 30 Dec 2026 at 12:00 UTC. these amounts show what’s at risk right now, and we still need to confirm what we owe or can recover.

## 1. **ORD-1056 · Cobalt · Enterprise · SLA breach · $190.00**

Cobalt delivered this order 72 hours late, and the scans don’t say why. at 10% of $1,900.00, the credit comes to $190.00.

we promised delivery by 10 Dec 2026 at 18:00:00 UTC. Cobalt reported a delay on 10 Dec 2026 at 16:00:00 UTC (EV-1056-2), which gave us 2 hours before the deadline to step in. the next scan, out for delivery (EV-1056-3), came 68 hours later on 13 Dec 2026 at 12:00:00 UTC. Cobalt confirmed delivery on 13 Dec 2026 at 18:00:00 UTC (EV-1056-4).

INV-1056 billed $105.00. Contracted shipping rate: $80.00. that same $25.00 excess appears on 7 invoices across Atlas, Beacon, and Cobalt.

**next step** I’d ask Cobalt for the dispatch log and confirm with Finance what credit the customer qualifies for. I’d also check whether that surcharge is in the carriers’ rate agreements.

## 2. **ORD-1042 · Atlas · Enterprise · SLA breach · $155.00**

what stood out to me here was the timing. when Atlas first marked this order out for delivery, it was already 66 hours late, and it arrived 6 hours later, bringing the total delay to 72 hours. the scans give no reason for the holdup.

- 20 Dec 2026 at 16:00:00 UTC | delay reported (EV-1042-2)
- 20 Dec 2026 at 18:00:00 UTC | delivery promised
- 23 Dec 2026 at 12:00:00 UTC | out for delivery (EV-1042-3)
- 23 Dec 2026 at 18:00:00 UTC | delivered (EV-1042-4)

we may owe the customer $155.00 (10% of $1,550.00), and there’s also a separate issue on the invoice.

INV-1042 billed $150.00. Contracted shipping rate: $100.00. Only INV-1042 exceeds its rate by exactly $50.00 in this batch.

**next step** I’d ask Atlas when this shipment reached the depot and when it left. we also need an itemized breakdown of INV-1042 before approving the excess.

## 3. **ORD-1037 · Beacon · Standard · Billing overcharge · $130.00**

the first thing I’d check here is when we cancelled this order. our rule assumes there’s no charge for cancelled orders, and there’s no cancellation timestamp in the ERP, so we can’t tell if it had already shipped.

we promised delivery by 15 Dec 2026 at 18:00:00 UTC. Beacon confirmed delivery on 18 Dec 2026 at 18:00:00 UTC (EV-1037-4).

INV-1037 billed $130.00. Contracted shipping rate: $130.00.

**next step** I’d hold this bill until we compare our cancellation log with the carrier’s dispatch approval and proof of delivery.

## carrier dispute

```text
Subject: Invoice dispute for INV-1037 / ORD-1037

hi Beacon team,

we’re disputing $130.00 on invoice INV-1037 for order ORD-1037. the amount matches the rate we agreed on.

our order system marks this shipment as cancelled. your tracking shows delivery on 18 Dec 2026 at 18:00:00 UTC.

could you share the dispatch approval and proof of delivery so we can check them against our cancellation log? if the charge went through in error, we’re asking for a credit note.

thanks,
SwiftShip Logistics | Operations
```

## customer update

```text
Subject: Delivery update for ORD-1056

hello,

I’m sorry we missed the delivery date for your order ORD-1056. we promised delivery by 10 Dec 2026 at 18:00 UTC, and Cobalt confirmed it arrived on 13 Dec 2026 at 18:00 UTC.

I’m following up with Cobalt on what caused the delay and checking whether a service credit applies. I’ll update you within one business day, even if I’m still waiting on the carrier.

best,
SwiftShip Logistics | Customer Operations
```
