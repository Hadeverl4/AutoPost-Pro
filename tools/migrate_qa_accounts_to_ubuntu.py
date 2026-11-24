"""Owner-run QA -> Ubuntu staging account copier. No intermediate file or secret logs."""
import getpass
import json
import subprocess
from sqlalchemy import create_engine, text
from tools.migrate_qa_database import QA_URL_NO_PASSWORD, validate_identity

REMOTE = "/opt/autopost-accounts/tools/receive_qa_accounts_stage.py"

def load_qa_users(password):
    engine = create_engine(QA_URL_NO_PASSWORD, connect_args={"password": password, "connect_timeout": 5})
    try:
        with engine.connect() as conn:
            identity = conn.execute(text(
                "SELECT current_user, current_database(), pg_catalog.pg_get_userbyid(d.datdba),"
                "(SELECT r.rolsuper FROM pg_catalog.pg_roles r WHERE r.rolname=current_user)"
                " FROM pg_catalog.pg_database d WHERE d.datname=current_database()")).one()
            validate_identity(tuple(identity))
            rows = conn.execute(text(
                "SELECT CAST(u.id AS text),u.email,u.password_hash,u.full_name,u.is_active,r.name"
                " FROM users u JOIN roles r ON r.id=u.role_id ORDER BY r.name")).all()
            if len(rows) != 3 or {r[5] for r in rows} != {"ADMIN", "SUPPORT", "USER"}:
                raise ValueError("QA source must contain exactly one account per required role.")
            return {"users": [{"id": str(r[0]),"email":r[1],"password_hash":r[2],
                               "full_name":r[3],"is_active":r[4],"role":r[5]} for r in rows]}
    finally:
        engine.dispose()

def run_remote(payload, commit):
    command = ["ssh", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes", "hyperix-server",
               "sudo -n runuser -u autopoststage -- /opt/autopost-accounts/.venv/bin/python " + REMOTE +
               (" --commit" if commit else "")]
    return subprocess.run(command, input=json.dumps(payload), text=True,
                          capture_output=True, timeout=30, check=False)

def main():
    print("Copy exactly 3 QA USER/ADMIN/SUPPORT accounts to isolated Ubuntu staging.")
    print("No credentials are exported to files; original QA database stays unchanged.")
    password = getpass.getpass("QA PostgreSQL password (hidden): ")
    if not password: return 2
    try:
        payload = load_qa_users(password)
    except Exception as exc:
        print("Source read aborted:", type(exc).__name__)
        return 2
    finally:
        del password
    preflight = run_remote(payload, False)
    if preflight.returncode:
        print("Remote preflight failed. No account records written.", preflight.stderr.splitlines()[-1:] )
        return 2
    print("Destination preflight OK; matching roles and empty destination verified.")
    if input("Type MIGRATE 3 QA ACCOUNTS to authorize import: ").strip() != "MIGRATE 3 QA ACCOUNTS":
        print("Cancelled without importing.")
        return 0
    result = run_remote(payload, True)
    if result.returncode:
        print("Import failed:", result.stderr.splitlines()[-1:])
        return 2
    print("Import confirmed: exactly 3 accounts. Test login over local-only API before public exposure.")
    return 0

if __name__=="__main__":
    raise SystemExit(main())
