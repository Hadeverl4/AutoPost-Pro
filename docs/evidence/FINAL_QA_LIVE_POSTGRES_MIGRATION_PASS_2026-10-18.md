# AutoPost Pro — Real PostgreSQL 18 QA Alembic Migration PASS (18/10/2026)

**Primary evidence:** actual PowerShell transcript supplied by project owner after following `tools/migrate_qa_database.py` interactive prompt. No credentials were shared.

## Verified target and preflight (owner transcript)

- `Target: autopost_qa@127.0.0.1:5432/autopost_klcn_qa`.
- Source Alembic head expected `d91a7c5e4b20`.
- Interactive script printed `Verified QA identity, owner, non-superuser login`.
- Before migration: `Public objects: 0 | extra schemas: 0`.
- Owner typed the exact confirmation `MIGRATE autopost_klcn_qa`.

## Real Alembic migration transcript

```text
INFO [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO [alembic.runtime.migration] Will assume transactional DDL.
INFO [alembic.runtime.migration] Running upgrade -> a488ab672eba, initial klcn schema
INFO [alembic.runtime.migration] Running upgrade a488ab672eba -> c9f42a1e7b11, add content quality results
INFO [alembic.runtime.migration] Running upgrade c9f42a1e7b11 -> f2d8a4b7c901, add schedule publish targets
INFO [alembic.runtime.migration] Running upgrade f2d8a4b7c901 -> b7e31f4a920d, add platform account health circuit breaker fields
INFO [alembic.runtime.migration] Running upgrade b7e31f4a920d -> d91a7c5e4b20, add support ticket and chat workflow
[PASS] QA migrated to: d91a7c5e4b20
[PASS] Public schema objects: 21
[SAFE] No .env or other database changed by this tool.
```

## QA status

- **QA-07 PASS**: owner-verified actual PostgreSQL connection, schema migration and revision current.
- **QA-22 PASS**: first real PostgreSQL schema migration artifact, as distinct from SQLite/mock/offline SQL compilation.
- **QA-08 PENDING**: live registered user, role enforcement, CSKH ticket and admin workflow not yet exercised.
- This does **not** establish production-grade PostgreSQL throughput, backup/recovery, account login correctness, real AI generation or platform publishing.
- The migration output indicates the script did not access `autopost_pro` or change `.env`; assistant has not inspected sensitive credentials and did not run database writes.

## Recommended next

Run isolated QA server on port 8001 via `tools/run_qa_server.py` (manual password prompt, transient child-only credentials) and verify `/api/runtime-info`, registration/login/session/logout and support tickets. No seeded user/account has yet been created through this QA flow.
