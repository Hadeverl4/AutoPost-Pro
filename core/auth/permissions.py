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
}


def normalize_permission_codes(codes: Iterable[str]) -> Set[str]:
    return {code.strip().lower() for code in codes if code and code.strip()}
