import unittest
import tempfile
from pathlib import Path
from app import create_app


class OrganizationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        cls.app = create_app(
            {"TESTING": True, "DATABASE": str(Path(directory.name) / "org.sqlite")}
        )

    def post(self, client, path, **fields):
        with client.session_transaction() as state:
            csrf = state["csrf"]
        return client.post(path, data=dict(csrf=csrf, **fields))

    def register(self, name):
        client = self.app.test_client()
        client.get("/account")
        self.assertEqual(
            self.post(
                client,
                "/account",
                mode="register",
                email=name + "@example.test",
                password="long-test-password",
            ).status_code,
            302,
        )
        client.get("/account")
        return client

    def setUp(self):
        self.owner = self.register(self._testMethodName)
        self.assertEqual(
            self.post(
                self.owner, "/organization", name="Local company", opening="100"
            ).status_code,
            302,
        )
        for ref in ["A", "B"]:
            self.assertEqual(
                self.post(
                    self.owner,
                    "/invoices",
                    reference=ref,
                    customer="Private buyer",
                    issued="2025-01-01",
                    due="2025-01-31",
                    amount="200",
                ).status_code,
                302,
            )

    def test_isolation(self):
        other = self.register("auditor")
        with self.owner.session_transaction() as state:
            workspace = state["workspace"]
        self.assertEqual(
            self.post(other, "/switch", workspace=workspace).status_code, 403
        )
        self.assertEqual(other.get("/reminder?ref=A").status_code, 404)
        self.assertEqual(
            self.post(
                self.owner, "/members", email="auditor@example.test", role="Auditor"
            ).status_code,
            302,
        )
        self.assertEqual(
            self.post(other, "/switch", workspace=workspace).status_code, 302
        )
        self.assertIn(b"Private buyer", other.get("/").data)
        self.assertEqual(self.post(other, "/business", opening="999").status_code, 403)
        self.assertEqual(self.post(other, "/members", role="Owner").status_code, 403)

    def test_split(self):
        def pay(token, b):
            return self.post(
                self.owner,
                "/receipt",
                token=token,
                total="350",
                **{"share:A": "100", "share:B": b}
            )

        self.assertEqual(pay("bank", "210").status_code, 400)
        self.assertEqual(pay("bank", "200").status_code, 302)
        self.assertEqual(pay("bank", "200").status_code, 400)
        self.assertEqual(self.owner.get("/api/v1/balance").json["balance_paise"], 45000)
        self.assertIn(b"Partially paid", self.owner.get("/").data)

    def test_twin(self):
        before = self.owner.get("/api/v1/balance").json
        self.assertEqual(
            self.owner.get("/twin?expense=1000&delay:A=7").status_code, 200
        )
        self.assertEqual(before, self.owner.get("/api/v1/balance").json)

    def test_suppression(self):
        for state in ["Eligible", "Promise", "Opt out", "Dispute"]:
            self.assertEqual(
                self.post(
                    self.owner, "/policy", reference="A", state=state
                ).status_code,
                302,
            )
            self.assertEqual(
                b'id="message"' in self.owner.get("/reminder?ref=A").data,
                state == "Eligible",
            )

    def test_sandbox(self):
        import re
        from sandbox import signature

        client = self.app.test_client()
        client.get("/")
        response = self.post(client, "/sandbox/link", reference="INV-104")
        link = re.search(b"/checkout/([A-Za-z0-9_-]+)", response.data).group(1)
        other = self.app.test_client()
        self.assertEqual(other.post("/sandbox/event", data=link).status_code, 403)
        self.assertEqual(other.post("/checkout/" + link.decode()).status_code, 200)
        self.assertEqual(
            other.post(
                "/sandbox/event",
                data=link,
                headers={"X-Test-Signature": signature(self.app.secret_key, link)},
            ).status_code,
            204,
        )
        self.assertEqual(client.get("/api/v1/balance").json["balance_paise"], 14500000)
