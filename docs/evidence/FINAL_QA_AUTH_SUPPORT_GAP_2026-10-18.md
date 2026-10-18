# Auth / Support Center QA Gap — 18/10/2026

**Type:** source + live API read-only audit after owner's screenshot.
**Scope:** AutoPost Pro branch klcn-refactor, compatibility mode (`AUTH_ENFORCE=false`); no test account or PostgreSQL server available.

## Observed runtime

- Unauthenticated `GET /api/auth/session`: HTTP 200, `authenticated=false`, `user=null`.
- Unauthenticated GET `/support`, `/staff/support`, `/staff/technical`, `/admin`: HTTP 401 (expected permission boundary).
- PostgreSQL localhost:5432 does not respond; owner reproduced connection timeout. Hence real register/login/RBAC and ticket/chat persistence were NOT exercised.

## Confirmed UI issue (QA-18)

- Owner's dashboard screenshot displays all three account actions simultaneously: `Đăng nhập / Hỗ trợ`, `Support`, `Đăng xuất` while live session is anonymous.
- `web/index.html` marks `account-portal-link` and `account-logout` hidden initially.
- `web/style.css` `.account-button` sets `display: inline-flex` without a matching `.account-button[hidden]` display-none rule; author stylesheet wins over user-agent `[hidden]`, so the intended hidden action can still be visible.
- `web/script.js` `loadAccountSession()` handles unauthenticated state by setting `hidden=true`; CSS styling can override it. Catch fallback at ~line 962 sets only login visible but does not explicitly hide portal/logout/user chip.
- **Severity:** P1 visual UX/auth state consistency, NOT evidence of an authorization bypass. Server guarded routes return 401.

## Implemented but not live-tested

- Auth router: login, register USER only, session, logout, change password, admin role/user routes.
- Support router: ticket create/list/detail, messages, assignment, escalation, status, staff directory.
- Portal templates and JS exist for USER, SUPPORT, TECHNICIAN, ADMIN.
- These prove source availability only. They do NOT prove complete functional QA, successful DB persistence, or production readiness.

## Recommended corrections / tests

1. Minimal non-destructive UI patch: ensure `[hidden]` wins in CSS for account actions and set all guest state controls explicitly in JS failure handling; add deterministic front-end regression/smoke coverage.
2. After authorized separate PostgreSQL test DB has been provisioned/migrated: create disposable QA users with USER/SUPPORT/TECHNICIAN/ADMIN roles through supported setup; test login, logout, session expiry, role-based access and password change.
3. E2E Support: USER opens ticket -> SUPPORT replies -> assigns TECHNICIAN -> escalates/updates state -> USER can view but cannot access others' tickets.
4. Retest mobile/desktop visible header account states. Keep `PUBLISH_EXECUTION_ENABLED=false`; no live platform action needed.

**State:** QA-18 `FAIL` (confirmed UI). Live Auth/Support persistent E2E `BLOCKED` under QA-07/QA-08. No source changes or DB mutations performed in this audit.
