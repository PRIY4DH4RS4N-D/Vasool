"""Local document review. Parsed values never post without confirmation."""

import hashlib
import io
import json
import re
import secrets
from datetime import datetime
from pathlib import Path

from flask import abort, g, redirect, render_template, request, send_file, session

from operations import audit
from round2 import DATA


def read_document(data, extension):
    import pypdfium2 as pdf
    from PIL import Image
    import numpy as np
    from rapidocr_onnxruntime import RapidOCR

    texts = []
    thumbnails = []
    if extension == "pdf" and data.startswith(b"%PDF-"):
        with pdf.PdfDocument(data) as document:
            if not 1 <= len(document) <= 5:
                raise ValueError("Use a PDF with one to five pages.")
            for page in document:
                width, height = page.get_size()
                if width * height * (240 / 72) ** 2 > 16_000_000:
                    raise ValueError("PDF page is too large.")
                texts.append(page.get_textpage().get_text_range())
                thumbnails.append(page.render(scale=240 / 72).to_pil())
    elif extension in {"png", "jpg", "jpeg"}:
        with Image.open(io.BytesIO(data)) as source:
            if (
                source.format != ("PNG" if extension == "png" else "JPEG")
                or source.width * source.height > 16_000_000
            ):
                raise ValueError("Image format or dimensions are unsupported.")
            thumbnails.append(source.convert("RGB"))
            texts.append("")
    else:
        raise ValueError("Choose a PDF, PNG or JPEG.")
    engine = None
    evidence = []
    for index, image in enumerate(thumbnails):
        if not texts[index].strip():
            engine = engine or RapidOCR(intra_op_num_threads=2, inter_op_num_threads=2)
            results, _ = engine(np.asarray(image.convert("RGB")))
            texts[index] = "\n".join(line for _, line, _ in results or [])
            evidence.extend(
                {"page": index + 1, "box": box, "text": line, "score": float(score)}
                for box, line, score in results or []
            )
    image = thumbnails[0]
    image.thumbnail((900, 1200))
    preview = io.BytesIO()
    image.convert("RGB").save(preview, format="JPEG", quality=78)
    return "\n".join(texts), preview.getvalue(), evidence


def parse(text, evidence=()):
    def first(pattern):
        result = re.search(pattern, text, re.I | re.M)
        return result.group(1).strip() if result else ""

    def amount(pattern):
        return first(
            r"^(?:" + pattern + r")(?=\W|$)[^\d]*([\d,]+(?:\.\d{1,2})?)"
        ).replace(",", "")

    def day(pattern):
        raw = first(
            pattern + r"[^\d]*(\d{1,2}[ \t]*[A-Za-z]{3,9}[ \t]*\d{4}|\d{4}-\d{2}-\d{2})"
        )
        raw = re.sub(r"(?<=\d)(?=[A-Za-z])|(?<=[A-Za-z])(?=\d)", " ", raw)
        for fmt in ("%d %b %Y", "%d %B %Y", "%Y-%m-%d"):
            try:
                return datetime.strptime(raw, fmt).date().isoformat()
            except ValueError:
                continue
        return ""

    buyer = first(r"^Bill[ \t]+To[ \t]*:?[ \t]+([^\n]+)")
    heading = next(
        (word for word in evidence if word["text"].strip().lower() == "bill to"), None
    )
    if heading:
        x, y = heading["box"][0]
        below = [
            word
            for word in evidence
            if word["page"] == heading["page"]
            and abs(word["box"][0][0] - x) < 100
            and word["box"][0][1] > y
        ]
        if below:
            buyer = min(below, key=lambda word: word["box"][0][1])["text"]
    return {
        "reference": first(
            r"(?:Invoice\s*(?:no\.?|number|#|ID))\s*[:#]?\s*([\w-]*\d[\w-]*)"
        ),
        "customer": buyer,
        "issued": day(r"(?:Invoice\s+Date|Issued(?:\s+on)?)"),
        "due": day(r"(?:Due\s+Date|Due\s+on)"),
        "subtotal": amount(r"subtotal|taxable value"),
        "cgst": amount(r"CGST[^\n]*?%"),
        "sgst": amount(r"SGST[^\n]*?%"),
        "gross": amount(r"grand total|invoice total|gross total|total"),
        "advance": amount(r"advance(?: received| paid)?|prior payment"),
        "balance": amount(r"balance due|amount due|net payable|outstanding"),
    }


def install_scan(app, db, money, label, iso_day):
    with app.app_context():
        db().execute(
            """CREATE TABLE IF NOT EXISTS scan_review(workspace TEXT, key TEXT, digest TEXT, text TEXT,
            preview BLOB, evidence TEXT, PRIMARY KEY(workspace,key))"""
        )
        db().commit()

    @app.get("/judge/sample")
    def judge_sample():
        if not g.judge:
            abort(404)
        return send_file(DATA / "Vasool-OCR-KE-1042.pdf", as_attachment=True)

    @app.route("/judge/scan", methods=["GET", "POST"])
    def judge_scan():
        if not g.judge:
            abort(404)
        if request.method == "GET":
            return render_template("judge_scan.html")
        if app.config.get("HOSTED_SAMPLE"):
            data = (DATA / "Vasool-OCR-KE-1042.pdf").read_bytes()
        else:
            upload = request.files.get("document")
            if upload is None:
                raise ValueError("Select a document.")
            extension = Path(upload.filename).suffix.lower()[1:]
            data = upload.stream.read(10_000_001)
        if len(data) > 10_000_000:
            raise ValueError("Upload is limited to 10 MB.")
        checksum = hashlib.sha256(data).hexdigest()
        conn = db()
        if conn.execute(
            "SELECT 1 FROM judge_invoice WHERE workspace=? AND digest=?",
            (g.workspace, checksum),
        ).fetchone():
            raise ValueError("This document was already imported.")
        try:
            if app.config.get("HOSTED_SAMPLE"):
                saved = json.loads((DATA / "ocr.json").read_text())
                if saved["digest"] != checksum:
                    raise ValueError("The hosted OCR sample needs reprocessing.")
                text, preview, evidence = (
                    saved["text"],
                    (DATA / "preview.jpg").read_bytes(),
                    saved["evidence"],
                )
            else:
                text, preview, evidence = read_document(data, extension)
        except ImportError:
            raise ValueError(
                "Local OCR dependencies are missing. Install requirements-ocr.txt or use manual invoice entry."
            )
        except ValueError:
            raise
        except Exception as error:
            raise ValueError(
                "Unable to decode or read this document. Check the file or use manual invoice entry."
            ) from error
        key = secrets.token_hex(16)
        with conn:
            conn.execute(
                "INSERT INTO scan_review VALUES (?,?,?,?,?,?)",
                (g.workspace, key, checksum, text, preview, json.dumps(evidence)),
            )
        return redirect("/judge/review/" + key)

    @app.get("/judge/preview/<key>")
    def judge_preview(key):
        row = (
            db()
            .execute(
                "SELECT preview FROM scan_review WHERE workspace=? AND key=?",
                (g.workspace, key),
            )
            .fetchone()
        )
        if not row or not g.judge:
            abort(404)
        return send_file(io.BytesIO(row["preview"]), mimetype="image/jpeg")

    @app.route("/judge/review/<key>", methods=["GET", "POST"])
    def judge_review(key):
        conn = db()
        row = conn.execute(
            "SELECT * FROM scan_review WHERE workspace=? AND key=?", (g.workspace, key)
        ).fetchone()
        if not row or not g.judge:
            abort(404)
        fixture = json.loads((DATA / "scenario.json").read_text())
        customers = {c["id"]: c["name"] for c in fixture["customers"]}
        if request.method == "GET":
            return render_template(
                "judge_scan.html",
                key=key,
                fields=parse(row["text"], json.loads(row["evidence"])),
                source=row["text"],
                customers=customers,
            )
        fields = request.form
        buyer = fields["buyer"]
        if buyer not in customers:
            raise ValueError("Select the matching buyer explicitly.")
        ref = label(fields.get("reference"))
        issued, due = iso_day(fields.get("issued")), iso_day(fields.get("due"))
        if not issued <= due or issued > g.today:
            raise ValueError("Check invoice and due dates.")
        values = {
            name: money(fields.get(name), True)
            for name in ("subtotal", "cgst", "sgst", "gross", "advance", "balance")
        }
        if (
            values["subtotal"] + values["cgst"] + values["sgst"] != values["gross"]
            or values["gross"] - values["advance"] != values["balance"]
            or not values["balance"]
        ):
            raise ValueError(
                "Subtotal plus taxes must equal gross. Gross less advance must equal a positive open balance."
            )
        with conn:
            conn.execute(
                "INSERT INTO invoices VALUES (?,?,?,?,?,?,?,NULL)",
                (
                    g.workspace,
                    ref,
                    customers[buyer],
                    values["gross"],
                    values["balance"],
                    issued.isoformat(),
                    due.isoformat(),
                ),
            )
            conn.execute(
                "INSERT INTO judge_invoice VALUES (?,?,?,?,?,?)",
                (
                    g.workspace,
                    ref,
                    buyer,
                    values["gross"],
                    values["advance"],
                    row["digest"],
                ),
            )
            conn.execute(
                "INSERT INTO policy VALUES (?,?,'Eligible')", (g.workspace, ref)
            )
            audit(conn, ref + " · Confirmed scan " + key)
        return redirect("/")
