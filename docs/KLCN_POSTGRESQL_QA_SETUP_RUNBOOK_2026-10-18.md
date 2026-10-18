# PostgreSQL QA Environment — Safe Setup Runbook (18/10/2026)

Purpose: unblock AutoPost Pro Auth/RBAC/Support and persistent Content/Scheduler E2E testing without touching existing production or personal data.

**CURRENT RESULT 18/10:** Owner has now run the guarded PostgreSQL 18 migration on `autopost_klcn_qa` successfully: `[PASS] QA migrated to: d91a7c5e4b20` and 21 public objects. Earlier notes below saying 'not yet migrated' are historical pre-migration steps. **Do not run migrations again just to start the app.** Proceed using `docs/KLCN_LIVE_AUTH_SUPPORT_QA_RUNBOOK_2026-10-18.md` and `python -m tools.run_qa_server` to verify real Auth/Support over localhost:8001. The launcher performs DB identity/head verification read-only, requires local QA password, and locks all publishing OFF.

## 0. Current evidence

**Update 18/10 after owner installation:** PostgreSQL 18 service `postgresql-x64-18` is Running/Automatic, TCP 5432 listening. `tools/database_setup.py --check` now reaches the server but returns `FATAL: password authentication failed for user "autopost"` against the existing `autopost_pro` configuration. Do not reset the old role's password or migrate the existing database. Follow section 2 and create a separate QA role/database under owner control.

- Windows PostgreSQL service query returned empty; port 5432 has no listener; database_setup.py --check timed out against 127.0.0.1:5432.
- Current app runs in compatibility mode with AUTH_ENFORCE=false and PUBLISH_RUNTIME_ENABLED=false; PUBLISH_EXECUTION_ENABLED=false.
- No installation, DB change or role creation has been performed by assistant. Existing .env is unchanged.

## 1. Owner-only local PostgreSQL installation check

1. Look for PostgreSQL in Windows Settings > Apps, and, if used, Docker or a remote server. The usual Program Files PostgreSQL path was not found in previous read-only check but is not conclusive.
2. If absent, obtain a supported PostgreSQL installer only from the official download page: https://www.postgresql.org/download/windows/ . Installation changes the system and must be initiated and controlled by the owner, not by unattended project tooling.
3. During installation record the chosen port (typically 5432) and postgres administrator password privately. Do not send passwords to ChatGPT or commit them.
4. After installation run ONLY the following non-mutating checks in PowerShell:

    Get-Service -Name 'postgresql*' -ErrorAction SilentlyContinue | Select-Object Name,Status,StartType
    Get-NetTCPConnection -LocalPort 5432 -State Listen -ErrorAction SilentlyContinue | Select-Object LocalAddress,LocalPort,State

5. Send only service and port status to project assistant. Stop here if service is missing/stopped or chosen port differs; don't reset or reconfigure other users' instances without agreement.

## 2. Isolated QA database — AFTER permission and installation

**Cập nhật 18/10 — đã được chủ project đồng ý migrate đúng QA DB:** người dùng xác nhận `current_user=autopost_qa`, `current_database=autopost_klcn_qa`, `db_owner=autopost_qa` và `public_base_tables=0`. Source Alembic head `d91a7c5e4b20`. Script tương tác `tools/migrate_qa_database.py` đã được thêm; chỉ người dùng mới có thể nhập mật khẩu riêng trong PowerShell. **Chưa chạy migration** cho tới khi chủ project thực hiện lệnh dưới đây.

Mở PowerShell **tại repo root** và chạy (không cần sửa `.env`):

```powershell
cd 'C:\Users\jony\Documents\Automation Project'
.\.venv\Scripts\python.exe tools\migrate_qa_database.py
```

Script nhập mật khẩu `autopost_qa` bằng `getpass` (ký tự không hiển thị); kiểm tra chính xác host/cổng/user/db/owner, xác nhận role không phải superuser, `public` không có bảng/view/sequence và không có schema tùy biến. **Nếu bất kỳ kiểm tra nào sai, tự dừng không migrate.** Nếu đúng, chỉ khi người dùng gõ nguyên văn `MIGRATE autopost_klcn_qa` thì script mới chạy `python -m alembic upgrade head` trong tiến trình con với target và credential chỉ tồn tại tạm thời trong môi trường con; không ghi mật khẩu vào file, command line hay Git. Sau khi tạo schema, script kiểm tra lại revision trong QA DB và đếm public objects. Bước này có ghi **DDL chỉ vào QA DB** như đã được cho phép.

Kết quả kỳ vọng: `[PASS] QA migrated to: d91a7c5e4b20`, số object > 0. Nếu báo lỗi, dừng và gửi phần log đã lược bỏ credentials; **không tự rerun bằng `Setup_Database.bat`**. Để kiểm tra lại ở bước sau có thể chạy các câu SQL chỉ đọc qua pgAdmin ở đúng `autopost_klcn_qa`:

```sql
SELECT version_num FROM public.alembic_version;
SELECT count(*) AS tables_in_public
FROM information_schema.tables
WHERE table_schema='public' AND table_type='BASE TABLE';
```

Lưu ý mật khẩu truyền tới Alembic thông qua biến môi trường `PGPASSWORD` trong **tiến trình con tạm thời**; có thể được quan sát bởi phần mềm quản trị tiến trình có đặc quyền trên máy cục bộ. Không chạy script trên máy hoặc tài khoản Windows không tin cậy.

- Create a fresh database named e.g. autopost_klcn_qa, owned by a dedicated least-privilege role autopost_qa (manual owner-led pgAdmin workflow), not autopost_pro.
- Do not reuse or migrate any database that may contain real AutoPost Pro data.
- Verify that target database is truly empty/test-only and record DB name without credentials.
- Configure DATABASE_URL only in the PowerShell session that launches the isolated QA process, NOT in committed source, NOT in .env until explicitly agreed.
- Keep PUBLISH_RUNTIME_ENABLED=false and PUBLISH_EXECUTION_ENABLED=false for testing. AUTH_ENFORCE may only be enabled on the test instance once user accounts and a nondefault session secret are ready.
- On approved empty QA DB run Alembic upgrade head only through the session-scoped target URL; first verify that alembic version is d91a7c5e4b20. This step is a database write and must not run automatically without owner approval.
- Start the QA app on a separate port from the running compatibility server; do not stop the user's existing AutoPost instance. Avoid using real browser profiles.

## 3. Definition of done after PG is available

1. QA-07: PostgreSQL connection and migration HEAD validated against QA DB.
2. QA-08: Admin bootstrap test-only, USER registration/login/logout, support ticket creation, staff reply, escalation, TECHNICIAN/Admin response and RBAC isolation, persistence after server restart.
3. Screenshots and sanitized logs, not passwords/cookies, under docs/evidence; no live publishing.

Do not run Setup_Database.bat or Alembic upgrade on existing .env target autopost_pro. Wait for QA database owner authorization and confirm all target values before any writing command.
