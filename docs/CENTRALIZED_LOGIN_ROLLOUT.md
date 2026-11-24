# AutoPost Pro — Centralized USER / ADMIN / SUPPORT login rollout

Status: source checklist only. No server provisioned or live database migrated.

## Existing architecture
- Existing FastAPI `/api/auth/login`, `/api/auth/session`, `/api/auth/logout`, `/api/auth/me` and RBAC already provide USER / ADMIN / SUPPORT login.
- Each device uses its own HTTP-only (Starlette SessionMiddleware) signed session cookie; login on one does not overwrite another's cookie.
- A single centrally hosted FastAPI instance (or coordinated instances with the same session secret) and PostgreSQL is sufficient for authentication and CSKH across locations.
- Do NOT reuse the experimental Cloud OAuth/Native Hybrid work as a prerequisite for this goal.

## Production configuration (set securely on the actual server, never in tracked files)
```dotenv
AUTH_ENFORCE=true
GUEST_TOOL_ACCESS_ENABLED=false
AUTH_COOKIE_SECURE=true
AUTH_SESSION_SECRET=<unique-strong-random-secret-kept-only-on-server>
DATABASE_URL=postgresql+psycopg://<db-user>:<secret>@<private-db-host>:5432/<db-name>
PUBLISH_RUNTIME_ENABLED=false
PUBLISH_EXECUTION_ENABLED=false
```
- Provide first ADMIN account via existing bootstrap procedure in an isolated initial setup; avoid leaving bootstrap password in runtime environment afterward. Create SUPPORT accounts via ADMIN UI; USER uses existing registration.
- Serve FastAPI behind HTTPS reverse proxy and a stable hostname. Restrict application ingress; only proxy/API port is public. PostgreSQL 5432 MUST remain private.
- Use TLS certificates, proxy timeouts, security headers, authentication throttling, logging without passwords/session tokens, managed backups and restore testing.
- For multiple API replicas use exactly one consistent session signing secret and shared authoritative PostgreSQL; do not use local SQLite or separate users databases.
- Cookie options in main.py are SameSite=strict, eight-hour expiration and Secure controlled by AUTH_COOKIE_SECURE; verify reverse proxy HTTPS end-to-end.
- **Important:** Starlette signed cookie sessions are stateless. A normal logout clears only that browser; immediate all-device logout / session revocation is NOT implemented and requires a server-side session registry or credential-version enforcement.

## Staging acceptance checks
1. Fresh browser A logs in ADMIN; browser B remains anonymous until separately authenticated.
2. Browser B logs in SUPPORT; ADMIN-only user-management API rejects SUPPORT.
3. USER registers and receives USER role, never ADMIN/SUPPORT.
4. Same SUPPORT account logs into A and B simultaneously. Logout A does not affect B.
5. Disabled account rejected; invalid credentials rejected. Test HTTPS Secure/HttpOnly/SameSite cookie flags.
6. Verify DB unreachable -> 503 rather than bypass; authenticate from a different external network.
7. Verify backup/restore, rate limiting, secret rotation plan and persistent service restart.
8. Do not expose publishing runtime or personal video/file paths over the public service until separately reviewed.

## Deployment blockers
- No remote server/domain/managed PostgreSQL access or staging credentials were supplied to this run; no live deployment, database migration or public E2E was performed.
- Password login brute-force throttling and distributed request limiting must be reviewed before internet exposure.
- For the stated goal, prefer central account/support API only; keep video processing and uploads local unless explicitly scoped later.
