import io
import re
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from app import create_app
from engine import chase_list, forecast


class ForecastTest(unittest.TestCase):
    def test_dated_flows_and_chase_order(self):
        today = date(2026, 12, 25)
        shortage_day = today + timedelta(days=3)
        late = {"remaining": 6000, "expected": shortage_day + timedelta(days=1)}
        on_time = {"remaining": 1000, "expected": today}
        paid = {"remaining": 0, "expected": today}
        invoices = [late, on_time, paid]
        payables = [{"amount": 9000, "due": shortage_day}]
        timeline, gap = forecast(today, 3000, invoices, payables)
        self.assertEqual(gap, (shortage_day, 5000))
        self.assertEqual(timeline[4][1], 1000)
        self.assertEqual(chase_list(invoices, gap), [late])
        self.assertIsNone(forecast(today, 10000, invoices, payables)[1])


class WorkflowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.directory.cleanup)
        cls.app = create_app(
            {"TESTING": True, "DATABASE": str(Path(cls.directory.name) / "test.sqlite")}
        )

    def setUp(self):
        self.client = self.app.test_client()
        self.page = self.client.get("/").get_data(as_text=True)
        with self.client.session_transaction() as session:
            self.csrf = session["csrf"]

    def post(self, path, **data):
        return self.client.post(path, data={"csrf": self.csrf, **data})

    def test_seed_and_payment_replay(self):
        self.assertIn("projected shortfall", self.page)
        self.assertIn("Mean absolute error", self.page)
        reminder = self.client.get("/reminder?ref=INV-104").get_data(as_text=True)
        token = re.search(r'name="action" value="([^"]+)"', reminder).group(1)
        self.assertEqual(
            self.post(
                "/simulate", reference="INV-104", amount="45001", action=token
            ).status_code,
            400,
        )
        self.assertEqual(
            self.post(
                "/simulate", reference="INV-104", amount="10000", action=token
            ).status_code,
            302,
        )
        self.assertEqual(
            self.post(
                "/simulate", reference="INV-104", amount="10000", action=token
            ).status_code,
            400,
        )
        dashboard = self.client.get("/").get_data(as_text=True)
        self.assertIn("Partially paid", dashboard)
        self.assertIn("1,10,000", dashboard)
        self.assertNotIn(
            "Partially paid", self.app.test_client().get("/").get_data(as_text=True)
        )

    def test_csv_is_atomic(self):
        header = b"reference,customer,amount,issued,due\n"
        valid = b"NEW-1,New Customer,2500,2026-12-20,2027-01-04\n"
        duplicate = b"INV-104,Duplicate,100,2026-12-20,2027-01-04\n"
        response = self.post(
            "/invoices/import",
            csv=(io.BytesIO(header + valid + duplicate), "invoices.csv"),
        )
        self.assertEqual(response.status_code, 409)
        self.assertNotIn("NEW-1", self.client.get("/").get_data(as_text=True))
        self.assertEqual(
            self.post(
                "/invoices/import", csv=(io.BytesIO(header + valid), "invoices.csv")
            ).status_code,
            302,
        )
        self.assertIn("NEW-1", self.client.get("/").get_data(as_text=True))

    def test_cash_reconciliation(self):
        def twin():
            return self.client.get("/twin?format=json").json

        before = twin()
        early, expected, late = before["lines"]
        self.assertEqual(expected, before["baseline"])
        self.assertTrue(all(a >= b >= c for a, b, c in zip(early, expected, late)))
        self.assertEqual(min(expected), -5200000)
        self.post("/payables", name="Rent", amount="20000.25", due="2026-12-28")
        self.assertEqual(min(twin()["baseline"]), -7200025)
        page = self.client.get("/").get_data(as_text=True)
        path = re.findall(r"/payables/[0-9]+/remove", page)[-1]
        self.assertEqual(self.post(path).status_code, 302)
        self.assertEqual(before, twin())
        reminder = self.client.get("/reminder?ref=INV-104").get_data(as_text=True)
        token = re.search(r'name="action" value="([^"]+)"', reminder).group(1)
        self.post("/simulate", reference="INV-104", amount="10000", action=token)
        after = twin()
        self.assertEqual(after["opening"], before["opening"] + 1000000)
        self.assertEqual(min(after["baseline"]), -4200000)
        self.assertEqual(after["baseline"][-1], expected[-1])
        self.post("/policy", reference="INV-104", state="Dispute")
        self.assertEqual(twin()["baseline"][-1], expected[-1] - 3500000)

    def test_future_gap_drives_judge_plan(self):
        self.post("/judge/start")
        self.post("/business", opening="120000")
        self.post("/payables", name="Warehouse", amount="10000", due="2026-12-29")
        page = self.client.get("/").get_data(as_text=True)
        self.assertIn("10,000 short on 29 Dec", page)
        self.assertIn("Compare if collected by 29 Dec", page)
        forecast = self.client.get("/twin?format=json").json
        self.assertEqual(forecast["lines"][1][:2], [0, -1000000])

    def test_forms(self):
        self.assertEqual(
            self.client.post("/business", data={"opening": "100"}).status_code, 400
        )
        self.assertEqual(self.post("/business", opening="250000").status_code, 302)
        self.assertNotIn(
            "projected shortfall", self.client.get("/").get_data(as_text=True)
        )
        self.assertEqual(
            self.post(
                "/payables", name="Rent", amount="12.345", due="2026-12-28"
            ).status_code,
            400,
        )
        self.assertEqual(
            self.post(
                "/payables", name="Rent", amount="20000.25", due="2026-12-28"
            ).status_code,
            302,
        )
        self.assertEqual(
            self.post(
                "/invoices",
                reference="NEW-2",
                customer="Manual",
                amount="500",
                issued="2026-12-24",
                due="2027-01-15",
            ).status_code,
            302,
        )
        self.assertEqual(self.client.get("/health").json, {"status": "ok"})


if __name__ == "__main__":
    unittest.main()
