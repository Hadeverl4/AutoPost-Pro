# QA Runbook — Ba vai trò hỗ trợ USER / SUPPORT / ADMIN (Developer)

**Ngày:** 18/10/2026. **Trạng thái:** Source + automated tests PASS; live browser/PostgreSQL ba vai trò PENDING.

## Phạm vi và điều kiện an toàn

- Chỉ dùng server QA `http://localhost:8001` trên `autopost_klcn_qa` đã có migration/role owner hợp lệ. Không sử dụng port 8000/`autopost_pro`.
- Không thao tác `.env`, không chạy setup/migration lại, không tạo/đổi quyền tài khoản thật. Không khởi chạy publishing/Smart Batch hoặc nền tảng bên ngoài.
- ADMIN đã được owner tạo trước bằng `qa-admin-01@example.invalid`. Không chạy lại bootstrap.
- Không gửi mật khẩu, cookie, token, API key hay log thô của người dùng.
- Sau cập nhật backend mã nguồn, QA server đang chạy **cần khởi động lại thủ công trong chính terminal QA** để nạp code mới; không tắt service 8000, không kill process không rõ nguồn gốc. QA session secret tự đổi sau restart nên phải đăng nhập lại.

## 1. ADMIN truy cập

1. Vào `http://localhost:8001/login` bằng trình duyệt/profile QA riêng, đăng nhập QA ADMIN do owner đã tạo.
2. Vào `/admin`: thấy `Developer / Quản trị hệ thống`, phần tạo nhân sự và ba vai trò cấp mới USER/SUPPORT/ADMIN; không có TECHNICIAN trong form.
3. Không chỉnh role/disable ADMIN hiện có. Ghi kết quả PASS/FAIL ảnh đã che dữ liệu.

## 2. Tạo CSKH QA

1. Ở Admin, nhập email demo chưa trùng như `qa-support-01@example.invalid`, họ tên giả và mật khẩu thử riêng; chọn SUPPORT.
2. Tạo bằng UI, kiểm tra xuất hiện trong danh sách với SUPPORT (thao tác ghi 1 account QA được owner chủ động thực hiện).
3. Logout ADMIN. Login SUPPORT và mở `/staff/support`.

## 3. USER → SUPPORT

1. USER đã tạo từ trước mở `/support` bằng session riêng; chọn ticket đã gửi và đọc nội dung ban đầu.
2. SUPPORT đăng nhập, mở ticket, gửi câu trả lời CUSTOMER, kiểm tra trạng thái và người phụ trách.
3. USER refresh, thấy đúng phản hồi công khai của SUPPORT.
4. SUPPORT gửi thêm tin `INTERNAL` để ghi chú chẩn đoán; USER refresh và **không** thấy nội dung INTERNAL.

## 4. SUPPORT → ADMIN → USER

1. SUPPORT chọn ticket cần sửa mã nguồn, bấm `Chuyển Developer`; luồng mới ghi `escalated_to_role=ADMIN` và note INTERNAL.
2. ADMIN đăng nhập, xem ticket ở `/admin`, bấm ticket để vào `/staff/support?ticket_id=...`.
3. ADMIN kiểm tra note, cập nhật `FIX_IN_PROGRESS` rồi `FIX_READY` hoặc trạng thái phù hợp, gửi tin `CUSTOMER` trực tiếp cho USER khi cần.
4. SUPPORT refresh, thấy phản hồi công khai của ADMIN và note nội bộ; USER chỉ thấy public reply từ SUPPORT/ADMIN, không thấy note.
5. USER khác không xem được ticket; Guest không vào endpoints `/api/support/tickets` hay `/admin`; SUPPORT không cấp quyền user.

## 5. Kết quả kỳ vọng

- Form tạo tài khoản và API không nhận tạo mới TECHNICIAN/EDITOR/PUBLISHER/VIEWER hoặc gán vai trò lịch sử.
- Danh bạ SUPPORT chỉ có SUPPORT và ADMIN, chuyển cấp mới tới ADMIN; tài khoản/dữ liệu TECHNICIAN cũ không bị xóa.
- Ticket/messages/status được duy trì đúng trên QA PostgreSQL, cùng ID qua các lần reload; không bị lộ tin INTERNAL cho USER.
- ADMIN có thể trực tiếp reply public, nhưng quy trình ưu tiên CSKH tiếp nhận trước.

**Không xác nhận PASS live khi chỉ có unittest hoặc server trả 200.** Lưu thời điểm, phiên bản Git, ảnh đã che thông tin và bước tái hiện; tiếp tục QA-08 / QA-27 / QA-30 sau khi owner kiểm chứng.
