# PostgreSQL 18 now running — AutoPost Pro QA connectivity check (18/10/2026)

Evidence from owner PowerShell (manual install) and independent assistant **read-only** project check:

- Service: `postgresql-x64-18`, status `Running`, StartType `Automatic`.
- Port: `5432` listening on `::` and `0.0.0.0` per owner, meaning service is network-listening; firewall access should be restricted to local/trusted hosts, not opened publicly for AutoPost Pro.
- AutoPost Pro `.venv\Scripts\python.exe tools\database_setup.py --check` tested its **existing configured target** (password masked): user `autopost`, database `autopost_pro` at `127.0.0.1:5432`.
- Outcome: `FATAL: password authentication failed for user "autopost"`; exit=2. This means PostgreSQL is reachable and responding; it does not prove whether role `autopost` exists or what password should be used.
- No SQL schema, migration, DB, role, `.env`, service or password was changed by the assistant.

QA status: infrastructure server/listener **PASS**; QA-07 live DB connection/migration **BLOCKED BY AUTH CREDENTIALS**; QA-08 isolated test DB HTTP E2E **BLOCKED**.

Approved safe next phase as owner-led instructions only:

1. Use pgAdmin4 (installed with PostgreSQL if selected) with `postgres` admin account and password set during setup; keep password private.
2. Do not reset or alter pre-existing AutoPost `autopost` credentials or touch `autopost_pro`.
3. Upon owner approval, create separate non-superuser login role `autopost_qa` and separate database `autopost_klcn_qa` owned by this QA role, using pgAdmin; test data only.
4. Session-only `DATABASE_URL` override for later read-only checks; then seek explicit approval before Alembic migration into verified test-only DB.
5. Keep `PUBLISH_RUNTIME_ENABLED=false`, `PUBLISH_EXECUTION_ENABLED=false` and never expose database credentials in repository or evidence.
