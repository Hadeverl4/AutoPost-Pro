# QA ADMIN bootstrap helper — PREPARED, NOT YET EXECUTED (18/10/2026)

## Authorization and safety boundary

Owner replied `đồng ý` to the assistant's offer to **prepare a tool to create a disposable ADMIN only inside `autopost_klcn_qa`**. This permission is limited to QA; it does not authorize modifying `autopost_pro`, existing USER role/password, .env or operating system accounts.

## Implementation

- Added `tools/bootstrap_qa_admin.py` (run locally as module `python -m tools.bootstrap_qa_admin`).
- Hard-coded database destination: `postgresql+psycopg://autopost_qa@127.0.0.1:5432/autopost_klcn_qa`.
- Hard-coded disposable account identity: `qa-admin-01@example.invalid` (ADMIN) with `QA Administrator` display name.
- Uses `getpass` for PostgreSQL QA password, new ADMIN password and confirmation. ADMIN secret must be 16–256 chars, match confirmation and differ from QA database password.
- First checks exact PostgreSQL current user/database/owner and rejects superuser; checks actual migration head equals source head `d91a7c5e4b20`; checks seeded ADMIN role contains expected permissions including `users.manage`; detects duplicate email, inactive/misrole email or another ADMIN. **Does not escalate an existing USER, rotate passwords or re-seed RBAC.**
- Owner must type `CREATE QA ADMIN` to write exactly one QA ADMIN account through the existing `core.auth.service.create_user` path. Uses only SQLAlchemy `connect_args` for password; no password in the DB URL, CLI args, `.env`, logs or Git.
- Performs persisted account check after creation; if that check fails after commit, abort without blind retry. Does not touch the currently running server at port 8001.

## Validation

- Focused tests: `python -m unittest tests.test_qa_admin_bootstrap -v` -> **9/9 PASS**.
- Full project regression: `python -m unittest discover -s tests -v` -> **218/218 PASS in 113.677 seconds**.
- Python compileall, `pip check`, three JS syntax checks and `git diff --check` all PASS.
- Tests simulate wrong database, short/mismatched/same DB password, existing/inactive/nonadmin accounts, duplicate ADMIN, missing role/permissions, wrong confirmation, and fixed target.

## Not yet established

- No real QA ADMIN was created by the assistant. As of this record the owner has not executed the tool with real private credentials.
- No successful ADMIN login, SUPPORT creation or CSKH staff reply to the existing user ticket yet.
- QA-26 PASS is strictly CLI readiness, QA-27 remains PENDING until owner executes locally and confirms login.

## Next

Owner opens a separate PowerShell (leave isolated QA server 8001 running) and runs:

```powershell
cd 'C:\Users\jony\Documents\Automation Project'
.\.venv\Scripts\python.exe -m tools.bootstrap_qa_admin
```

Enter QA PostgreSQL password, a new distinct QA ADMIN password twice, and the exact confirmation phrase `CREATE QA ADMIN` in the local terminal. Send only sanitized `[PASS]` or `[ABORT]` lines. Then log in with `qa-admin-01@example.invalid` at `http://localhost:8001/login`; successful role redirects to `/admin`. Do not share secrets or use port 8000.
