import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from swiftship.ingest import ingest, cents
from swiftship.seed import generate


class ImportTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        generate(self.folder)
        self.feed = self.folder / "tracking.json"
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.stats = ingest(self.db, self.folder)

    def query(self, sql):
        return self.db.execute(sql).fetchall()

    def test_replay(self):
        self.assertEqual(self.stats, dict(orders=60, events=237, invoices=62,
                                          duplicates=2, quarantined=3))
        before = list(self.db.iterdump())
        ingest(self.db, self.folder)
        self.assertEqual(before, list(self.db.iterdump()))

    def test_quarantine(self):
        self.assertEqual(self.query("SELECT reason FROM quarantine ORDER BY id"),
                         [("Missing or invalid carrier",), ("Invalid occurred_at: yesterday",),
                          ("Invalid amount_usd: unknown",)])

    def test_orphans_and_repeat_charge_survive(self):
        for source in ("invoices", "events"):
            self.assertEqual(self.query(f"SELECT order_id FROM {source} WHERE order_id NOT IN "
                                        "(SELECT order_id FROM orders)"), [("ORD-9999",)])
        self.assertEqual(self.query("SELECT COUNT(*) FROM invoices WHERE order_id='ORD-1004'"), [(2,)])

    def test_time_and_money(self):
        self.assertEqual(self.query("SELECT promised_at FROM orders WHERE order_id='ORD-1001'"),
                         [("2026-12-03T18:00:00Z",)])
        self.assertEqual(self.query("SELECT status FROM events WHERE order_id='ORD-1001' "
                                    "ORDER BY occurred_at LIMIT 1"), [("PickedUp",)])
        self.assertEqual(cents({"amount": "19.99"}, "amount"), 1999)
        self.assertEqual(self.query("SELECT amount_cents-rate_cents FROM invoices JOIN orders "
                                    "USING(order_id) WHERE order_id='ORD-1042'"), [(5000,)])

    def test_conflicting_id_preserves_original(self):
        event = json.loads(self.feed.read_text())[0]
        event["status"] = "Delivered"
        self.feed.write_text(json.dumps([event]))
        ingest(self.db, self.folder)
        self.assertEqual(self.query("SELECT status FROM events WHERE event_id='EV-1001-1'"),
                         [("InTransit",)])
        self.assertEqual(self.query("SELECT reason FROM quarantine WHERE reason LIKE 'Conflicting%'"),
                         [("Conflicting event_id: EV-1001-1",)])

    def test_broken_json(self):
        self.feed.write_text("[{")
        self.assertEqual(ingest(self.db, self.folder)["quarantined"], 1)
        self.assertEqual(self.query("SELECT COUNT(*) FROM events"), [(237,)])

    def test_bad_rows_do_not_hide_later_invoices(self):
        path = self.folder / "invoices.csv"
        with path.open("ab") as file:
            file.write(b"BAD,ORD-1001,90,extra\nBAD2,ORD-1002,\xff\nGOOD,ORD-1003,25\n")
        stats = ingest(self.db, self.folder)
        self.assertEqual(stats["quarantined"], 2)
        self.assertEqual(stats["invoices"], 1)
        extra, corrupt = self.query("SELECT raw, reason FROM quarantine WHERE id>3 ORDER BY id")
        self.assertIn("extra", extra[0])
        self.assertIn("Extra CSV", extra[1])
        self.assertIn("UTF-8", corrupt[1])
        self.assertEqual(json.loads(corrupt[0])["amount_usd"].encode("utf8", "surrogateescape"), b"\xff")
        self.assertEqual(ingest(self.db, self.folder)["already quarantined"], 5)

    def test_missing_column_preserves_file(self):
        path = self.folder / "orders.csv"
        path.write_text("order_id,carrier\nNEW,Atlas\n")
        ingest(self.db, self.folder)
        raw, reason = self.query("SELECT raw,reason FROM quarantine WHERE id=4")[0]
        self.assertEqual(json.loads(raw), path.read_text())
        self.assertIn("promised_at", reason)

    def test_broken_csv_keeps_evidence_and_other_feeds(self):
        path = self.folder / "orders.csv"
        with path.open("a") as file:
            file.write('NEW,"unterminated')
        self.db.execute("DELETE FROM invoices")
        stats = ingest(self.db, self.folder)
        self.assertEqual(stats["invoices"], 62)
        raw, reason = self.query("SELECT raw,reason FROM quarantine WHERE id=4")[0]
        self.assertEqual(json.loads(raw), path.read_text())
        self.assertIn("Invalid CSV", reason)
