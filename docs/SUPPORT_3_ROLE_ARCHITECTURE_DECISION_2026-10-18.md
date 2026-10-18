# AutoPost Pro — Chốt kiến trúc hỗ trợ 3 vai trò (18/10/2026)

## Quyết định sản phẩm

Chủ project đã chốt **USER — SUPPORT (CSKH) — ADMIN (Developer)**. Đây là ba vai trò nghiệp vụ **đang cấp mới** cho Support Center. Ứng dụng desktop vẫn theo định hướng desktop-first/local-first: công cụ AI, video, cấu hình, lịch đăng của bản tương thích có thể sử dụng theo chế độ Guest; tài khoản dành cho luồng báo lỗi/hỗ trợ là tùy chọn trong trải nghiệm sử dụng cuối.

- **USER:** gửi ticket, xem ticket của chính mình, chat công khai, đóng ticket của chính mình; không đọc ghi chú nội bộ và không vào Admin/CSKH.
- **SUPPORT:** tiếp nhận và phân loại, hướng dẫn lỗi đơn giản, trả lời công khai, lưu ghi chú nội bộ, giao việc cho SUPPORT/ADMIN và chuyển sự cố kỹ thuật lên ADMIN.
- **ADMIN = Developer:** xem và xử lý sự cố chuyển cấp, cập nhật trạng thái kỹ thuật, xem các trao đổi giữa CSKH và USER; được phép **trả lời USER trực tiếp** và lưu ghi chú INTERNAL khi cần; quản lý nhân viên và quyền hỗ trợ. Quy trình mặc định: USER → SUPPORT → ADMIN (khi cần) → SUPPORT → USER.

## Cách triển khai tương thích trong mã nguồn hiện tại

- Endpoint tạo tài khoản từ admin portal và cập nhật role chỉ chấp nhận ba tên `USER`, `SUPPORT`, `ADMIN`; giao diện loại role TECHNICIAN ra khỏi thao tác tạo mới.
- Support Center trả về danh bạ làm việc SUPPORT và ADMIN; chuyển cấp mới chỉ cho phép `target_role=ADMIN` và người nhận phải là ADMIN.
- Trang ADMIN liên kết tới `/staff/support?ticket_id=...` để Developer mở, xem và trả lời ticket. Trang `/staff/support` hỗ trợ cả SUPPORT lẫn ADMIN đã xác thực; công khai `CUSTOMER` hiển thị với USER, `INTERNAL` chỉ dành cho nhân viên/Developer.
- Các role lịch sử `TECHNICIAN`, `EDITOR`, `PUBLISHER`, `VIEWER`, quyền RBAC, các bản ghi PostgreSQL và đường dẫn dành cho tài khoản đã tồn tại **không bị xóa/migration/đổi role tự động**. TECHNICIAN cũ không được cấp mới và không còn nằm trong danh bạ/luồng chuyển cấp mới. Giai đoạn chuyển đổi hoàn chỉnh cho user cũ là việc riêng cần backup, inventory và xác nhận sau.
- Không sửa `.env`, Alembic hay database thật, không tắt/bật publishing, không sửa cờ xác thực của bản QA. QA localhost:8001 vẫn có Auth enforced và xuất bản OFF.

## Traceability với tài liệu Tú

Bản đối chiếu `docs/KLCN_TU_SUPPORT_DESIGN_CROSSWALK_2026-10-18.md` được lập từ tài liệu `Phan_tich_thiet_ke_AutoPost (1).docx`, ghi ba tác nhân Khách hàng / CSKH / Admin và luồng chuyển cấp CSKH → Admin → CSKH. Kiến trúc chốt nay trùng ba tác nhân nghiệp vụ, diễn giải Admin là Developer thay vì có role TECHNICIAN riêng. Nhưng **không tuyên bố đã triển khai 100%**: yêu cầu khung chat nổi, FAQ Template Excel, unread badge/reopen và một số use case vẫn khác hoặc chưa được xác nhận. Bản Word gốc của Tú chưa được chỉnh và cần Tú/GVHD đồng ý nếu thuộc tài liệu nộp chính thức.

Trong khóa luận chính `CNTT-KLCN166`, trọng tâm vẫn là AI → review → schedule → publishing monitoring; Support Center là extension giúp gửi lỗi và triage, không được thay thế nội dung chính của báo cáo.

## Triển khai sản phẩm phân phối trong tương lai

QA PostgreSQL ở `127.0.0.1` chỉ chứng minh chức năng trên máy dev. Để gửi ticket từ nhiều máy người dùng đến developer, sẽ cần dịch vụ nhận support trực tuyến/tài khoản tập trung (hoặc cơ chế gửi email được kiểm soát), kết nối TLS và cơ chế đồng ý gửi log. Hiện chưa triển khai sản phẩm phân phối đa máy, không được xem là PASS của live support server.

## Kiểm thử cần duy trì

1. Guest sử dụng công cụ desktop tương thích; Auth QA tiếp tục bảo vệ ticket.
2. ADMIN tạo SUPPORT, chỉ cấp mới USER/SUPPORT/ADMIN, không thể gán TECHNICIAN/legacy role qua API tạo mới.
3. USER không thể xem ticket người khác hay INTERNAL.
4. SUPPORT được chuyển `target_role=ADMIN` nhưng không được chuyển sang TECHNICIAN; ADMIN có thể sửa trạng thái kỹ thuật và phản hồi CUSTOMER trực tiếp.
5. SUPPORT tiếp tục thấy public reply của ADMIN; các notes INTERNAL giữa ADMIN/SUPPORT không hiện ở USER.
6. Ticket đang lưu, người dùng và role cũ trong QA/production **không bị động chạm**; E2E PostgreSQL vẫn cần owner kiểm chứng ở browser riêng.

**Phân loại bằng chứng:** mã nguồn + SQLite API fixture PASS là kiểm thử tự động; owner chưa thực hiện live 3-role E2E trên `autopost_klcn_qa`. Không đánh đồng hai nguồn bằng chứng.
