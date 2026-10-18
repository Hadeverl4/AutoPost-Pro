import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from core.auth.permissions import (
    SUPPORT_INTERNAL_NOTE,
    SUPPORT_MESSAGE_SEND_OWN,
    SUPPORT_TECHNICAL_UPDATE,
    SUPPORT_TICKET_ASSIGN,
    SUPPORT_TICKET_CREATE,
    SUPPORT_TICKET_ESCALATE,
    SUPPORT_TICKET_READ,
    SUPPORT_TICKET_READ_OWN,
    SUPPORT_TICKET_REPLY,
    SUPPORT_TICKET_RESOLVE,
)
from core.auth.service import AuthPrincipal, get_user_by_id
from core.db.models import ActivityLog, Role, SupportMessage, SupportTicket, User


TICKET_STATUSES = {
    "OPEN",
    "IN_PROGRESS",
    "WAITING_USER",
    "ESCALATED",
    "FIX_IN_PROGRESS",
    "FIX_READY",
    "VERIFYING",
    "RESOLVED",
    "CLOSED",
}

TICKET_CATEGORIES = {
    "GENERAL_HELP",
    "ACCOUNT_SESSION",
    "AI_GENERATION",
    "SCHEDULER",
    "PUBLISHING",
    "PLATFORM_UI_CHANGED",
    "SELECTOR_FAILURE",
    "SYSTEM_LOGIC",
    "PERFORMANCE",
    "OTHER",
}

TICKET_PRIORITIES = {"LOW", "NORMAL", "HIGH", "URGENT"}

# Legacy TECHNICIAN accounts/tickets remain readable for backwards compatibility.
# New support assignments and escalation flows use only SUPPORT and ADMIN.
STAFF_ROLES = {"SUPPORT", "TECHNICIAN", "ADMIN"}
ACTIVE_SUPPORT_ROLES = {"SUPPORT", "ADMIN"}


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _ticket_query():
    return (
        select(SupportTicket)
        .options(
            selectinload(SupportTicket.created_by).selectinload(User.role),
            selectinload(SupportTicket.assigned_to).selectinload(User.role),
            selectinload(SupportTicket.messages)
            .selectinload(SupportMessage.sender)
            .selectinload(User.role),
        )
        .execution_options(populate_existing=True)
    )


def _activity(
    db: Session,
    actor_id: Optional[uuid.UUID],
    ticket: SupportTicket,
    action: str,
    message: str,
    details: Optional[Dict[str, Any]] = None,
    level: str = "INFO",
) -> None:
    db.add(
        ActivityLog(
            user_id=actor_id,
            entity_type="SupportTicket",
            entity_id=ticket.id,
            action=action,
            level=level,
            message=message,
            details=dict(details or {}),
        )
    )


def _normalize(value: str) -> str:
    return (value or "").strip().upper()


def validate_category(value: str) -> str:
    normalized = _normalize(value)
    if normalized not in TICKET_CATEGORIES:
        raise ValueError("Unsupported support ticket category.")
    return normalized


def validate_priority(value: str) -> str:
    normalized = _normalize(value)
    if normalized not in TICKET_PRIORITIES:
        raise ValueError("Unsupported support ticket priority.")
    return normalized


def validate_status(value: str) -> str:
    normalized = _normalize(value)
    if normalized not in TICKET_STATUSES:
        raise ValueError("Unsupported support ticket status.")
    return normalized


def get_ticket(db: Session, ticket_id: uuid.UUID) -> Optional[SupportTicket]:
    return db.scalar(_ticket_query().where(SupportTicket.id == ticket_id))


def can_read_ticket(principal: AuthPrincipal, ticket: SupportTicket) -> bool:
    if principal.role_name == "ADMIN":
        return True
    if principal.has_permission(SUPPORT_TICKET_READ):
        if principal.role_name == "TECHNICIAN":
            return (
                ticket.assigned_to_user_id == principal.user_id
                or ticket.escalated_to_role == "TECHNICIAN"
                or ticket.status
                in {"FIX_IN_PROGRESS", "FIX_READY", "VERIFYING"}
            )
        return True
    return (
        principal.has_permission(SUPPORT_TICKET_READ_OWN)
        and ticket.created_by_user_id == principal.user_id
    )


def list_tickets(db: Session, principal: AuthPrincipal) -> List[SupportTicket]:
    stmt = _ticket_query().order_by(SupportTicket.updated_at.desc())
    if principal.role_name == "ADMIN":
        pass
    elif principal.has_permission(SUPPORT_TICKET_READ):
        if principal.role_name == "TECHNICIAN":
            stmt = stmt.where(
                or_(
                    SupportTicket.assigned_to_user_id == principal.user_id,
                    SupportTicket.escalated_to_role == "TECHNICIAN",
                    SupportTicket.status.in_(
                        ["FIX_IN_PROGRESS", "FIX_READY", "VERIFYING"]
                    ),
                )
            )
    else:
        stmt = stmt.where(SupportTicket.created_by_user_id == principal.user_id)
    return list(db.scalars(stmt).unique().all())


def create_ticket(
    db: Session,
    principal: AuthPrincipal,
    *,
    subject: str,
    category: str,
    priority: str,
    description: str,
    related_entity_type: Optional[str] = None,
    related_entity_id: Optional[uuid.UUID] = None,
    diagnostic_context: Optional[Dict[str, Any]] = None,
) -> SupportTicket:
    if not (
        principal.has_permission(SUPPORT_TICKET_CREATE)
        or principal.role_name == "ADMIN"
    ):
        raise PermissionError("Support ticket creation is not allowed.")

    ticket = SupportTicket(
        created_by_user_id=principal.user_id,
        subject=subject.strip(),
        category=validate_category(category),
        priority=validate_priority(priority),
        status="OPEN",
        related_entity_type=(related_entity_type or "").strip() or None,
        related_entity_id=related_entity_id,
        diagnostic_context=dict(diagnostic_context or {}),
    )
    db.add(ticket)
    db.flush()
    db.add(
        SupportMessage(
            ticket_id=ticket.id,
            sender_user_id=principal.user_id,
            visibility="CUSTOMER",
            body=description.strip(),
        )
    )
    _activity(
        db,
        principal.user_id,
        ticket,
        "support.ticket.create",
        "Support ticket created.",
        {
            "category": ticket.category,
            "priority": ticket.priority,
            "related_entity_type": ticket.related_entity_type,
            "related_entity_id": (
                str(ticket.related_entity_id) if ticket.related_entity_id else None
            ),
        },
    )
    db.commit()
    return get_ticket(db, ticket.id)


def add_message(
    db: Session,
    principal: AuthPrincipal,
    ticket: SupportTicket,
    *,
    body: str,
    visibility: str = "CUSTOMER",
) -> SupportMessage:
    if not can_read_ticket(principal, ticket):
        raise PermissionError("Support ticket is not accessible.")

    normalized_visibility = _normalize(visibility)
    if normalized_visibility not in {"CUSTOMER", "INTERNAL"}:
        raise ValueError("Unsupported support message visibility.")

    is_owner = ticket.created_by_user_id == principal.user_id
    if principal.role_name not in STAFF_ROLES:
        if not is_owner or not principal.has_permission(SUPPORT_MESSAGE_SEND_OWN):
            raise PermissionError("Support message is not allowed.")
        normalized_visibility = "CUSTOMER"
    else:
        if normalized_visibility == "INTERNAL":
            if not principal.has_permission(SUPPORT_INTERNAL_NOTE):
                raise PermissionError("Internal support notes are not allowed.")
        elif not (
            principal.has_permission(SUPPORT_TICKET_REPLY)
            or principal.role_name == "ADMIN"
        ):
            raise PermissionError("Support reply is not allowed.")

    message = SupportMessage(
        ticket_id=ticket.id,
        sender_user_id=principal.user_id,
        visibility=normalized_visibility,
        body=body.strip(),
    )
    db.add(message)
    if ticket.status == "OPEN" and principal.role_name in STAFF_ROLES:
        ticket.status = "IN_PROGRESS"
    _activity(
        db,
        principal.user_id,
        ticket,
        "support.message.create",
        "Support message added.",
        {"visibility": normalized_visibility},
    )
    db.commit()
    db.refresh(message)
    return message


def list_staff(db: Session, principal: AuthPrincipal) -> List[User]:
    if not (
        principal.has_permission(SUPPORT_TICKET_ASSIGN)
        or principal.has_permission(SUPPORT_TICKET_ESCALATE)
        or principal.role_name == "ADMIN"
    ):
        raise PermissionError("Support staff directory is not allowed.")

    return list(
        db.scalars(
            select(User)
            .join(Role, User.role_id == Role.id)
            .where(User.is_active.is_(True))
            .where(Role.name.in_(["SUPPORT", "ADMIN"]))
            .order_by(Role.name.asc(), User.email.asc())
        ).all()
    )


def _validate_assignee(
    db: Session,
    assignee_id: uuid.UUID,
    *,
    allowed_roles: Optional[set] = None,
) -> User:
    user = get_user_by_id(db, assignee_id)
    if user is None or not user.is_active or user.role is None:
        raise ValueError("Support assignee does not exist or is inactive.")
    if allowed_roles and user.role.name not in allowed_roles:
        raise ValueError("Support assignee role is not allowed for this action.")
    return user


def assign_ticket(
    db: Session,
    principal: AuthPrincipal,
    ticket: SupportTicket,
    assigned_to_user_id: Optional[uuid.UUID],
) -> SupportTicket:
    if not (
        principal.has_permission(SUPPORT_TICKET_ASSIGN)
        or principal.role_name == "ADMIN"
    ):
        raise PermissionError("Support ticket assignment is not allowed.")
    if not can_read_ticket(principal, ticket):
        raise PermissionError("Support ticket is not accessible.")

    assignee = None
    if assigned_to_user_id is not None:
        assignee = _validate_assignee(
            db,
            assigned_to_user_id,
            allowed_roles=ACTIVE_SUPPORT_ROLES,
        )

    ticket.assigned_to_user_id = assignee.id if assignee else None
    if ticket.status == "OPEN" and assignee is not None:
        ticket.status = "IN_PROGRESS"
    _activity(
        db,
        principal.user_id,
        ticket,
        "support.ticket.assign",
        "Support ticket assignment changed.",
        {
            "assigned_to_user_id": str(assignee.id) if assignee else None,
            "assigned_role": assignee.role.name if assignee and assignee.role else None,
        },
    )
    db.commit()
    return get_ticket(db, ticket.id)


def escalate_ticket(
    db: Session,
    principal: AuthPrincipal,
    ticket: SupportTicket,
    *,
    target_role: str,
    assigned_to_user_id: Optional[uuid.UUID] = None,
    note: Optional[str] = None,
) -> SupportTicket:
    if not (
        principal.has_permission(SUPPORT_TICKET_ESCALATE)
        or principal.role_name == "ADMIN"
    ):
        raise PermissionError("Support ticket escalation is not allowed.")
    if not can_read_ticket(principal, ticket):
        raise PermissionError("Support ticket is not accessible.")

    role = _normalize(target_role)
    if role != "ADMIN":
        raise ValueError("Escalation target must be ADMIN (Developer).")

    assignee = None
    if assigned_to_user_id is not None:
        assignee = _validate_assignee(
            db,
            assigned_to_user_id,
            allowed_roles={"ADMIN"},
        )

    ticket.status = "ESCALATED"
    ticket.escalated_to_role = role
    ticket.assigned_to_user_id = assignee.id if assignee else None

    if note:
        db.add(
            SupportMessage(
                ticket_id=ticket.id,
                sender_user_id=principal.user_id,
                visibility="INTERNAL",
                body=note.strip(),
            )
        )

    _activity(
        db,
        principal.user_id,
        ticket,
        "support.ticket.escalate",
        "Support ticket escalated.",
        {
            "target_role": role,
            "assigned_to_user_id": str(assignee.id) if assignee else None,
        },
        level="WARN",
    )
    db.commit()
    return get_ticket(db, ticket.id)


def update_ticket_status(
    db: Session,
    principal: AuthPrincipal,
    ticket: SupportTicket,
    *,
    status: str,
    note: Optional[str] = None,
) -> SupportTicket:
    if not can_read_ticket(principal, ticket):
        raise PermissionError("Support ticket is not accessible.")

    normalized = validate_status(status)
    is_staff = principal.role_name in STAFF_ROLES
    if not is_staff:
        if normalized != "CLOSED" or ticket.created_by_user_id != principal.user_id:
            raise PermissionError("Customer can only close their own support ticket.")
    else:
        if principal.role_name == "ADMIN":
            allowed = True
        elif principal.role_name == "TECHNICIAN":
            allowed = (
                principal.has_permission(SUPPORT_TECHNICAL_UPDATE)
                and normalized
                in {"FIX_IN_PROGRESS", "FIX_READY", "VERIFYING", "RESOLVED"}
            )
        elif principal.role_name == "SUPPORT":
            allowed = (
                principal.has_permission(SUPPORT_TICKET_RESOLVE)
                and normalized
                in {"IN_PROGRESS", "WAITING_USER", "RESOLVED", "CLOSED"}
            )
        else:
            allowed = False
        if not allowed:
            raise PermissionError("Support ticket status update is not allowed.")

    previous = ticket.status
    ticket.status = normalized
    if normalized == "RESOLVED":
        ticket.resolved_at = now_utc()
    elif normalized == "CLOSED":
        ticket.closed_at = now_utc()

    if note:
        visibility = "INTERNAL" if is_staff else "CUSTOMER"
        db.add(
            SupportMessage(
                ticket_id=ticket.id,
                sender_user_id=principal.user_id,
                visibility=visibility,
                body=note.strip(),
            )
        )

    _activity(
        db,
        principal.user_id,
        ticket,
        "support.ticket.status",
        "Support ticket status changed.",
        {"previous_status": previous, "status": normalized},
    )
    db.commit()
    return get_ticket(db, ticket.id)


def visible_messages(
    principal: AuthPrincipal,
    ticket: SupportTicket,
) -> List[SupportMessage]:
    if principal.role_name in STAFF_ROLES:
        return list(ticket.messages)
    return [
        item for item in ticket.messages if item.visibility == "CUSTOMER"
    ]


def user_summary(user: Optional[User]) -> Optional[Dict[str, Any]]:
    if user is None:
        return None
    return {
        "id": str(user.id),
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role.name if user.role else None,
        "is_active": user.is_active,
    }


def message_payload(message: SupportMessage) -> Dict[str, Any]:
    return {
        "id": str(message.id),
        "ticket_id": str(message.ticket_id),
        "sender": user_summary(message.sender),
        "visibility": message.visibility,
        "body": message.body,
        "created_at": message.created_at.isoformat() if message.created_at else None,
    }


def ticket_payload(
    principal: AuthPrincipal,
    ticket: SupportTicket,
    *,
    include_messages: bool = True,
) -> Dict[str, Any]:
    payload = {
        "id": str(ticket.id),
        "subject": ticket.subject,
        "category": ticket.category,
        "priority": ticket.priority,
        "status": ticket.status,
        "created_by": user_summary(ticket.created_by),
        "assigned_to": user_summary(ticket.assigned_to),
        "escalated_to_role": ticket.escalated_to_role,
        "related_entity_type": ticket.related_entity_type,
        "related_entity_id": (
            str(ticket.related_entity_id) if ticket.related_entity_id else None
        ),
        "diagnostic_context": ticket.diagnostic_context or {},
        "created_at": ticket.created_at.isoformat() if ticket.created_at else None,
        "updated_at": ticket.updated_at.isoformat() if ticket.updated_at else None,
        "resolved_at": ticket.resolved_at.isoformat() if ticket.resolved_at else None,
        "closed_at": ticket.closed_at.isoformat() if ticket.closed_at else None,
    }
    if include_messages:
        payload["messages"] = [
            message_payload(item) for item in visible_messages(principal, ticket)
        ]
    return payload
