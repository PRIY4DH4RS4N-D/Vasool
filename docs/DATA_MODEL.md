# Storage
Legacy workspaces hold id, today and opening. Invoices use workspace and reference as key, payables and collections use integer IDs. Legacy collections.recorded stores a replay token. Migration 001 introduces accounts, memberships, policy, receipts, allocations and audit. Existing cash already reflects legacy payments so only new receipts affect balances. All amounts are INR paise.
