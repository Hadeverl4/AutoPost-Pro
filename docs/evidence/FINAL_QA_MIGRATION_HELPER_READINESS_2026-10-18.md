# Guarded QA Migration Helper — Readiness Evidence (18/10/2026)

## Explicit owner authorization & scope

Owner replied `đồng ý` to creation of Alembic schema **only inside** the dedicated test database `autopost_klcn_qa`, after reporting read-only `public_base_tables = 0`. No permission to modify `autopost_pro`, `.env`, PostgreSQL role/password, system services or social publishing.

## Implementation

- `tools/migrate_qa_database.py` is an interactive PowerShell-friendly migration helper.
- Exact fixed destination: `autopost_qa@127.0.0.1:5432/autopost_klcn_qa`. No CLI flag to override to production.
- Checks current_user, current_database and actual owner and disallows superuser.
- Requires public schema objects = 0 and no additional user schemas on first invocation; will NOT migrate if QA database has unexpected objects.
- Reads password securely via Python `getpass` on owner's local terminal, never stores in Git, `.env`, command-line arguments or output. The transient Alembic child environment receives `PGPASSWORD` and a credential-free DATABASE_URL.
- Requires owner type exactly `MIGRATE autopost_klcn_qa` after all guards pass.
- Runs migration `python -m alembic upgrade head` with fixed QA target then reconnects and validates actual `public.alembic_version` equals source head and schema is nonempty.
- If already at migration HEAD, returns success without additional writes. Unexpected contents/wrong owner cause refusal without running Alembic.

## Automated test results

- Focused `python -m unittest tests.test_isolated_qa_migration -v` -> 6/6 PASS.
- Full project `python -m unittest discover -s tests -v` -> **203/203 PASS**, 68.940s.
- Python compileall, pip check, JS syntax checks for three script files, git diff --check -> PASS.
- Simulated test checks wrong user/database/owner/superuser; nonempty DB; incorrect confirmation; password absent from command args/stdout; explicit fixed credentials-free URL; already-at-head behavior.

## Critically NOT completed

- **Migration has NOT been run on PostgreSQL as of this evidence record.** No user password was obtained and no DB changes were made.
- Live QA database Alembic version, number of tables after migration and actual Auth/Support persistent workflow are NOT yet verified.
- The owner must execute `.\.venv\Scripts\python.exe tools\migrate_qa_database.py` from the project directory, enter the QA password locally and confirm the exact QA target phrase.

After migration, user can share `[PASS] QA migrated to: d91a7c5e4b20` and public objects count, excluding passwords. Assistant will then verify migration/table count with read-only tools and update QA-07; QA-08 remains until live authenticated API tests.
