import re
import tempfile
import unittest
from io import BytesIO
from pathlib import Path

from app import create_app
from round2 import DATA


class JudgeJourney(unittest.TestCase):
    def test_scan_plan_and_two_receipts(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = create_app({"TESTING": True, "DATABASE": str(Path(tmp) / "test.db")})
            owner = app.test_client()
            buyer = app.test_client()
            owner.get("/")
            with owner.session_transaction() as state:
                csrf = state["csrf"]

            def post(path, **fields):
                return owner.post(path, data=dict(fields, csrf=csrf))

            def close():
                return owner.get("/twin?format=json").json["lines"][1][0]

            post("/judge/start")
            self.assertEqual(close(), -5200000)
            self.assertIn(b"2 contacts", owner.get("/").data)
            path = DATA / "Vasool-OCR-KE-1042.pdf"
            result = post(
                "/judge/scan", document=(BytesIO(path.read_bytes()), path.name)
            )
            self.assertEqual(result.status_code, 302, result.data[:300])
            review = owner.get(result.location).data
            for value in [
                b"KE-1042",
                b"59000.00",
                b"7000.00",
                b"52000.00",
                b"2026-12-28",
            ]:
                self.assertIn(value, review)
            result = post(
                result.location,
                buyer="C001",
                reference="KE-1042",
                issued="2026-12-14",
                due="2026-12-28",
                subtotal="50000",
                cgst="4500",
                sgst="4500",
                gross="59000",
                advance="7000",
                balance="52000",
            )
            self.assertEqual(result.status_code, 302)
            self.assertEqual(close(), -5200000)
            self.assertIn(b"6 of the last 8", owner.get("/").data)
            self.assertEqual(
                owner.get("/twin?format=json&delay:KE-1040=1").json["lines"][1][0],
                -13200000,
            )
            post("/judge/approve", reference="KE-1042", language="ta")
            post("/judge/inbox")
            link = re.search(rb'href="(/pay/[^"]+)"', owner.get("/judge/inbox").data)[
                1
            ].decode()
            for balance, amount, expected in [
                ("5200000", "32000", -2000000),
                ("2000000", "20000", 0),
            ]:
                page = buyer.get(link)
                event = re.search(rb'name="event" value="([^"]+)"', page.data)[
                    1
                ].decode()
                data = dict(action="pay", balance=balance, amount=amount, event=event)
                self.assertEqual(buyer.post(link, data=data).status_code, 303)
                self.assertEqual(close(), expected)
                self.assertEqual(buyer.post(link, data=data).status_code, 303)
                self.assertEqual(close(), expected)
            self.assertEqual(
                owner.get("/twin?format=json&delay:KE-1040=1").json["lines"][1][0],
                -8000000,
            )
