# PgAdmin owner screenshot: isolated QA objects visible (18/10/2026)

Owner screenshot shows pgAdmin connected to `PostgreSQL 18` with a database whose name begins `autopost_klcn...` (left tree truncates rest) and a Login/Group Role named `autopost_qa`. The default `postgres` database also remains visible. The screenshot is an input in the conversation; original screenshot bytes are not copied into Git.

### Evidence boundaries

- **VISUALLY OBSERVED:** PostgreSQL 18 registered and browsable; QA-named database entry and role visible.
- **NOT VERIFIED:** exact full database name, owner, login privilege, QA role password, actual connection as `autopost_qa`, empty QA schema, Alembic migration head, account/support API E2E.
- **NOT PERFORMED BY ASSISTANT:** install/create/alter database/role, migration, .env or password update, production/social posting.
- This is progress within QA-07 but NOT PASS. QA-08 persistent flow remains BLOCKED.

### Read-only verification requested from owner

1. pgAdmin: DB Properties -> General: confirm Name=`autopost_klcn_qa`, Owner=`autopost_qa`. Do not edit.
2. On Windows PowerShell, connect with PostgreSQL 18 `psql` CLI as dedicated QA role; enter password locally when prompted (never send credentials):

    & 'C:\Program Files\PostgreSQL\18\bin\psql.exe' -X -h 127.0.0.1 -p 5432 -U autopost_qa -d autopost_klcn_qa -c "SELECT current_user, current_database(), (SELECT pg_get_userbyid(datdba) FROM pg_database WHERE datname = current_database()) AS db_owner;"

3. Expect three values: `autopost_qa`, `autopost_klcn_qa`, `autopost_qa`.
4. Stop and report sanitized stdout if authentication or ownership differs; DO NOT reset password or edit existing autopost_pro DB. No migration before separate approval.
