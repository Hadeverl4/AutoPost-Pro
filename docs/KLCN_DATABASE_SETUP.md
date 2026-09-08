# AutoPost Pro KLCN - PostgreSQL / Alembic setup

## 1. Muc tieu

PostgreSQL la runtime database cho ban KLCN. File Excel chi con la nguon import; task, content, AI usage va publishing state phai duoc persist trong database.

## 2. Cau hinh local

Khong commit credential vao Git. Tao `.env` tu `.env.example` va thay user/password/database cho moi truong local:

```env
DATABASE_URL=postgresql+psycopg://autopost:CHANGE_ME@127.0.0.1:5432/autopost_pro
AUTH_ENFORCE=true
AUTH_SESSION_SECRET=CHANGE_TO_A_LONG_RANDOM_SECRET
AUTH_COOKIE_SECURE=false
AUTOPOST_BOOTSTRAP_ADMIN_EMAIL=admin@example.com
AUTOPOST_BOOTSTRAP_ADMIN_PASSWORD=CHANGE_ME_TO_A_STRONG_PASSWORD
AUTOPOST_BOOTSTRAP_ADMIN_NAME=Administrator
GEMINI_API_KEY=
GEMINI_MODEL=gemma-4-31b-it
AI_INPUT_COST_USD_PER_1M_TOKENS=
AI_OUTPUT_COST_USD_PER_1M_TOKENS=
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

## 7. Auth / RBAC baseline

Auth dung signed session cookie va Argon2 password hash. Khong luu plaintext password vao database.

RBAC seed 4 role:

- `ADMIN`: toan bo quyen.
- `EDITOR`: doc/sua/duyet content, AI generation, xem publish/report.
- `PUBLISHER`: doc content, xem/chay publishing, quan ly platform account.
- `VIEWER`: chi doc content, publish status va report.

Permission codes baseline:

- `content.read`, `content.write`, `content.approve`
- `ai.generate`
- `publish.read`, `publish.execute`
- `platform.manage`
- `settings.manage`
- `users.manage`
- `reports.read`

Lan startup dau tien, neu `AUTOPOST_BOOTSTRAP_ADMIN_EMAIL` va
`AUTOPOST_BOOTSTRAP_ADMIN_PASSWORD` duoc khai bao, he thong se seed RBAC va tao admin neu email do chua ton tai.
Khong commit `.env` hoac password bootstrap vao Git.

Trong giai doan may dev chua co PostgreSQL, dat `AUTH_ENFORCE=false` de giu prototype cu chay binh thuong.
Khi PostgreSQL da duoc provision va migration `upgrade head` thanh cong, chuyen sang `AUTH_ENFORCE=true`.

## 8. Persistent AI / cost tracking

KLCN AI flow ghi `AIRequest` vao database truoc khi goi Gemini, sau do luu latency, retry count, token usage va ket qua validated. Thanh cong se tao `GeneratedContent` + `ContentVersion` va dua ContentItem ve `NEEDS_REVIEW`.

`AI_INPUT_COST_USD_PER_1M_TOKENS` va `AI_OUTPUT_COST_USD_PER_1M_TOKENS` la optional configuration. Dien don gia cua model thuc te tai thoi diem lam experiment. Khong hard-code provider pricing vao source code. Neu bo trong hoac Gemini response khong co token usage thi `ai_requests.estimated_cost` se de `NULL` thay vi tao so lieu gia.
