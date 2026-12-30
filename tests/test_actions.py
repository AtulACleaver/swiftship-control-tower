import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from api.dashboard import load
from swiftship.storage import local_history


def billing_action(action, version):
    return dict(order_id="ORD-1042", source_id="INV-1042", kind="Billing overcharge",
                action=action, note="Checked against the contract", version=version)


class ActionTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        storage = patch("swiftship.storage.DATA", Path(folder.name))
        history = patch("api.dashboard.history", side_effect=local_history)
        storage.start()
        history.start()
        self.addCleanup(storage.stop)
        self.addCleanup(history.stop)

    def test_decision_history(self):
        load("/", "one", billing_action("Approve Dispute", 0))
        load("/", "one", billing_action("Escalate", 1))
        load("/", "one", billing_action("Mark Resolved", 2))
        report = load("/", "one")
        self.assertEqual(report["total"], "$1,636.25")
        self.assertEqual([event["status"] for event in report["audit"]], ["Resolved", "Escalated", "Approved"])
        self.assertEqual(report["audit"][0]["previous_status"], "Escalated")
        self.assertEqual(report["audit"][0]["amount"], "$50.00")
        for item in report["queue"]:
            if item["source_id"] == "INV-1042":
                self.assertEqual(item["choices"], [])
            if item["source_id"] == "EV-1042-4":
                self.assertEqual(item["status"], "Open")
        self.assertEqual(load("/", "other")["audit"], [])

    def test_stale_and_repeated_actions(self):
        load("/", "one", billing_action("Escalate", 0))
        for action, version in [("Mark Resolved", 0), ("Escalate", 1)]:
            with self.assertRaises(ValueError):
                load("/", "one", billing_action(action, version))
        load("/", "one", billing_action("Mark Resolved", 1))
        with self.assertRaises(ValueError):
            load("/", "one", billing_action("Approve Dispute", 2))
        self.assertEqual(len(load("/", "one")["audit"]), 2)

    def test_server_validates_decisions(self):
        request = billing_action("Approve Dispute", 0)
        for fields in [dict(kind="SLA breach", source_id="EV-1042-4"), dict(source_id="INV-X"),
                       dict(note="x"*201), dict(cents=5), dict(action="Refund")]:
            with self.assertRaises(ValueError):
                load("/", "one", dict(request, **fields))
        self.assertEqual(load("/", "one")["audit"], [])

    def test_replayed_invoice(self):
        data = load("/", "one", dict(record_id="INV-BAD", correction="90.00"))
        item = next(row for row in data["queue"] if row["source_id"] == "INV-BAD")
        request = dict(order_id=item["order_id"], kind=item["kind"], source_id=item["source_id"],
                       action="Approve Dispute", version=0, note="")
        result = load("/?kind=Billing+overcharge", "one", request)
        self.assertEqual(result["audit"][0]["amount"], "$90.00")
        self.assertEqual(len(result["history"]), 1)
