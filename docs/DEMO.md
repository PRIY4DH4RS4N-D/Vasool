# Round 2 rehearsal

Install dependencies and start local Waitress from the project root. Python 3.11 or newer works on Windows or Linux.

```
python -m pip install -r requirements.txt -r requirements-ocr.txt
python -m waitress --call --listen=127.0.0.1:8220 --max-request-body-size=11000000 app:create_app
```

Open http://127.0.0.1:8220 and choose Start Judge demo. The fixture uses fictional businesses and INR.

| Time | Show |
|---|---|
| 0–12 s | ₹68,000 available plus ₹80,000 expected less the ₹2 lakh instalment leaves a ₹52,000 shortfall. |
| 12–27 s | Scan the downloadable PDF. Confirm the recognized ₹50,000 subtotal, two ₹4,500 taxes, ₹59,000 gross, ₹7,000 advance and ₹52,000 balance. Select Kurinji as the buyer. |
| 27–41 s | The recommended plan now takes one buyer. Kurinji paid six of the eight previously settled invoices late. Kaveri is already forecast and adds no incremental coverage. |
| 41–56 s | Preview the draft. Select English or Tamil, approve and run due reminders in the local inbox. Open the buyer link in a separate browser context. |
| 56–72 s | Simulate ₹32,000 and refresh Today. Nila becomes the backup while Kurinji is in cooldown. Simulate the remaining ₹20,000 on the same link and view the test receipt. |
| 72–90 s | Show the conditional ₹0 close, then choose the Kaveri slips scenario. The ₹80,000 deficit shows the remaining risk. |

An electrical wholesaler can import invoices from its existing workflow and decide which balances are worth following up before a dated obligation. One unvalidated pricing hypothesis is a flat monthly fee per business workspace. For a pilot, compare time to payment, overdue balance, follow-ups per recovered invoice and complaints with a comparable invoice cohort under the existing process.

## Data flow

```
Scan -> local PDF or image extraction -> reviewed invoice -> dated forecast
     -> deadline plan -> approved local inbox -> scoped buyer checkout
     -> transaction and allocation -> revised balance and plan
```

OCR uses local PDFium and RapidOCR. Allow extra time for its first initialization. Uploads and previews are private to the workspace and remain in its local SQLite database. Use fictional invoices only. Restart demo generates a fresh workspace and invalidates the previous buyer links. Use Exit demo to return to the original workspace.
