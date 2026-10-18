"""Launch isolated AutoPost Pro QA HTTP server with strict PostgreSQL guardrails.

Run locally: python -m tools.run_qa_server
Credentials are entered locally and passed only to the child environment.
"""

import getpass
import os
import secrets
import socket
import subprocess
import sys

from tools.migrate_qa_database import (
    PROJECT_ROOT, QA_DATABASE, QA_HOST, QA_PORT, QA_URL_NO_PASSWORD,
    QA_USER, expected_heads, qa_state,
)

QA_HTTP_HOST = "127.0.0.1"
QA_HTTP_PORT = 8001


def qa_server_env(password: str) -> dict:
    environment = os.environ.copy()
    environment.update({
        "DATABASE_URL": QA_URL_NO_PASSWORD,
        "PGPASSWORD": password,
        "AUTH_ENFORCE": "true",
        "GUEST_TOOL_ACCESS_ENABLED": "false",
        "AUTH_SESSION_SECRET": secrets.token_urlsafe(48),
        "AUTH_COOKIE_SECURE": "false",  # localhost QA is HTTP, never Internet.
        "PUBLISH_RUNTIME_ENABLED": "false",
        "PUBLISH_EXECUTION_ENABLED": "false",
        "AUTOPOST_DISABLE_BROWSER_OPEN": "1",
        "AUTOPOST_PORT": str(QA_HTTP_PORT),
    })
    return environment


def port_occupied() -> bool:
    try:
        with socket.create_connection((QA_HTTP_HOST, QA_HTTP_PORT), timeout=0.5):
            return True
    except OSError:
        return False


def verify_migrated_state(password: str):
    state = qa_state(password)  # checks exact user/database/owner and no superuser.
    if sorted(state["revisions"]) != sorted(expected_heads()):
        raise ValueError("QA database Alembic revision is not current.")
    if state["public_objects"] <= 0 or state["other_schemas"] != 0:
        raise ValueError("QA database schema is missing or unexpectedly changed.")
    return state


def main() -> int:
    print("AutoPost Pro — isolated localhost QA login/support server")
    print("Database: {}@{}:{}/{}".format(QA_USER, QA_HOST, QA_PORT, QA_DATABASE))
    print("HTTP QA URL: http://localhost:{}/login".format(QA_HTTP_PORT))
    print("Existing app at 127.0.0.1:8000 is not changed.")
    print("Publishing worker and real publishing will be disabled.")
    try:
        if port_occupied():
            print("[ABORT] Port 8001 already has a listener; no process started.")
            return 2
        password = getpass.getpass("Local QA PostgreSQL password (hidden): ")
        if not password:
            print("[ABORT] Empty password; no process started.")
            return 2
        state = verify_migrated_state(password)
        print("[PASS] QA DB owner and Alembic migration head validated.")
        print("[INFO] QA public objects:", state["public_objects"])
        environment = qa_server_env(password)
        print("[START] Open http://localhost:8001/login in a private browser window.")
        print("[SAFETY] Auth enforced; guest tool access OFF; publishing OFF.")
        print("Press Ctrl+C in this terminal when finished; do not close the old server.")
        args = [sys.executable, "-m", "uvicorn", "main:app",
                "--host", QA_HTTP_HOST, "--port", str(QA_HTTP_PORT)]
        return subprocess.run(
            args, cwd=str(PROJECT_ROOT), env=environment, check=False
        ).returncode
    except KeyboardInterrupt:
        print("[STOP] QA test session interrupted.")
        return 0
    except Exception as error:
        # Avoid including DB errors/credentials in any printed traceback.
        print("[ABORT] QA preflight failed:", type(error).__name__,
              "- database and app were not modified by preflight.")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
