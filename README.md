# SwiftShip Control Tower

Deterministic freight reconciliation and operations console connecting three disconnected systems—ERP order exports, carrier tracking webhooks, and billing invoices—to quantify financial exposure in integer cents and surface actionable exceptions.

Built with Python 3.10+ (standard library only), SQLite, and vanilla HTML/CSS/JS. No external Python packages, login, or API keys are required.

- **Live Dashboard:** https://swiftship-ops-atul-2026.vercel.app
- **Diagnosis & Correspondence Report:** [PART_C.md](PART_C.md)

---

## Baseline Snapshot (`2026-12-30T12:00:00Z`)

Across 62 raw ERP orders, 239 tracking events, and 63 invoices, ingestion isolates 3 malformed rows in quarantine and reconciliation surfaces **29 exceptions across 21 orders totaling $1,636.25 at risk**.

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

---

## Architecture & Pipeline

### 1. Safe, Idempotent Ingestion (`swiftship/seed.py`, `swiftship/ingest.py`)
- **Messy Feed Normalization:** Parses mixed date formats (`DD/MM/YYYY` and textual UTC timestamps) into sortable UTC ISO-8601 strings and converts dollar amounts into integer cents to eliminate floating-point rounding drift.
- **Deduplication & Conflict Isolation:** Re-running ingestion on the same batch leaves SQLite unchanged (`361` duplicates skipped on a second pass). Records sharing an ID with conflicting fields—and invalid rows such as missing carriers, unparseable dates, or non-numeric amounts—are routed to `quarantine` with the raw payload and rejection reason rather than dropped or overwritten.
- **Timeline Ordering:** Stores raw payloads alongside normalized columns and sorts events chronologically by `occurred_at` so out-of-order webhooks reconstruct accurately.

### 2. Deterministic Reconciliation (`swiftship/reconcile.py`)
Each feed is grouped by `order_id` prior to matching across the union of order IDs, preventing many-to-many join multiplication when an order has multiple tracking scans and multiple invoices.

- **SLA Breach:** Flags active orders whose first delivery (or snapshot cutoff if still open) exceeds `promised_at`. Models contractual credits at `10%` of order value for Enterprise and `5%` for Standard, rounded half-cent up (`(order_cents * pct + 50) // 100`).
- **Billing Overcharge:** Disputes the full amount of any invoice on a cancelled order. For active orders, retains the invoice closest to the contracted shipping rate (breaking ties by `invoice_id`), flags extra invoices in full as potential duplicates, and flags base-invoice excess above a `$1.00` tolerance.
- **Stalled Shipment:** Flags active, undelivered shipments with more than `48` hours of silence after their latest underway scan (`PickedUp`, `InTransit`, `Delayed`, or `OutForDelivery`).
- **Orphan or Conflict:** Holds unmatched invoices at face value under `Unknown` carrier and flags orphan scans, tracking activity on cancelled orders, or non-delivery scans occurring at or after delivery.

### 3. Root-Cause Diagnosis & Verification (`swiftship/diagnose.py`, `PART_C.md`)
- Traces the top three exceptions by dollar impact (`ORD-1056`, `ORD-1042`, `ORD-1037`) directly to database order values, scan timelines, and billed vs. contracted rates.
- Generates carrier dispute and customer update drafts from SQLite records. Running `python3 -m swiftship.diagnose --check` verifies the entire saved report against the live database and rejects any stale figure or ungrounded edit.

### 4. Control Tower UI & Interactive Workflows (`public/`, `api/dashboard.py`, `swiftship/dashboard.py`)
- **Operations Console:** Displays KPIs (total exposure, SLA breach rate, billing overcharges, quarantined count), exposure charts, carrier/tier/exception filters, order search, CSV export, and a side-by-side ERP, tracking timeline, and invoice evidence drawer.
  - Inspect `ORD-1042` to see independent risks summed cleanly (`$155.00` SLA credit + `$50.00` invoice overcharge = `$205.00`).
  - Inspect `ORD-9999` to see orphan invoice/tracking handling when no ERP order exists.
- **Quarantine Replay (`swiftship/replay.py`):** Allows operators to correct rejected records in the UI (`INV-BAD` → `90.00`, `EV-BAD` → `2 Dec 2026, 17:00 UTC`, `ORD-1061` → `Atlas`) and re-run them through the same ingestion validation pipeline inside an isolated workspace overlay without mutating baseline exports.
- **Disputes & Audit Log (`swiftship/actions.py`):** Supports structured case transitions (`Approve Dispute` for billing cases, `Escalate`, and `Mark Resolved`) with optimistic version checks and an append-only audit trail persisted to `data/replays.sqlite` locally or to PostgreSQL via an authenticated Supabase Edge Function (`supabase/`) in production.

---

## Quick Start

### Run the Dashboard Locally
```sh
python3 serve.py
```
Open http://127.0.0.1:8080.

### Run the Pipeline, Reconciliation & Test Suite
```sh
python3 -m swiftship.seed            # Generate deterministic sample feeds
python3 -m swiftship.ingest          # Ingest into data/swiftship.sqlite
python3 -m swiftship.ingest          # Verify idempotency (0 new rows, 361 duplicates)
python3 -m swiftship.reconcile       # Print exposure summary and top 3 fixes
python3 -m swiftship.diagnose --check # Verify PART_C.md against SQLite
python3 -m unittest discover -v      # Run all 28 unit and integration tests
sqlite3 -readonly data/swiftship.sqlite < inspect.sql
```

Useful targeted reconciliation checks:
```sh
python3 -m swiftship.reconcile --order ORD-1042
python3 -m swiftship.reconcile --order ORD-1005
python3 -m swiftship.reconcile --order ORD-1004
python3 -m swiftship.reconcile --order ORD-9999
```

---

## Repository Structure

```text
.
├── api/dashboard.py              # HTTP API (GET report, POST replay & dispute actions)
├── data/                         # Sample CSV/JSON feeds (SQLite DB generated locally)
├── public/                       # Control Tower frontend (index.html, app.js, style.css)
├── supabase/                     # Edge function & migrations for deployed workspace persistence
├── swiftship/
│   ├── seed.py                   # Reproducible sample data generator
│   ├── ingest.py                 # Normalization, deduplication, and quarantine engine
│   ├── reconcile.py              # Financial exposure rules and ranking
│   ├── diagnose.py               # Top-3 evidence tracer and correspondence verifier
│   ├── dashboard.py              # Filtered KPIs and side-by-side evidence builder
│   ├── replay.py                 # Quarantine correction validation and workspace replay
│   └── actions.py                # Dispute state machine and versioned audit log
├── tests/                        # 28 tests covering ingest, reconcile, diagnose, replay, actions
├── PART_C.md                     # Verified root-cause traces and correspondence drafts
├── inspect.sql                   # Quick SQLite inspection queries
├── serve.py                      # Local stdlib HTTP server (127.0.0.1:8080)
└── vercel.json                   # Vercel serverless deployment configuration
```
