# SwiftShip Control Tower

**[Open the live dashboard ↗](https://swiftship-control-tower.vercel.app)** · [Walkthrough](#illustrated-walkthrough) · [Case review](PART_C.md) · [Customer handover](CUSTOMER_HANDOVER.md) · [Run locally](#run-locally)

SwiftShip matches orders, tracking scans and invoices to find late deliveries and billing errors. The fictional sample flags **$1,636.25 at risk across 29 exceptions** on 21 order IDs.

[![SwiftShip overview showing total exposure, the four exception types, carrier totals and the highest-risk orders](docs/images/overview.png)](https://swiftship-control-tower.vercel.app)

**Try it without signing in.** Open **ORD-1042** to see why a $50 billing dispute appears on a $205 order.

| On the dashboard | How to read it |
| --- | --- |
| **1 · Overview** | Check exposure, the late delivery rate, flagged bills and rejected records. Carrier and tier narrow the financial totals. Data quality covers the whole batch. |
| **2 · Exception type** | Select a segment to find affected orders. The hollow segment represents stalled shipments with no extra charge. |
| **3 · Carrier** | Cobalt has the highest overall exposure. Beacon leads on billing alone, with $300 in flagged charges. |
| **4 · Queue** | Open an order to see every issue behind its total. Search and exception type narrow the queue without changing the overview. |

## Illustrated walkthrough

### Review an order

Atlas delivered **ORD-1042** three days late. The Enterprise policy estimates a **$155 credit** on a $1,550 order. Atlas also billed $150 against a $100 rate. The **$50 overcharge** is a separate decision.

![Annotated order drawer with the two decisions, tracking timeline, ERP promise and invoice evidence](docs/images/order-review.png)

1. Search for **ORD-1042** and open it. Add a note to the billing case and choose **Approve Dispute**. Close the drawer and check **Audit log**. Each decision belongs to one exception. **Escalate** and **Mark Resolved** also record decisions. No email or refund is issued.
2. With the search still on ORD-1042, select **Billing overcharge**. The queue keeps the full $205 order in view. **Export CSV** includes only the matching $50 exception.

### Follow a case through resolution

Select **Approved** to see the $50 case on its own. Choose **Escalate**, then find it under **Escalated**. Counts reflect the current search and filters. **Unresolved** includes Open, Approved and Escalated. **All** groups issues by order. Other tabs show individual cases and open the matching issue first.

Sort by highest or lowest exposure, order ID, or the latest decision time in either direction. Cases without a decision come last in both date sorts. The CSV includes matching exceptions across all pages, with their statuses, timestamps and outcomes.

Choose **Mark Resolved** and select the outcome. For example, record a $32.05 credit against the $50 billing case using a fictional reference. Confirming closes the full case. The $155 delivery issue stays open.

| Measure | What changes after the credit |
| --- | --- |
| Original exposure | Remains $1,636.25 for this batch |
| Unresolved exposure | Falls to $1,586.25 because the $50 case closed |
| Recovered | Increases by $32.05, the credit received |
| Payment prevented | Stays at $0.00. Only an avoided payment counts here. |

These are operator-reported amounts. Finance still needs to check the reference against its records. Only use a financial outcome for an invoice. A valid charge, an accepted loss or an operational fix adds nothing to recovery. Historical decisions without an outcome also contribute zero.

### Why can fixing a record increase exposure?

Clear the filters and open **Data quality**. In a fresh demo, enter `90.00` for **INV-BAD** and choose **Validate and replay**. The invoice was unreadable before the correction. Now the billing rules can check it.

![Annotated Data quality panel showing a missing carrier, an invalid tracking time and an invoice ready for replay](docs/images/data-quality.png)

| Fresh workspace | Before replay | After replay |
| --- | ---: | ---: |
| Pending records | 3 | 2 |
| Flagged bills | 11 | 12 |
| Total exposure | $1,636.25 | $1,726.25 |

Check **Replay history** and refresh to confirm the change persisted. For the other two sample rows, try Atlas for ORD-1061 and 2 Dec 2026 at 17:00 UTC for EV-BAD. A new private browser session gives you a separate workspace.

## How the data moves

Python and SQLite handle matching and calculations. The dashboard uses HTML, CSS and JavaScript. Vercel serves the app, and Supabase stores demo corrections and decisions.

```mermaid
flowchart LR
    A["ERP orders · CSV"] --> D["Validate and deduplicate"]
    B["Carrier scans · JSON"] --> D
    C["Invoices · CSV"] --> D
    D -->|Rejected| E["Quarantine"]
    E -->|Correct and replay| D
    D -->|Valid| F["Match by order ID"]
    F --> G["Calculate exposure in cents"]
    G --> H["Dashboard"]
    G --> I["Case review and emails"]
    H --> J["Decision log"]
```

## What the sample shows

At the 30 December 2026 cutoff (12:00 UTC), 11 of 58 active orders had missed their delivery promise (19.0%). The four stalled shipments are already among the overdue orders. Confirming losses or monthly savings would require settlement records and a representative month of data.

| Exception type | Flags | Exposure |
| --- | ---: | ---: |
| SLA breach | 11 | $961.25 |
| Billing overcharge | 11 | $585.00 |
| Orphan or conflict | 3 | $90.00 |
| Stalled shipment | 4 | $0.00 |

| Carrier | Flags | Exposure |
| --- | ---: | ---: |
| Cobalt | 11 | $651.25 |
| Beacon | 11 | $588.75 |
| Atlas | 5 | $306.25 |
| Unknown | 2 | $90.00 |

| Highest-value fixes | Flags | Exposure |
| --- | ---: | ---: |
| Prevent late deliveries | 7 | $670.00 |
| Escalate overdue orders | 4 | $291.25 |
| Block cancelled charges | 2 | $240.00 |

The fixes above group exceptions by action. Part C ranks individual exceptions by dollars, so the two lists answer different questions.

## Run locally

Use Python 3.10 or newer. The local app uses the standard library and SQLite. It needs no credentials.

```sh
python3 serve.py
```

Open [localhost](http://127.0.0.1:8080). The API reads the local SQLite snapshot if present. Otherwise it imports the sample feeds in memory. After editing a feed, run ingestion again. A conflicting ID goes to quarantine and keeps the existing record intact.

### Reproduce the results in a fresh checkout

**All 40 automated tests passed** on the sample batch. They cover ingestion, financial rules, report accuracy, dashboard filters, replay and case decisions. Run the last command on its own to [check the test suite](tests/) without regenerating the sample files.

```sh
python3 -m swiftship.seed
python3 -m swiftship.ingest
python3 -m swiftship.ingest
python3 -m swiftship.reconcile
python3 -m swiftship.reconcile --order ORD-1042
python3 -m swiftship.diagnose --check
python3 -m unittest discover -v
```

The seed command rewrites the sample files. The first import reads 62 orders, 239 scans and 63 invoices. It stores 60 orders, 237 scans and 62 invoices, skips two duplicates and quarantines three records. The second import skips 361 duplicates and recognizes the three existing rejections. For a closer look, run `sqlite3 -readonly data/swiftship.sqlite < inspect.sql` with the SQLite CLI.

<details>
<summary><strong>How the financial and matching rules work</strong></summary>


- [Ingestion](swiftship/ingest.py) accepts UTC timestamps and day-first dates, treats both as UTC and converts USD to integer cents. A rejected record keeps its input and reason. If broken quoting, missing columns or invalid JSON make a file unsafe to split, the whole file goes to quarantine. Other feeds still load.
- [Reconciliation](swiftship/reconcile.py) groups each feed separately before matching orders. Four scans and two bills must still count as two bills. Scans after the cutoff are ignored.
- **Delivery** uses the first delivery scan, or the cutoff for an open order. A late active order incurs a modeled credit of 10% of order value for Enterprise or 5% for Standard, rounded half up to a cent. Over 48 hours without a new scan on an underway shipment also raises a stall. There is no separate stall fee.
- **Billing** assumes one shipment per order and no cancellation fee. Hold cancelled bills in full. Without invoice dates, keep the invoice closest to the contracted rate, breaking ties by invoice ID. Hold other invoices as possible duplicates. If the retained bill exceeds the rate by more than $1, count the entire difference. SwiftShip would need to confirm these terms.
- **Conflicts** include tracking on a cancelled order and a non-delivery scan at or after delivery. ORD-9999 has no ERP match. Its invoice counts in full under Unknown and its scan adds no extra dollars.
- [Part C](swiftship/diagnose.py) uses SQLite evidence and templates. Run `python3 -m swiftship.diagnose` to regenerate the report. The check compares the saved file with a fresh rendering. It catches edits and stale data but cannot detect a mistake shared by both renderings. [Tests](tests/test_diagnose.py) check specific amounts, timestamps and changes in ranking.

</details>

<details>
<summary><strong>What gets saved in each workspace</strong></summary>


The [browser](public/) calls a [Python API](api/dashboard.py). Each request starts with a private in-memory copy of the sample, applies [saved corrections](swiftship/replay.py) and recalculates the report. Replay validates one field at a time. Conflicting IDs, ambiguous records and broken files need source review. [Case decisions](swiftship/actions.py) use version checks so two tabs cannot silently overwrite each other.

[Storage](swiftship/storage.py) uses `data/replays.sqlite` locally. The hosted app uses a server-only `REPLAY_TOKEN` to call the [Supabase Edge Function](supabase/functions/replay/index.ts). The [migrations](supabase/migrations/) define private replay and audit tables. A 30-day browser cookie identifies a demo workspace. It does not authenticate a person. If storage is unavailable the dashboard labels the original sample read-only and hides saved decisions until a successful reload.

</details>
