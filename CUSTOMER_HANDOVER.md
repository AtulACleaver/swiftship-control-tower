# swiftship logistics | operations handover

*for the VP of Operations → [open the live dashboard](https://swiftship-ops-atul-2026.vercel.app)*

I went through the sample of orders, carrier scans, and invoices, and the issue is clear. three systems don’t talk to each other, so late deliveries, bad invoices, and unlinked records sit unresolved until someone catches them by hand.

## where I’d start

Cobalt has the most money at risk overall ($651.25), yet I’d start a 30-day billing pilot with **Beacon**.

when you look at billing alone, **Beacon accounts for $300.00 of the $585.00** flagged across the batch (Cobalt is $185.00, Atlas is $100.00). starting with Beacon lets Finance test disputes on more than half the billing exposure without chasing three carriers at once.

the **four overdue orders with no scan in over 48 hours** can’t wait for that pilot ($291.25 in potential credits). Operations should call those carriers today and give each customer a time for the next update, even without a firm delivery date.

## what we found

we matched 60 valid ERP orders against 237 tracking updates and 62 invoices, and quarantined 3 broken rows instead of dropping them. that surfaced **29 exceptions across 21 orders**, putting **<u>$1,636.25 at risk</u>**.

11 missed delivery promises   $961.25   7 late ($670.00) + 4 open overdue ($291.25, counted once)
11 bills to review            $585.00   $240.00 cancelled + $225.00 over rate + $120.00 duplicate
3 records that don't line up   `$90.00` unmatched `ORD-9999` / `INV-X` ($90.00) + cancelled delivery `ORD-1037`

Beacon delivered cancelled order `ORD-1037`, and its $130.00 charge is already included in the $585.00 billing total above.

those SLA numbers assume a 10% credit for Enterprise orders and 5% for Standard. Finance still needs to confirm the real contract terms before offering any credits.

## what we could get back

if we recover half of Beacon’s $300.00 in flagged charges, the pilot brings back **$150.00** from one carrier on a batch this size. the same 50% assumption across all three carriers comes to **$292.50** per batch, which already includes Beacon.

a 60-order snapshot doesn’t prove the estimated **$18,000 monthly loss**. we need a full month of live invoices, confirmed credit notes, and actual hours spent reviewing batches before sizing true monthly savings.

## day 1 and the first 30 days

**day 1 (works today):** Operations assigns one owner to triage the queue. in the live dashboard, that person already compares ERP promises, tracking scans, and invoices side by side, fixes rejected rows in **Data quality**, and logs dispute decisions in the **Audit log**, while teams still send emails and process refunds outside the tool.

**week 1 (lock the rules):** Finance verifies Beacon’s rate sheet, the $1.00 tolerance, cancellation fee rules, and when two bills on one order are valid. Operations times how long reviewing a batch takes so we have a baseline.

**week 2 (IT and ERP access):** IT sets up authenticated accounts in a private workspace with read-only feeds for ERP orders (including cancellation timestamps), carrier scans, invoices, and credit notes, keeping real customer data off the public demo. the team also agrees with Beacon on daily update expectations.

**week 3 (shadow pilot):** Beacon runs through the dashboard alongside the current workflow. Finance checks every flagged invoice before raising a dispute, and IT tests one missed carrier feed and one duplicate batch upload.

**week 4 (close the loop):** Finance matches credit notes back to disputed invoices, compares week 4 review time and late-delivery rates against week 1, and decides whether to onboard Cobalt and Atlas next.

## when something goes wrong

**a carrier feed stops updating.** Operations checks the latest imported scan against the carrier’s portal instead of waiting 48 hours, lists the open orders, alerts IT and the carrier, and requests a manual export. the team updates overdue and Enterprise customers first. once the feed resumes, IT backfills the missed window and checks order counts and latest scans against the portal.

**quarantined records pile up.** the shift lead opens **Data quality** at shift handoff, verifies the flagged value against the source file, enters the fix, and clicks **Validate and replay**, then checks **Replay history** for any new flags. if a value looks unclear, the reviewer leaves it pending with an assigned owner instead of guessing, and sends IT any repeated errors, conflicting IDs, or broken files along with the last clean export.

**the dashboard drops to read-only.** workspace storage is temporarily unreachable, so the screen shows the baseline batch without saved edits or audit entries. the team pauses queue updates and notifies IT, then reloads and checks **Replay history** and the **Audit log** once storage returns.

## day 30 metrics

**real cash recovered:** we’re aiming for <u>50% of Beacon’s flagged billing charges</u>, matched to actual credit notes or refunds. **Mark Resolved** only records a workflow step, so Finance still verifies every credit and tracks payments avoided separately.

**fewer late deliveries and stalls:** missed promises should drop from the sample rate of **19.0%** (11 of 58 active orders) to **under 10%**, with stalled shipments (over 48 hours without a scan) at **2 or fewer** per comparable batch against week 1 live figures.

**less review time:** week 4 hours per batch should drop below week 1, and every pending quarantine record should have an owner by shift end.
