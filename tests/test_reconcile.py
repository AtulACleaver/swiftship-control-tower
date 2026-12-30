import sqlite3
import tempfile
import unittest
from pathlib import Path

from swiftship.ingest import ingest
from swiftship.seed import generate
from swiftship.reconcile import BILL, CONFLICT, SLA, STALL, reconcile, summarize


class ReconciliationTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        with tempfile.TemporaryDirectory() as temp:
            generate(Path(temp))
            ingest(self.db, Path(temp))

    def amounts(self, key):
        return [(f.kind, f.cents) for f in reconcile(self.db) if f.order_id == key]

    def test_snapshot_and_rankings(self):
        items = reconcile(self.db)
        self.assertEqual(items, reconcile(self.db))
        self.assertEqual(summarize(items, "kind"), [
            (SLA, 11, 96125), (BILL, 11, 58500), (CONFLICT, 3, 9000), (STALL, 4, 0)])
        self.assertEqual(summarize(items, "carrier"), [
            ("Cobalt", 11, 65125), ("Beacon", 11, 58875), ("Atlas", 5, 30625), ("Unknown", 2, 9000)])
        self.assertEqual(summarize(items, "fix")[:3], [
            ("Prevent late deliveries", 7, 67000), ("Escalate overdue orders", 4, 29125),
            ("Block cancelled charges", 2, 24000)])
        for field in ("kind", "carrier", "fix"):
            self.assertEqual(sum(row[2] for row in summarize(items, field)), 163625)

    def test_independent_risks(self):
        self.assertEqual(self.amounts("ORD-1042"), [(SLA, 15500), (BILL, 5000)])
        self.assertEqual(self.amounts("ORD-1005"), [(SLA, 3125), (STALL, 0)])
        self.assertEqual(self.amounts("ORD-9999"), [(CONFLICT, 9000), (CONFLICT, 0)])

    def test_one_charge_one_dispute(self):
        self.assertEqual(self.amounts("ORD-1004"), [(BILL, 12000)])
        self.db.execute("UPDATE invoices SET amount_cents=20000 WHERE invoice_id='INV-REISSUE'")
        self.assertEqual(self.amounts("ORD-1004"), [(BILL, 20000)])
        self.assertEqual(self.amounts("ORD-1037"), [(BILL, 13000), (CONFLICT, 0)])

    def test_tolerance(self):
        for amount, expected in [(9100, []), (9101, [(BILL, 101)]), (8900, [])]:
            self.db.execute("UPDATE invoices SET amount_cents=? WHERE order_id='ORD-1001'", (amount,))
            self.assertEqual(self.amounts("ORD-1001"), expected)

    def test_delivery_deadline_and_half_cent(self):
        self.db.execute("UPDATE orders SET order_cents=1010 WHERE order_id='ORD-1001'")
        for seconds, expected in [("00", []), ("01", [(SLA, 51)])]:
            self.db.execute("UPDATE events SET occurred_at=? WHERE event_id='EV-1001-3'",
                            (f"2026-12-03T18:00:{seconds}Z",))
            self.assertEqual(self.amounts("ORD-1001"), expected)

    def test_open_deadline_and_stall_boundaries(self):
        self.db.execute("UPDATE orders SET promised_at='2026-12-30T12:00:00Z' WHERE order_id='ORD-1005'")
        for stamp, expected in [("12:00:00", []), ("11:59:59", [(STALL, 0)])]:
            self.db.execute("UPDATE events SET occurred_at=? WHERE event_id='EV-1005-1'",
                            (f"2026-12-28T{stamp}Z",))
            self.assertEqual(self.amounts("ORD-1005"), expected)
        self.db.execute("DELETE FROM events WHERE order_id='ORD-1005'")
        self.assertEqual(self.amounts("ORD-1005"), [])
        self.db.execute("UPDATE orders SET promised_at='2026-12-30T11:59:59Z' WHERE order_id='ORD-1005'")
        self.assertEqual(self.amounts("ORD-1005"), [(SLA, 3125)])

    def test_future_and_contradictory_scans(self):
        self.db.execute("UPDATE events SET occurred_at='2026-12-31T00:00:00Z' WHERE event_id='EV-1001-1'")
        self.assertEqual(self.amounts("ORD-1001"), [])
        self.db.execute("UPDATE events SET occurred_at='2026-12-04T00:00:00Z' WHERE event_id='EV-1001-1'")
        self.assertEqual(self.amounts("ORD-1001"), [(CONFLICT, 0)])
