# Live QA ADMIN Account Creation — Owner-Confirmed PASS (18 Oct 2026)

## Observed owner terminal output

After successfully retrying the guarded `tools.bootstrap_qa_admin` workflow, owner supplied:

```text
NEW QA ADMIN password (16+ chars, hidden):
Confirm NEW QA ADMIN password (hidden):
Type CREATE QA ADMIN to create one QA account: CREATE QA ADMIN
[PASS] Created QA-only ADMIN account: qa-admin-01@example.invalid
[SAFE] No .env, autopost_pro, passwords or other accounts modified.
```

Previous session independently inspected source: fixed database `autopost_klcn_qa`, QA role `autopost_qa`, guarded owner and Alembic preflight, no promotion of existing users, fixed new email `qa-admin-01@example.invalid`; new account creation is performed by owner-operated tool, not assistant.

**Supported claim:** a new ADMIN account was created in isolated PostgreSQL QA as reported by the actual CLI, after explicit typed owner confirmation. No passwords were shared. Owner did not yet provide proof of actual authenticated login to `/admin` or staff Support account creation.

Assistant separately rechecked `http://127.0.0.1:8001/api/runtime-info` as anonymous read-only GET: HTTP 200 (service still available). It does not establish authenticated ADMIN session.

Tracker: QA-28 PASS for account creation, QA-27 PENDING for login/role routing, QA-08 PENDING for authenticated ticket reply/roundtrip.

Next: keep QA server running. Open new private browser session at `http://localhost:8001/login` to sign in using own `qa-admin-01@example.invalid` credentials; expect `/admin` Admin Console. If successful, ADMIN can use `Tạo tài khoản nhân sự` to create disposable QA SUPPORT; use separate secret and role `SUPPORT` to test reply against existing QA USER ticket. Never send passwords/cookies.
