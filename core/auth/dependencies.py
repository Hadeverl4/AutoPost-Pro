import uuid
from typing import Callable, Optional

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from core.auth.service import AuthPrincipal, get_user_by_id, principal_from_user
from core.config import Config
from core.db.session import get_db


def _resolve_principal(request: Request, db: Session) -> Optional[AuthPrincipal]:
    cached = getattr(request.state, "auth_principal", None)
    if isinstance(cached, AuthPrincipal):
        return cached

    raw_user_id = request.session.get("user_id")
    if not raw_user_id:
        return None

    try:
        user_id = uuid.UUID(str(raw_user_id))
    except (TypeError, ValueError):
        request.session.clear()
        return None

    user = get_user_by_id(db, user_id)
    if user is None or not user.is_active:
        request.session.clear()
        return None
    principal = principal_from_user(user)
    request.state.auth_principal = principal
    return principal


def get_optional_principal(
    request: Request,
    db: Session = Depends(get_db),
) -> Optional[AuthPrincipal]:
    return _resolve_principal(request, db)


def get_current_principal(
    principal: Optional[AuthPrincipal] = Depends(get_optional_principal),
) -> AuthPrincipal:
    if principal is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )
    return principal


def require_permission(permission_code: str) -> Callable[..., AuthPrincipal]:
    def dependency(
        principal: AuthPrincipal = Depends(get_current_principal),
    ) -> AuthPrincipal:
        if not principal.has_permission(permission_code):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permission.",
            )
        return principal

    return dependency


def require_permissions_if_enforced(*permission_codes: str) -> Callable[..., Optional[AuthPrincipal]]:
    required = tuple(permission_codes)

    def dependency(
        request: Request,
        db: Session = Depends(get_db),
    ) -> Optional[AuthPrincipal]:
        if not Config.AUTH_ENFORCE:
            return None

        principal = _resolve_principal(request, db)
        if principal is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required.",
            )

        missing = [code for code in required if not principal.has_permission(code)]
        if missing:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permission.",
            )
        return principal

    return dependency


def allow_guest_tool_or_require_permissions(
    *permission_codes: str,
) -> Callable[..., Optional[AuthPrincipal]]:
    """Keep the legacy/local tool usable without login while preserving RBAC.

    Guest mode applies only to endpoints that explicitly opt into this
    dependency. Persistent/support/admin APIs continue to use the strict
    dependencies above.
    """

    required = tuple(permission_codes)

    def dependency(
        request: Request,
        db: Session = Depends(get_db),
    ) -> Optional[AuthPrincipal]:
        principal = _resolve_principal(request, db)
        if Config.GUEST_TOOL_ACCESS_ENABLED:
            return principal

        if not Config.AUTH_ENFORCE:
            return principal

        if principal is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required.",
            )

        missing = [code for code in required if not principal.has_permission(code)]
        if missing:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permission.",
            )
        return principal

    return dependency


def require_roles(*role_names: str) -> Callable[..., AuthPrincipal]:
    allowed = {item.strip().upper() for item in role_names if item and item.strip()}

    def dependency(
        principal: AuthPrincipal = Depends(get_current_principal),
    ) -> AuthPrincipal:
        if principal.role_name not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Role is not allowed for this portal.",
            )
        return principal

    return dependency
