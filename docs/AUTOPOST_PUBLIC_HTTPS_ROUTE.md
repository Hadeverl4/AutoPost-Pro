# AutoPost Pro — public HTTPS route, staging-only

Date: 2026-10-29

## Proven internal readiness
- Dedicated cloudflared tunnel service: autopost-auth-tunnel.service, active, NRestarts=0.
- Isolated API: autopost-accounts-stage.service, active, NRestarts=0.
- API bound **only** to 127.0.0.1:18082. PostgreSQL bound to 127.0.0.1:5432.
- Local health returns HTTP 200; previously verified 3 users (ADMIN, SUPPORT, USER).
- QA ADMIN login/session/role tested via trusted SSH.
- Local auth/guard/client automated tests: 23 PASS.
- Public DNS lookup and HTTPS test failed before route setup (expected).
- Existing hyperix-skins-tunnel.service remains active.

## Dashboard-only hostname mapping (must be performed by account owner)
1. Sign in to Cloudflare Dashboard > Networking > Tunnels.
2. Select **autopost-auth-staging** (the dedicated tunnel, NOT the Launcher/skins tunnel).
3. Routes > Add route > Published application.
4. Subdomain: `autopost-auth-service`
5. Domain: `hyperixl.id.vn`
6. Path: leave blank.
7. Service URL: `http://127.0.0.1:18082`
8. Save/Add route only after verifying the above. Avoid changing Hyperix Launcher routes or tunnel credentials.
9. Cloudflare can automatically create the proxied hostname DNS route. Do not manually create conflicting DNS records.

## After route creation — owner-side Windows validation
Run from the repository root:
```powershell
.\.venv\Scripts\python.exe -m tools.check_autopost_public_route
```
Successful check reports `PUBLIC_HTTPS_CHECK_PASS` after proving /health=200, anonymous session, support=401, publishing route=404 and invalid Origin=403. No credentials required.

For actual remote ADMIN login (only if the public preflight passes):
```powershell
.\.venv\Scripts\python.exe -m tools.check_autopost_public_route --login
```
Password is entered using hidden prompt and transmitted only via HTTPS with system TLS certificate validation; cookie remains in process memory. Redirects are blocked. Password, cookie and hash are not logged.

## Important limits
- This is a public **API**, not a full website/mobile app. A browser opening / may show 404. Use /health for initial check.
- New Native desktop login integration remains OPT-IN via AUTOPOST_CENTRAL_ACCOUNTS_ENABLED=1. EXE has NOT been rebuilt.
- Current rate limiting is in-memory and single-worker. Add appropriate Cloudflare edge protections and monitoring before production use.
- Cloudflare Access identity gates could block native client requests; do not turn one on for this API without engineering the compatible flow.
- An example.invalid QA ADMIN email is only suitable for staging/testing; plan verified real email before production.
- Rollback for unwanted Internet exposure: remove ONLY the new Published application route from autopost-auth-staging. Do not stop unrelated tunnel services.

No Cloudflare token should be copied into code, document, command history or chat.
