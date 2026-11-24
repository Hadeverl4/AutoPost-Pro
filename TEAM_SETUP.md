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

## Build app Windows từ một bản clone mới

Sau khi chạy setup, chạy các lệnh sau từ thư mục repo. Các lệnh tải lại detector nhận diện ngôn ngữ đã ghim revision và đóng gói bản QA cục bộ.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt -r requirements-native.txt
.\.venv\Scripts\python.exe tools/prepare_stt_language_model.py
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm AutoPost_Pro_Native_QA.spec
```

EXE nằm tại `dist/AutoPost_Pro_Native_QA.exe`. Bản build dùng workbook mẫu `packaging/danh_sach_video.xlsx`. Khi chạy từ source lần đầu, app cũng tạo workbook làm việc từ mẫu nếu chưa có.

Qwen được tải từ Settings. Model Whisper GGML dùng để chép lời được chọn theo hướng dẫn [Local STT](docs/LOCAL_STT.md). Hai máy có thể dùng cùng source nhưng tự quản lý dữ liệu người dùng: video, workbook làm việc, prompt/lịch riêng, phiên đăng nhập, khóa API và dữ liệu PostgreSQL. Khi chuyển máy, sao lưu phần dữ liệu cần giữ theo quy trình riêng và đăng nhập lại các nền tảng.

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
- `GUEST_TOOL_ACCESS_ENABLED=true`;
- `PUBLISH_RUNTIME_ENABLED=false`;
- `PUBLISH_EXECUTION_ENABLED=false`.

Vì vậy app có thể khởi động ở compatibility mode khi máy chưa provision PostgreSQL.

Các chức năng persistent mới như User/RBAC, Support Center, Product/Content persistence, Schedule, PublishTask và Worker cần PostgreSQL được provision và migration:

```
python -m alembic upgrade head
```

Để kiểm thử đầy đủ phần persistent/RBAC trên máy thành viên:

1. Cài PostgreSQL Server và nhớ mật khẩu tài khoản quản trị `postgres`.
2. Chạy `Setup_Database.bat`.
3. Script sẽ:
   - kiểm tra PostgreSQL có reachable hay không;
   - nếu cần, hỏi mật khẩu quản trị PostgreSQL tại thời điểm setup nhưng **không lưu mật khẩu này**;
   - tạo/cập nhật role riêng `autopost` và database `autopost_pro`;
   - sinh mật khẩu database ứng dụng ngẫu nhiên và chỉ lưu trong `.env` local đã gitignore;
   - chạy `alembic upgrade head`;
   - xác minh revision hiện tại đúng migration head;
   - seed RBAC;
   - yêu cầu tạo tài khoản `ADMIN` AutoPost đầu tiên; password được hash bằng Argon2 trong database và không ghi plaintext vào `.env`;
   - sau khi toàn bộ bước trên thành công mới bật `AUTH_ENFORCE=true` và `PUBLISH_RUNTIME_ENABLED=true`;
   - luôn giữ `PUBLISH_EXECUTION_ENABLED=false` để không tự đăng bài thật chỉ vì vừa setup database.

Sau đó chạy lại `Start_AutoPost.bat`. Preflight sẽ kiểm tra cả kết nối PostgreSQL **và migration revision** trước khi cho app khởi động.

Nếu PostgreSQL chưa được cài/chưa chạy, `Setup_Database.bat` dừng ở blocker và không sửa `.env`.

Có thể kiểm tra database mà không thay đổi gì bằng:

```bat
set AUTOPOST_DB_CHECK_ONLY=1
Setup_Database.bat
```

Khi chưa chạy Database Setup, thành viên vẫn có thể dùng compatibility mode để test UI/AI/legacy automation. Không bật real publishing execution trước khi database và platform session đã sẵn sàng.

### Guest va Support Center

- Guest mac dinh van mo dashboard `/` va cac legacy tool API, nen user thuong khong bi bat dang nhap.
- Nut `Dang nhap / Ho tro` tren dashboard la tuy chon.
- Public registration chi tao role `USER`.
- `USER` co portal `/support` de tao ticket/chat CSKH.
- `SUPPORT`, `TECHNICIAN`, `ADMIN` co giao dien rieng va can PostgreSQL/RBAC.
- CSKH/Ky thuat vien do Admin tao; khong chia se tai khoan nhan su giua cac thanh vien.
- Chat/ticket la persistent data, vi vay compatibility mode khong co PostgreSQL chi dung Guest tool; khong duoc hieu la Support Center da co persistence khi database chua san sang.

## 6. Hai mức kiểm thử cho thành viên

### Compatibility test

```text
Setup_AutoPost.bat
→ Start_AutoPost.bat
```

Phù hợp để test UI, Excel, AI, Quality Analysis và browser automation cũ.

### Full persistent test

```text
Setup_AutoPost.bat
→ cài PostgreSQL Server
→ Setup_Database.bat
→ Start_AutoPost.bat
```

Phù hợp để test thêm Login/RBAC, persistent Product/Content, Schedule, PublishTask, worker state/retry/recovery và các API mới.

## 7. Khởi động những lần sau

Chỉ chạy:

```
Start_AutoPost.bat
```

Script Start luôn dùng `.venv` của project và chạy preflight trước khi mở app. Nó không còn phụ thuộc đường dẫn Python trên máy của người phát triển ban đầu.

Để chỉ kiểm tra Start/preflight mà không mở server (dùng cho kiểm thử setup), có thể đặt `AUTOPOST_START_CHECK_ONLY=1` trước khi gọi script.

## 8. Ý nghĩa trạng thái preflight

- `[BLOCKERS]`: app không nên Start; chạy lại setup hoặc sửa cấu hình được nêu.
- `[WARNINGS]`: app vẫn Start được nhưng một nhóm chức năng chưa dùng được, ví dụ chưa có Chrome/Gemini/browser profile.
- `[INFO]`: trạng thái an toàn/khả dụng hiện tại.

Quy trình này là baseline dành cho source code trong giai đoạn phát triển. Installer `.exe` cuối khóa sẽ tái sử dụng cùng các nguyên tắc preflight nhưng đóng gói runtime/dependency để người dùng cuối không phải cài Python thủ công.
