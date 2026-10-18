# AutoPost Pro — Practical QA Runbook before KLCN Defense

Ngày lập: 18/10/2026
Branch: klcn-refactor
Automated baseline: 196/196 PASS (18/10, 150.995s)
Tình trạng: hướng dẫn thực hành; chưa phải bằng chứng manual QA đã PASS.

## 1. Safety boundary

- Đây là kiểm thử AutoPost Pro trên máy dev Windows với input TEST, không dùng dữ liệu/tài khoản thật ngoài phạm vi được duyệt.
- Không bật PUBLISH_EXECUTION_ENABLED=true.
- **KHÔNG bấm nút "Tiến hành Bắt đầu Lên Lịch Toàn Bộ" trong legacy dashboard.** Nút Smart Batch legacy có thể kích hoạt automation thật; PUBLISH_EXECUTION_ENABLED=false không nhất thiết chặn toàn bộ legacy path.
- Không bấm "Đăng nhập Kênh", "Gửi thử" Telegram, runtime tick, dispatch-due hoặc hành động publish khi chưa đồng ý rõ ràng.
- Không gửi .env, API key, password, cookie, profile cho người khác. Không xóa database, profile, log hoặc thay đổi dịch vụ hệ thống để test.
- Đối với CAPTCHA/2FA: USER_ACTION_REQUIRED và dừng; tuyệt đối không bypass.

## 2. Bước 1: preflight trên máy

Mở PowerShell tại C:\Users\jony\Documents\Automation Project rồi chạy:

    git status -sb
    Test-Path .\.venv\Scripts\python.exe
    Test-Path .\.env
    Test-Path .\danh_sach_video.xlsx
    Get-Content .\.env | Where-Object { $_ -match '^(AUTH_ENFORCE|GUEST_TOOL_ACCESS_ENABLED|PUBLISH_RUNTIME_ENABLED|PUBLISH_EXECUTION_ENABLED)=' }

Chỉ gửi kết quả các flags nêu trên, KHÔNG gửi toàn bộ .env.

Kết quả kiểm tra 18/10: .venv/.env/Excel/Chrome có mặt, nhánh sạch; không phát hiện Windows service postgresql* hoặc TCP listener 5432.

## 3. Bước 2: PostgreSQL read-only (đang BLOCKED)

    Get-Service -Name 'postgresql*' -ErrorAction SilentlyContinue | Select-Object Name,Status,StartType
    Get-NetTCPConnection -LocalPort 5432 -State Listen -ErrorAction SilentlyContinue | Select-Object LocalAddress,LocalPort,State
    .\.venv\Scripts\python.exe tools\database_setup.py --check

Ngày 18/10: database_setup.py --check => ConnectionTimeout, exit=2 tại 127.0.0.1:5432.

PASS chỉ khi kết nối DB thật và migration head phù hợp d91a7c5e4b20. Không dùng thông báo PostgreSQL OK từ unittest mock làm proof.
Nếu không có service/listener: xác định PostgreSQL chạy như Windows service, Docker hay máy khác. Không tự cài, reset, start system service hay thay .env.
Nếu cần upgrade/create DB: thống nhất một database test riêng, backup và xin phép trước. Setup_Database.bat có thể tạo role/DB và cập nhật .env, không phải lệnh read-only.

## 4. Bước 3: startup + UI compatibility

Chỉ chạy khi preflight không có BLOCKERS. Compatibility mode theo TEAM_SETUP.md có AUTH_ENFORCE=false và PUBLISH_RUNTIME_ENABLED=false; không tự chỉnh .env đang dùng.

Preflight-only PowerShell:

    $env:AUTOPOST_START_CHECK_ONLY='1'
    cmd /c Start_AutoPost.bat
    Remove-Item Env:\AUTOPOST_START_CHECK_ONLY -ErrorAction SilentlyContinue

Nếu PASS, người dùng khởi động Start_AutoPost.bat và để terminal mở.
URL mặc định: http://127.0.0.1:8000/

Kiểm tra endpoint read-only trong cửa sổ PowerShell khác:

    Invoke-RestMethod http://127.0.0.1:8000/api/runtime-info | Select-Object success,app_version,runtime_token,frozen

UI checklist:
- dashboard và runtime stamp hiển thị;
- nút Settings đóng/mở được; dark/light theme hoạt động;
- danh sách video tải được và "Quét lại" nhận ra media test nằm đúng folder upload;
- URL /login load;
- browser console không có lỗi nghiêm trọng;
- không bấm nút bắt đầu Smart Batch.

Lưu ý: legacy scan/UI chạy ở compatibility mode không chứng minh được Auth/RBAC, durable content, Schedule hay Monitoring persistent.

## 5. Bước 4: persistent KLCN golden path (chỉ trên DB test được phép)

Cần PostgreSQL test database cô lập + migration + tài khoản QA + publishing execution OFF.
Sử dụng dashboard và FastAPI OpenAPI ở /docs nếu route khả dụng. Đọc schema request từ OpenAPI thay vì tự đoán payload.
Các case kiểm chứng:
F01: Login/logout + RBAC; viewer không sửa nội dung.
F02: Excel import dry-run (POST /api/import/excel); dry-run không mutate DB; import thật chỉ vào DB test.
F03: Product, MediaAsset, ContentItem được persist; refresh/restart không mất.
F04: AI generate theo persistent API /api/products/{id}/ai-generate; ghi AIRequest status/attempt/latency/error. Gọi Gemini thật chỉ sau khi chủ project chủ động cho phép, dùng own key.
F05: ContentQualityResult đúng version, TF-IDF lexical relevance/keyword/platform compliance.
F06: Review/edit/approve. Edit approved phải quay về NEEDS_REVIEW; chưa approve không được schedule.
F07: Schedule trên platform account/test mode ASSISTED; không chạy legacy Smart Batch hoặc real publish.
F08: GET /api/publish-schedules, /api/publish-tasks, /api/publishing-monitoring đọc được, owner scope đúng, filter/calendar tương ứng.
F09: Controlled failure simulation: retry/network, auth expired, CAPTCHA/2FA USER_ACTION_REQUIRED, selector mismatch; không bypass.
F10: Restart app rồi GET lại persistent entities; state còn nguyên.

PASS chỉ sau khi có kết quả trực tiếp trên máy demo. PUBLISHED trong controlled stub là contract outcome, KHÔNG phải post thật.

## 6. Controlled publishing unit/integration regression

Không cần browser hoặc real account:

    .\.venv\Scripts\python.exe -m unittest tests.test_publishing_runtime tests.test_publishing_intervention_workflow tests.test_publishing_monitoring tests.test_controlled_adapter_evidence tests.test_controlled_monitoring_evidence -v

Các test này kiểm tra scheduler/worker/gateway/adapter classification, retry, intervention, monitoring. Không đánh đồng với live platform E2E.

## 7. AI experiment thật và manual vs system

- Chọn dataset chính thức (khuyến nghị 12 sample), người dùng duyệt rồi mới freeze v1 SHA-256.
- Làm manual baseline trước khi xem nội dung AI.
- Chạy mọi sample qua persistent AI pipeline, giữ sample lỗi, map sample_id -> AIRequest.id.
- Xuất metrics bằng tools/export_ai_evaluation_metrics.py.
- Dùng cùng sample IDs trong timing template và tools/summarize_manual_vs_system.py --manifest.
- Không dùng kết quả unittest/fixture thay số liệu thực nghiệm thật.

## 8. QA EXE và release candidate

Bản cũ AutoPost-Pro-Test-a9ee294.exe hiện diện, đúng hash checkpoint cũ, KHÔNG phải build mới.
Build_Test_EXE.bat có các lệnh rmdir /s /q build\test và dist\test. Không chạy trước khi người dùng đã xác nhận đúng phạm vi dọn thư mục build; không đụng browser profile, DB, logs.
Khi được duyệt: run final regression, build từ commit cuối, frozen import/resource smoke, HTTP smoke, ghi EXE hash và byte count; thử trên máy/demo user account.

## 9. Evidence & presentation rehearsal

Theo dõi trong docs/FINAL_QA_TRACKER.csv; PASS/FAIL/BLOCKED/PENDING/HISTORICAL phải đúng ý nghĩa.
Với mỗi case: ghi thời gian, commit, môi trường, expected, actual, screenshot/log đã che secret, severity bug và next action.
Ảnh/video nên gồm runtime screen; login; import; AIRequest+quality; review/approve; schedule; monitoring+attempt details; error/recovery. Luôn chuẩn bị demo backup.

Flow trình bày 7-10 phút: problem -> input -> AI+quality -> review -> schedule -> controlled/assisted state -> monitoring+recovery -> measured results (nếu có) -> limitations.

## 10. Hành động ngay bây giờ

Chạy các lệnh read-only ở mục 2 và 3, gửi kết quả đã che thông tin nhạy cảm. Khi PostgreSQL được xác định/khắc phục, mới sang QA full persistent; nếu PostgreSQL chưa sẵn sàng vẫn kiểm tra compatibility UI nhưng không gọi đó là full KLCN pass.
