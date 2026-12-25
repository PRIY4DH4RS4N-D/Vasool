# Local deployment
Run the README Waitress command from the project root or set VASOOL_SECRET in the shell and run docker compose up --build. Bind to loopback only. Use /health and verify /api/v1/balance. A named volume holds SQLite. Keep credentials outside source control. Preserve the same signing secret when restarting.
Follow MIGRATION_PLAN.md for backup and rollback. Rehearse recovery on an isolated copy. Compare ledger amounts, outstanding principal and audit counts. Target a 15-minute recovery point and four-hour recovery time after managed database adoption. These targets require testing.
Production deployment is blocked by the outstanding controls in IMPLEMENTATION_STATUS.md.
