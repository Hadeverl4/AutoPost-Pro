# AutoPost Pro: One sign-in, separated execution boundary
Updated: 2026-10-29
Status: Native unified login UI implemented behind opt-in flag; full Local backend identity migration NOT yet activated

## Implemented in Native QA preview (2026-10-29)
- With AUTOPOST_CENTRAL_ACCOUNTS_ENABLED=1, the Native app opens the loopback page with `?native_central=1`; its **one** Login/Register form uses the HTTPS central account server through the Python bridge.
- The explicit marker blocks accidental credential fallback to the Local `/api/auth/login` endpoint while the Native bridge is loading.
- Registration creates only a central USER, then checks the returned user identity against the authenticated server session. Login performs the same session check.
- Native ADMIN/CSKH use the same central cookie, with server permission enforcement. The browser/legacy Local flow remains unchanged for backward compatibility.
- The separate Local processing backend still exists; this is **UI consolidation**, not a Local authorization grant or remote-controlled video publishing permission.
- No real account registration, production deployment, or Native EXE rebuild was performed by these changes. Owner must reopen the QA Preview to test the new UX.

## Current staging state
- Local sign-in: existing FastAPI loopback app authorization, database/cookie/runtime.
- Internet sign-in: Windows Native Python client logs into a dedicated FastAPI/PostgreSQL account server at https://autopost-auth-service.hyperixl.id.vn.
- These are separate **sessions** to avoid silently turning a central cookie or UI-displayed role into Local runtime/publishing authorization.
- Native ADMIN and CSKH now use the central session directly. No second Local login is needed for central account management or support tickets.

## Recommended final UX
- One visible sign-in area with email/password, remote account source as the default.
- USER/SUPPORT/ADMIN permissions for account/ticket operations come from central FastAPI.
- Local video processing/AI/browser profiles/publishing stay physically on Windows and follow explicit local execution policy. A remote ADMIN role must **not** imply permission to run local video jobs.
- No duplicated local account creation for central users. Local PostgreSQL (if required for jobs) remains for **data/tasks**, not an independent user-identity authority.

## Safe migration boundary
1. Audit existing Local auth dependencies (routes, current principal, settings, job execution, data isolation) before changing middleware.
2. Implement a server-verifiable, short-lived central login exchange for the loopback application (issuer, audience, expiration, replay prevention) OR a Python-owned native local session broker validating the remote session against central HTTPS. Never trust an arbitrary role string from JavaScript or just accept Cloudflare Origin as proof.
3. Explicitly map central user UUIDs to local workspace/task ownership; keep data-isolation constraints and server revocation checks.
4. Test new unified sign-in across ADMIN/SUPPORT/USER, revoked accounts, expired sessions, network loss and concurrent devices. Gradually remove redundant Local **login UI** only after all tests pass.
5. Keep read-only preview and local guest features as configured; do not silently enable publishing on login. Staging uses in-memory rate limits; improve edge anti-abuse before production.

No token/OAuth architecture proliferation or offline-role emulation is needed for the current thesis milestone.
