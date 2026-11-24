import os
import uuid

from sqlalchemy.exc import SQLAlchemyError
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, RedirectResponse

from core.auth.service import get_user_by_id, principal_from_user
from core.config import Config
from core.db.session import get_session_factory


PUBLIC_PATHS = {
    "/login",
    "/favicon.ico",
    "/api/runtime-info",
    "/api/auth/login",
    "/api/auth/register",
    "/api/auth/session",
    "/api/beta-update/status",
    "/api/beta-update/check",
}
PUBLIC_PREFIXES = ("/static/",)

GUEST_TOOL_API_PATHS = {
    "/api/videos",
    "/api/generate-content",
    "/api/schedule-policy",
    "/api/start-batch",
    "/api/start-smart-batch",
    "/api/batch-status",
    "/api/stop-batch",
    "/api/shutdown-app",
    "/api/telegram-settings",
    "/api/test-telegram",
    "/api/ai-settings",
    "/api/setup-profile",
    "/api/profile-names",
    "/api/profile-platform-settings",
    "/api/rename-profile",
}


class AuthEnforcementMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if not Config.AUTH_ENFORCE:
            return await call_next(request)

        path = request.url.path
        # The isolated Native ADMIN page contains no account data or Local
        # permissions. Its PyWebView bridge validates central ADMIN remotely.
        # Allow just this HTML shell without requiring a second Local login.
        if (path == "/native-admin"
                and os.environ.get("AUTOPOST_LAUNCH_MODE") in {"native", "native_full"}
                and os.environ.get("AUTOPOST_CENTRAL_ACCOUNTS_ENABLED") == "1"):
            return await call_next(request)
        if path in PUBLIC_PATHS or any(path.startswith(prefix) for prefix in PUBLIC_PREFIXES):
            return await call_next(request)
        if Config.GUEST_TOOL_ACCESS_ENABLED and path == "/":
            return await call_next(request)
        if Config.GUEST_TOOL_ACCESS_ENABLED and (
            path in GUEST_TOOL_API_PATHS
            or path.startswith("/api/profile-platform-settings/")
        ):
            return await call_next(request)

        raw_user_id = request.session.get("user_id")
        if not raw_user_id:
            return self._unauthenticated_response(request)

        try:
            user_id = uuid.UUID(str(raw_user_id))
        except (TypeError, ValueError):
            request.session.clear()
            return self._unauthenticated_response(request)

        try:
            session = get_session_factory()()
            try:
                user = get_user_by_id(session, user_id)
            finally:
                session.close()
        except SQLAlchemyError:
            return JSONResponse(
                status_code=503,
                content={"success": False, "error": "Authentication database is unavailable."},
            )

        if user is None or not user.is_active:
            request.session.clear()
            return self._unauthenticated_response(request)

        request.state.auth_principal = principal_from_user(user)
        return await call_next(request)

    @staticmethod
    def _unauthenticated_response(request: Request):
        if request.url.path.startswith("/api/"):
            return JSONResponse(
                status_code=401,
                content={"success": False, "error": "Authentication required."},
            )
        return RedirectResponse(url="/login", status_code=303)
