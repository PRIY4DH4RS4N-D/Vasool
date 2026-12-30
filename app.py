import round2
import operations

"""Vasool's isolated, synthetic demo workspace."""
import csv
import io
import os
import secrets
import sqlite3
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path

from flask import (
    Flask,
    abort,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.exceptions import HTTPException

from engine import chase_list, forecast
from model import PaymentModel


def money(value, allow_zero=False):
    try:
        amount = Decimal(value)
        if (
            not amount.is_finite()
            or amount < 0
            or amount > 100000000
            or (amount == 0 and not allow_zero)
            or amount != amount.quantize(Decimal("0.01"))
        ):
            raise ValueError
        return int(amount * 100)
    except (InvalidOperation, ValueError, TypeError):
        raise ValueError(
            "Enter a rupee amount up to 100,000,000 with at most two decimal places."
        )


def label(value):
    value = (value or "").strip()
    if not 1 <= len(value) <= 100:
        raise ValueError("Names and references must contain 1 to 100 characters.")
    return value


def iso_day(value):
    try:
        result = date.fromisoformat(value)
        if not 2000 <= result.year <= 2100:
            raise ValueError
        return result
    except (ValueError, TypeError):
        raise ValueError("Enter a valid date between 2000 and 2100.")


def indian_money(paise):
    whole, fraction = divmod(abs(paise), 100)
    digits = str(whole)
    tail = digits[-3:]
    digits = digits[:-3]
    while digits:
        tail = digits[-2:] + "," + tail
        digits = digits[:-2]
    return (
        ("−" if paise < 0 else "")
        + "₹"
        + tail
        + (f".{fraction:02d}" if fraction else "")
    )


def invoice_values(data, today):
    issued, due = iso_day(data.get("issued")), iso_day(data.get("due"))
    if issued > today or not 0 <= (due - issued).days <= 365:
        raise ValueError(
            "Issue date must be on or before the forecast date, with terms of 0 to 365 days."
        )
    amount = money(data.get("amount"))
    return (
        label(data.get("reference")),
        label(data.get("customer")),
        amount,
        amount,
        issued.isoformat(),
        due.isoformat(),
        None,
    )


def create_app(config=None):
    app = Flask(__name__)
    if not (config or {}).get("DATABASE"):
        Path(app.instance_path).mkdir(exist_ok=True)
    secret = os.getenv("VASOOL_SECRET")
    secure = os.getenv("VASOOL_HTTPS") == "1"
    if secure and not secret:
        raise RuntimeError("Set VASOOL_SECRET when enabling HTTPS cookies.")
    app.config.update(
        SECRET_KEY=secret or secrets.token_hex(32),
        DATABASE=str(Path(app.instance_path) / "vasool.sqlite"),
        MAX_CONTENT_LENGTH=11_000_000,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=secure,
    )
    app.config.update(config or {})
    app.jinja_env.filters["money"] = indian_money
    model = PaymentModel()

    def db():
        if "db" not in g:
            g.db = sqlite3.connect(app.config["DATABASE"], timeout=10)
            g.db.execute("PRAGMA foreign_keys=ON")
            g.db.row_factory = sqlite3.Row
        return g.db

    @app.teardown_appcontext
    def close_db(_error):
        connection = g.pop("db", None)
        if connection is not None:
            connection.close()

    with app.app_context(), db() as connection:
        connection.executescript("""
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS workspaces (
                id TEXT PRIMARY KEY, today TEXT NOT NULL, opening INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS invoices (
                workspace TEXT NOT NULL, reference TEXT NOT NULL, customer TEXT NOT NULL,
                amount INTEGER NOT NULL, remaining INTEGER NOT NULL, issued TEXT NOT NULL,
                due TEXT NOT NULL, history REAL, PRIMARY KEY (workspace, reference)
            );
            CREATE TABLE IF NOT EXISTS payables (
                id INTEGER PRIMARY KEY, workspace TEXT NOT NULL, name TEXT NOT NULL,
                amount INTEGER NOT NULL, due TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS collections (
                id INTEGER PRIMARY KEY, workspace TEXT NOT NULL, reference TEXT NOT NULL,
                amount INTEGER NOT NULL, recorded TEXT NOT NULL
            );
        """)

    with app.app_context(), db() as conn:
        conn.executescript(
            (Path(app.root_path) / "migrations/001.sql").read_text(encoding="utf-8-sig")
        )

    @app.after_request
    def headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
        )
        if request.endpoint != "static":
            response.headers["Cache-Control"] = "no-store"
        return response

    def seed(workspace):
        today = date(2026, 12, 25)
        samples = [
            ("INV-104", "Sri Murugan Traders", 45000, 24, 30, 37),
            ("INV-105", "Kavya Hardware", 15000, 27, 30, 33),
            ("INV-106", "Annai Textiles", 28000, 12, 30, 48),
            ("INV-107", "Ravi Electricals", 60000, 27, 15, 19),
        ]
        with db() as connection:
            connection.execute(
                "INSERT INTO workspaces VALUES (?, ?, ?)",
                (workspace, today.isoformat(), 10000000),
            )
            for reference, customer, amount, age, terms, history in samples:
                issued = today - timedelta(days=age)
                connection.execute(
                    "INSERT INTO invoices VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        workspace,
                        reference,
                        customer,
                        amount * 100,
                        amount * 100,
                        issued.isoformat(),
                        (issued + timedelta(days=terms)).isoformat(),
                        history,
                    ),
                )
            connection.executemany(
                "INSERT INTO payables(workspace, name, amount, due) VALUES (?, ?, ?, ?)",
                [
                    (workspace, name, amount * 100, "2026-12-28")
                    for name, amount in [
                        ("Payroll", 120000),
                        ("GST and suppliers", 92000),
                    ]
                ],
            )

    @app.before_request
    def workspace_context():
        if request.endpoint in {"static", "health", "checkout", "webhook", "buyer_pay"}:
            return
        if request.method == "POST":
            token = session.get("csrf", "")
            if not token or not secrets.compare_digest(
                token.encode(), request.form.get("csrf", "").encode()
            ):
                abort(400, "This form expired. Reload the dashboard and try again.")
        if "workspace" not in session:
            workspace = secrets.token_hex(18)
            seed(workspace)
            session.update(workspace=workspace, csrf=secrets.token_hex(32))
        g.workspace = session["workspace"]
        g.settings = (
            db()
            .execute("SELECT * FROM workspaces WHERE id=?", (g.workspace,))
            .fetchone()
        )
        if g.settings is None:
            seed(g.workspace)
            g.settings = (
                db()
                .execute("SELECT * FROM workspaces WHERE id=?", (g.workspace,))
                .fetchone()
            )
        g.today = date.fromisoformat(g.settings["today"])
        judge = (
            db()
            .execute("SELECT merchant FROM judge WHERE workspace=?", (g.workspace,))
            .fetchone()
        )
        g.judge = judge["merchant"] if judge else None

    from sandbox import install_sandbox

    install_sandbox(app, db)
    operations.install(app, db, label, money)
    round2.install(app, db, money, label, iso_day)

    @app.get("/health")
    def health():
        db().execute("SELECT 1")
        return {"status": "ok"}

    def invoices():
        rows = db().execute(
            "SELECT * FROM invoices WHERE workspace=? ORDER BY reference",
            (g.workspace,),
        )
        policies = dict(
            db().execute(
                "SELECT reference,state FROM policy WHERE workspace=?", (g.workspace,)
            )
        )
        result = []
        for source in rows:
            row = dict(source)
            row["expected"], row["earliest"], row["latest"], row["reason"] = (
                model.predict(
                    row["amount"] / 100,
                    date.fromisoformat(row["issued"]),
                    date.fromisoformat(row["due"]),
                    row["history"],
                    g.today,
                )
            )
            row["state"] = policies.get(
                row["reference"], "Eligible" if not g.org else "Consent pending"
            )
            if g.judge:
                round2.enrich(db(), g.workspace, g.today, row)
                active = (
                    db()
                    .execute(
                        "SELECT status FROM judge_message WHERE workspace=? AND reference=?",
                        (g.workspace, row["reference"]),
                    )
                    .fetchone()
                )
                if (
                    active
                    and active["status"] == "Cooldown"
                    and row["state"] == "Eligible"
                ):
                    row["state"] = "Cooldown"
            result.append(row)
        return result

    @app.get("/product")
    def product():
        return render_template("product.html")

    @app.get("/twin")
    def twin():
        # Keep invoice balances and posted receipts in one SQLite snapshot.
        db().execute("BEGIN")
        items = [i for i in invoices() if i["remaining"] and i["state"] != "Dispute"]
        expenses = [
            dict(r)
            for r in db().execute(
                "SELECT * FROM payables WHERE workspace=?", (g.workspace,)
            )
        ]
        for expense in expenses:
            expense["due"] = date.fromisoformat(expense["due"])
        opening = operations.cash(db())
        horizon = request.args.get("days", 30, type=int)
        if horizon not in (7, 14, 30, 60, 90):
            abort(400)
        base, _ = forecast(g.today, opening, items, expenses, horizon)
        original = opening
        if request.args.get("cash"):
            opening = money(request.args["cash"], True)
        for expense in expenses:
            key = str(expense["id"])
            if request.args.get("cost:" + key):
                expense["amount"] = money(request.args["cost:" + key], True)
            if request.args.get("due:" + key):
                expense["due"] = iso_day(request.args["due:" + key])
        buffer = money(request.args.get("buffer", "0"), True)
        extra = money(request.args.get("expense", "0"), True)
        day = iso_day(request.args.get("day", g.today.isoformat()))
        if extra:
            expenses.append(dict(name="Scenario expense", due=day, amount=extra))
        for item in items:
            amount = request.args.get("collect:" + item["reference"])
            if amount:
                proposed = money(amount, True)
                if proposed > item["remaining"]:
                    raise ValueError("Collection exceeds the outstanding invoice.")
                item["remaining"] = proposed
            shift = int(request.args.get("delay:" + item["reference"], 0))
            if abs(shift) > 365:
                abort(400)
            item["base_expected"] = item["expected"]
            item["delay"] = shift
            item["expected"] = max(g.today, item["expected"] + timedelta(days=shift))
        rows = []
        for title, field in [
            ("Early", "earliest"),
            ("Expected", "expected"),
            ("Late", "latest"),
        ]:
            adjusted = [
                dict(
                    i,
                    expected=(
                        max(g.today, i[field] + timedelta(days=i["delay"]))
                        if field != "expected"
                        else i[field]
                    ),
                )
                for i in items
            ]
            line, _ = forecast(g.today, opening, adjusted, expenses, horizon)
            rows.append([value for _, value in line])
        if request.args.get("format") == "json":
            return dict(
                opening=opening,
                buffer=buffer,
                original=original,
                dates=[d.isoformat() for d, _ in base],
                baseline=[v for _, v in base],
                horizon=horizon,
                lines=rows,
                invoices=[
                    dict(
                        name=i["customer"],
                        ref=i["reference"],
                        amount=i["remaining"],
                        date=i["expected"].isoformat(),
                        state=i["state"],
                        reason=i["reason"],
                    )
                    for i in items
                ],
                bills=[
                    dict(
                        name=e["name"],
                        amount=e["amount"],
                        date=max(g.today, e["due"]).isoformat(),
                    )
                    for e in expenses
                ],
            )
        return render_template(
            "twin.html",
            opening=original,
            base=base,
            horizon=horizon,
            lines=rows,
            items=items,
            expenses=expenses,
            buffer=buffer,
            day=day,
            today=g.today,
        )

    @app.get("/")
    def dashboard():
        # Keep invoice balances and posted receipts in one SQLite snapshot.
        db().execute("BEGIN")
        items = invoices()
        payables = [
            dict(row)
            for row in db().execute(
                "SELECT * FROM payables WHERE workspace=? ORDER BY due, id",
                (g.workspace,),
            )
        ]
        for payable in payables:
            payable["due"] = date.fromisoformat(payable["due"])
        opening = operations.cash(db())
        ledger = (
            db()
            .execute(
                "SELECT * FROM receipts WHERE workspace=? ORDER BY rowid DESC",
                (g.workspace,),
            )
            .fetchall()
        )
        events = (
            db()
            .execute(
                "SELECT * FROM audit WHERE workspace=? ORDER BY id DESC LIMIT 100",
                (g.workspace,),
            )
            .fetchall()
        )
        eligible = [i for i in items if i["state"] != "Dispute"]
        timeline, gap = forecast(g.today, opening, eligible, payables)
        deadline = gap[0] if gap else timeline[-1][0]
        recommendations = (
            round2.plans(items, deadline, gap[1] if gap else 0) if g.judge else None
        )
        due_in = sum(i["remaining"] for i in eligible if i["expected"] <= deadline)
        due_out = sum(i["amount"] for i in payables if i["due"] <= deadline)
        payments = (
            db()
            .execute(
                "SELECT * FROM collections WHERE workspace=? ORDER BY id DESC",
                (g.workspace,),
            )
            .fetchall()
        )
        return render_template(
            "dashboard.html",
            items=items,
            payables=payables,
            payments=payments,
            opening=opening,
            today=g.today,
            timeline=timeline,
            recommendations=recommendations,
            deadline=deadline,
            coverage=(
                min(10000, (opening + due_in) * 10000 // due_out) if due_out else 10000
            ),
            due_in=due_in,
            due_out=due_out,
            gap=gap,
            ledger=ledger,
            events=events,
            chase=chase_list([i for i in items if i["state"] == "Eligible"], gap),
            metrics=model.metrics,
            radius=model.radius,
            receivables=sum(row["remaining"] for row in items),
            lowest=min(balance for _, balance in timeline),
        )

    @app.post("/business")
    def business():
        opening = money(request.form.get("opening"), allow_zero=True)
        with db() as connection:
            connection.execute(
                "UPDATE workspaces SET opening=? WHERE id=?", (opening, g.workspace)
            )
            operations.audit(connection, opening)
        flash("Opening cash updated.")
        return redirect(url_for("dashboard"))

    @app.post("/invoices")
    def add_invoice():
        row = invoice_values(request.form, g.today)
        with db() as connection:
            connection.execute(
                "INSERT INTO invoices VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (g.workspace, *row),
            )
            operations.audit(connection, row[0])
        flash("Invoice added and forecast refreshed.")
        return redirect(url_for("dashboard", _anchor="invoices"))

    @app.post("/invoices/import")
    def import_invoices():
        upload = request.files.get("csv")
        if not upload:
            raise ValueError("Choose a UTF-8 CSV file.")
        try:
            reader = csv.DictReader(
                io.StringIO(upload.stream.read().decode("utf-8-sig")), strict=True
            )
            columns = ["reference", "customer", "amount", "issued", "due"]
            if (
                not reader.fieldnames
                or len(set(reader.fieldnames)) != len(reader.fieldnames)
                or not set(columns).issubset(reader.fieldnames)
            ):
                raise ValueError(
                    "CSV requires reference, customer, amount, issued and due columns."
                )
            batch = []
            for index, row in enumerate(reader, start=2):
                if index > 501:
                    raise ValueError("Import up to 500 invoices per file.")
                try:
                    if None in row:
                        raise ValueError("Too many values for the header.")
                    batch.append((g.workspace, *invoice_values(row, g.today)))
                except ValueError as error:
                    raise ValueError(f"CSV line {index}. {error}") from error
            if not batch:
                raise ValueError("CSV has no invoice rows.")
        except (UnicodeError, csv.Error) as error:
            raise ValueError("Upload a valid UTF-8 CSV file.") from error
        with db() as connection:
            connection.executemany(
                "INSERT INTO invoices VALUES (?, ?, ?, ?, ?, ?, ?, ?)", batch
            )
            operations.audit(connection, len(batch))
        flash(f"Imported {len(batch)} invoices.")
        return redirect(url_for("dashboard", _anchor="invoices"))

    @app.post("/payables")
    def add_payable():
        name = label(request.form.get("name"))
        amount = money(request.form.get("amount"))
        due = iso_day(request.form.get("due"))
        with db() as connection:
            connection.execute(
                "INSERT INTO payables(workspace, name, amount, due) VALUES (?, ?, ?, ?)",
                (g.workspace, name, amount, due.isoformat()),
            )
            operations.audit(connection, name)
        flash("Payable added and forecast refreshed.")
        return redirect(url_for("dashboard", _anchor="payables"))

    @app.post("/payables/<int:item_id>/remove")
    def remove_payable(item_id):
        with db() as connection:
            connection.execute(
                "DELETE FROM payables WHERE id=? AND workspace=?",
                (item_id, g.workspace),
            )
            operations.audit(connection, item_id)
        flash("Payables updated.")
        return redirect(url_for("dashboard", _anchor="payables"))

    @app.post("/simulate")
    def simulate():
        reference = label(request.form.get("reference"))
        amount = money(request.form.get("amount"))
        action = request.form.get("action", "")
        if not action or session.get("payment_action") != [reference, action]:
            raise ValueError(
                "This payment form expired. Reopen the reminder to try again."
            )
        operations.post_receipt(db(), action, amount, {reference: amount}, "Simulation")
        session.pop("payment_action", None)
        flash(
            f"Recorded a simulated collection of {indian_money(amount)}. The forecast has been updated."
        )
        return redirect(url_for("dashboard"))

    @app.get("/reminder")
    def reminder():
        reference = request.args.get("ref")
        invoice = next(
            (
                row
                for row in invoices()
                if row["reference"] == reference and row["remaining"]
            ),
            None,
        )
        if invoice is None:
            abort(404, "Open invoice unavailable.")
        action = secrets.token_hex(20)
        session["payment_action"] = [reference, action]
        responses = 0
        if g.judge and invoice.get("buyer"):
            responses = (
                db()
                .execute(
                    """SELECT count(DISTINCT r.reference)
                FROM judge_report r JOIN judge_invoice j USING(workspace,reference)
                WHERE r.workspace=? AND j.buyer=?""",
                    (g.workspace, invoice["buyer"]),
                )
                .fetchone()[0]
            )
        return render_template(
            "reminder.html", invoice=invoice, action=action, responses=responses
        )

    @app.errorhandler(ValueError)
    def validation(error):
        return (
            render_template("error.html", title="Check your input", message=str(error)),
            400,
        )

    @app.errorhandler(sqlite3.IntegrityError)
    def duplicate(_error):
        return (
            render_template(
                "error.html",
                title="Invoice reference already exists",
                message="Use a unique reference for each invoice. No rows were added from this request.",
            ),
            409,
        )

    @app.errorhandler(HTTPException)
    def http_error(error):
        return (
            render_template("error.html", title=error.name, message=error.description),
            error.code,
        )

    return app


if __name__ == "__main__":
    create_app().run(port=8000)
