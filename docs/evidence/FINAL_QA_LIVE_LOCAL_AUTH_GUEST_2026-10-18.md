# Final QA — Live Isolated HTTP + Anonymous Access Check (18/10/2026)

## Sources and execution scope

- Owner provided console transcript for `.\.venv\Scripts\python.exe -m tools.run_qa_server` with PostgreSQL QA password entered locally (not shared).
- Server target shown: `autopost_qa@127.0.0.1:5432/autopost_klcn_qa`; original AutoPost server on port 8000 unaffected.
- Preflight confirmed QA DB owner and Alembic migration head; `[INFO] QA public objects: 21`.
- `[SAFETY] Auth enforced; guest tool access OFF; publishing OFF.` Startup log `[AUTH] RBAC ready | users=0 | enforce=True`.
- Uvicorn PID=28568 listening on `127.0.0.1:8001`, app v2.7, startup completed.
- Owner PowerShell confirmed `GET /api/runtime-info` success=True, app_version=2.7 and `GET /api/auth/session` success=True, authenticated=False.
- Assistant independently performed only read-only localhost GET checks, without cookies or authentication; no account or ticket was created.

## Live HTTP result

| Request | Observed | Expected | Status |
|---|---|---|---|
| GET /api/runtime-info | 200, app_version=2.7 | 200 | PASS |
| GET /api/auth/session | 200, authenticated=False | 200, Guest | PASS |
| GET /login | 200 | 200 | PASS |
| GET /api/auth/me | 401 | 401 to Guest | PASS |
| GET /api/support/tickets | 401 | 401 to Guest | PASS |

Auth and Support API 401 on Guest requests are intentional access denial, **not service failures**.

## Warnings and completion boundary

- `[AUTH] WARNING: AUTH_ENFORCE enabled but no users exist` is expected on fresh QA DB, not a migration failure. User registration via the UI is available and creates role USER; ADMIN/SUPPORT/TECHNICIAN must be provisioned through the designated admin process later.
- Python 3.9 EOL warnings from google-auth are dependency support notices, not startup failures.
- Anonymous session/401 evidence does not establish real login/registration/logout, cookie persistence, password changes, cross-user isolation, Support ticket create/message/assign/escalate, or any AI/publish workflow.
- No password, session cookie, .env secret, database mutation or cross-platform account action was performed by assistant.
- Actual application was launched by owner using locked-down isolated QA helper.

## Next task

Owner opens **http://localhost:8001/login** in private browser mode, switches to `Tạo tài khoản USER`, registers a disposable QA identity such as `qa-user-01@example.invalid` with a private 10+ character password, and observes redirect to `/support`. Avoid personal email/password. Provide screenshot without credentials or a description of result. Follow with manual session/logout checks, then create a benign sample support ticket when ready.

Tracker: QA-24 PASS; QA-08 remains PENDING until authenticated CRUD/role testing.
