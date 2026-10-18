# AutoPost Pro KLCN — Khởi động QA server trên database thật (sau migration)

**Status:** hướng dẫn chạy thật; **chưa có kết quả QA HTTP hay đăng nhập**. Owner already reported live PostgreSQL 18 Alembic PASS `d91a7c5e4b20`, 21 public objects; see `docs/evidence/FINAL_QA_LIVE_POSTGRES_MIGRATION_PASS_2026-10-18.md`.

## Mục đích và giới hạn

- Chạy phiên AutoPost Pro QA sử dụng **`autopost_klcn_qa`** qua tài khoản **`autopost_qa`**, không thay đổi `.env` và không dùng `autopost_pro`.
- Bind localhost port **8001**, không can thiệp phiên AutoPost Pro đang ở port 8000.
- Script tạo `AUTH_SESSION_SECRET` ngẫu nhiên cho phiên thử, `AUTH_ENFORCE=true`, `GUEST_TOOL_ACCESS_ENABLED=false`, `PUBLISH_RUNTIME_ENABLED=false`, `PUBLISH_EXECUTION_ENABLED=false`.
- Password QA được nhập cục bộ qua `getpass`; chuyển tới server child qua `PGPASSWORD`. Không truyền mật khẩu trong command line, không in ra log. Không gửi log chứa URL/password/cookie/token cá nhân.
- Chạy riêng port 8001 và truy cập trình duyệt qua **`http://localhost:8001`**, không dùng port 8000; hostname `localhost` giúp tránh trùng cookie host-only của phiên cũ tại `127.0.0.1` (cookies không tách biệt theo port).
- Dùng dữ liệu mẫu; không bấm nút legacy Smart Batch/Đăng nhập kênh. Các cờ publishing OFF không bảo đảm legacy batch vô hại.

## Bước 1. Chạy local QA server (read-only preflight, chỉ mở service)

Mở PowerShell mới, từ repo root:

```powershell
cd 'C:\Users\jony\Documents\Automation Project'
.\.venv\Scripts\python.exe -m tools.run_qa_server
```

Nhập mật khẩu PostgreSQL của `autopost_qa` tại terminal (hidden). Script kiểm tra lại chính xác QA DB owner + non-superuser + Alembic head. Nếu sai dừng; không cần sửa gì khác.

**Output kỳ vọng:**

```text
[PASS] QA DB owner and Alembic migration head validated.
[INFO] QA public objects: 21
[START] Open http://localhost:8001/login in a private browser window.
[SAFETY] Auth enforced; guest tool access OFF; publishing OFF.
Uvicorn running on http://127.0.0.1:8001
```

Nếu port 8001 bận hoặc preflight lỗi, không dùng Kill-Process hay tự đổi target; gửi trạng thái lỗi đã che thông tin nhạy cảm.

## Bước 2. HTTP smoke KHÔNG tạo tài khoản

Trong PowerShell thứ hai:

```powershell
Invoke-RestMethod http://localhost:8001/api/runtime-info |
  Select-Object success,app_version,launch_mode
Invoke-RestMethod http://localhost:8001/api/auth/session |
  Select-Object success,authenticated
```

Kỳ vọng: runtime success=True, phiên chưa đăng nhập authenticated=False. Nếu backend trả lỗi 500/503 thì dừng, không chuyển sang tạo account cho tới khi xem nguyên nhân.

## Bước 3. Browser manual (chỉ khi HTTP PASS)

- Dùng cửa sổ Private/Incognito, mở `http://localhost:8001/login`.
- Quan sát form Login/Register. Chưa nhập tài khoản thật hoặc thông tin đăng nhập kênh.
- Khi chủ project cho phép tạo tài khoản QA và xác nhận HTTP PASS: tạo một USER thử nghiệm bằng email `.invalid`/địa chỉ test không phải email cá nhân; đặt mật khẩu QA riêng; kiểm tra session, logout, đăng nhập lại. Đây là các thao tác ghi dữ liệu vào **QA database**, không làm tự động trước khi người dùng thao tác.
- Sau USER flow, thực hiện Support ticket → reply và phân quyền SUPPORT/TECHNICIAN/ADMIN với test accounts được tạo rõ ràng và không reuse credentials từ hệ thống thật.

## Bước 4. Kết thúc QA

- Trong terminal đang chạy QA server, nhấn Ctrl+C để dừng phiên QA đã tự khởi động.
- Không tắt server cổng 8000, không xóa dữ liệu, không chạy `Setup_Database.bat` hoặc reset PostgreSQL.
- Lưu screenshot/log đã che thông tin nhạy cảm vào hồ sơ test, cập nhật `docs/FINAL_QA_TRACKER.csv` chỉ sau quan sát thật.

**Expected next status:** QA-08 vẫn PENDING đến khi đã hoàn tất thao tác xác thực và Support trên PostgreSQL thật. Migration PASS không đồng nghĩa Auth/Support đã PASS.
