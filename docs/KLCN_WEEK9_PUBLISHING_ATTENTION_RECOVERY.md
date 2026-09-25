# KLCN166 — Week 9 Persistent Publishing Attention + Safe Recovery

## Scope

Milestone này nâng dashboard persistent từ màn hình quan sát thụ động thành hàng đợi **cần can thiệp / theo dõi** dựa trên dữ liệu đã persist.

Không có live-platform probe, không mở Chrome, không login, không gọi network nền tảng và không đăng bài thật trong milestone này.

## Attention model

Dashboard tổng hợp các tín hiệu sau:

- PlatformAccount: `AUTH_REQUIRED`, `USER_ACTION_REQUIRED`, `BLOCKED`, `DISABLED`;
- PublishTask: `AUTH_REQUIRED`, `USER_ACTION_REQUIRED`, `RETRYING`, `FAILED`;
- Schedule: `BLOCKED`, `FAILED`.

Mỗi item hiển thị guidance theo trạng thái thay vì chỉ hiển thị badge.

PublishTask hiển thị thêm:

- PlatformAccount status;
- latest attempt;
- error code;
- normalized `failure_category`;
- persisted error message;
- attempt/max-attempt;
- thời điểm retry nếu có.

## API payload

`GET /api/publish-tasks` và detail hiện trả thêm:

- `platform_account_status`;
- `platform_account_health_reason`;
- `latest_attempt`.

`latest_attempt` giữ error/evidence của attempt gần nhất để UI không cần tự suy diễn từ toàn bộ history.

## Safe recovery actions

Dashboard chỉ expose state-recovery actions đã tồn tại ở backend:

- Resume / Enable PlatformAccount;
- Resume PublishTask khi task đang chờ user và PlatformAccount đã ACTIVE.

Không có action chạy worker, runtime tick hay bật publishing execution.

Recovery UI dùng guard fail-closed:

- chỉ cho Resume/Enable khi dashboard đã xác nhận `execution_enabled === false`;
- nếu execution đang ON hoặc runtime state chưa xác minh, recovery bị khóa;
- `FAILED` task không auto-resume;
- selector/UI contract failure được hướng dẫn sửa adapter/selector rồi tạo hoặc schedule lại.

Điều này giảm nguy cơ một thao tác UI vô tình mở hàng đợi trong khi worker execution có thể chạy ngay.

## Controlled intervention E2E

`tests/test_publishing_intervention_workflow.py` có hai flow side-effect-free.

### CAPTCHA / account recovery

Controlled BrowserAutomationAdapter runner phát synthetic:

`CAPTCHA checkpoint detected`

Luồng được kiểm tra:

`PublishTask -> Worker -> Gateway -> BrowserAutomationAdapter controlled stub -> USER_ACTION_REQUIRED -> PlatformAccount USER_ACTION_REQUIRED -> API evidence -> account resume -> task RETRYING`

Sau resume, test không chạy worker lần hai. Số lần gọi controlled runner vẫn là 1.

### Assisted task recovery

Assisted adapter đưa task về `USER_ACTION_REQUIRED` nhưng account vẫn `ACTIVE`.

API `POST /api/publish-tasks/{id}/resume` được kiểm tra đưa task về `RETRYING` mà không chạy adapter.

## Safety boundary

Milestone này không chứng minh và không thực hiện:

- live session validation;
- live selector validation;
- browser navigation;
- upload thật;
- post thật;
- Official API publish;
- CAPTCHA/2FA bypass.

`PUBLISH_EXECUTION_ENABLED=false` vẫn là default project safety boundary.
