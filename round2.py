"""Isolated Round 2 fixture, calculation and buyer workflow."""

import csv
import hashlib
import itertools
import json
import secrets
import time
from datetime import date, timedelta
from pathlib import Path
from statistics import median
from functools import lru_cache

from flask import abort, g, redirect, render_template, request, session, url_for

from operations import post_receipt

DATA = Path(__file__).with_name("round2_data")
SCHEMA = """
CREATE TABLE IF NOT EXISTS approved_copy(workspace TEXT,reference TEXT,body TEXT NOT NULL, PRIMARY KEY(workspace,reference));
CREATE TABLE IF NOT EXISTS judge(workspace TEXT PRIMARY KEY REFERENCES workspaces(id), merchant TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS judge_invoice(
 workspace TEXT, reference TEXT, buyer TEXT NOT NULL, gross INTEGER NOT NULL, advance INTEGER NOT NULL,
 digest TEXT, PRIMARY KEY(workspace,reference), UNIQUE(workspace,digest),
 FOREIGN KEY(workspace,reference) REFERENCES invoices(workspace,reference));
CREATE TABLE IF NOT EXISTS judge_message(
 workspace TEXT, reference TEXT, digest TEXT UNIQUE NOT NULL, token TEXT NOT NULL,
 expires INTEGER NOT NULL, language TEXT NOT NULL, status TEXT NOT NULL,
 PRIMARY KEY(workspace,reference), FOREIGN KEY(workspace,reference) REFERENCES judge_invoice(workspace,reference));
CREATE TABLE IF NOT EXISTS judge_report(id INTEGER PRIMARY KEY, workspace TEXT, reference TEXT, kind TEXT, detail TEXT,
 created TEXT DEFAULT CURRENT_TIMESTAMP);
"""


@lru_cache(maxsize=1)
def settled_history():
    with (DATA / "history.csv").open(encoding="utf-8-sig", newline="") as source:
        rows = list(csv.DictReader(source))
    for row in rows:
        for field in ("issued_on", "due_on", "fully_paid_on"):
            row[field] = date.fromisoformat(row[field])
    return rows


def history(buyer, cutoff):
    return [
        (row["invoice_id"], (row["fully_paid_on"] - row["due_on"]).days)
        for row in settled_history()
        if row["customer_id"] == buyer and row["fully_paid_on"] < cutoff
    ]


def enrich(conn, workspace, today, item):
    record = conn.execute(
        "SELECT * FROM judge_invoice WHERE workspace=? AND reference=?",
        (workspace, item["reference"]),
    ).fetchone()
    if not record:
        return item
    past = history(record["buyer"], date.fromisoformat(item["issued"]))
    from round2_data.check_demo import inputs

    training = settled_history()
    raw = {
        "customer_id": record["buyer"],
        "issued_on": date.fromisoformat(item["issued"]),
        "due_on": date.fromisoformat(item["due"]),
        "gross_paise": item["amount"],
    }
    _, features, late, total = inputs(raw, training)
    risk = features[0]
    item["risk"] = (
        f"{risk:.0%} smoothed issue-time late risk"
        if total
        else "Insufficient buyer history"
    )
    delay = round(median([days for _, days in past])) if past else 0
    predicted = date.fromisoformat(item["due"]) + timedelta(days=delay)
    item.update(
        buyer=record["buyer"],
        expected=max(today, predicted),
        earliest=max(today, predicted - timedelta(days=2)),
        latest=max(today, predicted + timedelta(days=3)),
        reason=(
            f"{sum(days>0 for _,days in past)} of the last {len(past)} invoices were paid late."
            if past
            else "Insufficient settled history."
        ),
    )
    return item


def plans(items, deadline, gap, cap=4):
    groups = {}
    excluded = []
    for item in items:
        if not item["remaining"]:
            continue
        if (
            item["state"] != "Eligible"
            or item["expected"] <= deadline
            or date.fromisoformat(item["due"]) > deadline
        ):
            excluded.append(
                (
                    item,
                    (
                        item["state"]
                        if item["state"] != "Eligible"
                        else (
                            "Already expected by deadline"
                            if item["expected"] <= deadline
                            else "Not due by deadline"
                        )
                    ),
                )
            )
            continue
        groups.setdefault(item.get("buyer", item["customer"]), []).append(item)
    candidates = list(groups.values())
    candidates.sort(
        key=lambda group: (-sum(i["remaining"] for i in group), group[0]["reference"])
    )
    results = []
    if gap:
        for count in range(1, min(cap, len(candidates), 4) + 1):
            for combo in itertools.combinations(candidates[:24], count):
                total = sum(i["remaining"] for group in combo for i in group)
                results.append(
                    (max(0, gap - total), count, max(0, total - gap), total, combo)
                )
        results.sort(key=lambda row: row[:3])
    return results[:2], excluded, len(candidates) > 24


def install(app, db, money, label, iso_day):
    with app.app_context():
        db().executescript(SCHEMA)

    from invoice_scan import install_scan

    install_scan(app, db, money, label, iso_day)

    @app.post("/judge/start")
    def judge_start():
        if app.config.get("PUBLIC_DEMO") and not app.config.get("HOSTED_SAMPLE"):
            abort(404)
        fixture = json.loads((DATA / "scenario.json").read_text())
        workspace = secrets.token_hex(18)
        with db() as conn:
            conn.execute(
                "INSERT INTO workspaces VALUES (?,?,?)",
                (workspace, fixture["as_of"][:10], fixture["opening_available_paise"]),
            )
            conn.execute(
                "INSERT INTO judge VALUES (?,?)", (workspace, fixture["merchant"])
            )
            customers = {c["id"]: c for c in fixture["customers"]}
            for entry in fixture["open_invoices"]:
                ref, buyer = entry["invoice_id"], entry["customer_id"]
                gross, advance = entry["gross_paise"], entry["prior_paid_paise"]
                conn.execute(
                    "INSERT INTO invoices VALUES (?,?,?,?,?,?,?,NULL)",
                    (
                        workspace,
                        ref,
                        customers[buyer]["name"],
                        gross,
                        gross - advance,
                        entry["issued_on"],
                        entry["due_on"],
                    ),
                )
                conn.execute(
                    "INSERT INTO judge_invoice VALUES (?,?,?,?,?,NULL)",
                    (workspace, ref, buyer, gross, advance),
                )
                state = (
                    "Dispute"
                    if entry["disputed"]
                    else (
                        "Eligible"
                        if customers[buyer]["allow_demo_contact"]
                        else "Opt out"
                    )
                )
                conn.execute(
                    "INSERT INTO policy VALUES (?,?,?)", (workspace, ref, state)
                )
            for bill in fixture["obligations"]:
                conn.execute(
                    "INSERT INTO payables(workspace,name,due,amount) VALUES (?,?,?,?)",
                    (workspace, bill["name"], bill["due_on"], bill["amount_paise"]),
                )
        if not g.judge:
            session["judge_origin"] = g.workspace
        else:
            with db() as conn:
                conn.execute(
                    "UPDATE judge_message SET expires=0 WHERE workspace=?",
                    (g.workspace,),
                )
        session["workspace"] = workspace
        return redirect("/")

    @app.post("/judge/exit")
    def judge_exit():
        if not g.judge:
            abort(404)
        with db() as conn:
            conn.execute(
                "UPDATE judge_message SET expires=0 WHERE workspace=?", (g.workspace,)
            )
        session["workspace"] = session.pop("judge_origin")
        return redirect("/")

    @app.post("/judge/approve")
    def judge_approve():
        if not g.judge:
            abort(404)
        ref = request.form["reference"]
        language = request.form.get("language", "en")
        if language not in {"en", "ta", "hi"}:
            abort(400)
        token = secrets.token_urlsafe(32)
        with db() as conn:
            body = request.form.get("body", "").strip()
            if "body" in request.form and (
                not body or len(body) > 1500 or request.form.get("approved") != "yes"
            ):
                raise ValueError(
                    "Review and approve a non-empty draft of at most 1500 characters."
                )
            inserted = conn.execute(
                """INSERT OR IGNORE INTO judge_message
              SELECT i.workspace,i.reference,?,?,?,?,'Scheduled' FROM judge_invoice i
              JOIN invoices v USING(workspace,reference) JOIN policy p USING(workspace,reference)
              WHERE i.workspace=? AND i.reference=? AND v.remaining>0 AND p.state='Eligible'""",
                (
                    digest(token),
                    token,
                    int(time.time()) + 86400,
                    language,
                    g.workspace,
                    ref,
                ),
            )
            if inserted.rowcount and body:
                current = conn.execute(
                    "SELECT remaining FROM invoices WHERE workspace=? AND reference=?",
                    (g.workspace, ref),
                ).fetchone()
                if str(current[0]) != request.form.get("balance"):
                    raise ValueError(
                        "Balance changed. Reopen this invoice to approve a new draft."
                    )
                conn.execute(
                    "INSERT INTO approved_copy VALUES(?,?,?)", (g.workspace, ref, body)
                )
        return redirect(url_for("judge_inbox"))

    @app.route("/judge/inbox", methods=["GET", "POST"])
    def judge_inbox():
        if not g.judge:
            abort(404)
        if request.method == "POST":
            with db() as conn:
                conn.execute(
                    """UPDATE judge_message AS m SET status=CASE WHEN EXISTS(
                    SELECT 1 FROM invoices i JOIN policy p USING(workspace,reference)
                    WHERE i.workspace=m.workspace AND i.reference=m.reference AND i.remaining>0 AND p.state='Eligible')
                    THEN 'Sent to test inbox' ELSE 'Cancelled' END WHERE workspace=? AND status='Scheduled'""",
                    (g.workspace,),
                )
        rows = (
            db()
            .execute(
                """SELECT m.*,i.customer,i.remaining,i.due,j.advance,c.body FROM judge_message m LEFT JOIN approved_copy c USING(workspace,reference)
          JOIN invoices i USING(workspace,reference) JOIN judge_invoice j USING(workspace,reference)
          WHERE m.workspace=?""",
                (g.workspace,),
            )
            .fetchall()
        )
        return render_template("judge_inbox.html", messages=rows)

    @app.route("/pay/<token>", methods=["GET", "POST"])
    def buyer_pay(token):
        if len(token) != 43:
            abort(404)
        conn = db()
        row = conn.execute(
            """SELECT i.*,j.gross,j.advance,m.expires,k.merchant,m.language FROM judge_message m
          JOIN judge_invoice j USING(workspace,reference) JOIN invoices i USING(workspace,reference)
          JOIN judge k USING(workspace) WHERE m.digest=? AND m.status!='Scheduled'""",
            (digest(token),),
        ).fetchone()
        if not row or row["expires"] <= time.time():
            abort(404)
        if request.method == "POST":
            if request.form.get("balance") != str(row["remaining"]):
                return redirect(request.path, 303)
            if not secrets.compare_digest(
                request.form.get("event", ""), digest(token + str(row["remaining"]))
            ):
                abort(400)
            action = request.form.get("action")
            g.workspace = row["workspace"]
            if action == "pay":
                amount = money(request.form.get("amount"))
                event = request.form.get("event", "")
                if not secrets.compare_digest(
                    event, digest(token + str(row["remaining"]))
                ):
                    abort(400)
                post_receipt(
                    conn,
                    event,
                    amount,
                    {row["reference"]: amount},
                    "Judge simulation",
                    after=lambda transaction: transaction.execute(
                        "UPDATE judge_message SET status=? WHERE digest=?",
                        (
                            "Paid" if amount == row["remaining"] else "Cooldown",
                            digest(token),
                        ),
                    ),
                )
            elif action in {"Promise", "Dispute", "Already paid"}:
                detail = label(request.form.get("detail"))
                if action == "Promise":
                    iso_day(detail)
                with conn:
                    conn.execute(
                        "INSERT INTO judge_report(workspace,reference,kind,detail) VALUES (?,?,?,?)",
                        (g.workspace, row["reference"], action, detail),
                    )
                    conn.execute(
                        "INSERT OR REPLACE INTO policy VALUES (?,?,?)",
                        (
                            g.workspace,
                            row["reference"],
                            "Promise" if action == "Promise" else "Dispute",
                        ),
                    )
                    conn.execute(
                        "UPDATE judge_message SET status='Paused for review' WHERE digest=?",
                        (digest(token),),
                    )
            else:
                abort(400)
            return redirect(request.path, 303)
        return render_template(
            "judge_buyer.html",
            invoice=row,
            event=digest(token + str(row["remaining"])),
            paid=conn.execute(
                "SELECT COALESCE(SUM(amount),0) FROM allocations WHERE workspace=? AND reference=?",
                (row["workspace"], row["reference"]),
            ).fetchone()[0],
        )


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()
