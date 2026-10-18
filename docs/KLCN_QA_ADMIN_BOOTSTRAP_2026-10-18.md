# AutoPost Pro — QA-only ADMIN bootstrap (18/10/2026)

## Trạng thái / phạm vi

Owner đã đồng ý **chuẩn bị** công cụ tạo QA ADMIN để kiểm thử chiều CSKH → USER. **Cập nhật: owner đã tạo thành công QA ADMIN** qua prompt xác nhận `CREATE QA ADMIN`; login `/admin` vẫn chưa được kiểm thử.

- Database duy nhất: PostgreSQL 18 localhost `autopost_klcn_qa` (port 5432), role `autopost_qa`.
- Tài khoản được phép thêm: `qa-admin-01@example.invalid`, role `ADMIN`, name `QA Administrator`.
- Không thay đổi `.env`, `autopost_pro`, vai trò hiện tại, mật khẩu USER hoặc ticket đã tạo.
- Không thực hiện migration lần nữa, không tạo tài khoản mạng xã hội, không bật publishing.
- `tools/bootstrap_qa_admin.py` xác minh lại QA database user/owner/non-superuser, source Alembic head khớp thực tế, và ADMIN role chứa đủ quyền trước khi cho phép ghi.
- Nếu email QA ADMIN đã được dùng cho USER hoặc account đã disable, hoặc có một ADMIN khác, script **từ chối**; không tự nâng role hay reset mật khẩu.

## Bước 1 — Chủ project khởi tạo ADMIN (ghi đúng 1 tài khoản QA)

**Cập nhật sau lần chạy đầu (owner terminal):** `autopost_qa` PostgreSQL preflight PASS, public objects=21. Sau khi nhập mật khẩu ADMIN và xác nhận, script báo `[ABORT] ... ValueError` *trước* prompt `CREATE QA ADMIN`; **chưa có tài khoản ADMIN được tạo từ lần chạy này**. Code kiểm tra tại vị trí đó chỉ có 3 khả năng: độ dài mật khẩu ADMIN ngoài 16–256 ký tự, hai lần nhập không khớp, hoặc ADMIN password trùng PostgreSQL password. Vì `getpass` không hiển thị ký tự, không thể xác định chính xác trường hợp nào từ log. Owner không gửi mật khẩu.

**Lần chạy kế tiếp PASS:** owner nhập thành công `CREATE QA ADMIN` và cung cấp output `[PASS] Created QA-only ADMIN account: qa-admin-01@example.invalid`. **Không chạy lại bootstrap nữa**; chuyển sang bước Login Admin dưới đây. Không đưa mật khẩu QA vào chat.

Đã nâng cấp script: từ lần chạy tiếp theo, nó xuất **chính xác loại lỗi kiểm tra mật khẩu** nhưng không bao giờ hiển thị giá trị bí mật, ví dụ `[ABORT] QA ADMIN passwords do not match. No account was created.`. Chỉ sửa xử lý lỗi đầu vào trước thao tác ghi; các điều kiện khóa database, owner, role vẫn giữ nguyên. Không dùng `Setup_Database.bat`, không reset mật khẩu PostgreSQL, không chạy Alembic lại.

Mở **một cửa sổ PowerShell mới** (giữ server 8001 đang chạy), gõ:

```powershell
cd 'C:\Users\jony\Documents\Automation Project'
.\.venv\Scripts\python.exe -m tools.bootstrap_qa_admin
```

Script sẽ yêu cầu 3 input bí mật, gõ cục bộ và không gửi cho agent/chat:

1. Mật khẩu PostgreSQL `autopost_qa` (đã dùng để start server 8001).
2. Mật khẩu **mới, riêng biệt, ít nhất 16 ký tự** cho QA ADMIN.
3. Xác nhận mật khẩu QA ADMIN ở bước 2.

Nếu preflight và mật khẩu đạt, nhập nguyên văn:

```text
CREATE QA ADMIN
```

Kỳ vọng:

```text
[PASS] QA identity, owner and Alembic revision verified.
[PASS] Created QA-only ADMIN account: qa-admin-01@example.invalid
[SAFE] No .env, autopost_pro, passwords or other accounts modified.
```

Trường hợp `[ABORT]`: dừng, không chạy `Setup_Database.bat`, không sửa role/DB thủ công. Lỗi mật khẩu đầu vào báo **lý do cố định, không chứa mật khẩu**; các lỗi SQL/provider vẫn chỉ ghi kiểu exception để tránh lộ thông tin nhạy cảm. Nếu kiểm tra sau tạo thất bại, có thể tài khoản QA đã được commit; **không chạy lại mù quáng**.

## Bước 2 — Login Admin (không phát sinh tài khoản mới)

Giữ server đang chạy tại `http://localhost:8001`. Vào **`http://localhost:8001/login`**. Đăng nhập bằng email QA ADMIN và mật khẩu mới bạn đã nhập ở bước 1. Kỳ vọng chuyển tới **`http://localhost:8001/admin`** (Admin Console). Không dùng port 8000. Nếu vẫn đang đăng nhập bằng USER, hãy đăng xuất USER trước hoặc dùng cửa sổ profile trình duyệt riêng.

Không gửi mật khẩu, cookie, session token, PG URL chứa password, hoặc ảnh đang hiển thị ô mật khẩu. Chỉ gửi thông báo `[PASS]` và ảnh Admin Console đã che dữ liệu cá nhân.

## Bước 3 — STAFF SUPPORT (chưa tự động tạo)

Sau khi ADMIN đăng nhập thành công, giao diện `Admin Console` → `Tạo tài khoản nhân sự`: chọn role `CSKH / SUPPORT`, email demo khác (ví dụ `qa-support-01@example.invalid`), mật khẩu QA riêng (nên từ 16 ký tự). **Owner tự tạo và xác minh qua UI**, không chạy thêm tool tạo trực tiếp và không reuse mật khẩu của ADMIN. Sau đó đăng nhập SUPPORT, xác nhận ticket USER đã tạo, thử trả lời, USER kiểm tra câu trả lời, và xác minh phân quyền (INTERNAL không hiển thị với USER).

Đăng xuất và đăng nhập lại cùng URL giúp kiểm thử cookie và role đúng trạng thái. Mọi hành động này chỉ dùng dữ liệu QA, tránh thông tin thật.

## Evidence/QAs

- `QA-26`: chuẩn bị guarded QA ADMIN bootstrap helper và automated tests — PASS khi xong code/test.
- `QA-27`: ADMIN QA đã tạo; login live vẫn **PENDING cho đến khi owner xác nhận Admin Console**.
- `QA-28`: ADMIN QA được tạo thành công với confirmation và owner log — PASS.
- `QA-08`: golden path còn PENDING cho đến full USER↔SUPPORT/RBAC persistence E2E.
