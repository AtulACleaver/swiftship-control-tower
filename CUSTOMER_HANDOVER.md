# SwiftShip Logistics | Operations handover

For the VP of Operations · 30 December 2026, 12:00 UTC · [Open the dashboard](https://swiftship-ops-atul-2026.vercel.app)

## Where I’d start

Cobalt has the most money at risk overall. So why would I start a 30-day billing pilot with Beacon?

When I looked at billing alone, **Beacon accounted for $300 of the $585** we flagged. Cobalt came to $185 and Atlas to $100. So we can check more than half of that amount by starting with one carrier.

The four overdue orders can’t wait for the pilot. None has had a scan in over 48 hours. I’d have Operations call the carriers today and give each customer a time for the next update, even if we don’t have a delivery date yet.

## What we found

We compared 60 sample orders, 237 tracking updates and 62 invoices. We found 29 issues across 21 order IDs, with **$1,636.25 at risk**.

| Where the money is | Amount at risk | What we know so far |
| --- | ---: | --- |
| 11 missed delivery promises | $961.25 | Seven orders arrived late ($670 in possible credits). The four still overdue account for $291.25. We’ve counted those four only once. |
| 11 bills to review | $585.00 | We were billed $240 for cancelled orders and $225 above agreed rates. Another $120 looks like a duplicate. |
| Three records that don’t line up | $90.00 | We have a scan and a $90 invoice (INV-X) with no matching order. Hold that bill. Beacon also shows delivery for a cancelled order (ORD-1037). Its charge is already in the $585 above. |

The delivery figures assume a credit of 10% of the order value for Enterprise customers and 5% for Standard. Finance should check the actual terms before we offer anyone a credit.

## How much could we get back?

If we recover half of Beacon’s $300, that’s **$150 over the pilot**. We haven’t confirmed any recovery yet.

Across all three carriers, the same assumption gives us **$292.50 a month** if this sample represents a typical month. That already includes Beacon. I’d check a full month of invoices and track how long reviews take before drawing any conclusions about the estimated $18,000 monthly loss.

## How I’d run the first 30 days

- **Day 1.** Assign a reviewer. In the demo, they can open an order, compare scans and invoices, correct rejected records and log decisions. Someone still needs to send the emails and arrange refunds.
- **Week 1.** Finance checks Beacon’s rates, the $1 tolerance, cancellation fees and when two bills for one order are valid. Operations records delivery performance and review time per batch.
- **Week 2.** IT sets up individual accounts in a private workspace with read-only access to ERP orders, cancellation times, scans, invoices and credit notes. Agree with Beacon on when to expect updates. Keep real data out of the public demo.
- **Week 3.** Run the pilot alongside the current process. Finance checks each bill before raising a dispute. IT tests a missed update and a repeat import.
- **Week 4.** Match credits to invoices, compare results with Week 1 and decide whether to bring in another carrier.

## If something goes wrong

**A carrier misses an update.** Don’t wait 48 hours. Check the last import against the carrier’s portal, list affected orders, alert IT and the carrier, and request a manual export. Update overdue and Enterprise customers first. Once the feed resumes, IT loads the missing period and checks the counts and latest scans against the portal.

**Rejected records pile up.** Open **Data quality** at shift change. Verify the value against the source, correct it and select **Validate and replay**. Check replay history and any new issues. If you’re unsure, leave it pending and assign a reviewer. For repeated errors, conflicting IDs or a broken file, send IT an example and the last good export.

**The dashboard switches to read-only.** You’re seeing the original sample without saved changes. Pause updates and tell IT. Once access returns, reload and check replay history and the audit log before trying again.

## What I’d ask on day 30

- **How much did we actually get back?** Aim for 50% of Beacon’s flagged amount. Match every refund or credit to a bill. Marking a case resolved doesn’t prove recovery. Report payments avoided separately.
- **Are fewer orders late?** Aim for under 10% of active orders missing their deadline and at most two stalled shipments per comparable batch. The sample had 11 of 58 active orders past their deadline (19.0%) and four stalled. Use Week 1 live figures for comparison.
- **Is the review taking less time?** Compare time per batch in Weeks 1 and 4. Every pending record should have an owner by shift end.
