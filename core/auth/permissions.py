from typing import Dict, Iterable, Set


CONTENT_READ = "content.read"
CONTENT_WRITE = "content.write"
CONTENT_APPROVE = "content.approve"
AI_GENERATE = "ai.generate"
PUBLISH_READ = "publish.read"
PUBLISH_EXECUTE = "publish.execute"
PLATFORM_MANAGE = "platform.manage"
SETTINGS_MANAGE = "settings.manage"
USERS_MANAGE = "users.manage"
REPORTS_READ = "reports.read"
SUPPORT_TICKET_CREATE = "support.ticket.create"
SUPPORT_TICKET_READ_OWN = "support.ticket.read_own"
SUPPORT_MESSAGE_SEND_OWN = "support.message.send_own"
SUPPORT_TICKET_READ = "support.ticket.read"
SUPPORT_TICKET_REPLY = "support.ticket.reply"
SUPPORT_TICKET_ASSIGN = "support.ticket.assign"
SUPPORT_TICKET_ESCALATE = "support.ticket.escalate"
SUPPORT_TICKET_RESOLVE = "support.ticket.resolve"
SUPPORT_INTERNAL_NOTE = "support.internal_note"
SUPPORT_TECHNICAL_UPDATE = "support.technical_update"

ALL_PERMISSIONS: Set[str] = {
    CONTENT_READ,
    CONTENT_WRITE,
    CONTENT_APPROVE,
    AI_GENERATE,
    PUBLISH_READ,
    PUBLISH_EXECUTE,
    PLATFORM_MANAGE,
    SETTINGS_MANAGE,
    USERS_MANAGE,
    REPORTS_READ,
    SUPPORT_TICKET_CREATE,
    SUPPORT_TICKET_READ_OWN,
    SUPPORT_MESSAGE_SEND_OWN,
    SUPPORT_TICKET_READ,
    SUPPORT_TICKET_REPLY,
    SUPPORT_TICKET_ASSIGN,
    SUPPORT_TICKET_ESCALATE,
    SUPPORT_TICKET_RESOLVE,
    SUPPORT_INTERNAL_NOTE,
    SUPPORT_TECHNICAL_UPDATE,
}

ROLE_PERMISSIONS: Dict[str, Set[str]] = {
    "ADMIN": set(ALL_PERMISSIONS),
    "EDITOR": {
        CONTENT_READ,
        CONTENT_WRITE,
        CONTENT_APPROVE,
        AI_GENERATE,
        PUBLISH_READ,
        REPORTS_READ,
    },
    "PUBLISHER": {
        CONTENT_READ,
        PUBLISH_READ,
        PUBLISH_EXECUTE,
        PLATFORM_MANAGE,
        REPORTS_READ,
    },
    "VIEWER": {
        CONTENT_READ,
        PUBLISH_READ,
        REPORTS_READ,
    },
    "USER": {
        SUPPORT_TICKET_CREATE,
        SUPPORT_TICKET_READ_OWN,
        SUPPORT_MESSAGE_SEND_OWN,
    },
    "SUPPORT": {
        SUPPORT_TICKET_READ,
        SUPPORT_TICKET_REPLY,
        SUPPORT_TICKET_ASSIGN,
        SUPPORT_TICKET_ESCALATE,
        SUPPORT_TICKET_RESOLVE,
        SUPPORT_INTERNAL_NOTE,
    },
    "TECHNICIAN": {
        SUPPORT_TICKET_READ,
        SUPPORT_TICKET_REPLY,
        SUPPORT_TICKET_RESOLVE,
        SUPPORT_INTERNAL_NOTE,
        SUPPORT_TECHNICAL_UPDATE,
        PUBLISH_READ,
        PLATFORM_MANAGE,
        REPORTS_READ,
    },
}


def normalize_permission_codes(codes: Iterable[str]) -> Set[str]:
    return {code.strip().lower() for code in codes if code and code.strip()}
