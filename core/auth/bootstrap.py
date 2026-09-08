from typing import Dict

from sqlalchemy import func, select

from core.auth.service import bootstrap_admin, seed_rbac
from core.config import Config
from core.db.models import User
from core.db.session import session_scope


DEFAULT_SESSION_SECRET = "autopost-development-session-secret-change-me"


def initialize_auth() -> Dict[str, object]:
    result = {
        "database_ready": False,
        "rbac_seeded": False,
        "admin_bootstrapped": False,
        "user_count": 0,
        "warning": None,
    }

    # Compatibility mode: the legacy prototype must remain usable before
    # PostgreSQL is provisioned. When auth enforcement is disabled and there
    # is no bootstrap admin request, do not touch the database during FastAPI
    # startup. Otherwise an unavailable PostgreSQL instance can block Uvicorn
    # before it ever binds port 8000, leaving the browser on ERR_CONNECTION_REFUSED.
    bootstrap_requested = bool(
        Config.BOOTSTRAP_ADMIN_EMAIL and Config.BOOTSTRAP_ADMIN_PASSWORD
    )
    if not Config.AUTH_ENFORCE and not bootstrap_requested:
        return result

    if Config.AUTH_ENFORCE and Config.AUTH_SESSION_SECRET == DEFAULT_SESSION_SECRET:
        result["warning"] = (
            "AUTH_ENFORCE is enabled with the development session secret. "
            "Set AUTH_SESSION_SECRET before deployment."
        )

    try:
        with session_scope() as db:
            seed_rbac(db)
            result["rbac_seeded"] = True

            if Config.BOOTSTRAP_ADMIN_EMAIL and Config.BOOTSTRAP_ADMIN_PASSWORD:
                bootstrap_admin(
                    db,
                    Config.BOOTSTRAP_ADMIN_EMAIL,
                    Config.BOOTSTRAP_ADMIN_PASSWORD,
                    Config.BOOTSTRAP_ADMIN_NAME,
                )
                result["admin_bootstrapped"] = True

            result["user_count"] = db.scalar(select(func.count()).select_from(User)) or 0
            result["database_ready"] = True

            if Config.AUTH_ENFORCE and result["user_count"] == 0:
                result["warning"] = (
                    "AUTH_ENFORCE is enabled but no users exist. "
                    "Set AUTOPOST_BOOTSTRAP_ADMIN_EMAIL and AUTOPOST_BOOTSTRAP_ADMIN_PASSWORD."
                )
    except Exception as error:
        result["warning"] = "Auth database initialization failed: {}".format(error)

    return result
