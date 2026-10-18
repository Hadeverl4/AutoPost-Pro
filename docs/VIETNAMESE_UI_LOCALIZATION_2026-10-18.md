# Việt hóa giao diện AutoPost Pro — 2026-10-18

## Mục tiêu
Chuẩn hóa văn bản giao diện AutoPost Pro sang tiếng Việt, đặc biệt bảng giám sát xuất bản phía dưới danh sách video, đồng thời không thay đổi hành vi của hệ thống.

## Phạm vi đã triển khai
- Sáu trang: dashboard (`web/index.html`), đăng nhập/đăng ký, quản trị, khách hàng hỗ trợ, nhân viên CSKH và kỹ thuật viên.
- Các thông báo/nút điều khiển trong `web/script.js`, `web/admin_portal.js`, `web/support_portal.js`.
- Từ điển `web/vi_locale.js` cho vai trò, trạng thái, nhóm lỗi, nhãn bằng chứng và một số lỗi API thông dụng.
- Các giá trị bộ lọc gửi lên API và trạng thái database **không thay đổi**. Chỉ nhãn hiển thị được dịch.
- Kiểm tra resource `vi_locale.js` trong frozen-smoke `main.py`; bản PyInstaller gom toàn bộ thư mục `web`.
- Kiểm thử cấu trúc giao diện và từ điển trong `tests/test_vietnamese_ui.py`, cập nhật kiểm thử contract cũ theo nhãn mới.

## Ý nghĩa bảng giám sát
Đây là dashboard chỉ đọc trạng thái tài khoản mạng xã hội, lịch đăng, tác vụ xuất bản, nhóm lỗi, chỉ số thử đăng và bộ xử lý nền từ backend/cơ sở dữ liệu. Khi `ĐÃ DỪNG · TẮT ĐĂNG BÀI`, bộ xử lý không được phép thực thi đăng bài; con số 0 không có nghĩa là mất video trong danh sách quét cục bộ.

## Giới hạn và an toàn
- Không đổi route, payload, enum, cơ sở dữ liệu, Alembic, `.env`, service hoặc trạng thái publishing. Không khởi chạy luồng đăng bài.
- Tên riêng YouTube, TikTok, Gemini, PostgreSQL, API, mã ID, tên file video và mã lỗi phục vụ chẩn đoán vẫn giữ nguyên.
- Phản hồi tự do từ dịch vụ ngoài và một số lỗi backend không có từ điển sẽ giữ nguyên để tránh dịch sai thông tin kỹ thuật. Vì vậy phạm vi Việt hóa giao diện chính đã hoàn tất, **không khẳng định mọi thông báo không xác định từ bên thứ ba đều được dịch 100%**.
- Chưa coi thay đổi này là bằng chứng E2E DB-backed Auth/Support/Publishing; QA đó vẫn cần xác minh riêng trên database QA cô lập.

## Xác minh
- `node --check web/vi_locale.js web/script.js web/support_portal.js web/admin_portal.js` (thực thi kiểm tra cho từng file).
- `python -m unittest tests.test_vietnamese_ui tests.test_publishing_dashboard_ui tests.test_support_ui_contract tests.test_test_build_packaging`.
- `python -m unittest discover -s tests -q` (toàn bộ suite không dùng nền tảng đăng thật).
- `git diff --check` và kiểm tra `GET /static/vi_locale.js` trả HTTP 200 với máy chủ đang chạy.

Nguyên tắc: lưu thay đổi qua git, không sửa dữ liệu hay cấu hình triển khai.
