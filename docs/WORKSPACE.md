# Vasool workspace guide

## Dashboard

The ring measures how much of the bills due by the first projected shortage is covered by available cash and expected receipts, capped at 100%. With no shortage it covers the full 30-day window. The striped red segment shows the amount still missing. The minimum balance can occur later than the first shortage.

In the standard sample, select Sri Murugan Traders under **Follow up first**. Moving its ₹45,000 receipt to 28 December leaves ₹7,000 to cover. Select **Try in Digital Twin** to inspect all three paths. The preview shifts the receipt once and does not post cash. Shaded intervals indicate when expected cash is below the selected buffer. Navigation starts collapsed on small screens. Animations follow the device’s reduced motion setting.

## Standard sample and CSV import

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

## Local accounts

Open /account to register locally, then create an INR workspace or select a membership. Existing accounts can be granted Finance or Auditor access by an owner. Use fictional data for testing. Opening cash is now the balance before new receipts. New receipts are added separately. Legacy simulated collections remain included in the migrated opening amount.

Use Digital Twin to shift an expected payment by seven days, enter a hypothetical expense and compare daily balances. In a sample reminder create a sandbox checkout to test payment reconciliation. In a registered workspace confirm contact eligibility before drafting and record manually reconciled amounts in Payments.

## Hosting

Flask renders the workspace, SQLite stores demo data, and scikit-learn provides the payment model. The app includes validated writes, CSRF checks, browser-scoped data, and transactional simulated collections. `GET /health` checks database availability.

This build is for demo data. For a hosted demo, use a TLS reverse proxy, set `VASOOL_HTTPS=1` and a stable `VASOOL_SECRET`, and protect the preview with access controls and request limits. Before a real MSME rollout, harden identity and access control, a retention and backup policy, operational monitoring, consented real-data validation, and verified provider payment callbacks.

For deployment, run `python stage_vercel.py` with local OCR installed, then `vercel deploy --cwd instance/vasool-web --prod` using the linked Vercel project. The staging script packages runtime files and the sample extraction only. Keep local databases, backups and secrets out of the deployment.
