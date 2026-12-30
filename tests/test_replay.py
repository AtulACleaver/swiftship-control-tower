import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from api.dashboard import load
from swiftship.ingest import ingest
from swiftship.replay import pending, replay, local_history


class ReplayTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        storage = patch("swiftship.replay.DATA", Path(folder.name))
        history = patch("api.dashboard.history", side_effect=local_history)
        storage.start()
        history.start()
        self.addCleanup(storage.stop)
        self.addCleanup(history.stop)

    def test_invalid_values_leave_queue_intact(self):
        for key, value in [("EV-BAD", "yesterday"), ("ORD-1061", "Unknown"),
                           ("INV-BAD", "-10"), ("EV-BAD", "2027-01-01T00:00:00Z")]:
            with self.assertRaises(ValueError):
                load("/", "one", dict(record_id=key, correction=value))
        self.assertEqual(len(load("/", "one")["quarantine"]), 3)

    def test_persistence_and_isolation(self):
        change = dict(record_id="INV-BAD", correction="90.00")
        result = load("/", "one", change)
        self.assertEqual(len(result["quarantine"]), 2)
        self.assertEqual(result["total"], "$1,726.25")
        self.assertEqual(result["bills"], 12)
        with self.assertRaises(ValueError):
            load("/", "one", change)
        self.assertEqual(load("/", "one"), result)
        self.assertEqual(load("/", "two")["total"], "$1,636.25")

    def test_all_sources(self):
        load("/", "one", dict(record_id="EV-BAD", correction="2026-12-02T17:00:00Z"))
        load("/", "one", dict(record_id="ORD-1061", correction="Atlas"))
        load("/", "one", dict(record_id="INV-BAD", correction="90.00"))
        data = load("/", "one")
        self.assertEqual(len(data["history"]), 3)
        self.assertEqual(data["quarantine"], [])
        self.assertEqual(data["active"], 59)
        self.assertEqual(data["breaches"], 12)

    def test_conflict_never_overwrites(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        ingest(db)
        db.execute("INSERT INTO invoices VALUES ('INV-BAD','ORD-1001',1500,'{}')")
        db.commit()
        with self.assertRaises(ValueError):
            replay(db, "INV-BAD", "90.00")
        self.assertEqual(len(pending(db)), 3)
        self.assertEqual(db.execute("SELECT amount_cents FROM invoices WHERE invoice_id='INV-BAD'").fetchone()[0], 1500)
