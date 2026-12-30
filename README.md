# SwiftShip Control Tower

[Open the dashboard](https://swiftship-ops-atul-2026.vercel.app) · [Read the three diagnoses and two email drafts](PART_C.md)

SwiftShip gets orders, tracking scans and invoices in separate files. This demo matches them by order ID and shows which deliveries and charges need attention. All records are fictional.

## Try it

1. Search for **ORD-1042** and open the row. Atlas delivered three days late. The estimated customer credit is $155.00. Atlas also billed $150.00 against a $100.00 rate. The two risks add up to $205.00.
2. Select **Billing overcharge**. The row still shows the whole order. Export CSV to see only the matching $50.00 billing exception. Carrier and tier change the overview totals. Search and exception type narrow the queue.
3. Add a note, approve the dispute and open **Audit log**. You can also escalate or resolve a case. These decisions record work done. They don't send emails, issue credits or prove that money came back.
4. Clear the filters. In **Data quality**, correct INV-BAD to `90.00` and replay it. In a fresh workspace the pending count falls from 3 to 2 and exposure rises from $1,636.25 to $1,726.25. The previously unreadable invoice is now visible to reconciliation.
5. Other sample corrections are Atlas for ORD-1061 and 2 Dec 2026 at 17:00 UTC for EV-BAD. Open a private browser window for a separate demo workspace.

## What the sample shows

At 12:00 UTC on 30 December 2026, **29 exceptions across 21 orders put $1,636.25 at risk**. Eleven of 58 active orders breached their delivery promise (19.0%). The sample measures exposure at a fixed cutoff. Actual losses and monthly savings would need settlement records and a representative month of data.

| Exception Type | Flags | Exposure |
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

| Top 3 Ranked Fixes | Flags | Exposure |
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

## How the rules work

- [Ingestion](swiftship/ingest.py) accepts UTC timestamps and day-first dates, treats both as UTC and converts USD to integer cents. A rejected record keeps its input and reason. If broken quoting, missing columns or invalid JSON make a file unsafe to split, the whole file goes to quarantine. Other feeds still load.
- [Reconciliation](swiftship/reconcile.py) groups each feed separately before matching orders. Four scans and two bills must still count as two bills. Scans after the cutoff are ignored.
- **Delivery** uses the first delivery scan, or the cutoff for an open order. A late active order incurs a modeled credit of 10% of order value for Enterprise or 5% for Standard, rounded half up to a cent. Over 48 hours without a new scan on an underway shipment also raises a stall. There is no separate stall fee.
- **Billing** assumes one shipment per order and no cancellation fee. Hold cancelled bills in full. Without invoice dates, keep the invoice closest to the contracted rate, breaking ties by invoice ID. Hold other invoices as possible duplicates. If the retained bill exceeds the rate by more than $1, count the entire difference. SwiftShip would need to confirm these terms.
- **Conflicts** include tracking on a cancelled order and a non-delivery scan at or after delivery. ORD-9999 has no ERP match. Its invoice counts in full under Unknown and its scan adds no extra dollars.
- [Part C](swiftship/diagnose.py) uses SQLite evidence and templates. Run `python3 -m swiftship.diagnose` to regenerate the report. The check compares the saved file with a fresh rendering. It catches edits and stale data but cannot detect a mistake shared by both renderings. [Tests](tests/test_diagnose.py) check specific amounts, timestamps and changes in ranking.

## What gets saved

The [browser](public/) calls a [Python API](api/dashboard.py). Each request starts with a private in-memory copy of the sample, applies [saved corrections](swiftship/replay.py) and recalculates the report. Replay validates one field at a time. Conflicting IDs, ambiguous records and broken files need source review. [Case decisions](swiftship/actions.py) use version checks so two tabs cannot silently overwrite each other.

[Storage](swiftship/storage.py) uses `data/replays.sqlite` locally. The hosted app uses a server-only `REPLAY_TOKEN` to call the [Supabase Edge Function](supabase/functions/replay/index.ts). The [migrations](supabase/migrations/) define private replay and audit tables. A 30-day browser cookie identifies a demo workspace. It does not authenticate a person. If storage is unavailable the dashboard labels the original sample read-only and hides saved decisions until a successful reload.
