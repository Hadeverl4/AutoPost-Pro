import uuid
from dataclasses import dataclass
from typing import List, Optional, Set

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from core.auth.permissions import ALL_PERMISSIONS, ROLE_PERMISSIONS
from core.auth.security import hash_password, password_needs_rehash, verify_password
from core.db.models import Permission, Role, User


@dataclass(frozen=True)
class AuthPrincipal:
    user_id: uuid.UUID
    email: str
    full_name: Optional[str]
    role_name: str
    permissions: Set[str]
    is_active: bool

    def has_permission(self, permission_code: str) -> bool:
        return permission_code in self.permissions


def normalize_email(email: str) -> str:
    return email.strip().lower()


def normalize_role_name(role_name: str) -> str:
    return role_name.strip().upper()


def _user_query():
    return select(User).options(selectinload(User.role).selectinload(Role.permissions))


def get_user_by_id(db: Session, user_id: uuid.UUID) -> Optional[User]:
    return db.scalar(_user_query().where(User.id == user_id))


def get_user_by_email(db: Session, email: str) -> Optional[User]:
    return db.scalar(_user_query().where(User.email == normalize_email(email)))


def principal_from_user(user: User) -> AuthPrincipal:
    role_name = user.role.name if user.role else ""
    permissions = {permission.code for permission in user.role.permissions} if user.role else set()
    return AuthPrincipal(
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
        role_name=role_name,
        permissions=permissions,
        is_active=user.is_active,
    )


def authenticate_user(db: Session, email: str, password: str) -> Optional[AuthPrincipal]:
    user = get_user_by_email(db, email)
    if user is None or not user.is_active:
        return None
    if not verify_password(password, user.password_hash):
        return None

    if password_needs_rehash(user.password_hash):
        user.password_hash = hash_password(password)
        db.commit()

    return principal_from_user(user)


def change_password(db: Session, user: User, current_password: str, new_password: str) -> None:
    if not verify_password(current_password, user.password_hash):
        raise ValueError("Current password is incorrect.")
    if verify_password(new_password, user.password_hash):
        raise ValueError("New password must be different from the current password.")

    user.password_hash = hash_password(new_password)
    db.commit()


def seed_rbac(db: Session) -> None:
    permissions_by_code = {
        permission.code: permission for permission in db.scalars(select(Permission)).all()
    }
    for code in sorted(ALL_PERMISSIONS):
        if code not in permissions_by_code:
            permission = Permission(code=code)
            db.add(permission)
            permissions_by_code[code] = permission

    roles_by_name = {role.name: role for role in db.scalars(select(Role)).all()}
    for role_name, permission_codes in ROLE_PERMISSIONS.items():
        role = roles_by_name.get(role_name)
        if role is None:
            role = Role(name=role_name)
            db.add(role)
            roles_by_name[role_name] = role
        role.permissions = [permissions_by_code[code] for code in sorted(permission_codes)]

    db.commit()


def bootstrap_admin(db: Session, email: str, password: str, full_name: Optional[str] = None) -> Optional[User]:
    normalized_email = normalize_email(email)
    if not normalized_email or not password:
        return None

    seed_rbac(db)
    existing = get_user_by_email(db, normalized_email)
    if existing is not None:
        return existing

    admin_role = db.scalar(select(Role).where(Role.name == "ADMIN"))
    if admin_role is None:
        raise RuntimeError("ADMIN role is missing after RBAC seed.")

    user = User(
        email=normalized_email,
        password_hash=hash_password(password),
        full_name=(full_name or "Administrator").strip() or "Administrator",
        role=admin_role,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def list_roles(db: Session) -> List[Role]:
    return list(db.scalars(select(Role).order_by(Role.name)).all())


def list_users(db: Session) -> List[User]:
    return list(db.scalars(_user_query().order_by(User.email)).all())


def create_user(
    db: Session,
    email: str,
    password: str,
    role_name: str,
    full_name: Optional[str] = None,
) -> User:
    normalized_email = normalize_email(email)
    if get_user_by_email(db, normalized_email) is not None:
        raise ValueError("A user with this email already exists.")

    normalized_role = normalize_role_name(role_name)
    role = db.scalar(select(Role).where(Role.name == normalized_role))
    if role is None:
        raise ValueError("Unknown role.")

    user = User(
        email=normalized_email,
        password_hash=hash_password(password),
        full_name=(full_name or "").strip() or None,
        role=role,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def set_user_role(db: Session, user: User, role_name: str) -> User:
    normalized_role = normalize_role_name(role_name)
    role = db.scalar(select(Role).where(Role.name == normalized_role))
    if role is None:
        raise ValueError("Unknown role.")
    user.role = role
    db.commit()
    db.refresh(user)
    return user


def set_user_active(db: Session, user: User, is_active: bool) -> User:
    user.is_active = is_active
    db.commit()
    db.refresh(user)
    return user
