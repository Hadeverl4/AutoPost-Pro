# AutoPost Pro - Team Setup

Mục tiêu của quy trình này là để một thành viên khác có thể clone repository trên máy Windows sạch và chạy AutoPost Pro mà không cần copy môi trường riêng từ máy phát triển.

## 1. Cài đặt lần đầu

Yêu cầu hệ thống:

- Windows 10/11.
- Python 3.9 - 3.12, khuyến nghị Python 3.11 x64.
- Kết nối Internet trong lần setup để pip tải dependency.
- Google Chrome nếu cần test Browser Automation.

Sau khi clone repository:

1. Chạy `Setup_AutoPost.bat`.
2. Script sẽ:
   - tìm Python phù hợp;
   - tạo `.venv` riêng trong project;
   - cập nhật pip/setuptools/wheel;
   - ưu tiên cài bộ dependency đã khóa trong `requirements.lock.txt` (đã được kiểm thử cùng repo); nếu file lock không tồn tại mới fallback về `requirements.txt`;
   - Playwright đã là dependency chính thức của project;
   - chạy `pip check`;
   - tạo `.env` local nếu chưa có;
   - sinh `AUTH_SESSION_SECRET` riêng cho máy đó;
   - tạo các thư mục runtime còn thiếu;
   - kiểm tra Chrome, Gemini key, browser profile và trạng thái database.
3. Nếu không còn mục `[BLOCKERS]`, chạy `Start_AutoPost.bat`.

## 2. Những gì KHÔNG được chia sẻ giữa các thành viên

Không copy các file/thư mục sau từ máy người khác:

- `.env`;
- `core/ai_settings.json`;
- `browser_profile/` hoặc `browser_profile_*/`;
- cookies/session đăng nhập;
- Gemini API key;
- credential/token nền tảng.

Các mục này đã được gitignore và phải được cấu hình riêng trên từng máy.

## 3. Gemini

Không có Gemini API key không chặn app khởi động.

Thành viên có thể mở dashboard trước, sau đó nhập API key riêng trong Settings. Chỉ phần AI generation sẽ chưa hoạt động cho tới khi có key hợp lệ.

## 4. Chrome và Browser Profile

AutoPost hiện dùng Playwright với `channel="chrome"`.

Nếu máy chưa có Google Chrome:

- dashboard vẫn có thể chạy;
- AI vẫn có thể chạy nếu có Gemini key;
- Browser Automation và Setup Profile chưa chạy được.

Sau khi có Chrome, mỗi thành viên phải tạo browser profile riêng và tự đăng nhập YouTube/TikTok/Meta/X/Threads. Không dùng profile của thành viên khác.

## 5. PostgreSQL

Mặc định file `.env` được tạo với:

- `AUTH_ENFORCE=false`;
- `PUBLISH_RUNTIME_ENABLED=false`;
- `PUBLISH_EXECUTION_ENABLED=false`.

Vì vậy app có thể khởi động ở compatibility mode khi máy chưa provision PostgreSQL.

Các chức năng persistent mới như User/RBAC, Product/Content persistence, Schedule, PublishTask và Worker cần PostgreSQL được provision và migration:

```
python -m alembic upgrade head
```

Khi nhóm bắt đầu kiểm thử đầy đủ phần persistent, database sẽ được setup như một bước riêng. Không bật publishing execution trước khi database và platform session đã sẵn sàng.

## 6. Khởi động những lần sau

Chỉ chạy:

```
Start_AutoPost.bat
```

Script Start luôn dùng `.venv` của project và chạy preflight trước khi mở app. Nó không còn phụ thuộc đường dẫn Python trên máy của người phát triển ban đầu.

Để chỉ kiểm tra Start/preflight mà không mở server (dùng cho kiểm thử setup), có thể đặt `AUTOPOST_START_CHECK_ONLY=1` trước khi gọi script.

## 7. Ý nghĩa trạng thái preflight

- `[BLOCKERS]`: app không nên Start; chạy lại setup hoặc sửa cấu hình được nêu.
- `[WARNINGS]`: app vẫn Start được nhưng một nhóm chức năng chưa dùng được, ví dụ chưa có Chrome/Gemini/browser profile.
- `[INFO]`: trạng thái an toàn/khả dụng hiện tại.

Quy trình này là baseline dành cho source code trong giai đoạn phát triển. Installer `.exe` cuối khóa sẽ tái sử dụng cùng các nguyên tắc preflight nhưng đóng gói runtime/dependency để người dùng cuối không phải cài Python thủ công.
