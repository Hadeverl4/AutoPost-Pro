# AutoPost Pro KLCN - PostgreSQL / Alembic setup

## 1. Muc tieu

PostgreSQL la runtime database cho ban KLCN. File Excel chi con la nguon import; task, content, AI usage va publishing state phai duoc persist trong database.

## 2. Cau hinh local

Khong commit credential vao Git. Tao `.env` tu `.env.example` va thay user/password/database cho moi truong local:

```env
DATABASE_URL=postgresql+psycopg://autopost:CHANGE_ME@127.0.0.1:5432/autopost_pro
GEMINI_API_KEY=
```

`.env` da nam trong `.gitignore`.

## 3. Tao database PostgreSQL

Chay bang tai khoan PostgreSQL co quyen tao role/database:

```sql
CREATE USER autopost WITH PASSWORD 'CHANGE_ME';
CREATE DATABASE autopost_pro OWNER autopost;
```

Neu role/database da ton tai thi khong tao lai.

## 4. Cai dependency

Project hien chay bang Python 3.9 explicit tren may Windows dev:

```powershell
$py = "$env:LOCALAPPDATA\Programs\Python\Python39\python.exe"
& $py -m pip install -r requirements.txt
```

## 5. Chay migration

```powershell
$py = "$env:LOCALAPPDATA\Programs\Python\Python39\python.exe"
& $py -m alembic upgrade head
& $py -m alembic current
```

Rollback mot revision khi can:

```powershell
& $py -m alembic downgrade -1
```

Khong dung `Base.metadata.create_all()` de thay the migration trong runtime/production. `create_all()` chi duoc dung trong unit test DB tam.

## 6. Schema baseline KLCN

Initial revision: `a488ab672eba_initial_klcn_schema.py`.

Schema gom 16 bang:

- RBAC: `users`, `roles`, `permissions`, `role_permissions`
- Product/content: `products`, `media_assets`, `content_items`, `content_versions`
- AI tracking: `ai_requests`, `generated_contents`
- Publishing: `platform_accounts`, `schedules`, `publish_tasks`, `publish_attempts`, `publish_results`
- Audit: `activity_logs`

`publish_tasks.idempotency_key` la unique key de tao nen tang chong publish trung khi retry/crash recovery duoc trien khai o milestone tiep theo.
