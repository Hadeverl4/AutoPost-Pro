# AutoPost Pro — UI UX Pro Max × Impeccable Audit
Ngày: 2026-10-30
Phạm vi: Source Windows Native WebView2 HTML/CSS/JS + trang USER/SUPPORT/ADMIN. Không ghi ticket/tài khoản thật, không bật worker.

## Phương pháp và xuất xứ
- **UI UX Pro Max**: đọc `.claude/skills/ui-ux-pro-max/SKILL.md` và `references/quick-reference.md` từ https://github.com/nextlevelbuilder/ui-ux-pro-max-skill . Áp dụng thứ tự ưu tiên Accessibility → Interaction → Performance → Layout → Typography → Forms/Navigation, không thay nhận diện AutoPost Pro.
- **Impeccable**: đọc `.agents/skills/impeccable/SKILL.md`, `skill/reference/{audit,critique,distill,harden,adapt,craft-floor}.md` từ https://github.com/pbakaus/impeccable . Áp dụng workflow critique/audit → distill/harden → adapt → polish.
- Các bài kiểm thử dùng **HTML/CSS thật** qua Chromium headless + API/bridge giả. Đây là **áp dụng playbook gốc**, chưa cài skill engine, chưa chạy `impeccable detect` binary/installation hook, chưa quét CDP trực tiếp WebView2. Không gắn nhãn kết quả detector chính thức.

## Bằng chứng QA trực tiếp trong lượt này
- 12 trường hợp 3 vai trò (USER, SUPPORT, ADMIN) × 320/390/768/1280 px: không lỗi JS, không có control tràn viewport trong test. Các input visible trong khu vực vai trò được kiểm tra nhãn.
- Kiểm thử UI CSKH USER/SUPPORT/ADMIN giả lập: PASS, gồm mở/đọc ticket, tạo phản hồi với fake bridge, xem chẩn đoán/opt-out, focus Tab/Shift+Tab và xác nhận dọn sạch nội dung khi đổi phiên.
- Kiểm thử chuyển màn ADMIN, bảo toàn bản nháp màn chính, quyền truy cập và đăng nhập Native: PASS.
- Các phép đo con checkbox 18×18 px trước sửa cần phân biệt **kích thước hình vẽ** với **vùng nhấn qua label**; không tự tuyên bố WCAG thất bại khi label mở rộng vẫn nhấn được.
- Unit test backend/Local dialog và syntax JS thực hiện cuối lượt; xem kết quả trong handoff để kết luận.

## Phát hiện / ưu tiên

| Mức | Nhóm | Phát hiện, ảnh hưởng | Trạng thái |
|---|---|---|---|
| P1 | Security UX / harden | `web/native_support_portal.js` cũ giữ `selected`, tiêu đề, tin nhắn và `diagnostic_context` sau đổi phiên; người đăng nhập sau có thể thấy dữ liệu cũ khi giao diện mở lại trước khi fetch. | **ĐÃ SỬA** — reset DOM, danh sách, badge, ticket, diagnostics và hủy thế hệ request khi phiên thay đổi. |
| P1 | A11y / UX Pro Max | Dialog CSKH có `aria-modal=true` nhưng không khóa Tab; bàn phím có thể chuyển focus ra phía màn ứng dụng. | **ĐÃ SỬA** — vòng Tab/Shift+Tab, Esc và phục hồi focus khi đóng; smoke PASS. |
| P1 | Hardening / staff assignment | Nếu API `/api/support/staff` thất bại, code hiện bỏ qua lỗi và tạo select chỉ có “Chưa phân công”. Khi ticket đã được phân công, thao tác “Lưu phân công” có nguy cơ gỡ người phụ trách ngoài ý muốn. | **CHƯA SỬA XONG** — cần fail-closed chức năng phân công khi staff lookup lỗi, giữ giá trị cũ và thêm test cho 503/timeout. Không test mutation thật. |
| P2 | Touch / responsive | Checkbox chẩn đoán/note có ô hiển thị nhỏ. | **ĐÃ CẢI THIỆN** — 22px visual, label đích 44px, focus ring thống nhất; xác minh thêm bằng touch thật trước phát hành. |
| P2 | Feedback / clarify | `native_support_portal.js` hiện dùng trạng thái màu thành công cả khi hiển thị “Đang tải…”; không phân biệt neutral/loading với success. | Cần đổi thành neutral/loading/success/error theo semantic. |
| P2 | Theming / polish | Styles có token chuẩn nhưng một số trang ADMIN/CSKH dùng màu hard-coded cục bộ; nguy cơ drift khi thay theme và khó kiểm thử contrast. | Cần chuẩn hóa token và đo tỷ lệ tương phản trên WebView2 thực tế. |
| P2 | Performance / optimize | Cấu trúc `style.css` và nhiều script page lớn; audit chưa có timing thực (INP/CPU/paint), không đủ bằng chứng để nói đang chậm. | Đề xuất budget asset, long-list paging và timeline profiling; chưa sửa tùy tiện. |
| P3 | Distill | Legacy Local UI và asset một trang ADMIN standalone trước đây còn trong source để tương thích; có thể gây nhầm lẫn khi bảo trì. | Giữ nguyên cho đến khi xác định dependency/coverage, không xóa thiếu bằng chứng. |

## Đánh giá theo Impeccable (sơ bộ, không phải detector)
- Accessibility: 2/4 — đã có nhãn và focus nền tảng, cần kiểm tra modal và contrast trên WebView2 thật.
- Performance: 2/4 — chưa có telemetry thực và còn đường tải asset cần đo.
- Theming: 2/4 — có tokens nhưng còn màu trực tiếp.
- Responsive: 3/4 — 12/12 bài kiểm tra layout pass, còn điều kiện text zoom/touch vật lý.
- Implementation integrity: 2/4 — flow tài khoản tốt lên nhưng còn hardening khi backend lỗi.
- Tổng **11/20, mức sơ bộ**, không phải điểm máy quét Impeccable và không đồng nghĩa release-ready.

## Điều không kiểm chứng
- Chưa chạy CLI `impeccable detect` hoặc engine binary, để tránh cài hook / binary chưa được rà soát lên máy của user.
- Chưa thử thật màn hình bằng bàn phím trong Windows WebView2, không có máy cảm ứng thật; Chromium dùng mocked backend.
- Không khẳng định bất kỳ thay đổi quyền hay ticket trên Hyperix Server.
- Chưa đo WCAG contrast tự động đầy đủ, hiệu năng real-world, zoom 200%, leak RAM khi mở đóng trang nhiều lần.

## Khuyến nghị phát hành
1. **P1:** fail-closed trên trường hợp không tải được danh sách nhân viên; test timeout/503 và phiếu đã phân công.
2. **P2:** phân loại loading/success/error đúng semantic, chuẩn hóa theme tokens, kiểm tra contrast & zoom.
3. **P2:** chạy visual & keyboard UAT WebView2 bằng QA account, sau đó mới cân nhắc build EXE.
4. **P3:** dùng `impeccable detect` trong sandbox riêng sau khi xác minh binary và tác động installer, không bật hooks trên máy chính mặc định.
