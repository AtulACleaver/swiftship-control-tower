# SwiftShip exception review

These are the three largest individual issues I found as of 30 Dec 2026 at 12:00 UTC. The amounts show what’s at risk. We still need to confirm what we owe or can recover.

## 1. **ORD-1056 · Cobalt · Enterprise · SLA breach · $190.00**

Cobalt delivered this order 72 hours late. The scans don’t tell us what caused the delay. At 10% of $1,900.00, the credit would come to $190.00.

We promised delivery by 10 Dec 2026 at 18:00:00 UTC. Cobalt reported a delay on 10 Dec 2026 at 16:00:00 UTC (EV-1056-2). That gave us 2 hours to follow up before the deadline. The next scan, out for delivery (EV-1056-3), came 68 hours later on 13 Dec 2026 at 12:00:00 UTC. Cobalt confirmed delivery on 13 Dec 2026 at 18:00:00 UTC (EV-1056-4).

INV-1056 billed $105.00. Contracted shipping rate: $80.00. The same $25.00 excess appears on 7 invoices across Atlas, Beacon, Cobalt.

**Next step** I’d ask Cobalt for the dispatch log and check what credit the customer qualifies for. I’d also check whether the same surcharge appears in the carriers’ rate agreements.

## 2. **ORD-1042 · Atlas · Enterprise · SLA breach · $155.00**

What stood out to me here was the timing. When Atlas first marked the order out for delivery, it was already 66 hours late. It arrived 6 hours later, bringing the total delay to 72 hours. We still don’t know what held it up.

- 20 Dec 2026 at 16:00:00 UTC | Delay reported (EV-1042-2)
- 20 Dec 2026 at 18:00:00 UTC | Delivery promised
- 23 Dec 2026 at 12:00:00 UTC | Out for delivery (EV-1042-3)
- 23 Dec 2026 at 18:00:00 UTC | Delivered (EV-1042-4)

We may owe the customer $155.00 (10% of $1,550.00). There’s also a separate issue with the invoice.

INV-1042 billed $150.00. Contracted shipping rate: $100.00. Only INV-1042 exceeds its rate by exactly $50.00 in this batch.

**Next step** Ask Atlas when the shipment reached the depot and when it left. Request an itemized breakdown of INV-1042 before approving the excess.

## 3. **ORD-1037 · Beacon · Standard · Billing overcharge · $130.00**

The first thing I’d check is when we cancelled this order. We’ve assumed there’s no charge for cancelled orders. There’s no cancellation timestamp in the ERP, so we can’t tell whether the order had already shipped.

We promised delivery by 15 Dec 2026 at 18:00:00 UTC. Beacon confirmed delivery on 18 Dec 2026 at 18:00:00 UTC (EV-1037-4).

INV-1037 billed $130.00. Contracted shipping rate: $130.00.

**Next step** I’d hold the bill until we can compare our cancellation history with the carrier’s dispatch approval and proof of delivery.

## Carrier dispute

```text
Subject: Invoice dispute for INV-1037 / ORD-1037

Hi Beacon team,

We’re disputing $130.00 on invoice INV-1037 for order ORD-1037. The amount matches the rate we agreed on.

We have this order marked as cancelled on our end. Your tracking shows delivery on 18 Dec 2026 at 18:00:00 UTC.

Could you share the dispatch approval and proof of delivery? We’ll check both against our cancellation history. If the charge was made in error, please issue a credit note.

Thanks,
SwiftShip Logistics | Operations
```

## Customer update

```text
Subject: Delivery update for ORD-1056

Hello,

I’m sorry we missed the delivery date for your order ORD-1056. We said we’d deliver it by 10 Dec 2026 at 18:00 UTC. Cobalt confirmed it arrived on 13 Dec 2026 at 18:00 UTC.

I’ll check with Cobalt to find out what happened and see if you’re eligible for a service credit. I’ll get back to you within one business day, even if I’m still waiting to hear from the carrier.

Best,
SwiftShip Logistics | Customer Operations
```
