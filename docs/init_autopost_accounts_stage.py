"""One-time schema creation for the NEW isolated Ubuntu staging database only."""
import os
from sqlalchemy.engine import make_url

url = make_url(os.environ["DATABASE_URL"])
if url.database != "autopost_accounts_stage":
    raise SystemExit("Refusing to initialize a database outside isolated staging.")
if url.drivername != "postgresql+psycopg":
    raise SystemExit("PostgreSQL psycopg is required.")
from core.db.base import Base
import core.db.models  # Ensure metadata is populated.
from core.db.session import get_engine, session_scope
from core.auth.service import seed_rbac
Base.metadata.create_all(bind=get_engine())
with session_scope() as db:
    seed_rbac(db)
print("Isolated staging schema and RBAC initialized.")
