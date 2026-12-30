import secrets
from datetime import datetime, timezone, timedelta
from flask import g, session, request, abort, redirect, render_template
from werkzeug.security import generate_password_hash, check_password_hash


def audit(conn, resource):
    conn.execute(
        "INSERT INTO audit(workspace,actor,action,resource) VALUES(?,?,?,?)",
        (g.workspace, session.get("email", "Sample"), request.endpoint, str(resource)),
    )


def cash(conn):
    return conn.execute(
        """SELECT opening + COALESCE((SELECT SUM(amount) FROM receipts WHERE workspace=?),0)
      FROM workspaces WHERE id=?""",
        (g.workspace, g.workspace),
    ).fetchone()[0]


def post_receipt(conn, token, total, parts, origin, *, after=None):
    with conn:
        conn.execute("BEGIN IMMEDIATE")
        if not token or len(token) > 100 or sum(parts.values()) > total:
            raise ValueError("Check receipt reference and allocations.")
        if conn.execute(
            "SELECT 1 FROM receipts WHERE workspace=? AND token=?", (g.workspace, token)
        ).fetchone():
            raise ValueError("Receipt reference already recorded.")
        conn.execute(
            "INSERT INTO receipts(workspace,token,amount,origin) VALUES(?,?,?,?)",
            (g.workspace, token, total, origin),
        )
        for ref, amount in parts.items():
            updated = conn.execute(
                "UPDATE invoices SET remaining=remaining-? WHERE workspace=? AND reference=? AND remaining>=?",
                (amount, g.workspace, ref, amount),
            )
            if updated.rowcount != 1:
                raise ValueError("Review outstanding balances. No allocations saved.")
            conn.execute(
                "INSERT INTO allocations VALUES(?,?,?,?)",
                (g.workspace, token, ref, amount),
            )
            conn.execute(
                """UPDATE judge_message SET status=CASE WHEN
                (SELECT remaining FROM invoices WHERE workspace=? AND reference=?)=0 THEN 'Paid'
                WHEN status='Scheduled' THEN 'Cancelled' ELSE 'Cooldown' END
                WHERE workspace=? AND reference=?""",
                (g.workspace, ref, g.workspace, ref),
            )
        if after:
            after(conn)
        audit(conn, f"{origin} · {total} paise · {len(parts)} allocations")


def install(app, db, label, money):
    @app.before_request
    def authorize():
        if not hasattr(g, "workspace"):
            return
        conn = db()
        org = conn.execute(
            "SELECT name FROM organizations WHERE workspace=?", (g.workspace,)
        ).fetchone()
        g.org = org["name"] if org else None
        g.role = "Sample"
        g.memberships = conn.execute(
            "SELECT name,workspace,role FROM organizations JOIN members USING(workspace) WHERE email=?",
            (session.get("email"),),
        ).fetchall()
        if org:
            g.role = next(
                (r["role"] for r in g.memberships if r["workspace"] == g.workspace),
                None,
            )
            if not g.role:
                abort(403)
            g.today = datetime.now(timezone(timedelta(hours=5, minutes=30))).date()
            if request.endpoint == "simulate":
                abort(403)
        if request.method == "POST" and request.endpoint not in {
            "account",
            "switch",
            "logout",
            "create_org",
        }:
            if g.role == "Auditor" or (
                request.endpoint in {"business", "remove_payable"}
                and g.role == "Finance"
            ):
                abort(403)

    @app.route("/account", methods=["GET", "POST"])
    def account():
        if request.method == "GET":
            return render_template("account.html")
        email = label(request.form.get("email")).lower()
        password = request.form.get("password", "")
        with db() as conn:
            if request.form.get("mode") == "register":
                if len(password) < 12 or "@" not in email:
                    raise ValueError(
                        "Use an email and at least 12 password characters."
                    )
                if not conn.execute(
                    "INSERT OR IGNORE INTO accounts VALUES(?,?)",
                    (email, generate_password_hash(password)),
                ).rowcount:
                    raise ValueError("Account unavailable.")
            else:
                user = conn.execute(
                    "SELECT password FROM accounts WHERE email=?", (email,)
                ).fetchone()
                if not user or not check_password_hash(user[0], password):
                    abort(403)
        session.clear()
        session.update(email=email, csrf=secrets.token_hex(32))
        return redirect("/account")

    @app.post("/logout")
    def logout():
        session.clear()
        return redirect("/account")

    @app.post("/organization")
    def create_org():
        if not session.get("email"):
            abort(403)
        key = secrets.token_hex(18)
        with db() as conn:
            conn.execute(
                "INSERT INTO workspaces VALUES(?,?,?)",
                (key, g.today.isoformat(), money(request.form.get("opening"), True)),
            )
            conn.execute(
                "INSERT INTO organizations(workspace,name) VALUES(?,?)",
                (key, label(request.form.get("name"))),
            )
            conn.execute(
                "INSERT INTO members VALUES(?,?,'Owner')", (key, session["email"])
            )
            g.workspace = key
            audit(conn, "Organization created")
        session["workspace"] = key
        return redirect("/")

    @app.post("/switch")
    def switch():
        key = request.form.get("workspace")
        if not any(row["workspace"] == key for row in g.memberships):
            abort(403)
        session["workspace"] = key
        return redirect("/")

    @app.post("/members")
    def member():
        if g.role != "Owner":
            abort(403)
        email = label(request.form.get("email")).lower()
        role = request.form.get("role")
        if role not in ("Finance", "Auditor"):
            abort(400)
        with db() as conn:
            if not conn.execute(
                "SELECT 1 FROM accounts WHERE email=?", (email,)
            ).fetchone():
                raise ValueError("Ask the team member to register first.")
            if not conn.execute(
                "INSERT OR IGNORE INTO members VALUES(?,?,?)",
                (g.workspace, email, role),
            ).rowcount:
                raise ValueError("Already a member.")
            audit(conn, email + " " + role)
        return redirect("/account")

    @app.post("/receipt")
    def receipt():
        if not g.org:
            abort(403)
        parts = {
            key[6:]: money(value)
            for key, value in request.form.items()
            if key.startswith("share:") and value
        }
        post_receipt(
            db(),
            label(request.form.get("token")),
            money(request.form.get("total")),
            parts,
            "Manual reconciliation",
        )
        return redirect("/#ledger")

    @app.post("/policy")
    def policy():
        state = request.form.get("state")
        ref = request.form.get("reference")
        if state not in ("Eligible", "Dispute", "Promise", "Opt out"):
            abort(400)
        with db() as conn:
            if not conn.execute(
                "SELECT 1 FROM invoices WHERE workspace=? AND reference=?",
                (g.workspace, ref),
            ).fetchone():
                abort(404)
            conn.execute(
                "INSERT OR REPLACE INTO policy VALUES(?,?,?)", (g.workspace, ref, state)
            )
            audit(conn, ref + " · " + state)
        return redirect("/#invoices")

    @app.get("/api/v1/balance")
    def balance():
        return {"balance_paise": cash(db()), "currency": "INR", "sample": not g.org}
