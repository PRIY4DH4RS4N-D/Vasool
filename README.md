# Vasool

Vasool helps an MSME decide which invoices to follow up before a projected cash shortage. This Round 2 prototype uses a fictional electrical wholesaler, synthetic invoice history, and simulated collections.

## Reading the dashboard

The ring measures how much of the bills due by the first projected shortage is covered by available cash and expected receipts, capped at 100%. With no shortage it covers the full 30-day window. The striped red segment shows the amount still missing. The minimum balance can occur later than the first shortage.

In the standard sample, select Sri Murugan Traders under **Follow up first**. Moving its ₹45,000 receipt to 28 December leaves ₹7,000 to cover. Select **Try in Digital Twin** to inspect all three paths. The preview shifts the receipt once and does not post cash. Shaded intervals indicate when expected cash is below the selected buffer. Navigation starts collapsed on small screens. Animations follow the device’s reduced motion setting.

## Round 2 walkthrough

[Open the temporary Vercel demo](https://vasool-web.vercel.app/). Use only synthetic data. Each server instance uses temporary SQLite storage and a process session key. Restarts or switching instances can reset the demo or invalidate buyer links. Accounts are disabled there. For a repeatable presentation use the local setup below.

1. Choose **Start Judge demo**. The fixed clock is 28 Dec 2026. ₹68,000 available plus ₹80,000 expected less ₹2,00,000 due gives a ₹52,000 shortfall.
2. Choose **Scan invoice**. On Vercel review the saved extraction from the supplied synthetic PDF. Local OCR accepts a PDF, JPEG or PNG after installing the OCR requirements. Review the figures, choose buyer C001 and confirm once.
3. Check the predicted date, history and deadline. Judge mode uses historical median lateness with an illustrative two-day early and three-day late range. The standard sample uses the gradient boosting model described below. Judge plans group eligible past-due or due invoices by buyer and minimise uncovered cash, then contacts and excess. An invoice already expected by the deadline cannot provide extra coverage.
4. Preview the recommended reminder. Edit in English, Hindi or Tamil, approve, queue and run due reminders. The simulated inbox can use prior buyer replies as channel evidence. Without history, share manually. No WhatsApp or SMS delivery is connected.
5. Open buyer view. Simulate ₹32,000, then ₹20,000. The first shortfall should fall to ₹20,000 and then disappear. Return to Overview after each payment. Sandbox links are invoice-specific and never move real funds. The standard sample also supports CSV, manual invoices, payables and direct simulated receipts.
6. In Digital Twin change dates, compare minima or select a minimum to inspect its day. Changing the buffer changes the warning threshold. A positive buffer breach can occur before cash goes negative. Submit to refresh the daily table. Scenario edits do not post transactions.
7. On a reminder page compare discount cost against outstanding × annual rate × days saved / 365. Savings assume earlier payment and simple financing with no other fees. The calculator never applies a discount.

## Run on Windows

Use Python 3.11 or newer. In PowerShell, from the repository directory:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m waitress --call --listen=127.0.0.1:8000 app:create_app
```

Open http://127.0.0.1:8000. The initial page creates a browser-specific demo workspace. SQLite stores changes in `instance/vasool.sqlite`. Set a stable, random `VASOOL_SECRET` before launch to retain access to the same browser workspace across process restarts. Local development can also use `python app.py`.

## Demonstrate the workflow

1. Open the dashboard and show the projected ₹52,000 shortfall on 28 December 2026.
2. Review expected collection dates and reasons. Compare the ranked chase list with invoices already expected by the shortage date.
3. Open a recommended invoice, choose English, Tamil, or Hindi, edit and approve the reminder. Copy it to the clipboard.
4. Record the ₹45,000 and ₹15,000 simulated payments for Sri Murugan Traders and Kavya Hardware. The collections increase available cash and remove the same amounts from outstanding receivables. The projected shortage clears.
5. Explore manual entry, CSV import and dated payables. Open the model evaluation panel to show the holdout results.

Example CSV for the fixed demo forecast date:

```csv
reference,customer,amount,issued,due
INV-201,Sample Customer,24000.50,2026-12-15,2027-01-14
```

## Model and forecast

- The model generates 3,600 records for 30 fictional customers. Synthetic payment timing depends on payment terms, customer payment behavior, invoice amount, proximity to month end, and random variation.
- Gradient boosting uses amount, terms, issue day and the customer's historical median days to pay. Historical features only use payments observed before the invoice issue date. Invoices whose outcomes cross the training or calibration cutoff are excluded from those partitions.
- The baseline is the same historical customer median. The latest chronological partition measures mean absolute error. A separate calibration partition sets the displayed prediction range. The seeded holdout gives 3.26 days MAE versus 11.52 days for the baseline. The model trains once per server process.
- Cash is calculated in paise over 30 days. The first negative balance defines the cash gap. Amounts expected after that date stay out of that day's balance. Forecast dates that have elapsed are rolled to the demo date. Chase ranking uses outstanding value capped at the gap, discounted by how far payment is expected after the gap. It does not estimate how likely a reminder is to cause early payment.
- A simulated collection is applied in one database transaction. It reduces the invoice balance and increases available cash. Repeated submissions of the same action are rejected. Available cash includes posted receipts exactly once. Disputed invoices are excluded from forecast collections.

## Checks

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

## Delivery scope

Flask renders the workspace, SQLite stores demo data, and scikit-learn provides the payment model. The app includes validated writes, CSRF checks, browser-scoped data, and transactional simulated collections. `GET /health` checks database availability.

This build is for demo data. For a hosted demo, use a TLS reverse proxy, set `VASOOL_HTTPS=1` and a stable `VASOOL_SECRET`, and protect the preview with access controls and request limits. Before a real MSME rollout, harden identity and access control, a retention and backup policy, operational monitoring, consented real-data validation, and verified provider payment callbacks.

## Workspace upgrade

Open /account to register locally, then create an INR workspace or select a membership. Existing accounts can be granted Finance or Auditor access by an owner. Use fictional data for testing. Opening cash is now the balance before new receipts. New receipts are added separately. Legacy simulated collections remain included in the migrated opening amount.

Use Digital Twin to shift an expected payment by seven days, enter a hypothetical expense and compare daily balances. In a sample reminder create a sandbox checkout to test payment reconciliation. In a registered workspace confirm contact eligibility before drafting and record manually reconciled amounts in Payments.

Run the browser suite after installing playwright and Chromium with python -m playwright install chromium.

    python -m unittest discover -s tests -p browser.py

See docs/API.md, docs/DEPLOYMENT.md and docs/IMPLEMENTATION_STATUS.md for routes, rollout and outstanding work.

## Round 2 Judge demo

Install requirements-ocr.txt in addition to requirements.txt and launch locally.
See docs/DEMO.md for the sample scan and walkthrough, docs/MODEL.md for the synthetic benchmark and docs/build-status.md for remaining work.


For the full local rehearsal, run the server on port 8220 and execute `python -m tests.judge_browser` from another terminal. The Chromium suite needs Playwright. For deployment, run `python stage_vercel.py` with local OCR installed, then `vercel deploy --cwd instance/vasool-web --prod` using the linked Vercel project. The staging script packages runtime files and the sample extraction only. Keep local databases, backups and secrets out of the deployment.
