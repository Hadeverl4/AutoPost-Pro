import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from core.auth.dependencies import get_current_principal
from core.auth.service import AuthPrincipal
from core.db.session import get_db
from core.support.schemas import (
    SupportMessageCreateRequest,
    SupportTicketAssignRequest,
    SupportTicketCreateRequest,
    SupportTicketEscalateRequest,
    SupportTicketStatusRequest,
)
from core.support.service import (
    add_message,
    assign_ticket,
    takeover_ticket,
    reopen_ticket,
    can_read_ticket,
    create_ticket,
    escalate_ticket,
    get_ticket,
    list_staff,
    list_tickets,
    ticket_payload,
    update_ticket_status,
    user_summary,
)


router = APIRouter(prefix="/api/support", tags=["support"])


def _ticket_or_404(db: Session, ticket_id: uuid.UUID):
    ticket = get_ticket(db, ticket_id)
    if ticket is None:
        raise HTTPException(status_code=404, detail="Support ticket not found.")
    return ticket


def _translate_error(error: Exception):
    if isinstance(error, PermissionError):
        raise HTTPException(status_code=403, detail=str(error)) from error
    if isinstance(error, ValueError):
        raise HTTPException(status_code=400, detail=str(error)) from error
    raise error


@router.get("/tickets")
def tickets(
    principal: AuthPrincipal = Depends(get_current_principal),
    db: Session = Depends(get_db),
):
    items = list_tickets(db, principal)
    return {
        "success": True,
        "items": [
            ticket_payload(principal, item, include_messages=False) for item in items
        ],
    }


@router.post("/tickets", status_code=201)
def ticket_create(
    req: SupportTicketCreateRequest,
    principal: AuthPrincipal = Depends(get_current_principal),
    db: Session = Depends(get_db),
):
    try:
        ticket = create_ticket(
            db,
            principal,
            subject=req.subject,
            category=req.category,
            priority=req.priority,
            description=req.description,
            related_entity_type=req.related_entity_type,
            related_entity_id=req.related_entity_id,
            diagnostic_context=req.diagnostic_context,
        )
    except (PermissionError, ValueError) as error:
        _translate_error(error)
    return {
        "success": True,
        "ticket": ticket_payload(principal, ticket),
    }


@router.get("/tickets/{ticket_id}")
def ticket_detail(
    ticket_id: uuid.UUID,
    principal: AuthPrincipal = Depends(get_current_principal),
    db: Session = Depends(get_db),
):
    ticket = _ticket_or_404(db, ticket_id)
    if not can_read_ticket(principal, ticket):
        raise HTTPException(status_code=403, detail="Support ticket is not accessible.")
    return {
        "success": True,
        "ticket": ticket_payload(principal, ticket),
    }


@router.post("/tickets/{ticket_id}/messages", status_code=201)
def ticket_message(
    ticket_id: uuid.UUID,
    req: SupportMessageCreateRequest,
    principal: AuthPrincipal = Depends(get_current_principal),
    db: Session = Depends(get_db),
):
    ticket = _ticket_or_404(db, ticket_id)
    try:
        add_message(
            db,
            principal,
            ticket,
            body=req.body,
            visibility=req.visibility,
        )
    except (PermissionError, ValueError) as error:
        _translate_error(error)
    ticket = get_ticket(db, ticket_id)
    return {
        "success": True,
        "ticket": ticket_payload(principal, ticket),
    }


@router.post("/tickets/{ticket_id}/assign")
def ticket_assign(
    ticket_id: uuid.UUID,
    req: SupportTicketAssignRequest,
    principal: AuthPrincipal = Depends(get_current_principal),
    db: Session = Depends(get_db),
):
    ticket = _ticket_or_404(db, ticket_id)
    try:
        ticket = assign_ticket(
            db,
            principal,
            ticket,
            req.assigned_to_user_id,
        )
    except (PermissionError, ValueError) as error:
        _translate_error(error)
    return {
        "success": True,
        "ticket": ticket_payload(principal, ticket),
    }


@router.post("/tickets/{ticket_id}/escalate")
def ticket_escalate(
    ticket_id: uuid.UUID,
    req: SupportTicketEscalateRequest,
    principal: AuthPrincipal = Depends(get_current_principal),
    db: Session = Depends(get_db),
):
    ticket = _ticket_or_404(db, ticket_id)
    try:
        ticket = escalate_ticket(
            db,
            principal,
            ticket,
            target_role=req.target_role,
            assigned_to_user_id=req.assigned_to_user_id,
            note=req.note,
        )
    except (PermissionError, ValueError) as error:
        _translate_error(error)
    return {
        "success": True,
        "ticket": ticket_payload(principal, ticket),
    }


@router.put("/tickets/{ticket_id}/status")
def ticket_status(
    ticket_id: uuid.UUID,
    req: SupportTicketStatusRequest,
    principal: AuthPrincipal = Depends(get_current_principal),
    db: Session = Depends(get_db),
):
    ticket = _ticket_or_404(db, ticket_id)
    try:
        ticket = update_ticket_status(
            db,
            principal,
            ticket,
            status=req.status,
            note=req.note,
        )
    except (PermissionError, ValueError) as error:
        _translate_error(error)
    return {
        "success": True,
        "ticket": ticket_payload(principal, ticket),
    }


@router.get("/staff")
def support_staff(
    principal: AuthPrincipal = Depends(get_current_principal),
    db: Session = Depends(get_db),
):
    try:
        users = list_staff(db, principal)
    except PermissionError as error:
        _translate_error(error)
    return {
        "success": True,
        "items": [user_summary(user) for user in users],
    }


@router.post("/incidents", status_code=201)
def internal_incident(req: SupportTicketCreateRequest, principal=Depends(get_current_principal), db: Session=Depends(get_db)):
    try:
        ticket=create_ticket(db, principal, subject=req.subject, category=req.category, priority=req.priority,
                             description=req.description, internal=True)
        return {"success":True,"ticket":ticket_payload(principal,ticket)}
    except (PermissionError,ValueError) as error:
        _translate_error(error)


@router.post("/tickets/{ticket_id}/takeover")
def ticket_takeover(ticket_id: uuid.UUID, principal=Depends(get_current_principal), db: Session=Depends(get_db)):
    try:
        return {"success":True,"ticket":ticket_payload(principal,takeover_ticket(db,principal,_ticket_or_404(db,ticket_id)))}
    except (PermissionError,ValueError) as error:
        _translate_error(error)


@router.post("/tickets/{ticket_id}/reopen")
def ticket_reopen(ticket_id: uuid.UUID, principal=Depends(get_current_principal), db: Session=Depends(get_db)):
    try:
        return {"success":True,"ticket":ticket_payload(principal,reopen_ticket(db,principal,_ticket_or_404(db,ticket_id)))}
    except (PermissionError,ValueError) as error:
        _translate_error(error)
