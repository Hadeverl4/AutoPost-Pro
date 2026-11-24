"""Minimal account/support staging app. Never imports the publishing application."""
import os

from fastapi import FastAPI
from starlette.middleware.sessions import SessionMiddleware

from core.auth.router import router as auth_router
from core.support.router import router as support_router
from core.auth.bootstrap import DEFAULT_SESSION_SECRET
from core.auth.accounts_staging_guard import AccountsStagingGuard


def create_app(*, secret=None, secure_cookies=True, public_origin=None):
    secret = os.environ.get("AUTH_SESSION_SECRET") if secret is None else secret
    if (not isinstance(secret, str) or len(secret) < 32
            or secret == DEFAULT_SESSION_SECRET):
        raise RuntimeError("Dedicated strong AUTH_SESSION_SECRET required.")
    if not secure_cookies:
        raise RuntimeError("Auth-only staging requires HTTPS secure cookies.")
    public_origin = public_origin or os.environ.get("ACCOUNTS_PUBLIC_ORIGIN", "")
    if not public_origin:
        raise RuntimeError("ACCOUNTS_PUBLIC_ORIGIN is required.")

    app = FastAPI(title="AutoPost Pro Accounts", docs_url=None,
                  redoc_url=None, openapi_url=None)
    app.add_middleware(
        SessionMiddleware, secret_key=secret, session_cookie="autopost_accounts_session",
        max_age=8 * 60 * 60, same_site="strict", https_only=True,
    )
    app.add_middleware(AccountsStagingGuard, public_origin=public_origin)
    app.include_router(auth_router)
    app.include_router(support_router)

    @app.get("/health")
    def health():
        return {"ok": True, "service": "accounts"}

    return app


# ASGI factory entrypoint: uvicorn accounts_staging:create_app --factory.
# Importing this module never starts a server or touches the database.
