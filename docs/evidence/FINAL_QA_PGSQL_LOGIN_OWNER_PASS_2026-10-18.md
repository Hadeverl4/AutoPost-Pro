# PostgreSQL QA Login & Ownership Verification — 18/10/2026

## Owner-supplied read-only evidence

User executed a PostgreSQL 18 psql query as dedicated QA role from local Windows PowerShell. Observed result:

| current_user | current_database | db_owner |
|---|---|---|
| autopost_qa | autopost_klcn_qa | autopost_qa |

Evidence validates a real successful connection as `autopost_qa` to an isolated QA database `autopost_klcn_qa`, and that database owner is `autopost_qa`. Password was never shared or recorded.

## Independently verified source-only state

- `.venv\Scripts\python.exe -m alembic heads`: `d91a7c5e4b20 (head)`, the migration head **in source only**.
- PostgreSQL QA database table count and revision inside actual database are still unverified.
- No migration, credential reset, .env update, database write or service mutation run by assistant.

## QA implications

- QA-19 is PASS (real QA login + owner).
- QA-07 has moved from BLOCKED to PENDING: live connection is verified, but **migration head and schema are not**.
- QA-08 remains BLOCKED pending verified isolated test schema/migration and authorized app HTTP golden path.

## Next owner read-only check

Run in PowerShell. Enter only QA password into local psql prompt:

    & 'C:\Program Files\PostgreSQL\18\bin\psql.exe' -X -h 127.0.0.1 -p 5432 -U autopost_qa -d autopost_klcn_qa -c "SELECT COUNT(*) AS public_base_tables FROM information_schema.tables WHERE table_schema = 'public' AND table_type = 'BASE TABLE';"

Expect 0 on a new empty QA database. If result is not 0, STOP and inspect/confirm objects before migrating. No Alembic upgrade without explicit owner permission.
