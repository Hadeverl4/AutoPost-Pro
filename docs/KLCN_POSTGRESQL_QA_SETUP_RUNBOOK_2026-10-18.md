# PostgreSQL QA Environment — Safe Setup Runbook (18/10/2026)

Purpose: unblock AutoPost Pro Auth/RBAC/Support and persistent Content/Scheduler E2E testing without touching existing production or personal data.

## 0. Current evidence

**Update 18/10 after owner installation:** PostgreSQL 18 service `postgresql-x64-18` is Running/Automatic, TCP 5432 listening. `tools/database_setup.py --check` now reaches the server but returns `FATAL: password authentication failed for user "autopost"` against the existing `autopost_pro` configuration. Do not reset the old role's password or migrate the existing database. Follow section 2 and create a separate QA role/database under owner control.

- Windows PostgreSQL service query returned empty; port 5432 has no listener; database_setup.py --check timed out against 127.0.0.1:5432.
- Current app runs in compatibility mode with AUTH_ENFORCE=false and PUBLISH_RUNTIME_ENABLED=false; PUBLISH_EXECUTION_ENABLED=false.
- No installation, DB change or role creation has been performed by assistant. Existing .env is unchanged.

## 1. Owner-only local PostgreSQL installation check

1. Look for PostgreSQL in Windows Settings > Apps, and, if used, Docker or a remote server. The usual Program Files PostgreSQL path was not found in previous read-only check but is not conclusive.
2. If absent, obtain a supported PostgreSQL installer only from the official download page: https://www.postgresql.org/download/windows/ . Installation changes the system and must be initiated and controlled by the owner, not by unattended project tooling.
3. During installation record the chosen port (typically 5432) and postgres administrator password privately. Do not send passwords to ChatGPT or commit them.
4. After installation run ONLY the following non-mutating checks in PowerShell:

    Get-Service -Name 'postgresql*' -ErrorAction SilentlyContinue | Select-Object Name,Status,StartType
    Get-NetTCPConnection -LocalPort 5432 -State Listen -ErrorAction SilentlyContinue | Select-Object LocalAddress,LocalPort,State

5. Send only service and port status to project assistant. Stop here if service is missing/stopped or chosen port differs; don't reset or reconfigure other users' instances without agreement.

## 2. Isolated QA database — AFTER permission and installation

- Create a fresh database named e.g. autopost_klcn_qa, owned by a dedicated least-privilege role autopost_qa (manual owner-led pgAdmin workflow), not autopost_pro.
- Do not reuse or migrate any database that may contain real AutoPost Pro data.
- Verify that target database is truly empty/test-only and record DB name without credentials.
- Configure DATABASE_URL only in the PowerShell session that launches the isolated QA process, NOT in committed source, NOT in .env until explicitly agreed.
- Keep PUBLISH_RUNTIME_ENABLED=false and PUBLISH_EXECUTION_ENABLED=false for testing. AUTH_ENFORCE may only be enabled on the test instance once user accounts and a nondefault session secret are ready.
- On approved empty QA DB run Alembic upgrade head only through the session-scoped target URL; first verify that alembic version is d91a7c5e4b20. This step is a database write and must not run automatically without owner approval.
- Start the QA app on a separate port from the running compatibility server; do not stop the user's existing AutoPost instance. Avoid using real browser profiles.

## 3. Definition of done after PG is available

1. QA-07: PostgreSQL connection and migration HEAD validated against QA DB.
2. QA-08: Admin bootstrap test-only, USER registration/login/logout, support ticket creation, staff reply, escalation, TECHNICIAN/Admin response and RBAC isolation, persistence after server restart.
3. Screenshots and sanitized logs, not passwords/cookies, under docs/evidence; no live publishing.

Do not run Setup_Database.bat or Alembic upgrade on existing .env target autopost_pro. Wait for QA database owner authorization and confirm all target values before any writing command.
