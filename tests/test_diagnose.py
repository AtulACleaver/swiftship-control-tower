import sqlite3
import tempfile
import unittest
from pathlib import Path

from swiftship.diagnose import render, verify
from swiftship.ingest import ingest
from swiftship.seed import generate


class DiagnosisTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        with tempfile.TemporaryDirectory() as folder:
            generate(Path(folder))
            ingest(self.db, Path(folder))
        self.report = render(self.db)

    def test_ranking_and_evidence(self):
        _, first, second, third, dispute, update = self.report.split("\n## ")
        for section, key, amount, bill, rate in [
            (first, "1056", "190", "105", "80"),
            (second, "1042", "155", "150", "100"),
            (third, "1037", "130", "130", "130"),
        ]:
            self.assertIn(f"ORD-{key}", section)
            self.assertIn(f"· ${amount}.00", section)
            self.assertIn(f"INV-{key} billed ${bill}.00", section)
            self.assertIn(f"Contracted shipping rate: ${rate}.00", section)
        self.assertIn("68 hours later", first)
        self.assertIn("66 hours late", second)
        self.assertIn("6 hours later", second)
        self.assertIn("72 hours", second)
        self.assertIn("EV-1042-3", second)
        self.assertIn("EV-1042-4", second)
        self.assertIn("no cancellation timestamp", third)
        self.assertIn("disputing $130.00 on invoice INV-1037 for order ORD-1037", dispute)
        self.assertIn("18 Dec 2026 at 18:00:00 UTC", dispute)
        self.assertIn("ORD-1056", update)
        self.assertIn("13 Dec 2026 at 18:00 UTC", update)
        self.assertNotIn("$", update)

        self.db.execute("UPDATE events SET occurred_at='2026-12-23T10:00:00Z' WHERE event_id='EV-1042-3'")
        revised = render(self.db).split("\n## ")[2]
        self.assertIn("64 hours late", revised)
        self.assertIn("8 hours later", revised)
        self.assertIn("72 hours", revised)

    def test_billing_pattern_follows_the_invoices(self):
        self.assertIn("$25.00 excess appears on 7 invoices", self.report)
        self.assertIn("Only INV-1042 exceeds its rate by exactly $50.00", self.report)
        self.db.execute("UPDATE invoices SET amount_cents=12500 WHERE invoice_id='INV-1042'")
        changed = render(self.db)
        self.assertIn("$25.00 excess appears on 8 invoices", changed)
        self.assertNotIn("Only INV-1042", changed)

    def test_edits_fail_verification(self):
        verify(self.db, self.report)
        for old, new in [("ORD-1056", "ORD-1042"), ("INV-1037", "INV-1056"),
                         ("$130.00", "$131.00"), ("13 Dec 2026", "14 Dec 2026")]:
            with self.assertRaises(ValueError):
                verify(self.db, self.report.replace(old, new))

    def test_rank_changes_with_data(self):
        self.db.execute("UPDATE orders SET order_cents=300000 WHERE order_id='ORD-1028'")
        with self.assertRaises(ValueError):
            verify(self.db, self.report)
        changed = render(self.db)
        self.assertIn("## 1. **ORD-1028", changed)
        self.assertIn("Subject: Delivery update for ORD-1028", changed)
        self.assertIn("yet to receive delivery confirmation", changed)

    def test_no_cases(self):
        for table in ("events", "invoices", "orders"):
            self.db.execute(f"DELETE FROM {table}")
        self.assertEqual(render(self.db).count("No eligible case."), 2)
