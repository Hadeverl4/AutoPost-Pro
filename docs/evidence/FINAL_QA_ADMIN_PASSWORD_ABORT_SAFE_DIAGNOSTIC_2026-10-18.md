# QA ADMIN Bootstrap Initial Password Validation Abort — Owner Report (18/10/2026)

Owner ran `.\.venv\Scripts\python.exe -m tools.bootstrap_qa_admin` from correct repo root. Console showed:

```text
AutoPost Pro — QA-only ADMIN bootstrap
Target: autopost_qa@127.0.0.1:5432/autopost_klcn_qa
New account: qa-admin-01@example.invalid (ADMIN)
[PASS] QA identity, owner and Alembic revision verified.
[INFO] Public objects: 21
NEW QA ADMIN password (16+ chars, hidden):
Confirm NEW QA ADMIN password (hidden):
[ABORT] QA-only bootstrap did not complete: ValueError
```

Analysis of source `tools/bootstrap_qa_admin.py`: after both `getpass` prompts, `validate_admin_password()` runs before `input('Type CREATE QA ADMIN ...')` and before the only account-create call. Exactly three validation rules could raise `ValueError` at this point: length outside 16–256, confirmation mismatch, or reuse of the PostgreSQL password. Since hidden inputs were not provided, **root cause among these three is not proven**. No write can have occurred in this invocation and no ADMIN was created from this failed attempt.

Fix: script now catches ValueError only around `validate_admin_password()`, prints the known fixed human-readable reason (not inputs), exits 2 without prompting confirmation or calling `create_qa_admin`. Any DB/provider ValueError outside this narrow block still uses the generic sanitized exception-type output.

Test: new `test_invalid_password_shows_safe_reason_without_secret_or_db_write` covers all three failure paths; focused suite **10/10 PASS** and full regression **219/219 PASS in 89.940s**. Compileall, pip check, JavaScript syntax, and git diff check PASS.

Next owner action: rerun same safe command in a NEW PowerShell with PostgreSQL password first and a distinct QA ADMIN password 16–256 chars exactly repeated twice; do not send secret. Keep server on port 8001 running. Observe successful `CREATE QA ADMIN` prompt and confirmation; only then will a new account be persisted. If `[ABORT]` again, share only fixed reason printed.

Tracker QA-27 still PENDING. No QA DB/account/service/.env modification by assistant.
