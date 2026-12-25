"""In-process test merchant. Public checkout is limited to sample data."""

import hashlib
import hmac
import secrets
import time
from flask import abort, g, request, render_template, current_app
from operations import post_receipt


def signature(secret, body):
    return hmac.digest(secret.encode(), body, "sha256").hex()


def install_sandbox(app, db):
    def resolve(link):
        digest = hashlib.sha256(link.encode()).hexdigest()
        record = (
            db()
            .execute(
                """SELECT links.*, invoices.remaining FROM links
        JOIN invoices USING(workspace,reference)
        LEFT JOIN organizations USING(workspace)
        WHERE links.digest=? AND expires>? AND organizations.name IS NULL""",
                (digest, int(time.time())),
            )
            .fetchone()
        )
        if not record:
            abort(404)
        return record

    @app.post("/sandbox/link")
    def issue():
        if g.org:
            abort(403)
        ref = request.form.get("reference")
        link = secrets.token_urlsafe(32)
        digest = hashlib.sha256(link.encode()).hexdigest()
        with db() as conn:
            if not conn.execute(
                """INSERT INTO links SELECT ?,workspace,reference,remaining,? FROM invoices
            WHERE workspace=? AND reference=? AND remaining>0""",
                (digest, int(time.time()) + 900, g.workspace, ref),
            ).rowcount:
                abort(404)
        return render_template(
            "checkout.html", link=link, record=resolve(link), issued=True
        )

    def reconcile(body, sig):
        if not hmac.compare_digest(signature(current_app.secret_key, body), sig):
            abort(403)
        record = resolve(body.decode("ascii"))
        g.workspace = record["workspace"]
        key = "sandbox-" + record["digest"]
        if (
            db()
            .execute(
                "SELECT 1 FROM receipts WHERE workspace=? AND token=?",
                (g.workspace, key),
            )
            .fetchone()
        ):
            return
        if record["remaining"] != record["amount"]:
            abort(409)
        post_receipt(
            db(),
            key,
            record["amount"],
            {record["reference"]: record["amount"]},
            "Local sandbox",
        )

    @app.post("/sandbox/event")
    def webhook():
        reconcile(
            request.get_data(),
            request.headers.get("X-Test-Signature", "")
            .encode()
            .decode("ascii", "ignore"),
        )
        return "", 204

    @app.route("/checkout/<link>", methods=["GET", "POST"])
    def checkout(link):
        record = resolve(link)
        if request.method == "POST":
            body = link.encode()
            reconcile(body, signature(app.secret_key, body))
            record = resolve(link)
        return render_template("checkout.html", record=record, link=link)
