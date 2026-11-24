# Temporary Ubuntu staging — AutoPost Pro centralized account service
Date: 2026-10-27
Status: READ-ONLY SERVER PREFLIGHT COMPLETED. NOT INSTALLED / NOT EXPOSED.

## Verified via SSH (BatchMode + strict host key)
Alias: hyperix-server (configured SSH profile; no password collected).
Ubuntu 24.04.5 LTS; memory 7.7 GiB / approx 6.5 GiB available; root 457 GB, about 388 GB available.
python3: 3.12.3. cloudflared binary installed at /usr/local/bin/cloudflared.
docker and psql executables not found on default PATH. Named services cloudflared, docker, postgresql returned inactive.
Other services already listen on loopback 3000,3001,3003,8090, etc. Some interface ports belong to existing services: do not reuse them or change firewall/tunnel settings.
No server file written, no package installed, no systemd service changed.

## Narrow scope
- Only the existing FastAPI /api/auth login/register/logout/session/me, USER / ADMIN / SUPPORT permissions and support-ticket backend.
- Shared PostgreSQL dedicated to AutoPost, inside server only.
- HTTPS Cloudflare Tunnel hostname separate from Hyperix; verify current tunnel management before any changes.
- No AI processing, video automation or publishing jobs hosted publicly in this phase.
- Disable guest tools and publishing execution on the hosted instance.
- Prefer auth-only app factory over publishing the full main.py, whose routes otherwise exist and need security review.
- Allocate limited CPU/RAM; use dedicated OS service user, virtualenv, environment file restricted to service user and localhost bind.

## Preconditions before actual deployment
1. Review tunnel configuration securely without displaying credentials.
2. Create dedicated app entrypoint and tested health/auth routes only; require strong secure cookie, auth enforcement and rate limiting.
3. Decide database provisioning (PostgreSQL local Ubuntu or managed private); backup and restore procedure.
4. Verify no port conflict and resource headroom, then obtain specific authorization for package install/service creation/tunnel DNS changes.
5. Set safe staging hostname and HTTPS; verify access from external network, support roles and concurrent logins.

## Explicit non-actions
Do not install packages, migrate/modify DBs, build/push/deploy, restart/stop existing Hyperix services, edit Cloudflare configuration or expose secrets without a separate approved step.
