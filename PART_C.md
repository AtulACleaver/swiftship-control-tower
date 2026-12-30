# SwiftShip exception review

These are the three biggest individual issues I found as of 30 Dec 2026 at 12:00 UTC. These amounts show what’s at risk right now, and we still need to confirm what we owe or can recover.

## 1. **ORD-1056 · Cobalt · Enterprise · SLA breach · $190.00**

Cobalt delivered this order 72 hours late, and the scans don’t say why. At 10% of $1,900.00, the credit comes to $190.00.

We promised delivery by 10 Dec 2026 at 18:00:00 UTC. Cobalt reported a delay on 10 Dec 2026 at 16:00:00 UTC (EV-1056-2), which gave us 2 hours before the deadline to step in. The next scan, out for delivery (EV-1056-3), came 68 hours later on 13 Dec 2026 at 12:00:00 UTC. Cobalt confirmed delivery on 13 Dec 2026 at 18:00:00 UTC (EV-1056-4).

INV-1056 billed $105.00. Contracted shipping rate: $80.00. That same $25.00 excess appears on 7 invoices across Atlas, Beacon, and Cobalt.

**Next step** I’d ask Cobalt for the dispatch log and confirm with Finance what credit the customer qualifies for. I’d also check whether that surcharge is in the carriers’ rate agreements.

## 2. **ORD-1042 · Atlas · Enterprise · SLA breach · $155.00**

What stood out to me here was the timing. When Atlas first marked this order out for delivery, it was already 66 hours late, and it arrived 6 hours later, bringing the total delay to 72 hours. The scans give no reason for the holdup.

- 20 Dec 2026 at 16:00:00 UTC | Delay reported (EV-1042-2)
- 20 Dec 2026 at 18:00:00 UTC | Delivery promised
- 23 Dec 2026 at 12:00:00 UTC | Out for delivery (EV-1042-3)
- 23 Dec 2026 at 18:00:00 UTC | Delivered (EV-1042-4)

We may owe the customer $155.00 (10% of $1,550.00), and there’s also a separate issue on the invoice.

INV-1042 billed $150.00. Contracted shipping rate: $100.00. Only INV-1042 exceeds its rate by exactly $50.00 in this batch.

**Next step** I’d ask Atlas when this shipment reached the depot and when it left. We also need an itemized breakdown of INV-1042 before approving the excess.

## 3. **ORD-1037 · Beacon · Standard · Billing overcharge · $130.00**

The first thing I’d check here is when we cancelled this order. Our rule assumes there’s no charge for cancelled orders, and there’s no cancellation timestamp in the ERP, so we can’t tell if it had already shipped.

We promised delivery by 15 Dec 2026 at 18:00:00 UTC. Beacon confirmed delivery on 18 Dec 2026 at 18:00:00 UTC (EV-1037-4).

INV-1037 billed $130.00. Contracted shipping rate: $130.00.

**Next step** I’d hold this bill until we compare our cancellation log with the carrier’s dispatch approval and proof of delivery.

## Carrier dispute

```text
Subject: Invoice dispute for INV-1037 / ORD-1037

Hi Beacon team,

We’re disputing $130.00 on invoice INV-1037 for order ORD-1037. The amount matches the rate we agreed on.

Our order system marks this shipment as cancelled. Your tracking shows delivery on 18 Dec 2026 at 18:00:00 UTC.

Could you share the dispatch approval and proof of delivery so we can check them against our cancellation log? If the charge went through in error, we’re asking for a credit note.

Thanks,
SwiftShip Logistics | Operations
```

## Customer update

```text
Subject: Delivery update for ORD-1056

Hello,

I’m sorry we missed the delivery date for your order ORD-1056. We promised delivery by 10 Dec 2026 at 18:00 UTC, and Cobalt confirmed it arrived on 13 Dec 2026 at 18:00 UTC.

I’m following up with Cobalt on what caused the delay and checking whether a service credit applies. I’ll update you within one business day, even if I’m still waiting on the carrier.

Best,
SwiftShip Logistics | Customer Operations
```
