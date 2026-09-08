import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from core.auth.dependencies import get_current_principal, require_permission
from core.auth.permissions import USERS_MANAGE
from core.auth.schemas import (
    ChangePasswordRequest,
    CreateUserRequest,
    LoginRequest,
    UpdateUserRoleRequest,
    UpdateUserStatusRequest,
)
from core.auth.service import (
    AuthPrincipal,
    authenticate_user,
    change_password,
    create_user,
    get_user_by_id,
    list_roles,
    list_users,
    principal_from_user,
    set_user_active,
    set_user_role,
)
from core.db.session import get_db


router = APIRouter(prefix="/api/auth", tags=["auth"])


def principal_payload(principal: AuthPrincipal):
    return {
        "id": str(principal.user_id),
        "email": principal.email,
        "full_name": principal.full_name,
        "role": principal.role_name,
        "permissions": sorted(principal.permissions),
        "is_active": principal.is_active,
    }


def user_payload(user):
    return principal_payload(principal_from_user(user))


@router.post("/login")
def login(request: Request, req: LoginRequest, db: Session = Depends(get_db)):
    try:
        principal = authenticate_user(db, req.email, req.password)
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication database is unavailable.",
        ) from error
    if principal is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    request.session.clear()
    request.session["user_id"] = str(principal.user_id)
    return {"success": True, "user": principal_payload(principal)}


@router.post("/logout")
def logout(request: Request):
    request.session.clear()
    return {"success": True}


@router.get("/me")
def me(principal: AuthPrincipal = Depends(get_current_principal)):
    return {"success": True, "user": principal_payload(principal)}


@router.post("/change-password")
def update_password(
    request: Request,
    req: ChangePasswordRequest,
    principal: AuthPrincipal = Depends(get_current_principal),
    db: Session = Depends(get_db),
):
    user = get_user_by_id(db, principal.user_id)
    if user is None:
        request.session.clear()
        raise HTTPException(status_code=401, detail="Authentication required.")

    try:
        change_password(db, user, req.current_password, req.new_password)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error

    # Invalidate the current browser session after a credential change.
    request.session.clear()
    return {"success": True, "reauthentication_required": True}


@router.get("/roles")
def roles(
    _principal: AuthPrincipal = Depends(require_permission(USERS_MANAGE)),
    db: Session = Depends(get_db),
):
    return {
        "success": True,
        "roles": [
            {
                "name": role.name,
                "description": role.description,
                "permissions": sorted(permission.code for permission in role.permissions),
            }
            for role in list_roles(db)
        ],
    }


@router.get("/users")
def users(
    _principal: AuthPrincipal = Depends(require_permission(USERS_MANAGE)),
    db: Session = Depends(get_db),
):
    return {"success": True, "users": [user_payload(user) for user in list_users(db)]}


@router.post("/users", status_code=201)
def add_user(
    req: CreateUserRequest,
    _principal: AuthPrincipal = Depends(require_permission(USERS_MANAGE)),
    db: Session = Depends(get_db),
):
    try:
        user = create_user(
            db,
            email=req.email,
            password=req.password,
            role_name=req.role_name,
            full_name=req.full_name,
        )
        user = get_user_by_id(db, user.id)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    return {"success": True, "user": user_payload(user)}


@router.put("/users/{user_id}/role")
def update_role(
    user_id: uuid.UUID,
    req: UpdateUserRoleRequest,
    principal: AuthPrincipal = Depends(require_permission(USERS_MANAGE)),
    db: Session = Depends(get_db),
):
    user = get_user_by_id(db, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found.")
    if user.id == principal.user_id and req.role_name.strip().upper() != "ADMIN":
        raise HTTPException(status_code=409, detail="You cannot remove your own ADMIN role.")

    try:
        set_user_role(db, user, req.role_name)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    user = get_user_by_id(db, user_id)
    return {"success": True, "user": user_payload(user)}


@router.put("/users/{user_id}/status")
def update_status(
    user_id: uuid.UUID,
    req: UpdateUserStatusRequest,
    principal: AuthPrincipal = Depends(require_permission(USERS_MANAGE)),
    db: Session = Depends(get_db),
):
    user = get_user_by_id(db, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found.")
    if user.id == principal.user_id and not req.is_active:
        raise HTTPException(status_code=409, detail="You cannot disable your own account.")

    set_user_active(db, user, req.is_active)
    user = get_user_by_id(db, user_id)
    return {"success": True, "user": user_payload(user)}
