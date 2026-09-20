# AutoPost Pro - Test Build Workflow

Mục tiêu của Test Build là tạo một file EXE có thể gửi cho thành viên QA mà **không yêu cầu họ cài Python, pip, virtual environment hoặc requirements của project**.

Đây là baseline QA build trong giai đoạn phát triển, chưa phải installer release cuối cùng.

## 1. Ba tầng môi trường

~~~text
DEV
source + .venv
→ lập trình / debug / regression test

TEST BUILD
single-file AutoPost-Pro-Test-<git-sha>.exe
→ Sơn / thành viên nhóm / QA

RELEASE
AutoPost-Pro-Setup.exe
→ làm sau khi kiến trúc ổn định hơn
~~~

## 2. Build environment

Runtime source dùng .venv. PyInstaller/build tooling dùng môi trường riêng .build-venv.

Không cài PyInstaller vào .venv runtime để tránh làm lệch requirements.lock.txt.

Chuẩn bị build environment một lần:

~~~bat
Setup_Build_Environment.bat
~~~

Script sẽ:
- yêu cầu .venv đã tồn tại;
- tạo .build-venv;
- cài đúng requirements.lock.txt;
- cài requirements-build.txt;
- chạy pip check.

## 3. Tạo Test Build

Chạy:

~~~bat
Build_Test_EXE.bat
~~~

Pipeline hiện có 6 gate:

1. full regression test;
2. compile + source import smoke;
3. PyInstaller single-file build;
4. frozen import/resource smoke trên chính EXE;
5. frozen HTTP startup smoke:
   - khởi động EXE trên cổng test tạm;
   - không tự mở browser;
   - kiểm tra /api/runtime-info;
   - kiểm tra dashboard / trả HTML;
   - kiểm tra `/login` trả HTML để xác nhận Login/Register resource được bundle;
   - tự dừng process;
6. tạo SHA-256 và báo kích thước artifact.

Nếu một gate fail, build không được coi là bản QA hợp lệ.

Trong lúc sửa packaging có thể đặt AUTOPOST_SKIP_TESTS=1 để lặp build nhanh hơn **chỉ sau khi full regression vừa được chạy sạch**. Trước khi commit/release checkpoint vẫn phải chạy lại full suite.

## 4. Artifact

Artifact nằm tại:

~~~text
artifacts\test\AutoPost-Pro-Test-<git-sha>.exe
~~~

Nếu working tree đang có thay đổi chưa commit:

~~~text
AutoPost-Pro-Test-<git-sha>-dirty.exe
~~~

Pipeline đồng thời tạo file .sha256.txt cạnh EXE.

artifacts/ được gitignore; binary build không commit vào source repo.

## 5. Tester cần gì?

### Không cần

Tester **không cần**:
- Python;
- pip;
- .venv;
- source code;
- requirements.txt;
- PyInstaller.

Python interpreter và Python packages cần thiết được đóng gói trong EXE.

### Hiện vẫn cần bên ngoài

Baseline Test Build đầu tiên **chưa bundle**:
- Google Chrome — cần cho Browser Automation vì engine hiện dùng channel="chrome";
- PostgreSQL Server — chỉ cần khi muốn test đầy đủ Login/RBAC/Support Center/persistent Schedule/PublishTask;
- Gemini API key — mỗi tester dùng key riêng;
- login YouTube/TikTok/Meta/X/Threads — mỗi tester tự đăng nhập profile riêng.

Do đó baseline EXE hiện phù hợp nhất cho:
- dashboard;
- Excel/video workflow;
- Gemini sau khi cấu hình key;
- Quality Analysis;
- compatibility-mode flow;
- Guest dashboard + Login/Register UI (không cần DB để render trang);
- legacy Browser Automation trên máy có Chrome;
- kiểm thử packaging/startup độc lập với Python environment.

Support ticket/chat thật vẫn cần PostgreSQL vì `support_tickets` và `support_messages` là dữ liệu persistent. Guest không bị bắt đăng nhập để dùng legacy tool khi `GUEST_TOOL_ACCESS_ENABLED=true`.

Full persistent/RBAC QA qua một EXE hoàn toàn self-contained vẫn là milestone tiếp theo của packaging; không được mô tả baseline này như đã bundle PostgreSQL/Chrome.

## 6. Dữ liệu writable của EXE

Source mode vẫn dùng repo root như trước.

Frozen EXE tách resource read-only khỏi user data:

~~~text
PyInstaller temp bundle
├─ web\
├─ migrations\
├─ alembic.ini
├─ .env.example
└─ danh_sach_video.xlsx (template)

%LOCALAPPDATA%\AutoPostPro\
├─ .env
├─ danh_sach_video.xlsx
├─ uploads\
├─ logs\
├─ screenshots\
├─ core\
│  ├─ ai_settings.json
│  ├─ telegram_settings.json
│  ├─ profile_names.json
│  ├─ profile_platform_settings.json
│  ├─ locator_memory.json
│  └─ error_logs.json
└─ browser_profile*
~~~

Lần đầu EXE chạy:
- tự tạo %LOCALAPPDATA%\AutoPostPro;
- tự tạo .env local với session secret ngẫu nhiên;
- copy workbook mẫu nếu chưa có;
- không ghi settings/profile vào thư mục tạm _MEIPASS.

Có thể override data root cho smoke/testing bằng AUTOPOST_DATA_DIR.

## 7. Secrets và profile

Không bundle vào EXE:
- .env thật của developer;
- Gemini key;
- cookies;
- browser profile của Phong;
- platform credentials;
- PostgreSQL admin password.

Mỗi tester có app-data/profile riêng.

## 8. Safety

Test Build không tự bật real durable publishing.

Default local .env vẫn giữ:

~~~text
AUTH_ENFORCE=false
GUEST_TOOL_ACCESS_ENABLED=true
PUBLISH_RUNTIME_ENABLED=false
PUBLISH_EXECUTION_ENABLED=false
~~~

Browser Automation cũ chỉ chạy khi tester chủ động thao tác flow tương ứng.

CAPTCHA/2FA không được bypass.

## 9. Roadmap packaging

Baseline hiện tại:

~~~text
single EXE + Python/runtime bundled
~~~

Các bước sau có thể nghiên cứu:
1. First-run setup wizard;
2. session/account health;
3. DB bootstrap trực tiếp từ app;
4. portable/private PostgreSQL hoặc giải pháp persistence đóng gói phù hợp;
5. browser runtime riêng nếu cần loại dependency Chrome;
6. windowed build, app icon, version metadata;
7. code signing;
8. installer/update flow.

Mục tiêu cuối là trải nghiệm tương tự Hyperix:

~~~text
download
→ chạy/cài
→ first-run setup
→ test/use
~~~

mà người dùng cuối không cần hiểu Python environment.
