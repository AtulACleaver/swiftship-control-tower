import sqlite3
import unittest

from swiftship.dashboard import dashboard
from swiftship.ingest import ingest
from swiftship.reconcile import BILL


class DashboardTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        ingest(self.db)

    def test_overview(self):
        data = dashboard(self.db)
        self.assertEqual(data["total"], "$1,636.25")
        self.assertEqual(data["rate"], "19.0%")
        self.assertEqual(data["active"], 58)
        self.assertEqual(data["bills"], 11)
        self.assertEqual(len(data["quarantine"]), 3)
        self.assertEqual(len(data["queue"]), 29)

    def test_filters_and_evidence(self):
        data = dashboard(self.db, "Atlas", "Enterprise", BILL)
        self.assertTrue(data["queue"])
        for item in data["queue"]:
            self.assertEqual(item["carrier"], "Atlas")
            self.assertEqual(item["tier"], "Enterprise")
            self.assertEqual(item["kind"], BILL)
        case = next(item for item in data["queue"] if item["order_id"] == "ORD-1042")
        self.assertEqual(case["order"]["rate"], "$100.00")
        self.assertEqual(case["invoices"][0]["amount"], "$150.00")
        self.assertEqual(case["events"][-1]["status"], "Delivered")
        self.assertEqual(case["amount"], "$50.00")
        self.assertEqual(case["order_total"], "$205.00")
        self.assertEqual(case["invoices"][0]["above_rate"], "$50.00")

    def test_unknown(self):
        data = dashboard(self.db, carrier="Unknown")
        self.assertEqual(data["rate"], "N/A")
        self.assertEqual(data["total"], "$90.00")
        self.assertIsNone(data["queue"][0]["order"])
        self.assertEqual(dashboard(self.db, "Unknown", "Standard")["queue"], [])

    def test_carrier_choices_keep_tier_totals(self):
        all_carriers = dashboard(self.db, tier="Enterprise")
        filtered = dashboard(self.db, "Atlas", "Enterprise")
        self.assertEqual(filtered["carrier_options"], all_carriers["by_carrier"])
        self.assertEqual(len(filtered["by_carrier"]), 1)
