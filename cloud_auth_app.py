"""Isolated cloud account API foundation (staging only, not a Native token flow).

This deliberately does not expose the application publishing endpoints.
Production deployment is blocked until the native PKCE/token flow is added.
"""
import os
from fastapi import FastAPI, HTTPException, Request
from starlette.middleware.sessions import SessionMiddleware

from core.auth.router import router as existing_auth_router
from core.auth.cloud_oauth_router import router as cloud_oauth_router
from core.auth.cloud_oauth_consent import router as cloud_oauth_consent_router


def validate_cloud_settings(env):
    if env.get("AUTOPOST_CLOUD_AUTH_ENABLED") != "1":
        raise RuntimeError("Cloud auth service is opt-in.")
    secret = env.get("AUTH_SESSION_SECRET", "")
    if len(secret) < 32 or secret == "autopost-development-session-secret-change-me":
        raise RuntimeError("A strong unique session secret is required.")
    access_secret = env.get("AUTOPOST_CLOUD_ACCESS_TOKEN_SECRET", "")
    if (len(access_secret) < 32 or access_secret == secret
            or access_secret == "autopost-development-session-secret-change-me"):
        raise RuntimeError("A separate strong Cloud access-token signing secret is required.")
    db_url = env.get("DATABASE_URL", "")
    if not db_url.startswith(("postgresql+psycopg://", "postgresql://")):
        raise RuntimeError("Cloud auth requires a configured PostgreSQL connection.")
    if env.get("AUTH_ENFORCE", "").lower() not in ("1", "true"):
        raise RuntimeError("Authentication must be enforced.")
    if env.get("GUEST_TOOL_ACCESS_ENABLED", "").lower() not in ("0", "false"):
        raise RuntimeError("Guest tool access must be disabled.")
    if env.get("PUBLISH_RUNTIME_ENABLED", "").lower() not in ("0", "false"):
        raise RuntimeError("Publishing runtime must be disabled.")
    if env.get("PUBLISH_EXECUTION_ENABLED", "").lower() not in ("0", "false"):
        raise RuntimeError("Publishing execution must be disabled.")
    if env.get("AUTH_COOKIE_SECURE", "").lower() not in ("1", "true"):
        raise RuntimeError("Secure session cookies are required.")
    return secret


def create_app(env=None):
    env = os.environ if env is None else env
    secret = validate_cloud_settings(env)
    app = FastAPI(title="AutoPost Pro Cloud Auth (staging)")
    app.state.cloud_token_secret = env["AUTOPOST_CLOUD_ACCESS_TOKEN_SECRET"]
    app.add_middleware(
        SessionMiddleware,
        secret_key=secret,
        session_cookie="autopost_cloud_session",
        max_age=3600,
        same_site="strict",
        https_only=True,
    )

    @app.middleware("http")
    async def require_safe_origin(request: Request, call_next):
        # Browser cookies must not authorize cross-origin mutating requests.
        if request.method not in ("GET", "HEAD", "OPTIONS") and request.url.path not in ("/oauth/token", "/oauth/refresh", "/oauth/revoke"):
            origin = request.headers.get("origin")
            host = request.headers.get("host", "").lower()
            if not origin or not origin.lower().startswith("https://") or origin[8:].lower() != host:
                return __import__("fastapi").responses.JSONResponse(
                    {"detail": "Same-origin HTTPS required."}, status_code=403
                )
        return await call_next(request)

    @app.get("/health")
    def health():
        return {"status": "ok", "service": "cloud-auth-staging"}

    # Existing endpoints and DB/RBAC remain reusable; no publishing routes.
    # Disable open self-registration: account creation must be admin-controlled.
    @app.middleware("http")
    async def disable_public_registration(request: Request, call_next):
        if request.url.path == "/api/auth/register":
            return __import__("fastapi").responses.JSONResponse(
                {"detail": "Public registration is disabled."}, status_code=403
            )
        return await call_next(request)

    app.include_router(existing_auth_router)
    app.include_router(cloud_oauth_router)
    app.include_router(cloud_oauth_consent_router)
    return app


# Explicit deployment must use --factory:
# uvicorn cloud_auth_app:create_app --factory --host 127.0.0.1 --port 8010
