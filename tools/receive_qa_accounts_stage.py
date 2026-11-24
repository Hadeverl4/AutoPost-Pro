"""Receive QA account records on stdin. Only isolated Ubuntu staging DB is writable."""
import json
import sys
import uuid
from sqlalchemy import create_engine, text

ALLOWED = {"USER", "ADMIN", "SUPPORT"}
DB = "autopost_accounts_stage"

def import_rows(payload, *, commit=False, engine=None):
    rows = payload["users"]
    if len(rows) != 3 or {r["role"] for r in rows} != ALLOWED:
        raise ValueError("Expected exactly one USER, ADMIN and SUPPORT.")
    ids = [uuid.UUID(r["id"]) for r in rows]
    emails = [r["email"].strip().lower() for r in rows]
    if len(set(ids)) != 3 or len(set(emails)) != 3:
        raise ValueError("Duplicate user IDs or emails.")
    if any(not isinstance(r["password_hash"], str) or not r["password_hash"].startswith("$argon2") for r in rows):
        raise ValueError("Unrecognized password hash.")
    engine = engine or create_engine("postgresql+psycopg:///autopost_accounts_stage?host=/var/run/postgresql")
    with engine.connect() as conn:
        if conn.execute(text("select current_database()")).scalar_one() != DB:
            raise ValueError("Wrong destination database.")
        existing = conn.execute(text("select count(*) from users")).scalar_one()
        if existing:
            raise ValueError("Destination users table must be empty.")
        role_map = dict(conn.execute(text("select name, id from roles where name in ('USER','ADMIN','SUPPORT')")).all())
        if set(role_map) != ALLOWED:
            raise ValueError("Required roles not seeded.")
        if commit:
            for row in rows:
                conn.execute(text("insert into users (id,email,password_hash,full_name,is_active,role_id) values (:id,:email,:hash,:full_name,:is_active,:role_id)"), {
                    "id": uuid.UUID(row["id"]), "email": row["email"].lower(), "hash": row["password_hash"],
                    "full_name": row["full_name"], "is_active": row["is_active"], "role_id": role_map[row["role"]]
                })
            if conn.execute(text("select count(*) from users")).scalar_one() != 3:
                raise ValueError("Row verification failed.")
            conn.commit()
    return len(rows)

def main():
    try:
        payload = json.load(sys.stdin)
        commit = sys.argv[1:] == ["--commit"]
        result = import_rows(payload, commit=commit)
        print(("IMPORTED" if commit else "PREFLIGHT_OK"), result)
        return 0
    except Exception as exc:
        print("ABORT", type(exc).__name__, file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
