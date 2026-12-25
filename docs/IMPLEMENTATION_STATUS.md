# Local release assessment
The original four tests passed before migration. New tests cover tenant access, receipt splits and rollback, collection suppression, scenario isolation and sandbox replay. Browser coverage includes demo payments, scenario changes and organization creation at 390 and 1366 pixels.

Local only. Sample payments are explicit simulations. Registered accounts support manually reconciled receipts. Consent state is per invoice and manually maintained. Changes suppress new drafts only. No delivery provider is connected. The sandbox signs test events inside the app. Avoid logging checkout URLs.

Open work before production
- Replace local storage with PostgreSQL, reviewed migrations, database isolation and immutable ledger enforcement. Implement refunds, credits, reversal events, unallocated cash application and bank reconciliation.
- Add MFA, account recovery, verified invitations, session revocation, rate limits, retention controls and independent security and privacy reviews.
- Validate probability models, overdue handling and intervention effects. Current forecast books remaining principal on a single date. Early and late paths are sensitivity tests. Customer histories for imported records use the model prior.
- Add customer profiles, durable reminders, customer promises, portal identity, provider onboarding and verified external callbacks. Integrate accounting, billing and contextual AI.
- Verify builds and restore exercises, load and failure testing, alerts, trace redaction, TLS and hosting before accepting real data.
