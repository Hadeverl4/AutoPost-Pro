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
}
PUBLIC_PREFIXES = ("/static/",)


class AuthEnforcementMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if not Config.AUTH_ENFORCE:
            return await call_next(request)

        path = request.url.path
        if path in PUBLIC_PATHS or any(path.startswith(prefix) for prefix in PUBLIC_PREFIXES):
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
