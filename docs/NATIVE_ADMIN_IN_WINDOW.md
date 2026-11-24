# AutoPost Pro — Màn hình ADMIN trong cùng cửa sổ Native

Cập nhật: 2026-10-30
Trạng thái: Đã triển khai vào source Windows, đã kiểm thử UI giả lập; **chưa kiểm thử thao tác thật trên WebView2 của người dùng**. Chưa rebuild EXE.

## Trải nghiệm
- Sau khi đăng nhập ADMIN, góc phải ứng dụng hiển thị vai trò ADMIN như trước.
- Nhấn **Quản trị** trên header để chuyển toàn bộ vùng nội dung sang trang quản trị chuyên biệt **bên trong chính cửa sổ AutoPost Pro**. Hộp thoại tài khoản chỉ có hồ sơ và nút Đăng xuất khi đã đăng nhập; không còn nút quản trị trùng lặp. Không tạo thêm cửa sổ WebView2, không mở browser, không thay địa chỉ trang chính.
- Trang quản trị có tiêu đề riêng, thống kê, tài khoản/phân quyền, tạo tài khoản, ticket và chi tiết ticket kèm thông tin chẩn đoán. Khi nhấn **Đóng quản trị · Về ứng dụng**, nội dung video được hiển thị lại với state JavaScript, ô nhập và tab nguyên vẹn.
- ADMIN screen là một vùng `#native-admin-screen` riêng, fixed full-viewport, không phải popup/modal. Khi chuyển màn hình, `.container`/nền chính được ẩn khỏi viewport, không bị tháo khỏi DOM. Không có reload trang chính.
- Nội dung ADMIN HTML chỉ được nạp một lần từ endpoint nội bộ `GET /native-admin`, được phân tích và chèn phần `.admin-workspace` vào một screen container không chứa scripts động. CSS `native_admin_standalone.css` được dùng cho giao diện quản trị.
- Chuyển ADMIN/ứng dụng nhiều lần sẽ dùng lại DOM screen đã nạp, nhưng làm mới dữ liệu server mỗi lần.
- Khi vào ADMIN, khóa scrollbar gốc từ thẻ `html` (bình thường luôn có gutter dự trữ) và giữ **chỉ một scrollbar của màn ADMIN**. Khi trở về video, scrollbar và vị trí cuộn cũ của ứng dụng được khôi phục, không reload DOM. Kiểm thử `tests/native_admin_scroll_smoke.py` PASS trên 5 độ rộng.
- Sau khi đăng xuất/chuyển tài khoản, ADMIN screen bị ẩn và dữ liệu account/ticket đã hiển thị được làm sạch; đăng nhập lại ADMIN phải xác minh session mới.

## Bảo mật
- Nút Quản trị chỉ xuất hiện với tài khoản đăng nhập tập trung có vai trò ADMIN.
- Mỗi lần mở, Native JavaScript xác minh phiên hiện tại lại qua `central_accounts_status()`; quyền quản trị của các API được Python xác minh từ server và backend Ubuntu kiểm soát. Không chuyển quyền thành phiên Local.
- HTML template chỉ có cấu trúc tĩnh, không chứa dữ liệu của ADMIN khi tải; route chỉ xuất hiện trong chế độ Native opt-in.
- Bỏ hẳn đường mở WebView2 child window và class NativeAdminWindowBridge; chỉ còn một OS window do NativeShell sở hữu.
- Có kiểm tra quyền khi đọc/ghi ticket và quản lý người dùng. Không thao tác ghi trong test.

## Kiểm thử
- tests/native_admin_ui_smoke.py mô phỏng một WebView duy nhất: ADMIN mở/đóng/đổi màn hình hai lần, không reload URL, bảo toàn input bản nháp, đọc ticket; USER và SUPPORT bị chặn, ADMIN hết hạn bị từ chối; đăng xuất cập nhật lại nhãn.
- tests/test_native_admin_window.py đảm bảo không còn API mở cửa sổ thứ hai, kiểm tra endpoint template chỉ trong Native.
- Các test Python auth/CSKH/Native và UI smoke regression được chạy lại trước khi bàn giao; chưa dùng mật khẩu thật hay thay đổi database trên Ubuntu.

## Cách kiểm tra trực tiếp
1. Đóng cửa sổ Native Preview cũ. Từ thư mục repo, chạy `tools\start_native_central_preview.bat`.
2. Đăng nhập ADMIN; nhấn **Quản trị**: **chính cửa sổ hiện tại** chuyển sang trang quản trị toàn màn hình.
3. Nhấn **Đóng quản trị · Về ứng dụng**: màn hình video trước đó hiện lại, không mất trạng thái.
4. Nhấn lần nữa để kiểm tra; chỉ xem danh sách 3 tài khoản, chưa cần chỉnh sửa dữ liệu thật.

Các dịch vụ Hyperix Server, Cloudflare và database Ubuntu không bị thay đổi.
