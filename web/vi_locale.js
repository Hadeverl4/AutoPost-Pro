/* Các nhãn chỉ phục vụ hiển thị; mã API, DB, quyền và trạng thái không thay đổi. */
(() => {
    "use strict";
    const labels = Object.freeze({
        ADMIN: "Quản trị viên", SUPPORT: "Nhân viên CSKH", TECHNICIAN: "Kỹ thuật viên",
        USER: "Người dùng", EDITOR: "Biên tập viên", PUBLISHER: "Nhân viên xuất bản", VIEWER: "Chỉ xem",
        OPEN: "Mới tiếp nhận", IN_PROGRESS: "Đang xử lý", WAITING_USER: "Chờ người dùng",
        ESCALATED: "Đã chuyển cấp", FIX_IN_PROGRESS: "Đang khắc phục", FIX_READY: "Đã sửa xong",
        VERIFYING: "Đang xác minh", RESOLVED: "Đã giải quyết", CLOSED: "Đã đóng",
        ACTIVE: "Đang hoạt động", DISABLED: "Đã vô hiệu hóa", ENABLED: "Đã bật",
        PENDING: "Đang chờ", DRAFT: "Bản nháp", QUEUED: "Trong hàng đợi",
        SCHEDULED: "Đã lên lịch", PROCESSING: "Đang xử lý", RETRYING: "Đang thử lại",
        PUBLISHED: "Đã xuất bản", FAILED: "Thất bại", CANCELED: "Đã hủy",
        CANCELLED: "Đã hủy", COMPLETED: "Hoàn tất", SUCCESS: "Thành công",
        BLOCKED: "Đang bị chặn", AUTH_REQUIRED: "Cần đăng nhập lại",
        USER_ACTION_REQUIRED: "Cần thao tác thủ công", UNKNOWN: "Chưa xác định",
        READY: "Sẵn sàng", NOT_READY: "Chưa sẵn sàng", NOT_CHECKED: "Chưa kiểm tra",
        AVAILABLE: "Khả dụng", MISSING: "Không tìm thấy",
        BROWSER_AUTOMATION: "Tự động qua trình duyệt", ASSISTED: "Có hỗ trợ",
        OFFICIAL_API: "API chính thức", MANUAL: "Thủ công", AUTO: "Tự động",
        LOW: "Thấp", NORMAL: "Bình thường", HIGH: "Cao", URGENT: "Khẩn cấp",
        CUSTOMER: "Khách hàng", INTERNAL: "Nội bộ",
        GENERAL_HELP: "Hỗ trợ sử dụng", ACCOUNT_SESSION: "Tài khoản / phiên đăng nhập",
        AI_GENERATION: "Tạo nội dung bằng AI", SCHEDULER: "Lên lịch", PUBLISHING: "Đăng bài",
        PLATFORM_UI_CHANGED: "Giao diện nền tảng thay đổi", SELECTOR_FAILURE: "Không tìm thấy thành phần giao diện",
        SYSTEM_LOGIC: "Xử lý hệ thống", PERFORMANCE: "Hiệu năng", OTHER: "Khác",
        SELECTOR_OR_UI_CONTRACT: "Lỗi bộ chọn / giao diện",
        NETWORK: "Lỗi kết nối mạng", NETWORK_ERROR: "Lỗi kết nối mạng",
        AUTH: "Lỗi xác thực", RATE_LIMIT: "Vượt giới hạn yêu cầu",
        PLATFORM_REJECTION: "Nền tảng từ chối", TIMEOUT: "Quá thời gian chờ",
        NONE: "Không có", OFF: "Đã tắt", ON: "Đã bật",
        GENERATED: "Đã tạo nội dung", VALIDATED: "Đã kiểm tra",
        NEEDS_REVIEW: "Cần xem xét", APPROVED: "Đã phê duyệt",
        PASS: "Đạt", RUNNING: "Đang chạy", STOPPED: "Đã dừng",
        USER_INTERVENTION: "Cần người dùng can thiệp",
        AUTHENTICATION: "Lỗi đăng nhập / xác thực",
        TRANSIENT: "Lỗi tạm thời",
    });
    const evidenceKeys = Object.freeze({
        failure_category: "Nhóm lỗi", matched_marker: "Dấu hiệu gây lỗi",
        url: "Đường dẫn", platform: "Nền tảng",
        publishing_mode: "Chế độ xuất bản", browser_opened: "Đã mở trình duyệt",
        network_accessed: "Đã truy cập mạng", login_verified: "Đã xác minh đăng nhập",
        profile_directory_present: "Có hồ sơ trình duyệt trên máy",
        readiness: "Mức độ sẵn sàng", error_code: "Mã lỗi",
        error_message: "Thông báo lỗi", started_at: "Bắt đầu",
        finished_at: "Kết thúc", verified_at: "Đã xác minh",
        published_at: "Đã xuất bản", attempt_number: "Lần thực hiện",
    });
    const messages = Object.freeze({
        "Invalid credentials.": "Email hoặc mật khẩu không đúng.",
        "Invalid email or password.": "Email hoặc mật khẩu không đúng.",
        "Account is disabled.": "Tài khoản đã bị vô hiệu hóa.",
        "Authentication required.": "Vui lòng đăng nhập.",
        "Permission denied.": "Bạn không có quyền thực hiện thao tác này.",
        "Forbidden.": "Bạn không có quyền truy cập.",
        "Support ticket is not accessible.": "Bạn không có quyền xem yêu cầu hỗ trợ này.",
        "Support ticket creation is not allowed.": "Bạn không có quyền tạo yêu cầu hỗ trợ.",
        "Support message is not allowed.": "Bạn không có quyền gửi tin nhắn.",
        "Unsupported support ticket category.": "Nhóm yêu cầu hỗ trợ không hợp lệ.",
        "Unsupported support ticket priority.": "Độ ưu tiên không hợp lệ.",
        "Unsupported support message visibility.": "Chế độ hiển thị tin nhắn không hợp lệ.",
        "A user with this email already exists.": "Email này đã được sử dụng.",
        "Unknown role.": "Vai trò không hợp lệ.",
        "Not authenticated": "Bạn chưa đăng nhập.",
        "Not Found": "Không tìm thấy nội dung yêu cầu.",
    });
    function label(value) {
        if (value === null || value === undefined || value === "") return "—";
        const raw = String(value);
        return Object.prototype.hasOwnProperty.call(labels, raw.toUpperCase())
            ? labels[raw.toUpperCase()] : raw;
    }
    function failureCategory(value) {
        if (String(value || "").toUpperCase() === "BROWSER_AUTOMATION") {
            return "Lỗi tự động hóa trình duyệt";
        }
        return label(value);
    }
    function message(value) {
        const raw = String(value ?? "");
        return Object.prototype.hasOwnProperty.call(messages, raw) ? messages[raw] : raw;
    }
    function field(key) {
        const raw = String(key ?? "");
        return Object.prototype.hasOwnProperty.call(evidenceKeys, raw) ? evidenceKeys[raw] : raw;
    }
    window.AutoPostVi = Object.freeze({ label, message, field, failureCategory });
})();
