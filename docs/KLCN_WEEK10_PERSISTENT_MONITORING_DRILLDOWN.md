# KLCN166 — Week 10 Persistent Monitoring Drill-down

## Scope

Milestone này mở rộng persistent Publishing Dashboard theo hướng **monitoring có thể kiểm chứng từ dữ liệu DB**:

- aggregate metrics owner-scoped;
- filter task/schedule ở API/DB boundary;
- drill-down toàn bộ `PublishAttempt.evidence`;
- Schedule calendar theo dữ liệu persistent;
- controlled monitoring evidence artifact có thể tái tạo.

Milestone không mở browser, không login platform, không gọi social-platform network, không chạy worker và không đăng bài thật.

## Monitoring API

Endpoint mới:

`GET /api/publishing-monitoring`

Endpoint yêu cầu quyền `publish.read` khi auth được enforce và dùng cùng owner scope với các persistent publishing API khác:

- user thường chỉ thấy dữ liệu thuộc PlatformAccount/Schedule của chính mình;
- Admin có thể xem aggregate toàn bộ owner theo boundary hiện có.

Snapshot trả về:

- account status counts và unhealthy count;
- schedule status counts và attention count;
- task status counts và platform counts;
- terminal task count;
- published/failed task count;
- **terminal_published_ratio**;
- intervention task count;
- retrying task count;
- PublishAttempt total/error count;
- failure-category count;
- error-code count;
- available filter values.

### Terminal PUBLISHED ratio

Định nghĩa:

`PUBLISHED / (PUBLISHED + FAILED)`

chỉ trên **persistent PublishTask terminal states**.

Đây **không phải** live-platform publish success rate và không chứng minh post đã được platform xác nhận. Ý nghĩa của metric chỉ là tỷ lệ task terminal hiện đang được hệ thống persist ở trạng thái `PUBLISHED`.

Nếu chưa có task terminal thì giá trị là `null`.

## Aggregate implementation

Monitoring không materialize toàn bộ `PublishAttempt` ORM objects mỗi lần dashboard poll.

Backend dùng SQL aggregate cho:

- account status;
- task status;
- task platform;
- schedule status;
- attempt total;
- attempt có error;
- error-code count;
- JSON `evidence.failure_category` count.

Điều này giữ payload nhỏ hơn và giảm Python object allocation khi dashboard polling.

## Persistent filters

### PublishTask

`GET /api/publish-tasks` hỗ trợ thêm:

- `platform`;
- `failure_category`;

ngoài `status`, `limit`, `offset` đã có.

`failure_category` match **bất kỳ persisted PublishAttempt** nào của task có:

`evidence.failure_category == requested_category`

nên drill-down history vẫn là nguồn giải thích task match filter.

### Schedule

`GET /api/publish-schedules` hỗ trợ thêm:

- `platform`;
- `scheduled_from`;
- `scheduled_to`;

ngoài `status`, `limit`, `offset`.

Range dùng:

- `scheduled_for >= scheduled_from`;
- `scheduled_for < scheduled_to`.

UI month filter chuyển tháng local của browser thành cặp ISO boundary để query API.

## Dashboard monitoring UI

Section **Monitoring drill-down** có:

- Terminal PUBLISHED ratio;
- Intervention tasks;
- Retrying tasks;
- Attempts có lỗi;
- Platform filter;
- Task status filter;
- Attempt error-category filter;
- Schedule status filter;
- Month filter;
- Clear filters.

Metrics phía trên luôn là aggregate owner-scoped tổng thể.

Task/Schedule lists, attention detail và calendar dùng query filter hiện hành.

Dashboard dùng request sequence counter; response cũ của poll/filter request không được phép ghi đè response mới hơn.

## Attempt/evidence drill-down

Mỗi PublishTask có expandable:

`Attempt / evidence history (N)`

Nội dung:

- attempt number;
- status;
- publishing mode;
- start/finish time;
- error code;
- error message;
- toàn bộ persisted evidence key/value;
- PublishResult summary nếu có.

API-derived values được render bằng DOM `textContent`, không raw HTML injection.

Evidence object dài được cắt ở mức hiển thị UI để tránh card phình quá mức; dữ liệu DB không bị sửa.

## Schedule calendar

Calendar:

- dùng Schedule persistent từ DB;
- group theo ngày local ở UI;
- hiển thị giờ;
- target platforms;
- schedule status;
- tuân theo platform/status/month filter.

Calendar **không** có dispatch action, worker action hay execution enable action.

## Controlled monitoring evidence

Generator:

`tools/controlled_monitoring_evidence.py`

Artifact:

`docs/evidence/week10_controlled_monitoring_evidence.json`

Schema:

`autopost.week10.controlled_monitoring_evidence.v1`

SHA-256:

`486C31D92507C3ACFC823409899AB9D478B20EDC6CEB1389E5A6F43D14B2F4DC`

Fixture deterministic:

- 2 PlatformAccount;
- 5 PublishTask;
- 4 PublishAttempt;
- 3 Schedule.

Expected snapshot:

- accounts total = 2;
- unhealthy account = 1;
- tasks total = 5;
- terminal tasks = 2;
- Terminal PUBLISHED ratio = 0.5;
- intervention tasks = 1;
- retrying tasks = 1;
- attempts total = 4;
- attempts with errors = 3;
- schedules total = 3;
- attention signals total = 5.

Failure-category evidence:

- `SELECTOR_OR_UI_CONTRACT = 1`;
- `TRANSIENT = 1`;
- `USER_INTERVENTION = 1`.

Filter checks:

- YouTube + selector contract -> 1 task;
- TikTok + transient -> 1 task;
- September + YouTube -> 1 schedule.

Artifact safety flags:

- `browser_opened=false`;
- `network_accessed=false`;
- `login_performed=false`;
- `real_post_performed=false`;
- `captcha_or_2fa_bypassed=false`;
- `worker_executed=false`.

## Safety boundary

Milestone này không chứng minh:

- live PostgreSQL provisioning;
- live login/session validity;
- current production selector compatibility;
- live upload/post;
- platform-side verification;
- Official API publishing.

`PUBLISH_EXECUTION_ENABLED=false` vẫn là default safety boundary.
