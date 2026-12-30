# SwiftShip exception review

Snapshot as of 2026-12-30T12:00:00+00:00. Amounts are exposure under the sample policies, not confirmed losses.

## 1. **ORD-1056 · Cobalt · Enterprise · SLA breach · $190.00**

Delivery missed the promise by 72 hours. The scans give no reason for the delay. The modeled credit is 10% of $1,900.00, or $190.00.

The ERP shows active status and a delivery promise of 10 Dec 2026 at 18:00:00 UTC. Cobalt reported a delay on 10 Dec 2026 at 16:00:00 UTC (EV-1056-2). That left 2 hours to act before the deadline. The next scan, out for delivery (EV-1056-3), came 68 hours later on 13 Dec 2026 at 12:00:00 UTC. The first delivery confirmation was on 13 Dec 2026 at 18:00:00 UTC (EV-1056-4).

INV-1056 billed $105.00. Contracted shipping rate: $80.00. The same $25.00 excess appears on 7 invoices across Atlas, Beacon, Cobalt.

**Next step** Ask Cobalt for the dispatch log and check the customer’s credit terms. Compare the rate cards for a common surcharge before disputing these invoices.

## 2. **ORD-1042 · Atlas · Enterprise · SLA breach · $155.00**

Delivery missed the promise by 72 hours. The scans give no reason for the delay. The modeled credit is 10% of $1,550.00, or $155.00.

The ERP shows active status and a delivery promise of 20 Dec 2026 at 18:00:00 UTC. Atlas reported a delay on 20 Dec 2026 at 16:00:00 UTC (EV-1042-2). That left 2 hours to act before the deadline. The next scan, out for delivery (EV-1042-3), came 68 hours later on 23 Dec 2026 at 12:00:00 UTC. The first delivery confirmation was on 23 Dec 2026 at 18:00:00 UTC (EV-1042-4).

INV-1042 billed $150.00. Contracted shipping rate: $100.00. Only INV-1042 exceeds its rate by exactly $50.00 in this batch.

**Next step** Ask Atlas for the dispatch log and check the customer’s credit terms. Ask for an itemized breakdown of INV-1042 before approving the excess.

## 3. **ORD-1037 · Beacon · Standard · Billing overcharge · $130.00**

The charge conflicts with the ERP cancellation. Our policy assumes no charge for cancelled shipments. The ERP has no cancellation timestamp, so we cannot establish whether cancellation preceded shipment.

The ERP shows cancelled status and a delivery promise of 15 Dec 2026 at 18:00:00 UTC. The first delivery confirmation was on 18 Dec 2026 at 18:00:00 UTC (EV-1037-4).

INV-1037 billed $130.00. Contracted shipping rate: $130.00.

**Next step** Hold this bill and compare the cancellation history with the carrier’s authorization and delivery records.

## Carrier dispute

```text
Subject: Invoice dispute for INV-1037 / ORD-1037

Hello Beacon billing team,

We’re disputing $130.00 on invoice INV-1037 for order ORD-1037. The amount matches our agreed rate. We need to verify whether the shipment was authorized.

Our order system marks this shipment as cancelled. Your tracking shows delivery on 18 Dec 2026 at 18:00:00 UTC.

Please send the dispatch authorization and any proof of delivery so we can check them against our cancellation history. If the charge is unsupported, please issue a credit note.

Thank you,
SwiftShip Logistics | Operations
```

## Customer update

```text
Subject: Delivery update for ORD-1056

Hello,

I’m sorry your order ORD-1056 was delayed. We promised delivery by 10 Dec 2026 at 18:00 UTC. Cobalt confirmed delivery on 13 Dec 2026 at 18:00 UTC.

We’ll ask the carrier what caused the delay and check whether a service credit applies. We’ll update you within one business day, even if the carrier hasn’t replied.

SwiftShip Logistics | Customer Operations
```
