# HANDOFF + CHECKPOINT KLCN — 2026-09-20

> **Authoritative checkpoint cho đề tài CNTT-KLCN166 / AutoPost Pro**
>
> File này dùng để bàn giao cho chat/agent tiếp theo. Nếu thông tin ở các handoff cũ mâu thuẫn với file này, ưu tiên file này và source code tại commit được ghi bên dưới.

---

## 0. CHECKPOINT GIT HIỆN TẠI

- Repo local: `C:\Users\jony\Documents\Automation Project`
- Remote: `https://github.com/Hadeverl4/AutoPost-Pro.git`
- Nhánh đang làm: `klcn-refactor`
- Source/code checkpoint mới nhất: `73cd4d3 Add measured evaluation readiness tooling`.
- Documentation/rubric closure milestone: `e9a9138 Close Week 1-7 rubric traceability`.
- Final QA tracker checkpoint #49: `180259b Record final QA plan and baseline tracker`.
- Final QA baseline 18/10/2026 da duoc chay tren `a7f6b6b`; checkpoint #50 chi bo sung huong dan kiem thu thuc te, khong doi source runtime.
- Nhánh checkpoint trước KLCN:
  - `checkpoint/pre-klcn-2026-09-08`
  - commit `c1bf686 Checkpoint local changes before KLCN refactor`

Không merge ngược các nhánh experiment cũ vào `klcn-refactor` nếu chưa đối chiếu rõ diff và mục đích.

---

# 1. THÔNG TIN ĐỀ TÀI

- Mã đề tài: **CNTT-KLCN166**
- Tên chính thức: **Ứng dụng AI tạo sinh hỗ trợ viết mô tả sản phẩm và nội dung marketing tự động**
- Hướng: **Integration**
- Trường: HUIT
- Thời gian chính thức: **11/08/2026 → 03/11/2026**
- Ngày checkpoint: **20/09/2026**
- Tiến độ kỹ thuật: **Week 11 controlled evaluation package + Week 11/12 measured-evaluation readiness đã có; chưa freeze approved dataset và chưa có measured AI/manual-vs-system results.**

Nhóm:
- Mã Nhật Phong — 2001230662 — 14DHTH09
- Nguyễn Hữu Nhật Tú — 2001230838 — 14DHTH07
- Cao Minh Sơn — 2001230760 — 14DHTH06

Giảng viên:
- TS. Ngô Dương Hà
- ThS. Nguyễn Minh Hiến

---

# 2. TÀI LIỆU GIÁO VIÊN / RUBRIC ĐANG LÀ AUTHORITY

Đề cương chi tiết đã được giáo viên tinh chỉnh là authority chính cho scope/rubric.

Authority duoc doi chieu lai trong phien 20/09/2026:

- `CNTT-KLCN166_NgoDuongHa.docx` do user cung cap;
- nam hoc 2026-2027, dinh huong Tich hop;
- roadmap chinh thuc: Week 1 ToS/anti-bot/scope/metric -> Week 2 requirements/use case/workflow/phan cong -> Week 3 architecture/CSDL/Gateway/task state -> Week 4 DB/media/content/import -> Week 5 AI -> Week 6 scheduler/queue/retry/recovery -> Week 7 adapter/3 mode/session -> Week 8 controlled Assisted/Playwright evidence -> Week 9 dashboard -> Week 10 E2E/intervention -> Week 11 experiment -> Week 12 report/slide.

De cuong moi **khong bat buoc ReactJS, email marketing hay SEO**. Ngon ngu moi truong ghi Python, JavaScript, HTML/CSS, SQL. Redis/Celery duoc liet ke trong moi truong, nhung source hien tai dung `DatabasePublishQueue`; khong duoc bao cao Redis/Celery da trien khai.

Các trọng tâm kỹ thuật trong rubric:
- phân tích hệ thống;
- thiết kế hệ thống;
- CSDL;
- giao diện;
- API;
- login/logout/change password/RBAC;
- quản lý dữ liệu sản phẩm/đầu vào;
- AI marketing content;
- review workflow;
- schedule/publish đa nền tảng;
- monitoring/error/activity statistics;
- **kỹ thuật/thuật toán dữ liệu**;
- **cài đặt thuật toán**;
- **tích hợp kết quả thuật toán vào app**;
- testing/deployment;
- báo cáo/slide.

Phần thuật toán liên quan tổng cộng khoảng **1.25 điểm** trong rubric, nên module TF-IDF/Cosine Similarity hiện tại là một artifact quan trọng, không được xóa nếu không có phương án thay thế tốt hơn.

Không ưu tiên SEO/email/project entity chỉ vì các draft cũ từng nhắc; giáo viên-refined rubric hiện tại không bắt buộc các mục đó.

---

# 3. PRODUCT FRAMING CẦN GIỮ KHI BẢO VỆ

Mục tiêu sản phẩm:

```text
Video + kịch bản
        ↓
AI tạo nội dung theo nền tảng
        ↓
người dùng duyệt/chỉnh sửa
        ↓
chọn nền tảng + thời gian
        ↓
scheduler / publishing
        ↓
theo dõi trạng thái / lỗi / kết quả
```

Auth/RBAC là phần hỗ trợ quản lý hệ thống, không được trình bày như mục tiêu chính của đề tài.

Câu framing an toàn:

> Mục tiêu chính của đề tài vẫn là hỗ trợ nhà sáng tạo nội dung giảm thời gian chuẩn bị nội dung và đăng video lên nhiều nền tảng. Các phần tài khoản, phân quyền, cơ sở dữ liệu, scheduler và task state là lớp hỗ trợ để quy trình này rõ ràng, an toàn và có thể theo dõi/đánh giá được.

---

# 4. SO SÁNH BẢN CŨ TRƯỚC KLCN VÀ BẢN HIỆN TẠI

## Bản cũ

```text
Excel + Video
   ↓
Gemini
   ↓
Playwright engine
   ↓
Upload/Publish
```

Đặc điểm:
- Excel gần như là nguồn dữ liệu chính;
- trạng thái chủ yếu nằm trong RAM/log terminal;
- không có user/RBAC đầy đủ;
- không có ContentVersion;
- không có approval workflow rõ;
- không có PublishTask bền;
- không có worker/state machine bền;
- không có thuật toán quality riêng;
- setup phụ thuộc môi trường máy dev.

## Bản hiện tại

```text
User / RBAC
      ↓
Product + MediaAsset
      ↓
ContentItem + ContentVersion
      ↓
AIRequest → Gemini → GeneratedContent
      ↓
TF-IDF/Cosine Quality Analysis
      ↓
Human Review / Approve
      ↓
Schedule + ScheduleTarget
      ↓
PublishTask durable queue
      ↓
Worker
      ↓
Publishing Gateway
      ↓
Official API / Assisted / Browser Automation
      ↓
PublishAttempt / PublishResult / ActivityLog
```

Tức là project đã chuyển từ **tool automation** sang **hệ thống có persistence, workflow, state machine, algorithm, testability và deployment workflow**.

---

# 5. KIẾN TRÚC TARGET HIỆN TẠI

```text
User
 ↓
Web Dashboard
 ↓
FastAPI / Application Layer
 ↓
Product + Content Services
 ↓
PostgreSQL
 ↓
Scheduler
 ↓
DatabasePublishQueue (PublishTask)
 ↓
PublishWorker
 ↓
Publishing Gateway
 ├─ Official API adapter        (Tuần 7 mở rộng)
 ├─ Assisted adapter            (baseline đã có)
 └─ Browser Automation adapter  (baseline đã có)
        ↓
Platform
        ↓
PublishAttempt / PublishResult / ActivityLog / Metrics
```

Nguyên tắc:
- scheduler quyết định **khi nào**;
- worker quyết định **task nào và vòng đời retry/recovery**;
- gateway/adapter quyết định **đăng bằng cách nào**.

Không để dashboard gọi trực tiếp Playwright trong kiến trúc KLCN mới.

---

# 6. DATABASE / PERSISTENCE

Alembic revisions:

1. `a488ab672eba_initial_klcn_schema.py`
2. `c9f42a1e7b11_add_content_quality_results.py`
3. `f2d8a4b7c901_add_schedule_publish_targets.py`

Schema hiện tại: **19 bảng**.

Các domain chính:
- roles
- permissions
- role_permissions
- users
- products
- media_assets
- content_items
- content_versions
- ai_requests
- generated_contents
- content_quality_results
- platform_accounts
- schedules
- schedule_targets
- publish_tasks
- publish_attempts
- publish_results
- activity_logs
- các bảng hỗ trợ còn lại trong schema initial

PostgreSQL là target persistence chính.

### Trạng thái xác minh DB
- Migration SQLite thật: PASS
- SQLite schema sau migration: **19 bảng**
- PostgreSQL Alembic SQL compile offline: PASS
- **Chưa chạy provisioning live PostgreSQL trên máy dev hiện tại** vì máy dev chưa có PostgreSQL server live.

Không được báo cáo rằng PostgreSQL live đã được kiểm chứng trên máy dev.

---

# 7. AUTH / RBAC

Đã có:
- login
- logout
- change password
- signed Starlette session cookie
- Argon2 password hashing
- session invalidation khi đổi password
- role + permission
- bootstrap/seed RBAC

Roles:
- ADMIN
- EDITOR
- PUBLISHER
- VIEWER

Permissions chính:
- content.read
- content.write
- content.approve
- ai.generate
- publish.read
- publish.execute
- platform.manage
- settings.manage
- users.manage
- reports.read

Compatibility:
- `AUTH_ENFORCE=false` mặc định cho source/team setup chưa provision PostgreSQL.
- Sau `Setup_Database.bat` thành công, có thể bật `AUTH_ENFORCE=true`.

Security boundary:
- Publisher chỉ schedule được PlatformAccount của chính user đó.
- Admin có thể thao tác cross-user.

---

# 8. PRODUCT / MEDIA / CONTENT DOMAIN

Đã có:
- Product CRUD
- MediaAsset
- ContentItem
- ContentVersion
- version history
- approval
- edit lock
- ActivityLog

Workflow nội dung:

```text
DRAFT
→ GENERATED
→ VALIDATED
→ NEEDS_REVIEW
→ APPROVED
→ SCHEDULED
→ PUBLISHED
```

Invariant:
- nội dung đã APPROVED mà sửa → quay về NEEDS_REVIEW;
- SCHEDULED/PUBLISHED bị khóa khỏi edit theo flow hiện tại;
- AI output không publish ngay, phải qua review.

---

# 9. EXCEL IMPORT

Workbook hiện tại:
- `danh_sach_video.xlsx`
- Sheet1
- columns:
  - `File Video`
  - `Kịch bản`

Mapping hiện tại:
- Product.name = filename stem
- Product.sku = NULL
- provenance lưu trong source_data
- MediaAsset kind=video nếu có file
- Excel chỉ là **import source**, không phải runtime database

Importer có idempotency:
- import lần đầu → tạo record
- import lại cùng dữ liệu → không duplicate

API:
- `POST /api/import/excel`

---

# 10. PERSISTENT AI PIPELINE

Flow:

```text
Product / ContentItem
      ↓
AIRequest = PROCESSING
      ↓
Gemini
      ↓
GeneratedContent
      ↓
ContentVersion
      ↓
Quality Evaluation
      ↓
NEEDS_REVIEW
```

APIs:
- `POST /api/products/{product_id}/ai-generate`
- `POST /api/contents/{content_item_id}/ai-generate`
- `GET /api/contents/{content_item_id}/ai-requests`

Legacy:
- `/api/generate-content` vẫn giữ compatibility.

AIRequest lưu:
- model
- rendered prompt
- prompt hash
- timestamps
- latency
- attempts
- tokens
- optional estimated cost
- error/status

Terminal states:
- SUCCESS
- FAILED
- STOPPED
- PERSISTENCE_FAILED

Prompt markers:
- `{video_script}`
- `{product_name}`
- `{product_description}`
- `{sku}`
- `{video_filename}`

Không tự bịa dữ liệu product còn thiếu.

---

# 11. GEMINI RESILIENCE

Đã xử lý:
- explicit HTTP timeout
- disable hidden SDK retries
- outer attempt timeout
- retry classification
- model fallback
- process-wide model cooldown
- Smart Batch transient skip
- không publish video thiếu AI content

Model order hiện tại:
1. `gemini-3.5-flash`
2. `gemini-3.1-flash-lite`
3. `gemini-3.8-flash`

Env:
- `GEMINI_MODEL`
- `GEMINI_FALLBACK_MODEL`
- `GEMINI_TERTIARY_MODEL`
- `GEMINI_MODEL_COOLDOWN_SECONDS`

Error classes/semantics:
- AUTH_OR_PERMISSION
- MODEL_UNAVAILABLE
- RATE_LIMIT
- PROVIDER_TEMPORARY
- REQUEST_REJECTED
- TIMEOUT
- INVALID_RESPONSE
- PROVIDER_ERROR

Smart Batch:
- transient AI failure chỉ skip video đó;
- auth/request rejection có thể fail cả batch;
- không đưa video thiếu content xuống publishing;
- batch partial hiện báo **completed_with_errors**, không còn giả báo clean completed.

Lưu ý:
- rate limit hiện đã xử lý 429 + cooldown/retry;
- chưa có proactive token bucket/RPM limiter riêng.

---

# 12. CONTENT QUALITY ALGORITHM

Đây là phần phục vụ trực tiếp rubric thuật toán.

Module:
- `core/content_quality/`

Thuật toán:
- text preprocessing/tokenization
- TF
- smoothed IDF
- TF-IDF vector
- cosine similarity

Tên:
- `TFIDF_COSINE_CONTENT_RELEVANCE`
- version baseline: `1.0`

Quality score:
- relevance: 70%
- keyword coverage: 20%
- platform compliance: 10%

Nếu không có keyword:
- không cho điểm giả;
- normalize lại trọng số active.

Status:
- PASS
- NEEDS_REVIEW

Precision của framing:
- đây là **lexical/textual relevance**;
- không gọi quá mức là deep semantic similarity.

Persistence:
- `content_quality_results`
- lưu theo ContentVersion
- algorithm/version
- relevance
- keyword coverage
- platform compliance
- overall
- status
- evidence/details
- actor/time
- SHA-256 evaluation key chống duplicate cùng input/config

APIs:
- `POST /api/content-quality/evaluate`
- `POST /api/contents/{id}/quality-check`
- `GET /api/contents/{id}/quality-results`

Tự động:
- AI generation success → best-effort quality evaluation
- quality error không được biến AI SUCCESS thành AI failure

UI:
- card/modal có Content Quality Analysis
- Relevance / Keywords / Platform / Overall
- sửa content → score bị đánh dấu stale, cần đánh giá lại

---

# 13. PUBLISHTASK LIFECYCLE

Package:
- `core/publishing/`

State:
- PENDING
- PROCESSING
- RETRYING
- PUBLISHED
- FAILED
- AUTH_REQUIRED
- USER_ACTION_REQUIRED

Đã có:
- create
- list/detail
- claim
- retry
- failed
- published
- auth-required
- user-action-required
- resume
- stale recovery

Behavior:
- chỉ tạo task từ content APPROVED/SCHEDULED
- active PlatformAccount
- đúng một current ContentVersion
- idempotency key
- snapshot content version + body + platform + mode + media/video path + schedule metadata
- claim bằng conditional SQL update
- increment attempt count
- lock worker
- tạo PublishAttempt
- exponential retry backoff
- stale PROCESSING → WORKER_INTERRUPTED → RETRYING/FAILED
- published result và task state transactional
- Content → PUBLISHED khi phù hợp
- Schedule aggregate status

---

# 14. SCHEDULER + SCHEDULETARGET

Mới thêm:
- `ScheduleTarget`

Một Schedule có thể target nhiều PlatformAccount:

```text
Schedule 21:00
├─ YouTube account
├─ TikTok account
└─ Meta account
```

Scheduler:
- chỉ dispatch schedule đến hạn;
- claim `SCHEDULED → DISPATCHING` bằng conditional UPDATE;
- chống hai scheduler dispatch cùng lịch;
- tạo các target task all-or-nothing transaction;
- target thứ N lỗi → rollback toàn bộ target task của schedule đó.

Status Schedule:
- SCHEDULED
- DISPATCHING
- QUEUED
- PROCESSING
- BLOCKED
- COMPLETED
- FAILED

APIs:
- create schedule
- list schedule
- detail schedule
- dispatch due
- runtime status/tick

---

# 15. DATABASE-BACKED DURABLE QUEUE

Current queue:
- `DatabasePublishQueue`
- dùng PublishTask rows làm durable queue.

Lý do chưa ép Redis/Celery:
- state/attempt/retry/locks đã nằm trong DB;
- phù hợp quy mô đồ án;
- giảm thêm infrastructure khi PostgreSQL live dev chưa provision;
- queue abstraction riêng nên sau này đổi Redis/Celery mà không đổi state machine/gateway.

Không được nói “Redis/Celery đã triển khai” — hiện chưa.

---

# 16. PUBLISHWORKER

`PublishWorker`:
- claim task
- build PublishJob
- gọi PublishingGateway
- map outcome về state

Outcomes:
- PUBLISHED
- RETRY
- FAILED
- AUTH_REQUIRED
- USER_ACTION_REQUIRED

Worker:
- hỗ trợ run once
- run until idle
- stale recovery
- worker_id/lock ownership

Retry:
- persistent next_attempt_at
- exponential backoff

---

# 17. PUBLISHING GATEWAY

Baseline đã có:
- `PublishingGateway`
- `AssistedPublishingAdapter`
- `BrowserAutomationAdapter`

Target modes:
1. OFFICIAL_API
2. ASSISTED
3. BROWSER_AUTOMATION

Hiện:
- Assisted baseline đã có
- Browser Automation baseline đã có
- Official API adapters chưa triển khai đầy đủ — **Tuần 7**

Browser adapter:
- wrap lại engine Playwright cũ;
- không rewrite wholesale engine;
- task đến hạn thì default publish-now;
- native platform scheduling chỉ opt-in.

Legacy engines đã được sửa để propagate exception lên Gateway, tránh worker hiểu nhầm lỗi là thành công.

---

# 18. CAPTCHA / 2FA / AUTH CLASSIFICATION

Không bypass CAPTCHA/2FA.

Classification:
- CAPTCHA / verification / 2FA / checkpoint → USER_ACTION_REQUIRED
- login/session expired/auth issue → AUTH_REQUIRED
- network/timeout/browser temporary → RETRY
- unknown automation contract error → FAILED

Mục tiêu:
```text
task
→ user intervention state
→ user xử lý
→ resume
```

Tuần 7/8 cần mở rộng circuit breaker/session health theo PlatformAccount.

---

# 19. PUBLISHING RUNTIME + SAFETY FLAGS

Config:
- `PUBLISH_RUNTIME_ENABLED=false`
- `PUBLISH_EXECUTION_ENABLED=false`
- interval/stale/max tasks per tick config

Safety:
- runtime thread mặc định OFF;
- real publishing execution có kill switch riêng;
- bật DB/auth không đồng nghĩa tự đăng thật.

Sau Database Setup:
- AUTH_ENFORCE có thể bật true
- PUBLISH_RUNTIME_ENABLED có thể bật true
- **PUBLISH_EXECUTION_ENABLED vẫn false**

Không tự bật real execution nếu chưa có explicit decision/test.

---

# 20. UI REDESIGN

UI đã chuyển từ glassmorphism nặng sang:
- simple surfaces
- elevated cards
- shadow nhẹ
- ít blur
- hierarchy rõ hơn
- dark/light giữ lại
- teal/coral giảm chói

Commit:
- `2494aa5 Redesign UI with simple elevated cards`

---

# 21. VIDEO GRID + DETAIL MODAL

Không còn render hàng loạt full-form dài xuống trang.

Hiện:
- video hiển thị dạng grid card nhỏ
- card có:
  - tên file
  - lịch
  - selected platforms
  - tổng trạng thái
  - progress
  - checkbox
  - nút xem chi tiết

Click → modal detail:
- script
- per-platform content
- quality analysis
- schedule
- selected platforms
- per-platform progress
- error
- overall status

Live batch progress telemetry:
- video_start
- platform_start
- platform_success
- platform_error
- video_done

Backend batch status có per-video/per-platform state.

Chrome headless render đã được test:
- 10 video
- viewport 1440
- khoảng 5 card/hàng
- modal open/close đúng
- body scroll lock
- không page JS error

Lưu ý:
- batch progress legacy hiện vẫn là RAM state;
- durable historical progress nên chuyển sang Schedule/PublishTask trong dashboard Tuần 9.

---

# 22. YOUTUBE COMPLETED CHECK STATUS FIX

Bug cũ:
- text `Đã kiểm tra xong. Không phát hiện vấn đề nào.`
- bị classifier hiểu là vẫn “đang kiểm tra” vì chứa chữ `kiểm tra`
- gây loop chờ giả.

Fix commit:
- `288a99a Fix YouTube completed checks detection`

Classifier:
- copyright marker ưu tiên
- complete
- checking
- unknown

Đã unit test.
Chưa được khẳng định live production resolved nếu không có một live run mới xác nhận.

---

# 23. SELF-HEALING / LOCATOR SUPPORT

Project trước KLCN đã có self-healing locator experiment/support:
- role
- text
- aria-label
- region
- geometry/candidate scoring
- stricter policy cho destructive controls

Không mở rộng tự động quá mức.
Publish/Post/Submit cần confidence cao hơn.

Không để self-healing bypass CAPTCHA/2FA hoặc click destructive control mơ hồ.

---

# 24. TEAM SETUP — MÁY THÀNH VIÊN

Commit:
- `27b26e9 Add reproducible team setup workflow`

Files:
- `Setup_AutoPost.bat`
- `Start_AutoPost.bat`
- `TEAM_SETUP.md`
- `tools/team_environment.py`
- `requirements.lock.txt`

Flow:
```text
clone repo
→ Setup_AutoPost.bat
→ tạo .venv
→ install dependency
→ pip check
→ tạo .env local
→ preflight
→ Start_AutoPost.bat
```

Setup:
- tìm Python 3.9–3.12
- khuyên 3.11
- không hardcode user path
- tạo project-local `.venv`
- cài requirements/lock
- Playwright là dependency chính thức
- tạo session secret riêng
- tạo runtime dirs
- check Chrome
- check Gemini
- check browser profile
- check DB nếu DB-backed features bật

Start:
- luôn dùng `.venv`
- preflight trước khi boot
- không còn phụ thuộc `C:\Users\jony\...`

Verified:
- Setup script chạy thật thành công trên máy dev
- Start check-only chạy đúng
- `.venv` do setup tạo đã chạy full regression suite

Secrets luôn local/gitignored:
- .env
- .venv
- browser_profile*
- core/ai_settings.json
- cookies/session
- API keys

---

# 25. DATABASE SETUP CHO TEAM

Commit:
- `be7910b Add PostgreSQL team database setup`

Files:
- `Setup_Database.bat`
- `tools/database_setup.py`
- tests DB setup

Flow full persistent test:

```text
Setup_AutoPost.bat
→ cài PostgreSQL Server
→ Setup_Database.bat
→ Start_AutoPost.bat
```

Setup_Database:
- không tự cài PostgreSQL;
- check PostgreSQL reachable;
- nếu chưa có → blocker, không sửa .env;
- dùng psycopg, không yêu cầu user tự gõ SQL;
- provision role `autopost`;
- provision database `autopost_pro`;
- random app DB password;
- PostgreSQL admin password không lưu;
- app DB credential chỉ lưu local .env gitignored;
- Alembic upgrade head;
- verify current revision == migration head;
- seed RBAC;
- tạo AutoPost ADMIN đầu tiên;
- ADMIN password Argon2 hashed;
- sau DB + migration + ADMIN success:
  - AUTH_ENFORCE=true
  - PUBLISH_RUNTIME_ENABLED=true
  - PUBLISH_EXECUTION_ENABLED=false

Recovery:
- nếu migration đã xong nhưng tạo ADMIN lỗi:
  - giữ DATABASE_URL đã xác minh;
  - ép auth/runtime/execution về false;
  - run setup lần sau tiếp tục được.

Start preflight:
- không chỉ SELECT 1;
- check `alembic_version`;
- stale migration → chặn startup và yêu cầu Setup_Database.

Verified:
- check-only missing PostgreSQL → exit 2
- setup missing PostgreSQL → exit 21
- .env byte-for-byte không đổi ở missing PostgreSQL path
- provisioning helpers/unit tests PASS
- ADMIN bootstrap/auth test bằng CSDL tạm PASS
- SQLite migration thật PASS
- PostgreSQL migration SQL offline PASS

Chưa verified:
- actual PostgreSQL server provisioning live trên máy dev.

---

# 26. CURRENT TEST STATUS

Tại checkpoint sau Database Setup:

**109/109 automated tests PASS**

Test files hiện có gồm:
- test_auth.py
- test_content_domain.py
- test_excel_import.py
- test_publish_tasks.py
- test_smart_batch_resilience.py
- test_youtube_check_status.py
- test_ai_pipeline.py
- test_content_quality.py
- test_db_schema.py
- test_publishing_runtime.py
- test_publish_schedule_api.py
- test_batch_progress.py
- test_team_environment.py
- test_team_setup_contract.py
- test_database_setup.py
- test_locator_healer.py

Ngoài test:
- Python compileall: PASS
- `import main`: PASS
- `pip check`: PASS
- `git diff --check`: PASS
- SQLite Alembic upgrade: PASS
- PostgreSQL Alembic offline SQL compile: PASS

Không fabricate E2E publishing success numbers cho báo cáo nếu chưa chạy thí nghiệm thật.

---

# 27. EXACT COMMIT CHAIN KLCN

Theo thứ tự:

- `c1bf686` — Checkpoint local changes before KLCN refactor
- `82fa9f2` — Add KLCN PostgreSQL persistence foundation
- `e46d34e` — Add KLCN authentication and RBAC
- `4882de4` — Fix startup without PostgreSQL in compatibility mode
- `7d35bda` — Handle existing AutoPost server gracefully
- `772f687` — Sync KLCN system analysis and design docs
- `714546f` — Add Product Media and Content domain baseline
- `f8429a2` — Add idempotent Excel import pipeline
- `ee13b49` — Add persistent AI generation pipeline
- `9b8407e` — Add persistent publish task lifecycle
- `92ee9e4` — Improve Gemini resilience and model fallback
- `b6ba640` — Harden smart batch against Gemini overload
- `147c956` — Add Gemini model cooldown across batch requests
- `288a99a` — Fix YouTube completed checks detection
- `9b222fd` — Add TF-IDF content quality scoring
- `2494aa5` — Redesign UI with simple elevated cards
- `e3a4596` — Add compact video grid and live progress modal
- `866248f` — Complete durable publishing runtime
- `27b26e9` — Add reproducible team setup workflow
- `be7910b` — Add PostgreSQL team database setup

Current HEAD trước commit handoff:
- `be7910b`

---

# 28. TEAM QA / PHÂN CÔNG TEST

Developer tests hiện tại không đồng nghĩa Phong nhận luôn QA của Sơn.

Phân tách hợp lý:

### Phong / development
- unit test
- integration test
- regression test
- architecture
- core implementation

### Sơn / QA
- test plan
- manual functional test
- E2E test
- setup trên máy độc lập
- login/session/browser scenarios
- CAPTCHA/2FA user-intervention test
- cross-machine test
- evidence/screenshots
- metrics
- experiment Week 10/11
- test report

Sơn nên clone source mới trên máy khác, chạy:
- Setup_AutoPost
- Setup_Database nếu full persistent
- Start
- test theo test cases độc lập.

---

# 29. DEMO / PRESENTATION SAFE SCRIPT

Demo ngắn 3–5 phút nên theo:

1. GitHub / branch hiện tại
2. Excel + video input
3. Product/Media/Content models
4. persistent AI pipeline
5. ContentVersion + Human Review
6. Quality Analysis TF-IDF/Cosine
7. Schedule/PublishTask states
8. Worker/retry/recovery
9. Grid + modal progress UI
10. test suite

Câu trạng thái an toàn:

> Hiện em đã có phần quản lý dữ liệu, nhập Excel, lưu lịch sử AI, version nội dung và quality scoring. Publishing đã có Schedule, PublishTask, retry, stale-task recovery, Worker và Publishing Gateway baseline. Browser Automation cũ được bọc qua adapter thay vì viết lại. Team Setup và Database Setup cho phép thành viên khác dựng môi trường độc lập để QA. Phần tiếp theo là hoàn thiện Platform Adapter theo ba mode, session/account health và E2E intervention.

DB caveat:

> Cấu trúc, migration và setup workflow PostgreSQL đã có; migration được kiểm tra bằng SQLite và PostgreSQL offline compile. PostgreSQL server live trên máy phát triển hiện chưa provision, nên nhóm chưa coi đó là live PostgreSQL validation.

---

# 30. ROADMAP TỪ CHECKPOINT NÀY

## Tuần 7 — NEXT

Ưu tiên:

1. **PlatformAccount session/credential management**
2. **Publishing Gateway đủ 3 mode**
   - OFFICIAL_API
   - ASSISTED
   - BROWSER_AUTOMATION
3. **Account-level session health**
4. **Circuit breaker theo PlatformAccount**
   - session expired
   - CAPTCHA
   - 2FA/checkpoint
5. pause các task cùng account khi account bị BLOCKED
6. resume sau user intervention
7. official API adapters nếu authorization thực tế cho phép
8. API/UI status cho PlatformAccount health

Không bypass CAPTCHA/2FA.

## Tuần 8

- Assisted flow rõ ràng
- Playwright controlled
- selector fallback
- logging/evidence
- session recovery
- platform-specific adapter polish

## Tuần 9

- Dashboard persistent
- approval queue
- calendar
- Schedule/PublishTask status
- dùng DB state thay batch-state RAM
- statistics cards

## Tuần 10

- E2E
- CAPTCHA/2FA intervention
- cross-machine QA
- setup reliability
- failure/retry/recovery test evidence

## Tuần 11

- experiment
- success rate
- latency
- retry
- AI cost
- publishing mode comparison
- manual vs system processing time
- Quality score vs human rating
- không fabricate số liệu

## Tuần 12

- report
- slide
- packaging/installer polish
- demo build

---

# 31. INSTALLER / EXE DIRECTION

Chưa build installer chính thức ngay.

Target cuối:

```text
AutoPost-Pro-Setup.exe
→ bundled runtime/dependencies
→ system preflight
→ local data dirs
→ database bootstrap
→ first-run wizard
→ AI key
→ accounts/session setup
→ AutoPost Pro.exe
```

Không bundle:
- browser profile của dev
- cookies
- Gemini key
- platform login
- secrets

Mốc hợp lý prototype installer:
- sau Tuần 9–10 khi architecture ổn định hơn.

Team setup hiện tại là baseline để tái sử dụng logic preflight trong installer sau này.

---

# 32. IMPORTANT DO-NOT-DO LIST

Agent tiếp theo cần giữ các ranh giới sau:

1. Không xóa/đổi Playwright engine wholesale nếu chưa có lý do và migration path.
2. Không bypass CAPTCHA/2FA.
3. Không tự động bật real publishing execution.
4. Không commit .env/API key/cookies/browser profiles.
5. Không hardcode path theo máy Jony.
6. Không coi Excel là runtime DB.
7. Không publish AI output trực tiếp trước human review.
8. Không gọi TF-IDF cosine là deep semantic similarity.
9. Không nói Redis/Celery đã triển khai.
10. Không nói live PostgreSQL đã validated nếu chưa chạy live.
11. Không fabricate experiment metrics.
12. Không xóa browser profiles (~9GB trước đây) nếu user chưa explicit cho phép.
13. Không làm dangerous machine operations.
14. Không đổi current KLCN branch sang experiment branch khi chưa explicit.
15. Không làm cho Setup/Database setup âm thầm cài software hệ thống.

---

# 33. OLD BROWSER PROFILE NOTE

Trước đây đã đo approximate:
- browser_profile ~6128.94 MB
- browser_profile_kenh_2 ~3020.38 MB
- browser_profile_kenh_3 ~89.23 MB
- browser_profile_kenh_4 ~48.6 MB

Tổng khoảng 9.3GB.

Các folder này local/gitignored.
Không delete nếu user chưa yêu cầu rõ.

---

# 34. FILES QUAN TRỌNG CHO AGENT MỚI

Đọc trước khi sửa:

- `docs/KLCN_SYSTEM_ANALYSIS_DESIGN_SYNC.md`
- file handoff này
- `TEAM_SETUP.md`
- `.env.example`
- `core/db/models.py`
- `core/domain_states.py`
- `core/ai_pipeline/service.py`
- `core/content_quality/`
- `core/publishing/service.py`
- `core/publishing/scheduler.py`
- `core/publishing/queue.py`
- `core/publishing/worker.py`
- `core/publishing/gateway.py`
- `core/publishing/browser_adapter.py`
- `core/publishing/runtime.py`
- `core/publishing/schedule_router.py`
- `core/publishing/account_health.py`
- `core/publishing/account_router.py`
- `migrations/versions/b7e31f4a920d_add_platform_account_health.py`
- `tools/team_environment.py`
- `tools/database_setup.py`
- `core/runtime_paths.py`
- `TEST_BUILD.md`
- `AutoPost_Pro_Test.spec`
- `Build_Test_EXE.bat`
- `Setup_Build_Environment.bat`
- `tools/frozen_http_smoke.py`
- `tests/`

---

# 35. QUICK CHECK COMMANDS

PowerShell không dùng `&&` trong môi trường hiện tại. Dùng `;` + `$LASTEXITCODE`.

Python dev known:
`C:\Users\jony\AppData\Local\Programs\Python\Python39\python.exe`

Team workflow ưu tiên:
`\.venv\Scripts\python.exe`

Full tests:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Compile:

```powershell
.\.venv\Scripts\python.exe -m compileall -q core engines main.py tests tools migrations
```

Dependency:

```powershell
.\.venv\Scripts\python.exe -m pip check
```

Team setup:
```text
Setup_AutoPost.bat
Start_AutoPost.bat
```

Full persistent setup:
```text
Setup_AutoPost.bat
Setup_Database.bat
Start_AutoPost.bat
```

Test Build:
```text
Setup_Build_Environment.bat
Build_Test_EXE.bat
```

---

# 36. CURRENT DEFINITION OF DONE

Tại checkpoint này, các milestone sau được coi là DONE baseline:

- PostgreSQL persistence foundation
- Auth/RBAC
- Product/Media/Content domain
- idempotent Excel import
- persistent AI pipeline
- Gemini resilience/fallback/cooldown
- ContentVersion workflow
- TF-IDF/Cosine quality algorithm + persistence + UI integration
- PublishTask lifecycle
- retry/backoff
- stale/crash recovery
- ScheduleTarget
- due scheduler
- database-backed queue
- PublishWorker
- Publishing Gateway baseline
- Assisted adapter baseline
- BrowserAutomation adapter baseline
- exception propagation from legacy engines
- UI elevated-card redesign
- compact video grid
- detail progress modal
- batch partial-error status
- YouTube completed-check classifier fix
- reproducible Team Setup
- Database Setup workflow
- dependency lock/preflight
- reproducible single-file QA Test Build baseline
- frozen resource/runtime path separation
- frozen import/resource/psycopg smoke
- frozen HTTP startup + dashboard smoke
- PlatformAccount health state baseline
- account-level circuit breaker
- pause/resume publish task theo PlatformAccount
- blocked schedule recovery theo account health
- PlatformAccount health API + RBAC ownership
- Publishing Gateway routing baseline đủ 3 mode
- Official API fail-safe placeholder (không gọi network)
- 130 automated tests baseline

Chưa DONE:
- Official API adapter thật cho platform/authorization phù hợp
- live session health probe / credential refresh theo từng platform
- UI quản lý PlatformAccount health/resume/disable/enable
- DB-backed dashboard/calendar
- full E2E publishing experiment
- live PostgreSQL provisioning validation on current dev machine
- fully self-contained installer (Chrome/PostgreSQL bundling/first-run wizard)
- live Browser Automation E2E from frozen EXE
- live full persistent/RBAC flow from frozen EXE against PostgreSQL
- Week 11 experiment metrics
- final report/slides

---

# 37. FIRST TASK FOR NEXT CHAT/AGENT

Baseline control-plane Tuần 7 đã hoàn tất. Nếu user nói “tiếp tục lấy điểm” hoặc “tiếp tục roadmap”, tiếp tục **phần còn lại của Tuần 7 / cầu nối sang Tuần 8**:

```text
Platform session health probe
├─ Browser/session profile presence + health evidence
├─ no CAPTCHA/2FA bypass
├─ read-only / controlled probe where possible
└─ update PlatformAccount health state

+
UI account health controls
+
DB-backed status presentation
+
controlled E2E adapter tests
```

Official API chỉ triển khai thật khi có API/authorization hợp lệ; placeholder hiện tại không được mô tả như integration hoàn chỉnh.

Không nhảy sang installer hoặc polish nhỏ nếu user không đổi ưu tiên.

---

# 38. LUẬT BẮT BUỘC VỀ HANDOFF SAU MỖI PHIÊN CHỈNH SỬA

Đây là quy tắc vận hành bắt buộc cho toàn bộ project KLCN này:

> **Mỗi phiên làm việc có chỉnh sửa source code, cấu hình, migration, test, tài liệu kỹ thuật, setup/deployment hoặc thay đổi kiến trúc/trạng thái project đều phải cập nhật lại handoff/checkpoint trước khi kết thúc phiên.**

Yêu cầu cụ thể:

1. Không kết thúc một phiên chỉnh sửa mà handoff vẫn mô tả trạng thái cũ.
2. Sau khi code/test sạch và trước khi bàn giao, phải cập nhật file handoff authoritative này với:
   - những gì vừa thay đổi;
   - commit/checkpoint mới;
   - test status mới;
   - phần đã xác minh thật / chưa xác minh;
   - rủi ro hoặc giới hạn còn lại;
   - roadmap / first task tiếp theo.
3. Nếu phiên chỉ phân tích/thảo luận và không thay đổi artifact/project state thì không bắt buộc tạo commit handoff mới; nhưng nếu quyết định đó làm thay đổi roadmap/kiến trúc/ưu tiên chính thức thì vẫn phải cập nhật handoff.
4. Nếu có nhiều commit trong một phiên, handoff phải phản ánh trạng thái cuối cùng của toàn phiên, không chỉ commit đầu tiên.
5. Handoff phải được commit/push cùng nhánh đang làm khi có quyền và Git ở trạng thái hợp lệ.
6. Chat/agent mới phải đọc handoff trước khi tiếp tục chỉnh sửa.
7. Nếu handoff và source code mâu thuẫn, source tại checkpoint Git mới nhất là sự thật kỹ thuật; sau đó phải sửa handoff ngay để khớp source.

Mục tiêu của luật này là tránh mất context giữa các phiên/chat/agent và bảo đảm mọi lần tiếp tục đều bắt đầu từ đúng checkpoint thực tế.

---

# 39. SESSION CHECKPOINT — REPRODUCIBLE SINGLE-FILE QA TEST BUILD

Quyet dinh san pham trong phien nay: ap dung **triet ly phat hanh Test Build giong Hyperix** cho AutoPost, nhung khong copy may moc kien truc Hyperix. Project co ba tang:

```text
DEV        = source + .venv
TEST BUILD = single-file EXE cho Son/QA
RELEASE    = installer chinh thuc lam sau
```

Muc tieu cua Test Build baseline: thanh vien QA co the nhan mot file EXE va chay dashboard/app ma **khong can cai Python, pip, .venv hay source dependency**.

## Runtime path separation

Da them `core/runtime_paths.py` de tach:

- read-only resource root:
  - source mode: repo root;
  - frozen mode: PyInstaller `_MEIPASS`.
- writable app-data root:
  - source mode: repo root de giu compatibility;
  - frozen mode: `%LOCALAPPDATA%\AutoPostPro`;
  - test override: `AUTOPOST_DATA_DIR`.

Frozen writable data gom:
- local `.env` voi session secret random;
- workbook local;
- uploads/logs/screenshots;
- AI/Telegram/profile/locator/error settings;
- browser_profile* cua tung tester.

Khong ghi profile/settings vao PyInstaller temp bundle.

Da noi runtime path moi vao:
- `core/config.py`;
- `browser_setup.py`;
- `core/batch_manager.py`;
- `engines/base_engine.py`;
- AI settings;
- Telegram settings;
- error tracker;
- locator healer;
- profile name/platform settings trong `main.py`.

## Build isolation

Runtime source:
`.venv`

Build tooling:
`.build-venv`

`requirements-build.txt` pin:
`pyinstaller==6.16.0`

`Setup_Build_Environment.bat` tao build env rieng, cai `requirements.lock.txt` + build dependency va chay `pip check`. PyInstaller khong duoc cai vao runtime `.venv`.

## Single-file spec

`AutoPost_Pro_Test.spec` tao:
`AutoPost_Pro_Test.exe`

Bundle:
- web;
- workbook template;
- `.env.example`;
- `alembic.ini`;
- migrations;
- Playwright package/runtime pieces;
- psycopg/psycopg binary pieces.

Artifact output duoc copy sang:
`artifacts/test/AutoPost-Pro-Test-<git-sha>[-dirty].exe`

`artifacts/` va `.build-venv/` duoc gitignore.

## Build gates

`Build_Test_EXE.bat` co 6 gate:

1. full regression tests;
2. compile + source import smoke;
3. PyInstaller one-file build;
4. frozen import/resource smoke;
5. frozen HTTP startup/dashboard smoke;
6. SHA-256 + artifact size.

Frozen import/resource smoke xac minh:
- frozen runtime import thanh cong;
- web resource co trong bundle;
- workbook resource co trong bundle/local data;
- `psycopg.pq.__impl__ == binary`.

`tools/frozen_http_smoke.py`:
- chon localhost port tam;
- dung app-data temp;
- ep auth/runtime/execution ve safe state;
- khong tu mo browser;
- khoi dong chinh EXE;
- GET `/api/runtime-info`;
- xac minh `frozen=true` va dung data root;
- GET dashboard `/` va xac minh HTML;
- tu terminate process va cleanup temp data.

`AUTOPOST_PORT` duoc them de HTTP smoke/test co the dung cong tu do; default van 8000.

## Validation trong phien

Full source regression sau thay doi:
- **119/119 PASS**
- compileall PASS
- `import main` PASS
- `pip check` PASS
- `git diff --check` PASS

Packaging proof tren working tree:
- PyInstaller **6.16.0**
- one-file build PASS
- frozen import/resource smoke PASS
- `psycopg_impl=binary`
- HTTP runtime-info PASS
- dashboard HTML PASS
- size khoang **83.31 MB**

Mot artifact dirty proof da duoc tao trong qua trinh phat trien:
- `AutoPost-Pro-Test-557aee1-dirty.exe`
- SHA-256 cua vong smoke day du: `A3AC85EBBD69740A28DC69F931C3DE917C8AAD223449BA1B2917C608D73467D3`

Artifact dirty chi la proof-of-build trong phien, **khong phai ten artifact QA chinh thuc sau commit**.

## Clean QA artifact da xac minh

Sau khi source + handoff baseline duoc commit, pipeline day du da duoc chay lai tu working tree sach:

- Git checkpoint dung de dat ten artifact: `1a8703d`
- Artifact:
  - `artifacts/test/AutoPost-Pro-Test-1a8703d.exe`
- Size:
  - **83.31 MB**
- SHA-256:
  - `9C44C509E16C5C46B43A74396A27790D690AB1A82D82224FAD6D2883B4A6D683`

Clean build nay da PASS day du ca 6 gate:

1. **119/119 automated tests PASS**;
2. source compile/import PASS;
3. PyInstaller one-file PASS;
4. frozen import/resource smoke PASS;
5. frozen FastAPI + runtime-info + dashboard HTML smoke PASS;
6. SHA-256 artifact generation PASS.

Frozen smoke cua clean artifact xac minh:
- `frozen=True`;
- `psycopg_impl=binary`;
- bundled web resource hop le;
- workbook resource hop le;
- app-data temp override hop le;
- HTTP startup tren localhost port tam hop le;
- dashboard `/` render HTML hop le.

Day la **QA Test Build clean dau tien co du packaging proof** cua baseline moi. Artifact nam trong `artifacts/` da gitignore, khong commit binary vao source repo.

## Gioi han can noi dung

Test Build baseline **khong can Python/pip** tren may tester, nhung chua self-contained 100%:

- Chrome van can cho Browser Automation vi engine dung `channel="chrome"`;
- PostgreSQL Server van can cho full persistent/RBAC test;
- Gemini API key la cua tung tester;
- platform login/browser profile la cua tung tester;
- chua live E2E Browser Automation tu frozen EXE;
- chua live full persistent/RBAC tu frozen EXE voi PostgreSQL;
- build hien `console=True`, chua phai polished installer/windowed release;
- khong bundle secret/cookie/profile cua dev.

Huong packaging sau nay:
- first-run wizard;
- account/session health;
- DB bootstrap tu app;
- nghien cuu private/portable PostgreSQL hoac persistence packaging phu hop;
- browser runtime rieng neu muon bo dependency Chrome;
- icon/version metadata/windowed build;
- code signing;
- installer/update flow.

Tai lieu van hanh: `TEST_BUILD.md`.

## Next task sau packaging baseline

Packaging baseline da du de tiep tuc QA artifact song song. **Khong de packaging lam lech roadmap KLCN.**

Batch PlatformAccount health/circuit breaker du kien o checkpoint packaging nay **da duoc trien khai sau do tai source checkpoint `34a37f2`**. Trang thai moi xem muc 40 ben duoi.

---

# 40. SESSION CHECKPOINT — WEEK 7 PLATFORMACCOUNT HEALTH / CIRCUIT BREAKER

Source checkpoint:

`34a37f2 Add platform account health circuit breaker`

Muc tieu batch:

```text
PlatformAccount health
-> worker claim gate
-> account-level circuit breaker
-> pause/resume sibling tasks
-> blocked schedule recovery
-> health API/RBAC
-> Gateway route 3 mode
```

## PlatformAccount health state

State baseline:

```text
ACTIVE
├─ session/login error -> AUTH_REQUIRED
├─ CAPTCHA/2FA/checkpoint -> USER_ACTION_REQUIRED
├─ repeated transient failure -> BLOCKED
└─ user/admin disable -> DISABLED
```

Health fields moi tren `platform_accounts`:

- `health_reason`;
- `health_details`;
- `consecutive_failures`;
- `health_checked_at`;
- `blocked_at`.

Migration moi:

`b7e31f4a920d_add_platform_account_health.py`

Chain:

`a488ab672eba -> c9f42a1e7b11 -> f2d8a4b7c901 -> b7e31f4a920d`

Tong so bang van **19**.

## Circuit breaker behavior

- worker chi claim `PENDING/RETRYING` neu PlatformAccount `ACTIVE`;
- auth/session error -> account `AUTH_REQUIRED`, sibling task claimable cung account bi pause;
- CAPTCHA/2FA/checkpoint -> account `USER_ACTION_REQUIRED`, khong bypass;
- transient failure tang failure counter;
- den `PUBLISH_ACCOUNT_FAILURE_THRESHOLD` (default 3) -> account `BLOCKED`;
- khi account circuit mo, task `PENDING/RETRYING` cua account bi pause;
- schedule den han co target account khong ACTIVE -> `BLOCKED`, khong tao publish task;
- transition schedule sang BLOCKED dung conditional update de giam duplicate transition khi co nhieu scheduler;
- resume account -> ACTIVE, reset failure counter, waiting task -> RETRYING neu con attempt, schedule BLOCKED chua co task -> SCHEDULED khi tat ca target active;
- account DISABLED phai enable, khong cho resume truc tiep;
- khong cho resume account dang ACTIVE, tranh vo tinh requeue Assisted task dang doi user;
- Assisted Mode user-action-required la behavior binh thuong, khong lam account unhealthy;
- publish success reset transient failure counter neu account van ACTIVE.

## Health API + RBAC

Routes:

- `GET /api/platform-accounts/health`;
- `GET /api/platform-accounts/{account_id}/health`;
- `POST /api/platform-accounts/{account_id}/resume`;
- `POST /api/platform-accounts/{account_id}/disable`;
- `POST /api/platform-accounts/{account_id}/enable`.

Quyen:

- read: `publish.read`;
- mutate: `platform.manage`;
- non-admin chi xem/thao tac account cua chinh minh;
- Admin co the cross-user.

Schedule payload hien expose them `account_status` va `health_reason`.

## Publishing Gateway 3 mode

Default Gateway route baseline:

1. `ASSISTED` -> Assisted adapter;
2. `BROWSER_AUTOMATION` -> BrowserAutomationAdapter;
3. `OFFICIAL_API` -> OfficialApiPublishingAdapter **fail-safe placeholder**.

Official API placeholder:

- khong goi network;
- tra `FAILED / OFFICIAL_API_NOT_CONFIGURED`;
- muc dich la khong fake official API behavior khi chua co authorization/integration that.

Khong duoc bao cao rang Official API publishing da hoan tat.

## Validation

Focused health/runtime regression:
- **40/40 PASS** trong focused suite rong;
- sau khi siết invariant, focused health/runtime: **23/23 PASS**.

Full regression:
- **130/130 PASS**.

Static:
- compileall PASS;
- `import main` -> `WEEK7_MAIN_IMPORT_OK`;
- `pip check` -> no broken requirements;
- `git diff --check` PASS;
- Alembic single head: `b7e31f4a920d`.

Migration:
- temp SQLite real `upgrade head`: PASS;
- schema count: **19**;
- 5 health columns: PASS;
- current revision: `b7e31f4a920d`;
- PostgreSQL offline SQL compile: PASS.

## Chua live-validated / chua DONE

- PostgreSQL live tren dev machine;
- session health probe tren account platform that;
- browser profile login/expiry probe theo tung platform;
- Browser Automation E2E qua PublishWorker/Gateway moi;
- Official API publish that;
- UI account-health management;
- DB-backed dashboard/calendar/status;
- Week 11 experiment.

`PUBLISH_EXECUTION_ENABLED` van mac dinh **false**. Phien nay khong dang bai that, khong mo login browser, khong bypass CAPTCHA/2FA.

## Clean QA Test Build cho milestone Week 7

Sau khi source `34a37f2` va handoff baseline `45202a7` duoc commit, pipeline Test Build duoc chay lai tu working tree sach.

Artifact:

- `artifacts/test/AutoPost-Pro-Test-45202a7.exe`
- size: **83.32 MB**
- SHA-256:
  - `FD13FB1B5FD436C4D11119EDC148447FE1C17824AEB32FE8E0F9396445BFE061`

Pipeline Week 7 artifact PASS du 6/6 gate:

1. full regression **130/130 PASS**;
2. source compile/import smoke PASS;
3. PyInstaller one-file build PASS;
4. frozen import/resource smoke PASS;
5. frozen FastAPI runtime-info + dashboard HTML smoke PASS;
6. SHA-256 artifact generation PASS.

Frozen proof:

- `frozen=True`;
- `psycopg_impl=binary`;
- bundled web/workbook resource PASS;
- temporary writable app-data root PASS;
- FastAPI startup PASS;
- `/api/runtime-info` PASS;
- dashboard `/` HTML PASS.

Day la QA artifact tuong ung voi milestone PlatformAccount health/circuit breaker. Binary van nam trong `artifacts/` da gitignore, khong commit EXE vao source repo.

## Next recommended batch

```text
Session health evidence/probe
+ UI PlatformAccount health
+ DB-backed task/schedule status
+ controlled adapter E2E
```

Uu tien probe read-only/controlled. Chi tich hop Official API that khi platform va authorization cho phep.

---

# 41. SESSION CHECKPOINT — SUPPORT CENTER / GUEST AUTH / ROLE PORTALS

Source milestone:

- commit: `2ba814a Add guest support center and role portals`;
- da push `origin/klcn-refactor`;
- QA artifact duoc build tu working tree sach o chinh commit `2ba814a`.

## Yeu cau nguoi dung da chot

User thuong co hai cach dung app:

1. dung AutoPost nhu hien tai ma **khong can dang nhap**;
2. tuy chon tao tai khoan de mo Support Center va chat voi CSKH.

He thong bo sung giao dien rieng cho:

- `USER`;
- `SUPPORT` / CSKH;
- `TECHNICIAN` / Ky thuat vien;
- `ADMIN`.

Module nay la **operational extension**, khong thay the workflow loi cua KLCN:

`AI -> Review -> Schedule -> Publish -> Monitor`.

## Guest access va Auth boundary

Config moi:

- `GUEST_TOOL_ACCESS_ENABLED=true` mac dinh.

Khi guest mode bat:

- dashboard `/` van mo khong can login;
- legacy tool endpoints cho video/AI/batch/profile/settings van dung duoc nhu truoc;
- Support/persistent/admin APIs van strict account/RBAC;
- dashboard co nut `Dang nhap / Ho tro`, nhung login la optional cho user thuong.

Khi guest mode tat:

- `/` quay ve strict auth redirect;
- legacy tool API quay ve auth/permission enforcement.

`AUTH_ENFORCE=true` khong con duoc mo ta la “toan bo app bat buoc login”. Nghia dung la persistent/support/admin route enforce account; legacy tool access van phu thuoc `GUEST_TOOL_ACCESS_ENABLED`.

## Auth / role baseline moi

Legacy KLCN roles duoc giu de tuong thich:

- `ADMIN`;
- `EDITOR`;
- `PUBLISHER`;
- `VIEWER`.

Operational roles bo sung:

- `USER`: tao/xem ticket cua chinh minh, gui customer message;
- `SUPPORT`: doc ticket, reply, assign, escalate, resolve, internal note;
- `TECHNICIAN`: doc ticket ky thuat, reply, internal note, technical status update;
- `ADMIN`: all permissions.

Public registration:

- `POST /api/auth/register`;
- client **khong** duoc chon role;
- moi public account luon tao role `USER`;
- password van Argon2 hash;
- registration thanh cong tao session ngay.

Public session API:

- `GET /api/auth/session`;
- tra authenticated false neu chua login/invalid session.

Staff account `SUPPORT` / `TECHNICIAN` do Admin tao.

## Support persistence

Models moi:

### `SupportTicket`

- UUID id;
- creator/assignee;
- subject;
- category;
- priority;
- status;
- `escalated_to_role`;
- optional `related_entity_type/id`;
- `diagnostic_context` JSON;
- resolved/closed timestamps.

### `SupportMessage`

- UUID id;
- ticket;
- sender;
- visibility `CUSTOMER` / `INTERNAL`;
- body;
- created_at.

Migration:

- `d91a7c5e4b20_add_support_center.py`;
- down revision: `b7e31f4a920d`.

Migration chain hien tai:

`a488ab672eba -> c9f42a1e7b11 -> f2d8a4b7c901 -> b7e31f4a920d -> d91a7c5e4b20`

Single Alembic head:

- `d91a7c5e4b20`.

Schema validation:

- temp SQLite real `upgrade head`: PASS;
- **21 tables** tinh ca `alembic_version`;
- `support_tickets`: PASS;
- `support_messages`: PASS;
- PostgreSQL offline SQL compile: PASS cho ca hai bang moi.

Khong duoc noi da live-validate PostgreSQL tren dev machine.

## Support API

Prefix:

- `/api/support`.

Routes:

- `GET /tickets`;
- `POST /tickets`;
- `GET /tickets/{ticket_id}`;
- `POST /tickets/{ticket_id}/messages`;
- `POST /tickets/{ticket_id}/assign`;
- `POST /tickets/{ticket_id}/escalate`;
- `PUT /tickets/{ticket_id}/status`;
- `GET /staff`.

Ticket states:

- `OPEN`;
- `IN_PROGRESS`;
- `WAITING_USER`;
- `ESCALATED`;
- `FIX_IN_PROGRESS`;
- `FIX_READY`;
- `VERIFYING`;
- `RESOLVED`;
- `CLOSED`.

Categories baseline:

- `GENERAL_HELP`;
- `ACCOUNT_SESSION`;
- `AI_GENERATION`;
- `SCHEDULER`;
- `PUBLISHING`;
- `PLATFORM_UI_CHANGED`;
- `SELECTOR_FAILURE`;
- `SYSTEM_LOGIC`;
- `PERFORMANCE`;
- `OTHER`.

## Privacy / visibility rule

- `CUSTOMER`: user va staff thay;
- `INTERNAL`: chi `SUPPORT / TECHNICIAN / ADMIN` thay;
- neu USER co tinh gui visibility `INTERNAL`, server ep ve `CUSTOMER`;
- user khac khong doc duoc ticket cua user hien tai;
- Technician khong doc duoc ticket escalate rieng cho `ADMIN`;
- action support duoc ghi `ActivityLog`.

Ticket detail query dung `populate_existing=True` de response chat sau commit khong tra relationship cache cu.

## Escalation workflow

```text
USER
  -> OPEN + public chat

SUPPORT
  -> IN_PROGRESS / WAITING_USER
  -> public reply / internal note
  -> assign
  -> ESCALATED -> TECHNICIAN / ADMIN

TECHNICIAN
  -> FIX_IN_PROGRESS
  -> FIX_READY
  -> VERIFYING
  -> RESOLVED

USER/SUPPORT
  -> CLOSED
```

Technician chi duoc technical-state update, khong duoc dung workflow status cua CSKH nhu `WAITING_USER`.

## UI rieng theo role

Pages:

- `/login`: Login + Register USER + Continue as Guest;
- `/support`: User Support portal;
- `/staff/support`: CSKH portal;
- `/staff/technical`: Technician portal;
- `/admin`: Admin console;
- `/`: dashboard chinh voi account-aware header controls.

Backend route gate:

- `/support`: USER or ADMIN;
- `/staff/support`: SUPPORT or ADMIN;
- `/staff/technical`: TECHNICIAN or ADMIN;
- `/admin`: ADMIN.

Khong chi dua vao frontend hide/show.

UI implementation:

- `web/portal.css` shared role UI;
- `web/support_portal.js` ticket/chat/polling/assign/escalate/status;
- `web/admin_portal.js` users/roles/account status/support overview;
- poll support ~3.5s, REST-based baseline;
- user-provided text duoc escape truoc khi render;
- ticket create thu diagnostic context gom page, user-agent, timestamp va runtime info neu doc duoc.

## Validation authoritative

Focused gate gan feature:

- Auth/Support/Guest/UI/schema/packaging: **39/39 PASS**;
- post-final-message change gate: **26/26 PASS**.

Full regression final:

- **147/147 PASS**.

Static/runtime source checks:

- `git diff --check`: PASS;
- `node --check web/script.js`: PASS;
- `node --check web/support_portal.js`: PASS;
- `node --check web/admin_portal.js`: PASS;
- compileall: PASS;
- `import main` -> `SUPPORT_FINAL_MAIN_IMPORT_OK`;
- `pip check` -> no broken requirements;
- Alembic single head -> `d91a7c5e4b20`.

Synthetic `RuntimeError("synthetic platform error")` trong batch regression la intentional test path va test van PASS.

## Clean QA Test Build — Support Center milestone

Artifact:

- `artifacts/test/AutoPost-Pro-Test-2ba814a.exe`;
- size: **87,394,811 bytes / 83.35 MB**;
- SHA-256:
  - `96730306AB8777031A5778A9104DB76CF7894C3CECD5E47FAE47E65D0DE0311B`.

Pipeline PASS du **6/6 gate**:

1. full regression **147/147 PASS**;
2. source compile/import smoke PASS;
3. PyInstaller one-file build PASS;
4. frozen import/resource smoke PASS;
5. frozen HTTP startup/dashboard/login smoke PASS;
6. SHA-256 + artifact info PASS.

Frozen proof:

- `frozen=True`;
- `psycopg_impl=binary`;
- required role/login/support web resources bundled;
- `/api/runtime-info` PASS;
- dashboard `/` HTML PASS;
- `/login` Login/Register HTML PASS;
- FastAPI startup PASS tren temporary port `65045`;
- temporary writable app-data root PASS.

Artifact duoc build tu working tree sach o source commit `2ba814a`. `artifacts/` van gitignore, khong commit EXE vao repo.

PyInstaller co warning ve optional hidden imports (`pysqlite2`, `MySQLdb`, `psycopg2`) va mot collect warning dau cho `psycopg_binary`, nhung frozen smoke xac nhan runtime dung `psycopg_impl=binary`; cac warning nay khong lam build gate fail.

## Safety / caveat

- Support ticket/chat persistence can PostgreSQL;
- dev machine chua live PostgreSQL validation;
- Guest tool van chay khong login khi guest mode true;
- login/register page co the render trong compatibility mode, nhung register/chat persistent can database;
- `PUBLISH_EXECUTION_ENABLED=false` van la default safe state;
- feature nay khong mo browser login va khong dang bai that;
- Browser Automation qua worker/gateway moi van chua live E2E;
- Official API van fail-safe placeholder;
- CAPTCHA/2FA khong bypass.

## Next recommended batch sau Support Center

Quay lai thesis core roadmap, khong de Support Center lan sang requirement chinh:

```text
Session health evidence/probe
+ UI PlatformAccount health
+ DB-backed task/schedule status
+ controlled adapter E2E
```

Uu tien read-only/controlled probes va evidence cho Week 7-10. Support Center chi la extension van hanh giup user bao loi va team triage khi logic/selector/session/platform UI thay doi.

---

# 42. SESSION CHECKPOINT — LOCAL SESSION EVIDENCE + PERSISTENT PUBLISHING DASHBOARD

Source milestone:

- commit: `a9ee294 Add persistent publishing health dashboard`;
- local va `origin/klcn-refactor` deu o `a9ee294` truoc khi sua handoff;
- working tree sach truoc QA build.

Batch nay tiep tuc roadmap thesis core sau Support Center:

```text
PlatformAccount local health evidence
-> permission-gated persistent dashboard
-> DB Schedule / PublishTask visibility
-> owner scoping hardening
-> safe runtime status
```

## Local PlatformAccount probe — READ-ONLY / SIDE-EFFECT-FREE

Core:

- `core/publishing/account_health.py`
- function `probe_platform_account_local(account)`.

Endpoint:

- `GET /api/platform-accounts/{account_id}/probe`.

Probe nay **khong phai live session check**. Contract bat buoc:

- khong mo Chrome/browser;
- khong doc/chinh sua cookie;
- khong network access;
- khong login platform;
- khong publish;
- `side_effect_free=true`;
- `browser_opened=false`;
- `network_accessed=false`;
- `login_verified=false`.

Readiness evidence theo mode:

### Assisted

- readiness: `READY_FOR_ASSISTED`.

### Official API

- co credential reference -> `CREDENTIAL_REFERENCE_PRESENT_UNVERIFIED`;
- khong co -> `OFFICIAL_API_NOT_CONFIGURED`;
- khong goi API network de xac minh credential.

### Browser Automation

- sanitize profile name truoc khi resolve local path;
- chi kiem tra thu muc/profile marker cuc bo;
- markers baseline gom `Local State`, `Default`, `First Run`;
- co local evidence -> `PROFILE_PRESENT_UNVERIFIED`;
- khong co -> `PROFILE_MISSING`;
- **khong duoc dien giai `PROFILE_PRESENT_UNVERIFIED` la login con song**.

Neu PlatformAccount dang unhealthy:

- auth/user intervention/block -> readiness `INTERVENTION_REQUIRED`;
- disabled -> `DISABLED`.

Health API payload hien co them `local_probe` de UI hien evidence ma khong tu mo browser.

## Persistent Publishing Dashboard

Dashboard `/` co panel moi:

- DOM id: `publishing-health-panel`;
- hidden by default;
- chi hien khi user da login va co permission `publish.read`.

Panel doc persistent APIs:

- `/api/platform-accounts/health`;
- `/api/publish-schedules?limit=12`;
- `/api/publish-tasks?limit=12`;
- `/api/publishing-runtime`.

Refresh baseline:

- poll khoang **10 giay** khi panel duoc phep hien.

Summary cards:

- PlatformAccount count;
- Schedule count;
- PublishTask count;
- worker/runtime state.

Sections:

- PlatformAccount Health;
- Schedule;
- PublishTask.

UI ghi ro local probe limitation:

> Probe cuc bo an toan: khong mo Chrome, khong goi nen tang va khong xac nhan phien dang nhap live. Trang thai profile co mat chi la bang chung cau hinh tren may.

Rendering contract:

- data moi tu API duoc render bang DOM `textContent`;
- khong dung unsafe HTML cho persistent API values.

## PlatformAccount actions tren dashboard

Neu principal co `platform.manage`, UI co the:

- disable account;
- enable account;
- resume blocked/intervention account;
- chay local probe.

Local probe alert hien ro:

- readiness;
- browser opened?;
- network accessed?;
- live login verified?.

Dashboard **khong** cung cap nut runtime tick hoac bat publishing execution.

`PUBLISH_EXECUTION_ENABLED=false` van la default safety gate.

## PublishTask ownership hardening

API baseline da duoc siết de tranh cross-user access:

- Publisher chi list task thuoc account/content scope cua minh;
- Publisher chi claim task cua minh;
- Publisher khong doc task nguoi khac;
- Publisher khong transition task nguoi khac;
- Publisher khong tao task voi PlatformAccount cua user khac;
- Admin co the doc/manage cross-user theo quyen;
- Viewer co the read theo permission nhung khong claim.

Regression moi:

- `tests/test_publish_task_ownership_api.py`.

## Schedule ownership hardening

- Publisher khong list/read schedule cua Admin/user khac;
- Publisher khong schedule vao PlatformAccount cua user khac;
- Admin co the xem tat ca schedule owner;
- Admin co the schedule cross-user khi role/permission cho phep;
- viewer read-only;
- unauthenticated persistent schedule API bi reject khi auth enforced.

## Runtime status safety

- persistent dashboard chi doc `/api/publishing-runtime`;
- runtime status duoc redacted phu hop voi role;
- runtime tick API la Admin-only trong regression;
- dashboard khong expose runtime tick / execution-enable action.

## UI / source files lien quan

Milestone `a9ee294` chinh sua:

- `core/publishing/account_health.py`;
- `core/publishing/account_router.py`;
- `core/publishing/router.py`;
- `core/publishing/schedule_router.py`;
- `core/publishing/scheduler.py`;
- `core/publishing/service.py`;
- `web/index.html`;
- `web/script.js`;
- `web/style.css`;
- `tools/frozen_http_smoke.py`;
- `tests/test_platform_account_health.py`;
- `tests/test_platform_account_health_api.py`;
- `tests/test_publish_schedule_api.py`;
- `tests/test_publish_task_ownership_api.py`;
- `tests/test_publishing_dashboard_ui.py`;
- `tests/test_test_build_packaging.py`;
- docs sync.

## Validation authoritative

Focused persistent-publishing suite:

- **42/42 PASS**.

Focused set gom:

- PlatformAccount health;
- health API;
- schedule API;
- PublishTask ownership API;
- persistent dashboard UI contract;
- Test Build packaging contract.

Full source regression:

- **164/164 PASS**.

Static/runtime:

- compileall: PASS;
- `import main` -> `PERSISTENT_DASHBOARD_MAIN_IMPORT_OK`;
- `pip check`: PASS, no broken requirements;
- `node --check web/script.js`: PASS;
- `git diff --check`: PASS.

Synthetic `RuntimeError("synthetic platform error")` trong test batch progress la intentional regression path va test PASS.

## Clean QA artifact — `a9ee294`

Artifact hien tai:

- `artifacts/test/AutoPost-Pro-Test-a9ee294.exe`;
- size: **87,402,521 bytes / 83.35 MB**;
- SHA-256:
  - `E951022B1A5CD439FEE0A65B58BEE13D4222C2F7DEE107DD0E9E98CD54986BD2`;
- `.sha256.txt` da duoc doi chieu va match hash;
- `artifacts/` van gitignored.

Build evidence:

1. full regression trong build: **164/164 PASS**;
2. source compile/import smoke: PASS;
3. PyInstaller one-file EXE: build thanh cong;
4. frozen import/resource smoke: PASS;
5. frozen HTTP startup/dashboard/login smoke: PASS;
6. SHA-256 + size: PASS.

Frozen proof:

- `frozen=True`;
- `psycopg_impl=binary`;
- temporary writable app-data root: PASS;
- bundled web resource: PASS;
- `/api/runtime-info`: PASS;
- dashboard + **persistent publishing panel HTML**: PASS;
- `/login` Login/Register HTML: PASS;
- HTTP smoke FastAPI port: `52893`.

### Packaging incident can ghi nho

Lan chay `Build_Test_EXE.bat` nay:

- test + PyInstaller build thanh cong;
- pipeline bi exit `58` tai buoc copy artifact vi **artifact `a9ee294` cu dang duoc chinh process Test Build cu giu lock**;
- process lock xac dinh chinh xac: `AutoPost-Pro-Test-a9ee294.exe`, PID `10596`;
- chi dung dung QA test process do, khong dung process he thong/user khac;
- copy EXE moi tu `dist/test/AutoPost_Pro_Test.exe` sang artifact thanh cong, size 1:1;
- gate frozen smoke + HTTP smoke + hash duoc chay lai thu cong va deu PASS;
- HTTP smoke moi de lai process QA PID `20996`; process nay da duoc dung sau khi evidence thu thap xong;
- sau cleanup, process count cua artifact `a9ee294` = 0.

Vi vay: **6 functional gates deu PASS**, nhung khong duoc mo ta la mot lan pipeline tu dong 6/6 lien mach; co mot artifact-lock recovery o giua.

PyInstaller warning optional van ton tai:

- `pysqlite2` missing;
- `MySQLdb` missing;
- `psycopg2` missing;
- initial collect warning cho `psycopg_binary`.

Frozen proof `psycopg_impl=binary` xac nhan backend binary thuc te duoc bundle va load thanh cong.

## Chua live-validated / khong duoc overclaim

- local probe **khong** xac minh live login/session;
- chua mo browser de probe;
- chua call platform network trong probe;
- chua live Browser Automation E2E qua Worker/Gateway moi;
- chua real post;
- chua live PostgreSQL tren dev machine;
- Official API van fail-safe placeholder;
- chua co platform-specific read-only session verifier duoc authorization ro rang;
- CAPTCHA/2FA khong bypass.

## Next recommended batch

Milestone local evidence + persistent status UI da co baseline. Huong tiep theo nen chuyen sang **Week 8 controlled adapter evidence**:

```text
BrowserAutomationAdapter controlled E2E harness
+ selector/error evidence capture
+ platform-specific session evidence neu co cach read-only an toan
+ CAPTCHA/2FA -> USER_ACTION_REQUIRED evidence
+ QA cases tren may rieng cua Son
```

Nguyen tac:

- khong live post neu chua explicit authorize;
- khong bypass CAPTCHA/2FA;
- uu tien dry-run / mocked / controlled page evidence;
- neu can live browser session thi user phai chu dong cho phep va su dung account test/authorized.

---

# 43. SESSION CHECKPOINT — WEEK 1–7 RUBRIC CLOSURE

Documentation milestone:

- `e9a9138 Close Week 1-7 rubric traceability`;
- source/runtime code khong doi trong batch nay; code milestone van la `a9ee294`.

## Authority duoc chot lai

User da cung cap de cuong chinh thuc:

- `CNTT-KLCN166_NgoDuongHa.docx`;
- nam hoc 2026-2027, dinh huong Tich hop;
- thoi gian 11/08/2026 -> 03/11/2026.

De cuong nay la authority cho roadmap/rubric tu checkpoint #43 tro di.

Khac voi draft cu:

- khong bat buoc ReactJS;
- khong bat buoc email marketing;
- khong bat buoc SEO;
- stack ngon ngu ghi Python, JavaScript, HTML/CSS, SQL;
- Redis/Celery duoc liet ke trong moi truong thuc hien.

## Artifact closure moi

Them:

- `docs/KLCN_WEEK1_7_CLOSURE.md`.

Tai lieu nay dong bo de cuong voi source va chot evidence:

### Week 1

- legacy/manual workflow va problem statement;
- scope in/out;
- authorization/anti-bot safety boundary;
- CAPTCHA/2FA -> user intervention, khong bypass;
- bang metric can cho experiment: AI success/latency/retry/token/cost, publish outcome/retry, selector/session/recovery, processing time va manual comparison.

Khong tu nhan da thuc hien platform-specific legal/ToS audit ngoai noi dung de cuong. Neu bao cao ve ToS cu the cua tung platform sau nay phai co evidence/tai lieu chinh thuc tai thoi diem do.

### Week 2

- functional requirements FR-01..FR-11;
- non-functional requirements NFR-01..NFR-10;
- Business Use Case diagram + specification;
- System Use Case diagram + specification;
- analysis class diagram;
- implementation-aligned design class diagram;
- workflow va team responsibility boundary.

Phan cong hien co evidence:

- Phong: development/architecture/unit-integration-regression;
- Son: QA/manual/E2E/cross-machine/evidence/experiment;
- chua co authoritative artifact de tu y gan nhiem vu cu the cho Tu, nen khong fabricate phan cong.

### Week 3–7

Traceability duoc doi chieu voi implementation:

- Week 3: architecture/CSDL/Publishing Gateway/task state -> baseline co;
- Week 4: DB/media/content/Excel import/mapping -> source baseline co;
- Week 5: AI pipeline/prompt/schema/rate-limit/cost -> baseline co;
- Week 6: scheduler/durable queue/retry/crash recovery -> baseline co;
- Week 7: adapter routing 3 mode/account health/session-readiness control plane -> baseline co.

Week 7 **khong** duoc overclaim live evidence:

- Official API van placeholder fail-safe;
- local profile probe khong xac nhan live login;
- chua BrowserAutomationAdapter E2E qua Worker/Gateway moi;
- chua real post.

## System design sync duoc sua de khop source

`docs/KLCN_SYSTEM_ANALYSIS_DESIGN_SYNC.md` duoc cap nhat:

- target diagram khong con ghi sai rang runtime hien tai dung Redis/Celery;
- queue hien tai duoc ghi dung la `PublishTask` durable queue / `DatabasePublishQueue`;
- note cu noi Content transition/invariant chua implement da duoc sua;
- note cu noi worker locking/retry chua implement da duoc sua.

## Redis/Celery — deviation phai giu ro

De cuong liet ke Redis/Celery trong moi truong, nhung source hien tai **khong co Redis/Celery**.

Source dang dung:

- `DatabasePublishQueue`;
- `PublishTask` rows;
- conditional claim;
- idempotency;
- persisted retry/backoff;
- stale lock/crash recovery.

Khong duoc bao cao Redis/Celery da trien khai.

Huong xu ly:

1. giu database-backed queue neu GVHD chap nhan nhu implementation tuong duong theo kien truc hien tai; hoac
2. them broker Redis/Celery sau neu GVHD yeu cau dung dung technology stack.

Khong doi queue chi de "tick box" neu chua co quyet dinh ro, vi state machine hien tai da co durability va regression evidence.

## PostgreSQL live check trong phien

Da chay read-only:

`\.venv\Scripts\python.exe tools\database_setup.py --check`

Ket qua:

- target: `127.0.0.1:5432/autopost_pro`;
- PostgreSQL connection timeout;
- khong thay doi DB/config.

Vi vay live PostgreSQL tren dev machine **van chua validated**.

## Validation sau documentation closure

Full gate:

- automated tests: **164/164 PASS**;
- compileall: PASS;
- `pip check`: PASS, no broken requirements;
- `node --check web/script.js`: PASS;
- `node --check web/support_portal.js`: PASS;
- `node --check web/admin_portal.js`: PASS;
- `git diff --check`: PASS.

Synthetic `RuntimeError("synthetic platform error")` trong batch regression van la intentional test path va test PASS.

Environment warning:

- runtime dev hien dung Python 3.9;
- google-auth canh bao Python 3.9 da EOL;
- khong lam regression fail;
- Team Setup van khuyen nghi Python 3.11, nen day la environment debt can xu ly truoc final release/installer.

## Trang thai Week 1–7 sau closure

Co the noi:

- Week 1–2 da co artifact traceability/formal specification de bao ve rubric;
- Week 3–6 co implementation baseline;
- Week 7 co control-plane/session-readiness baseline.

Khong duoc noi tat ca evidence live da DONE, vi con:

- live PostgreSQL validation;
- live platform session verification;
- controlled BrowserAutomationAdapter E2E;
- real Official API integration neu co authorization;
- Redis/Celery decision;
- authoritative assignment cu the cua Tu neu can cho phan planning.

## Next task authoritative

Sau closure nay, tiep tuc dung roadmap chinh thuc:

```text
Week 8 — controlled adapter evidence
├─ BrowserAutomationAdapter E2E harness khong real-post mac dinh
├─ Assisted/Playwright controlled cases
├─ selector/error evidence capture
├─ logging
├─ platform session evidence read-only neu hop le
└─ CAPTCHA/2FA -> USER_ACTION_REQUIRED evidence
```

Safety van giu:

- `PUBLISH_EXECUTION_ENABLED=false`;
- phien #43 khong mo browser platform;
- khong login platform;
- khong goi platform network de probe;
- khong dang bai that;
- khong bypass CAPTCHA/2FA.

---

# 44. SESSION CHECKPOINT — WEEK 8 CONTROLLED ADAPTER EVIDENCE

Source milestone:

- commit: `ab0261e Add Week 8 controlled adapter evidence`;
- batch nay thay doi publishing evidence + test harness, **khong them migration/schema**;
- Alembic head van la `d91a7c5e4b20`, schema baseline van **21 tables**.

## Muc tieu Week 8 da thuc hien

Dung controlled harness de kiem chung duong kien truc moi:

```text
Approved Content
-> due Schedule / ScheduleTarget
-> durable PublishTask
-> DatabasePublishQueue claim
-> PublishWorker
-> PublishingGateway
-> BrowserAutomationAdapter
-> controlled stub runner
-> PublishOutcome
-> PublishAttempt / PublishResult / Schedule / Content state
```

Harness **khong** mo Playwright/Chrome, khong login, khong goi network platform va khong real-post.

## BrowserAutomationAdapter evidence context

`core/publishing/browser_adapter.py` hien ghi structured evidence:

- adapter;
- platform;
- browser profile da sanitize;
- runner kind;
- video path;
- scheduled time;
- native schedule requested.

Label phan biet evidence:

- production default:
  - `runner_kind=legacy_playwright_engine`;
  - `verification_level=engine_completion`;
- injected runner generic:
  - `runner_kind=injected`;
  - `verification_level=injected_runner_completion`;
- Week 8 controlled harness:
  - `runner_kind=controlled_stub`;
  - `verification_level=controlled_stub_completion`.

Muc dich la khong de stub completion bi hieu nham thanh live platform verification.

## Error/intervention classification

Classifier hien co evidence category ro rang:

- CAPTCHA / 2FA / checkpoint
  -> `USER_ACTION_REQUIRED`
  -> `USER_INTERVENTION`;
- login/session/auth
  -> `AUTH_REQUIRED`
  -> `AUTHENTICATION`;
- timeout/network/temporary
  -> `RETRY`
  -> `BROWSER_TEMPORARY`
  -> `TRANSIENT`;
- selector/locator/UI contract
  -> `FAILED`
  -> `BROWSER_SELECTOR_ERROR`
  -> `SELECTOR_OR_UI_CONTRACT`;
- browser error khac
  -> `FAILED`
  -> `BROWSER_AUTOMATION_ERROR`.

`matched_marker` cung duoc luu trong evidence de ho tro triage.

## Success evidence persistence

Truoc Week 8:

- Browser adapter co tra `outcome.evidence`;
- nhung success path chi persist `PublishResult.verification_data`.

Sau Week 8:

- `mark_published(..., evidence=...)` nhan evidence;
- `PublishWorker` forward success evidence;
- active `PublishAttempt.evidence` giu adapter/platform/runner/profile/path/worker evidence.

Nhu vay attempt history co audit evidence cho ca success va failure.

## Controlled Worker/Gateway E2E tests

Them 5 E2E regression case tren SQLite in-memory:

1. controlled success:
   - Schedule dispatch;
   - task claim;
   - Worker -> Gateway -> BrowserAutomationAdapter;
   - stub duoc goi dung payload;
   - task PUBLISHED;
   - PublishAttempt evidence duoc persist;
   - PublishResult co `controlled_stub_completion`;
   - external post id/url van NULL;
   - schedule COMPLETED.

2. CAPTCHA:
   - task `USER_ACTION_REQUIRED`;
   - PlatformAccount `USER_ACTION_REQUIRED`;
   - evidence `USER_INTERVENTION`.

3. login/session expired:
   - task/account `AUTH_REQUIRED`;
   - evidence `AUTHENTICATION`.

4. network timeout:
   - task `RETRYING`;
   - persisted backoff;
   - evidence `TRANSIENT`.

5. selector contract:
   - task `FAILED`;
   - code `BROWSER_SELECTOR_ERROR`;
   - evidence `SELECTOR_OR_UI_CONTRACT`.

## Cross-platform controlled artifact

Generator:

- `tools/controlled_adapter_evidence.py`.

Artifact:

- `docs/evidence/week8_controlled_adapter_evidence.json`;
- schema: `autopost.week8.controlled_adapter_evidence.v1`;
- **11 controlled cases**;
- SHA-256:
  - `27FFE4039B49418C54039FBE3B7FECF9C505A3E91F9776414934AAF644867667`.

Mapping cases:

- YouTube;
- TikTok;
- Meta/Facebook+Instagram;
- X;
- Threads.

Controlled error cases:

- CAPTCHA;
- 2FA;
- expired auth/session;
- network timeout;
- selector/UI contract;
- generic browser error.

Artifact tu khai bao safety:

- `controlled=true`;
- `browser_opened=false`;
- `network_accessed=false`;
- `login_performed=false`;
- `real_post_performed=false`;
- `captcha_or_2fa_bypassed=false`.

Luu y: cac field `click_publish=true` / `click_post=true` trong artifact chi la argument mapping gui vao **stub function**, khong co browser button nao duoc click.

## Selector fallback evidence

Existing locator-healer regression duoc chay lai cung Week 8:

- independent candidate signals;
- viewport region;
- footer/right preference;
- selector success/failure memory;
- Vietnamese normalization;
- dangerous publish action bi reject neu chi co 1 independent signal.

Day la evidence cho fallback algorithm contract, **khong** phai proof live DOM cua platform hien tai van hop le.

## Validation authoritative

Focused Week 8:

- publishing runtime + controlled evidence tool + locator healer:
  - **27/27 PASS**.

Full source regression:

- **170/170 PASS**.

Static/dependency:

- compileall: PASS;
- `pip check`: PASS, no broken requirements;
- `node --check web/script.js`: PASS;
- `node --check web/support_portal.js`: PASS;
- `node --check web/admin_portal.js`: PASS;
- `git diff --check`: PASS.

Synthetic `RuntimeError("synthetic platform error")` trong batch progress van la intentional test path va test PASS.

Google Auth van canh bao Python 3.9 EOL; day la environment warning, khong lam validation fail.

## Khong duoc overclaim

Checkpoint #44 **khong** chung minh:

- live login/session con hop le;
- live platform navigation;
- selector production hien tai dang dung;
- upload that;
- post that;
- platform-side verification;
- Official API publish;
- ToS/legal authorization cu the cua tung platform.

Day la **controlled adapter E2E evidence**, khong phai live platform E2E.

## Safety state

- `PUBLISH_EXECUTION_ENABLED=false` van giu;
- khong mo browser platform trong batch;
- khong login;
- khong network platform;
- khong doc/chinh sua cookie;
- khong real-post;
- khong bypass CAPTCHA/2FA.

## Next recommended batch

Week 8 controlled layer da co baseline. Buoc live tiep theo chi duoc lam khi user explicit authorize va co test/authorized account:

```text
read-only live browser/session evidence
+ platform-specific current UI/selector evidence
+ CAPTCHA/2FA stop evidence
+ optional sandbox/test-account publish neu duoc authorize
```

Neu chua authorize live platform evidence, co the tiep tuc cac phan Week 9/10 khong can side effect: dashboard evidence, error/monitoring UI, E2E intervention flow tren controlled fixtures.

---

# 45. SESSION CHECKPOINT — PERSISTENT ATTENTION + SAFE RECOVERY

Source milestone:

- commit: `bbd1ed0 Add safe publishing intervention dashboard`;
- base truoc batch: `df46040 Document Week 8 controlled adapter checkpoint`;
- batch nay **khong them migration/schema**;
- Alembic head van la `d91a7c5e4b20`;
- schema baseline van **21 tables**.

## Muc tieu milestone

Nang dashboard persistent tu passive monitoring thanh **owner-scoped attention/intervention queue** nhung khong cho UI tu chay worker hay publish.

Dashboard tong hop:

- PlatformAccount:
  - `AUTH_REQUIRED`;
  - `USER_ACTION_REQUIRED`;
  - `BLOCKED`;
  - `DISABLED`;
- PublishTask:
  - `AUTH_REQUIRED`;
  - `USER_ACTION_REQUIRED`;
  - `RETRYING`;
  - `FAILED`;
- Schedule:
  - `BLOCKED`;
  - `FAILED`.

Summary panel co them `Tin hieu can xu ly` va section `Can can thiep / theo doi`.

## PublishTask API evidence payload

`core/publishing/router.py` hien tra them:

- `platform_account_status`;
- `platform_account_health_reason`;
- `latest_attempt`.

`latest_attempt` gom:

- attempt number/status/mode;
- started/finished time;
- error code/message;
- persisted evidence.

UI khong can suy dien latest error tu toan bo attempt history.

## Attention UI

`web/index.html`, `web/script.js`, `web/style.css` da co:

- attention count card;
- attention queue;
- responsive attention cards;
- state chip;
- next-action guidance theo account/task/schedule;
- task detail line gom:
  - attempt/max-attempt;
  - account status;
  - failure category;
  - error code;
  - timestamp;
  - persisted error.

Tat ca persistent API value moi van render bang DOM `textContent`, khong inject raw HTML.

## Safe recovery

Dashboard chi expose cac state transition co san o backend:

- Resume PlatformAccount;
- Enable PlatformAccount;
- Resume PublishTask khi task dang waiting va account da `ACTIVE`.

Dashboard **khong**:

- goi worker;
- goi BrowserAutomationAdapter;
- goi `/api/publishing-runtime/tick`;
- bat `PUBLISH_EXECUTION_ENABLED`;
- auto-resume task `FAILED`;
- ep task `RETRYING` chay som.

### Fail-closed execution guard

Recovery UI chi cho Resume/Enable neu runtime status da duoc doc thanh cong va:

`execution_enabled === false`

Neu:

- execution dang ON; hoac
- runtime status chua xac minh / load loi,

thi Resume/Enable bi khoa voi warning `Recovery dang bi khoa an toan`.

Muc dich: tranh viec state recovery lam task tro lai claimable trong luc worker co the execute ngay.

`Disable account` van duoc cho phep vi day la thao tac giam kha nang execution, khong mo hang doi.

## Guidance theo intervention

- Account `AUTH_REQUIRED`:
  - login/xac minh ben ngoai dashboard;
  - sau do Resume PlatformAccount.
- Account/task `USER_ACTION_REQUIRED`:
  - user tu hoan tat CAPTCHA/2FA/checkpoint;
  - khong bypass;
  - sau do resume.
- Task `RETRYING`:
  - hien `next_attempt_at`;
  - dashboard chi theo doi, khong force run.
- Task `FAILED`:
  - terminal;
  - khong auto-resume.
- `FAILED + SELECTOR_OR_UI_CONTRACT`:
  - sua selector/adapter;
  - tao task/schedule moi sau khi fix.
- Schedule `BLOCKED`:
  - khoi phuc cac target account khong ACTIVE.

## Controlled intervention E2E

Them `tests/test_publishing_intervention_workflow.py`.

### Flow 1 — CAPTCHA -> account recovery

Controlled path:

```text
PublishTask
-> PublishWorker
-> PublishingGateway
-> BrowserAutomationAdapter(controlled_stub)
-> synthetic "CAPTCHA checkpoint detected"
-> USER_ACTION_REQUIRED
-> PlatformAccount USER_ACTION_REQUIRED
-> GET PublishTask exposes latest_attempt evidence
-> POST PlatformAccount /resume
-> account ACTIVE
-> waiting task RETRYING
```

Assertions:

- evidence `failure_category=USER_INTERVENTION`;
- `runner_kind=controlled_stub`;
- resumed task id duoc tra ve;
- `next_attempt_at` duoc persist;
- controlled runner chi duoc goi **1 lan**;
- test khong run worker lan 2.

### Flow 2 — Assisted task recovery

```text
ASSISTED PublishTask
-> USER_ACTION_REQUIRED
-> PlatformAccount van ACTIVE
-> POST /api/publish-tasks/{id}/resume
-> RETRYING
```

Flow nay chi test durable state transition; khong browser/network.

## Focused validation

Suite:

```text
tests.test_publishing_dashboard_ui
tests.test_publishing_intervention_workflow
tests.test_publish_task_ownership_api
tests.test_platform_account_health_api
```

Result:

- **20/20 PASS**.

## Full validation

Full source regression:

- **174/174 PASS**.

Static/dependency gates:

- compileall `core engines main.py tests tools migrations`: PASS;
- `pip check`: PASS — no broken requirements;
- `node --check web/script.js`: PASS;
- `node --check web/support_portal.js`: PASS;
- `node --check web/admin_portal.js`: PASS;
- `git diff --check`: PASS.

Synthetic `RuntimeError("synthetic platform error")` trong batch progress van la intentional test path va PASS.

Google Auth van bao Python 3.9 EOL. Day la environment warning, khong phai regression failure.

## Safety / verified boundary

Batch #45:

- khong mo Chrome/Playwright live;
- khong login platform;
- khong goi network den social platform;
- khong doc/chinh sua cookie;
- khong upload/post that;
- khong bypass CAPTCHA/2FA;
- khong enable real publishing.

`PUBLISH_EXECUTION_ENABLED=false` van la project default safety boundary.

## Khong duoc overclaim

Checkpoint nay **khong** chung minh:

- live PostgreSQL provisioning tren may dev;
- live platform session validity;
- live selector compatibility;
- real upload/post;
- platform-side verification;
- Official API publishing.

Official API adapter van la fail-safe placeholder neu chua co integration/authorization hop le.

## Files milestone

- `core/publishing/router.py`;
- `web/index.html`;
- `web/script.js`;
- `web/style.css`;
- `tests/test_publishing_dashboard_ui.py`;
- `tests/test_publishing_intervention_workflow.py`;
- `docs/KLCN_WEEK9_PUBLISHING_ATTENTION_RECOVERY.md`;
- `docs/KLCN_SYSTEM_ANALYSIS_DESIGN_SYNC.md`.

## Next task authoritative

Neu van giu controlled/no-live boundary, batch hop ly tiep theo la mot trong cac phan Week 9/10:

```text
Persistent monitoring drill-down
+ attempt/evidence history detail
+ filter theo platform/status/error category
+ schedule/calendar view tren DB data
+ controlled monitoring metrics/report evidence
```

Live read-only browser/session/selector evidence chi duoc lam khi user explicit authorize va co test/authorized account.

---

# 46. SESSION CHECKPOINT — PERSISTENT MONITORING DRILL-DOWN

Source milestone:

- commit: `5713d9e Add persistent publishing monitoring drilldown`;
- base truoc batch: `c3d5e42 Document safe publishing intervention checkpoint`;
- batch nay **khong them migration/schema**;
- Alembic head van la `d91a7c5e4b20`;
- schema baseline van **21 tables**.

## Muc tieu milestone

Hoan thien controlled Week 10 monitoring layer ma khong can live platform:

```text
persistent aggregate metrics
+ DB-side filters
+ full PublishAttempt/evidence drill-down
+ Schedule calendar
+ reproducible monitoring evidence
```

Milestone nay chi doc/phuc vu quan sat du lieu persistent. No khong tu dispatch schedule, khong run worker va khong enable publishing execution.

## Monitoring aggregate API

Them:

`GET /api/publishing-monitoring`

Permission:

- khi auth enforced: can `publish.read`;
- publisher/user scope: chi aggregate PlatformAccount/Schedule/Task cua owner hien tai;
- Admin: theo owner boundary hien co, co the aggregate tat ca owner.

Snapshot gom:

- PlatformAccount:
  - total;
  - status counts;
  - unhealthy count;
- Schedule:
  - total;
  - status counts;
  - attention count;
- PublishTask:
  - total;
  - status counts;
  - platform counts;
  - terminal/published/failed counts;
  - `terminal_published_ratio`;
  - intervention count;
  - retrying count;
- PublishAttempt:
  - total;
  - attempts co error;
  - error-code counts;
  - `evidence.failure_category` counts;
- available filters;
- aggregate attention total.

## Dinh nghia metric

`terminal_published_ratio` duoc tinh:

```text
PUBLISHED / (PUBLISHED + FAILED)
```

chi tren **persistent PublishTask terminal states**.

Tuyet doi **khong** goi metric nay la live-platform publish success rate.

No khong chung minh:

- post da ton tai tren platform;
- platform da verify post;
- session/selector live dang hop le.

Neu khong co task terminal thi metric la `null`.

## Monitoring query optimization

`core/publishing/monitoring.py` dung SQL aggregate thay vi materialize toan bo `PublishAttempt` ORM object trong moi poll.

Aggregate query gom:

- account status;
- task status;
- task platform;
- schedule status;
- attempt total;
- attempts co error bang `SUM(CASE ...)`;
- error-code counts;
- JSON `evidence.failure_category` counts.

Muc dich:

- giam Python object allocation;
- giam memory churn trong polling;
- de DB xu ly grouping/count;
- giu monitoring payload gon.

## DB-side filters

### PublishTask

`GET /api/publish-tasks` co them:

- `platform`;
- `failure_category`.

`failure_category` match neu bat ky persisted `PublishAttempt` cua task co:

```text
evidence.failure_category == requested category
```

Owner/status/pagination boundary cu van giu.

### Schedule

`GET /api/publish-schedules` co them:

- `platform`;
- `scheduled_from`;
- `scheduled_to`.

Range:

- `scheduled_for >= scheduled_from`;
- `scheduled_for < scheduled_to`.

Platform filter di qua `ScheduleTarget -> PlatformAccount`.

Owner boundary cu van giu.

## PostgreSQL compatibility evidence

May dev hien tai **khong co live PostgreSQL provisioning validation**.

Batch #46 chi xac nhan:

- SQLAlchemy JSON failure-category expression compile duoc voi PostgreSQL dialect;
- PublishTask relationship filter compile duoc;
- Schedule target/platform relationship filter compile duoc.

Day la **compile compatibility evidence**, khong phai live PostgreSQL execution proof.

## Dashboard monitoring UI

Them section `Monitoring drill-down`.

Metrics:

- Terminal PUBLISHED ratio;
- Intervention tasks;
- Retrying tasks;
- Attempts co loi.

Filters:

- platform;
- task status;
- attempt error category;
- schedule status;
- month;
- clear filters.

Metrics tong the luon la aggregate owner-scoped.

Task/Schedule list va calendar dung filter API hien hanh.

## Request race hardening

`web/script.js` dung `persistentPublishingLoadSequence`.

Moi load:

- tang sequence;
- response chi duoc render neu sequence van la latest.

Response poll/filter cu khong duoc overwrite response moi hon.

Dieu nay quan trong vi dashboard poll ~10s va user co the doi filter trong khi request cu dang pending.

## Attempt/evidence drill-down

Moi PublishTask co expandable:

`Attempt / evidence history (N)`

Hien:

- attempt number;
- status;
- publishing mode;
- start/finish;
- error code;
- error message;
- tat ca persisted evidence key/value;
- PublishResult summary neu co.

API-derived content moi van render bang DOM `textContent`, khong raw HTML.

Object evidence qua dai chi bi cat o **presentation layer**; DB data khong bi sua.

## Schedule calendar

Calendar:

- doc Schedule persistent;
- group theo ngay local o UI;
- hien gio;
- target platforms;
- schedule status;
- tuan theo platform/status/month filters.

Calendar khong co:

- dispatch action;
- worker action;
- runtime tick;
- execution enable.

## Controlled monitoring evidence

Generator:

`tools/controlled_monitoring_evidence.py`

Artifact:

`docs/evidence/week10_controlled_monitoring_evidence.json`

Schema:

`autopost.week10.controlled_monitoring_evidence.v1`

SHA-256:

`486C31D92507C3ACFC823409899AB9D478B20EDC6CEB1389E5A6F43D14B2F4DC`

Deterministic fixture:

- 2 PlatformAccount;
- 5 PublishTask;
- 4 PublishAttempt;
- 3 Schedule.

Expected controlled snapshot:

- accounts total = 2;
- unhealthy account = 1;
- tasks total = 5;
- terminal tasks = 2;
- Terminal PUBLISHED ratio = 0.5;
- intervention tasks = 1;
- retrying tasks = 1;
- attempts = 4;
- attempts with errors = 3;
- schedules = 3;
- attention total = 5.

Failure categories:

- `SELECTOR_OR_UI_CONTRACT = 1`;
- `TRANSIENT = 1`;
- `USER_INTERVENTION = 1`.

Filter checks:

- YouTube + selector contract -> 1 task;
- TikTok + transient -> 1 task;
- September + YouTube -> 1 schedule.

Artifact duoc regenerate trong test va doi chieu voi committed artifact.

## Focused validation

Focused publishing/monitoring suite:

- **37/37 PASS**.

Suite bao gom:

- monitoring API/owner scope;
- deterministic monitoring artifact;
- dashboard UI contract;
- task ownership API;
- schedule ownership API;
- Week 9 intervention recovery.

PostgreSQL dialect compile checks nam trong focused suite va PASS.

## Full validation

Full source regression:

- **186/186 PASS**;
- runtime: 136.037s.

Static/dependency gates:

- compileall `core engines main.py tests tools migrations`: PASS;
- `pip check`: PASS — no broken requirements;
- `node --check web/script.js`: PASS;
- `node --check web/support_portal.js`: PASS;
- `node --check web/admin_portal.js`: PASS;
- `import main`: PASS — `WEEK10_MONITORING_MAIN_IMPORT_OK`;
- `git diff --check`: PASS.

Synthetic `RuntimeError("synthetic platform error")` trong batch progress van la intentional test path va test PASS.

Google Auth van bao Python 3.9 EOL; day la environment warning, khong phai regression failure.

## Safety state

Batch #46:

- `PUBLISH_EXECUTION_ENABLED=false` van la default;
- khong mo Chrome/Playwright live;
- khong login platform;
- khong goi social-platform network;
- khong doc/chinh sua cookie;
- khong run worker trong controlled monitoring artifact;
- khong upload/post that;
- khong bypass CAPTCHA/2FA.

Controlled artifact ghi:

- `browser_opened=false`;
- `network_accessed=false`;
- `login_performed=false`;
- `real_post_performed=false`;
- `captcha_or_2fa_bypassed=false`;
- `worker_executed=false`.

## Khong duoc overclaim

Checkpoint #46 **khong** chung minh:

- live PostgreSQL server/provisioning da valid tren may dev;
- live browser/session validity;
- current production selector compatibility;
- live upload/post;
- platform-side verification;
- Official API publishing.

Official API adapter van la fail-safe placeholder neu chua co integration/authorization hop le.

## Files milestone

- `core/publishing/monitoring.py`;
- `core/publishing/router.py`;
- `core/publishing/service.py`;
- `core/publishing/scheduler.py`;
- `core/publishing/schedule_router.py`;
- `web/index.html`;
- `web/script.js`;
- `web/style.css`;
- `tests/test_publishing_monitoring.py`;
- `tests/test_controlled_monitoring_evidence.py`;
- `tests/test_publishing_dashboard_ui.py`;
- `tools/controlled_monitoring_evidence.py`;
- `docs/evidence/week10_controlled_monitoring_evidence.json`;
- `docs/KLCN_WEEK10_PERSISTENT_MONITORING_DRILLDOWN.md`;
- `docs/KLCN_SYSTEM_ANALYSIS_DESIGN_SYNC.md`.

## Next task authoritative

Week 10 controlled monitoring baseline da hoan thanh.

Neu van giu no-live boundary, batch hop ly tiep theo:

```text
Week 11 thesis evaluation package
+ consolidate Week 8/10 controlled evidence
+ generate KLCN metric/test-case tables
+ report-ready architecture/algorithm/result references
+ refresh QA Test Build only if a distributable checkpoint is needed
```

Live read-only browser/session/selector evidence van chi duoc lam khi user explicit authorize va co test/authorized account.

---

# 47. SESSION CHECKPOINT — WEEK 11 THESIS EVALUATION PACKAGE

Source milestone:

- commit: `92f80e1 Add Week 11 thesis evaluation package`;
- base truoc batch: `94d11b6 Document Week 10 monitoring checkpoint`;
- batch nay **khong them migration/schema**;
- Alembic head van la `d91a7c5e4b20`;
- schema baseline van **21 tables**.

## Muc tieu milestone

Week 11 chuyen controlled evidence da co thanh package co the dua truc tiep vao report ma khong overclaim:

```text
Week 8 controlled adapter evidence
+ Week 10 persistent monitoring evidence
    -> deterministic consolidation
    -> metric table
    -> test-case table
    -> report-ready claim boundaries
    -> experiment protocol cho cac metric chua do
```

Batch nay khong mo rong publishing runtime va khong tu chay live experiment.

## Source evidence locked by hash

Week 8:

- artifact: `docs/evidence/week8_controlled_adapter_evidence.json`;
- schema: `autopost.week8.controlled_adapter_evidence.v1`;
- SHA-256:
  `27FFE4039B49418C54039FBE3B7FECF9C505A3E91F9776414934AAF644867667`;
- case count = **11**.

Week 10:

- artifact: `docs/evidence/week10_controlled_monitoring_evidence.json`;
- schema: `autopost.week10.controlled_monitoring_evidence.v1`;
- SHA-256:
  `486C31D92507C3ACFC823409899AB9D478B20EDC6CEB1389E5A6F43D14B2F4DC`.

## Week 11 generator + artifacts

Generator:

`tools/build_week11_evaluation_package.py`

Outputs:

- `docs/evidence/week11_thesis_evaluation_package.json`;
- `docs/evidence/week11_metric_table.csv`;
- `docs/evidence/week11_test_case_table.csv`.

JSON schema:

`autopost.week11.thesis_evaluation_package.v1`

SHA-256:

`A4CCFFD5FA1D38ABE4C4C8F424E25169F20560466AE348A7209BBCD19B0119C8`

Generator doc truc tiep source artifact va tu tinh hash; khong nhap tay lai cac controlled result.

## Controlled test-case consolidation

Package co **14 controlled test cases**:

- 11 Week 8 BrowserAutomationAdapter/error-classification cases;
- 3 Week 10 persistent DB filter cases.

Result:

- **14/14 PASS**.

Scope labels chi gom:

- `CONTROLLED_STUB`;
- `CONTROLLED_IN_MEMORY_DB`.

Khong co test-case nao duoc gan nhan LIVE.

## Week 8 summary trong package

11 controlled cases:

- 5 mapping-success contract cases:
  - YouTube;
  - TikTok;
  - Meta;
  - X;
  - Threads.
- 6 controlled intervention/error cases:
  - CAPTCHA -> `USER_ACTION_REQUIRED`;
  - 2FA -> `USER_ACTION_REQUIRED`;
  - auth expired -> `AUTH_REQUIRED`;
  - transient network -> `RETRY`;
  - selector contract -> `FAILED/BROWSER_SELECTOR_ERROR`;
  - generic browser error -> `FAILED/BROWSER_AUTOMATION_ERROR`.

Outcome counts:

- PUBLISHED = 5;
- USER_ACTION_REQUIRED = 2;
- AUTH_REQUIRED = 1;
- RETRY = 1;
- FAILED = 2.

Week 8 `PUBLISHED` la controlled injected-stub outcome, **khong** phai real platform post evidence.

## Week 10 summary trong package

Controlled fixture:

- 2 PlatformAccount;
- 5 PublishTask;
- 4 PublishAttempt;
- 3 Schedule.

Controlled values:

- terminal PUBLISHED ratio = **0.5**;
- attempts with errors = **3/4**;
- attention signals = **5**;
- YouTube + selector category filter = 1 task;
- TikTok + transient category filter = 1 task;
- September + YouTube schedule filter = 1 schedule.

`terminal_published_ratio` van chi co nghia:

```text
PUBLISHED / (PUBLISHED + FAILED)
```

tren persistent terminal task states.

No **khong** phai live-platform publish success rate.

## Metric table

Controlled measured metrics:

- `M-PUB-01`: adapter contract cases = 11;
- `M-PUB-02`: controlled platform mapping coverage = 5;
- `M-PUB-03`: intervention/error classification cases = 6;
- `M-MON-01`: terminal PUBLISHED ratio = 0.5;
- `M-MON-02`: attempts with errors = 3/4;
- `M-MON-03`: attention signals = 5.

Required metrics duoc co tinh de `NOT_MEASURED` va blank:

- `M-AI-01`: AI generation success/failure;
- `M-AI-02`: AI latency;
- `M-AI-03`: AI retry/attempt count;
- `M-AI-04`: token usage / estimated cost;
- `M-TIME-01`: system end-to-end duration;
- `M-TIME-02`: manual-vs-system time.

Khong duoc dien so cho nhom nay neu chua co approved evaluation dataset/run.

## Report-ready document

Them:

`docs/KLCN_WEEK11_THESIS_EVALUATION_PACKAGE.md`

Tai lieu gom:

- controlled evidence summary;
- metric table;
- test-case table;
- architecture reference map;
- algorithm wording;
- publishing reliability/recovery wording;
- AI evaluation protocol;
- manual-vs-system protocol;
- live evidence protocol;
- claim boundary cho report.

## Algorithm wording authoritative

Ten:

`TFIDF_COSINE_CONTENT_RELEVANCE v1.0`

Chi mo ta la:

- textual/lexical relevance;
- keyword coverage;
- platform compliance.

Khong duoc mo ta la:

- deep semantic similarity;
- embedding similarity;
- LLM semantic scoring.

## Publishing architecture wording

Current flow:

```text
Input / Excel / Media
  -> Product + MediaAsset
  -> AIRequest + GeneratedContent
  -> ContentVersion
  -> TF-IDF/Cosine + keyword/platform checks
  -> Human Review / Approval
  -> Schedule + ScheduleTarget
  -> durable PublishTask
  -> DatabasePublishQueue
  -> PublishWorker
  -> PublishingGateway
  -> OFFICIAL_API / ASSISTED / BROWSER_AUTOMATION
  -> PublishAttempt + PublishResult
  -> Persistent Monitoring
```

Khong goi queue hien tai la Redis/Celery.

## Experiment protocol prepared

AI experiment sau nay can:

- freeze approved input dataset;
- ghi model/config/version;
- giu request IDs de audit;
- export success/failure, latency, attempt count, tokens, optional cost, quality;
- khong bo failed rows;
- aggregate sau khi dataset da freeze.

Manual-vs-system comparison can:

- cung task set;
- sample ID;
- manual start/end;
- system start/end;
- human review/edit duration;
- final status;
- retry/error;
- cong thuc aggregate ro rang.

Khong dung unittest runtime hoac controlled fixture runtime lam manual-vs-system evidence.

## Focused validation

Focused Week 11/evidence suite:

- **7/7 PASS**.

Bao gom:

- Week 11 package determinism/claim boundary;
- Week 8 controlled evidence;
- Week 10 controlled monitoring evidence.

Committed JSON va hai CSV duoc compare voi package regenerate trong regression.

## Full validation

Full source regression:

- **190/190 PASS**;
- runtime: **53.341s**.

Gates:

- compileall `core engines main.py tests tools migrations`: PASS;
- `pip check`: PASS — no broken requirements;
- `node --check web/script.js`: PASS;
- `import main`: PASS — `WEEK11_EVALUATION_MAIN_IMPORT_OK`;
- `git diff --check`: PASS.

Synthetic `RuntimeError("synthetic platform error")` van la intentional test path va PASS.

Google Auth van canh bao Python 3.9 EOL; day la environment warning, khong phai regression failure.

## Safety state

Batch #47:

- khong mo Chrome/Playwright live;
- khong login platform;
- khong goi social-platform network;
- khong run real publishing;
- khong upload/post that;
- khong bypass CAPTCHA/2FA;
- khong thay doi `PUBLISH_EXECUTION_ENABLED=false` default.

Package claim boundary ghi:

- controlled_only = true;
- live_platform_verified = false;
- manual_comparison_measured = false;
- approved_ai_dataset_measured = false;
- browser/network/real_post = false;
- CAPTCHA/2FA bypass = false.

## Khong duoc overclaim

Checkpoint #47 **khong** chung minh:

- approved-dataset AI success rate/latency/cost;
- manual-vs-system time reduction;
- live PostgreSQL provisioning/integration tren may dev;
- live browser/session validity;
- current production selector compatibility;
- real upload/post;
- platform-side verification;
- Official API publishing.

Official API adapter van la fail-safe placeholder neu chua co integration/authorization hop le.

## Files milestone

- `tools/build_week11_evaluation_package.py`;
- `tests/test_week11_evaluation_package.py`;
- `docs/evidence/week11_thesis_evaluation_package.json`;
- `docs/evidence/week11_metric_table.csv`;
- `docs/evidence/week11_test_case_table.csv`;
- `docs/KLCN_WEEK11_THESIS_EVALUATION_PACKAGE.md`;
- `docs/KLCN_SYSTEM_ANALYSIS_DESIGN_SYNC.md`.

## Next task authoritative

Week 11 controlled evaluation-package baseline da hoan thanh.

Neu van chua co approved live/test account va khong mo live boundary, batch hop ly tiep theo la:

```text
Week 11/12 measured-evaluation readiness
+ freeze approved AI evaluation dataset/template
+ manual-vs-system timing sheet/template
+ exporter cho AIRequest/quality metrics
+ final report/result tables chi populate sau khi co so lieu thuc
+ QA Test Build refresh neu can distributable evaluation checkpoint
```

Khong fabricate metric.

Live browser/session/selector/post evidence chi duoc lam khi user explicit authorize va co test/authorized account.

---

# 48. SESSION CHECKPOINT — WEEK 11/12 MEASURED-EVALUATION READINESS

Source milestone:

- commit: `73cd4d3 Add measured evaluation readiness tooling`;
- base truoc batch: `5d78c9b Document Week 11 evaluation checkpoint`;
- batch nay **khong them migration/schema**;
- Alembic head van la `d91a7c5e4b20`;
- schema baseline van **21 tables**.

## Muc tieu milestone

Batch nay chi chuan bi tooling de do metric KLCN bang so lieu that sau nay:

```text
approved sample selection
    -> dataset CSV
    -> frozen/hash-locked manifest
    -> run every frozen sample through persistent AI pipeline
    -> sample_id -> AIRequest.id run map
    -> read-only DB metric export
    -> manual-vs-system timing on same task set
    -> final report metrics only when dataset coverage is complete
```

Khong co metric AI/manual nao duoc fabricate hoac populate tu controlled fixture.

## Evaluation package moi

Core:

- `core/evaluation/metrics.py`;
- `core/evaluation/timing.py`.

CLI:

- `tools/freeze_ai_evaluation_dataset.py`;
- `tools/export_ai_evaluation_metrics.py`;
- `tools/summarize_manual_vs_system.py`.

Templates:

- `docs/evaluation/ai_evaluation_dataset_template.csv`;
- `docs/evaluation/ai_evaluation_run_map_template.csv`;
- `docs/evaluation/manual_vs_system_timing_template.csv`;
- `docs/evaluation/README.md`.

Technical doc:

- `docs/KLCN_WEEK11_12_MEASURED_EVALUATION_READINESS.md`.

## Dataset freeze contract

Frozen dataset schema:

`autopost.evaluation.ai_dataset.v1`

Required dataset fields:

- unique `sample_id`;
- `source_filename`;
- `source_text`;
- `target_platforms`.

`target_keywords` va `notes` optional.

Freeze tool:

- normalize dataset;
- tinh SHA-256 tren canonical payload;
- ghi dataset name/version;
- ghi `approved_by` audit label;
- ghi frozen timestamp;
- ghi `measurement_state=FROZEN_NOT_MEASURED`.

`approved_by` chi la audit label do nguoi chay nhap, khong phai digital signature va khong tu chung minh giao vien da phe duyet.

Neu frozen rows bi sua sau freeze, exporter reject vi SHA-256 mismatch.

Checkpoint #48 **chua freeze approved dataset nao**.

## Run-map / anti-cherry-pick contract

Moi frozen sample bat buoc phai co mot row trong run map.

Rules:

- missing frozen sample -> reject;
- duplicate sample -> reject;
- unknown sample -> reject;
- `ai_request_id` neu co phai la UUID;
- sample chua tao duoc AIRequest van phai giu row, de request ID trong.

Muc tieu la khong silently drop case loi khoi denominator.

## Read-only AI metrics exporter

Exporter chi doc:

- `AIRequest`;
- `GeneratedContent`;
- `ContentQualityResult`.

Exporter khong:

- goi Gemini;
- mutate AIRequest/DB state;
- evaluate lai content;
- dispatch schedule;
- run worker;
- publish.

Per-sample evidence gom:

- request ID/status/model/prompt hash;
- timestamps/latency/attempt count;
- input/output tokens;
- estimated cost;
- error message;
- content/generated/version/quality IDs;
- relevance/keyword coverage/platform compliance/overall score.

`prompt_text` **khong duoc export**.

## Success-rate completeness rule

AI success rate chi duoc tinh khi:

1. run map cover day du frozen dataset;
2. moi mapped AIRequest ton tai;
3. moi request da terminal;
4. khong con `PENDING` / `PROCESSING`.

Neu chua day du:

- `measurement_status=INCOMPLETE`;
- `success_rate=null`.

Formula khi complete:

```text
SUCCESS request count / frozen dataset sample count
```

## Quality baseline policy

Neu generated ContentVersion co nhieu `ContentQualityResult`:

- exporter dung **first persisted quality result** cua version do;
- khong chon score cao nhat;
- khong de later manual re-evaluation silently thay experiment baseline.

Regression co case baseline overall = 85 va later recheck = 99; exporter van lay 85.

TF-IDF/cosine van chi duoc mo ta la lexical/textual relevance.

## Manual-vs-system timing

Timing sheet bat buoc co ISO-8601 timestamp **co timezone**:

- manual start/end;
- system workflow start/end;
- human review start/end;
- final status.

Review interval phai nam ben trong system workflow interval.

Summarizer ho tro `--manifest` de enforce exact same sample set voi frozen AI dataset.

Aggregate:

- median manual duration;
- median system workflow duration;
- median review duration;
- median time saved;
- median-based time reduction percent.

Khong dung:

- unittest runtime;
- build runtime;
- controlled fixture runtime;
- PyInstaller runtime;

lam manual-vs-system workflow metric.

## Focused validation

Evaluation-readiness tests:

- **6/6 PASS**.

Evaluation + Week 11 package focused:

- **10/10 PASS**.

Focused regression bao ve:

- hash tamper detection;
- freeze manifest;
- full frozen-dataset coverage;
- missing sample khong duoc drop;
- incomplete dataset -> no success rate;
- first quality result baseline;
- manual/system timezone va interval validation;
- exact same sample-set enforcement.

## Full validation

Full source regression:

- **196/196 PASS**;
- runtime: **107.087s**.

Gates:

- compileall `core engines main.py tests tools migrations`: PASS;
- `pip check`: PASS — no broken requirements;
- `node --check web/script.js`: PASS;
- `import main; import core.evaluation.metrics; import core.evaluation.timing`: PASS;
- marker: `EVALUATION_READINESS_IMPORT_OK`;
- `git diff --check`: PASS.

Synthetic `RuntimeError("synthetic platform error")` trong batch-progress regression van la intentional PASS path.

Google Auth Python 3.9 EOL warning van la environment warning, khong phai test failure.

## Current measurement state

READY:

- dataset template;
- dataset freeze/hash tool;
- run-map template;
- AI DB exporter;
- manual/system timing template;
- timing summarizer.

NOT FROZEN / NOT MEASURED:

- approved AI evaluation dataset;
- actual AI success/failure rate;
- actual AI latency/retry/token/cost aggregate;
- actual AI quality aggregate tren approved dataset;
- actual system end-to-end duration;
- actual manual-vs-system time reduction.

Do do cac metric `M-AI-01..04` va `M-TIME-01..02` van phai giu `NOT_MEASURED`.

## Safety state

Batch #48:

- khong goi Gemini live;
- khong mo Chrome/Playwright;
- khong login platform;
- khong goi social-platform network;
- khong run worker/publishing;
- khong upload/post that;
- khong bypass CAPTCHA/2FA;
- khong thay doi `PUBLISH_EXECUTION_ENABLED=false` default;
- khong commit key/cookie/profile.

## Khong duoc overclaim

Checkpoint #48 **khong** chung minh:

- approved dataset da duoc giao vien/user freeze;
- AI metric thuc da duoc do;
- manual-vs-system metric thuc da duoc do;
- live PostgreSQL integration da validated tren dev machine;
- live browser/session/selector validity;
- real publish/platform verification;
- Official API publishing.

Unit-test fixture numbers chi dung de verify cong thuc/tooling, **khong duoc dua vao final thesis result table**.

## Next task authoritative

Readiness tooling da hoan thanh.

De chuyen sang measured evidence can human/project-owner input:

```text
1. Chon tap sample evaluation duoc phep dung
2. Xac nhan day la dataset chinh thuc cho lan do
3. Freeze dataset version/hash
4. Chay moi sample qua persistent AI pipeline
5. Map day du sample_id -> AIRequest.id
6. Do manual/system tren dung cung task set
7. Export + verify completeness
8. Chi sau do populate final KLCN result tables
```

Khong tu dong coi workbook/Excel hien co la approved evaluation dataset neu user chua xac nhan.

Neu chua san sang chon dataset, batch source an toan tiep theo co the la **Week 12 final-result integration scaffold** chi chap nhan measured/complete exports, nhung van khong populate so lieu.

Live browser/session/selector/post evidence van la boundary rieng va can explicit authorization.

---

# 49. FINAL QA TEST PLAN + USER-VISIBLE PROGRESS TRACKER — 18/10/2026

## Muc dich

Nguoi dung yeu cau tu dong kiem thu AutoPost Pro, dong y lap Final QA Test Plan va can **ghi lai de theo doi**. Session nay chay automated regression va check an toan; tao bo tracker/report persistent trong repo. Khong mo browser, khong live publishing, khong mutate DB.

## Base commit / branch

- `klcn-refactor`;
- baseline source test: `a7f6b6b`;
- truoc batch documentation: `HEAD == origin/klcn-refactor == a7f6b6b`, clean;
- no source code/config/migration changes trong batch #49.

## Automated baseline verified 18/10/2026

` .venv\Scripts\python.exe -m unittest discover -s tests -v `

- **196/196 PASS**;
- **150.995s**.

Other gates PASS:

- compileall: `core engines main.py tests tools migrations`;
- `pip check`: no broken requirements;
- JS syntax `web/script.js`, `web/support_portal.js`, `web/admin_portal.js`;
- `import main`: `AUTOMATED_REGRESSION_IMPORT_OK`;
- `git diff --check`.

Synthetic `RuntimeError("synthetic platform error")` va Gemini mock 403/500/503 la intended test evidence, khong phai live outage. Python 3.9 EOL FutureWarning tu google-auth van ton tai.

## Live database check (real evidence, not mock)

Chi chay ` .venv\Scripts\python.exe tools\database_setup.py --check `:

- target: local `127.0.0.1:5432`;
- exit = **2**;
- error: `psycopg.errors.ConnectionTimeout`;
- **PostgreSQL integration = BLOCKED**.

Read-only command khong setup DB, khong chay migration, khong thay `.env`.

Source migration head (code metadata only): `d91a7c5e4b20`.

Chuan muc: mock `PostgreSQL connection successful` trong unittest KHONG chung minh live DB.

## Older QA EXE status

Co local:

`artifacts/test/AutoPost-Pro-Test-a9ee294.exe`

- bytes = **87,402,521**;
- SHA256 = `E951022B1A5CD439FEE0A65B58BEE13D4222C2F7DEE107DD0E9E98CD54986BD2`.

Hash trung checkpoint QA cu. **Khong** phai build cua source hien tai `a7f6b6b`, va batch nay KHONG chay frozen smoke/EXE.

Build script `Build_Test_EXE.bat` co `rmdir /s /q build\test` va `dist\test`. Theo safety constraints, can review safe cleanup scope truoc khi chay; khong tu dong run build destructive.

## Artifacts moi (de user theo doi)

- `docs/FINAL_QA_TEST_PLAN_2026-10-18.md` — six QA groups; pass/fail conditions; roadmap to 03/11; limitation + approvals;
- `docs/FINAL_QA_TRACKER.csv` — Excel-friendly, 15 QA gates, status/priority/commit/evidence/next action/owner/deadline;
- `docs/evidence/FINAL_QA_BASELINE_2026-10-18.md` — observed run summary, no full raw CI log claim.

Tracker at checkpoint creation:

- `PASS = 6`;
- `BLOCKED = 2`;
- `HISTORICAL = 1`;
- `PENDING = 6`;
- 15 rows total.

Do not mark `PENDING` as `FAIL`, and do not convert `HISTORICAL` old EXE to current release PASS.

## Conditions not yet completed

- live PostgreSQL validation + test DB migrations;
- clean-start HTTP golden path on PostgreSQL test database;
- QA EXE for latest commit + frozen resources/HTTP smoke;
- manual demo/rehearsal + screenshots/backup;
- approved AI dataset and actual AI metrics;
- actual manual-vs-system timed metrics;
- final report/slide/submission evidence;
- live social platform test: NOT authorized; optional and separate.

No live social/browser authorization was requested by this batch. `PUBLISH_EXECUTION_ENABLED=false` default safety boundary is not changed.

## Next action — highest priority

1. User/project owner checks local PostgreSQL service availability. Assistant can guide/read-only diagnose, **not** install/reset/change DB.
2. Confirm a **separate disposable test DB** and authorization before running migrations or isolated API smoke.
3. In parallel, user reviews 12-sample dataset candidates; only freeze with explicit confirmation.
4. When safe, create final-source QA EXE after review of `Build_Test_EXE.bat` cleanup paths, then frozen smoke.
5. Update `docs/FINAL_QA_TRACKER.csv`, evidence and handoff after each gate. Report observed PASS/BLOCKED/PENDING honestly.

Dates: 18–20/10 QA+DB; 21–24/10 test DB+dataset; 25–28/10 measured+QA RC; 29–31/10 final QA/report; 01–02/11 rehearsals; 03/11 deadline.

---

# 50. SESSION CHECKPOINT — HANDS-ON QA / DEFENSE DEMO RUNBOOK

Người dùng yêu cầu hướng dẫn kiểm thử thực tế để chuẩn bị trình bày khóa luận, nối tiếp Final QA tracker #49.

## Read-only state confirmed

- Branch: `klcn-refactor`;
- HEAD ban đầu: `180259b`, sync origin, clean;
- `.venv\Scripts\python.exe`: present;
- `.env`: present (KHONG doc/xuat secret);
- `danh_sach_video.xlsx`: present;
- Chrome default exe: present;
- `Get-Service -Name 'postgresql*'`: no returned Windows service;
- `Get-NetTCPConnection -LocalPort 5432 -State Listen`: no returned listener;
- checkpoint #49's live `database_setup.py --check`: ConnectionTimeout, exit 2.

No system service was started or modified; no DB/profiles/keys touched. Service absence does not prove PostgreSQL cannot be provided by Docker/remote host; DB target configuration must be checked with user.

## New documentation

- `docs/FINAL_QA_HANDS_ON_DEMO_RUNBOOK_2026-10-18.md` created.
- Covers safe preflight, read-only DB diagnosis, Start_AutoPost.bat check-only and compatibility UI, persistent KLCN golden path on test DB, controlled publishing tests, AI/manual evaluation, EXE safety, evidence screenshots and defense rehearsal.
- Explicit WARNING: legacy dashboard button `Tiến hành Bắt đầu Lên Lịch Toàn Bộ` can run legacy automation, so do NOT click while merely smoke-testing. `PUBLISH_EXECUTION_ENABLED=false` must not be treated as universal legacy guard.
- User action next: run safe flags and DB read-only commands, send sanitized result; then determine PostgreSQL service/Docker/host state before full persistent tests.

## QA state retained

No manual practical test has yet been claimed PASS. Tracker `docs/FINAL_QA_TRACKER.csv` still: 6 PASS, 2 BLOCKED, 1 HISTORICAL, 6 PENDING as of #49. 196/196 automated PASS belongs to 18/10 run against a7f6b6b. No fresh full regression was required by this doc-only batch.

Next sessions: read the runbook and tracker, walk the project owner through one gate at a time, record actual observations and screenshot evidence, update tracker/handoff after verified steps. Any setup/migration/build action with side effects must be separately reviewed before execution.

---

# 51. OWNER PREFLIGHT + POSTGRESQL CHECK — 18/10/2026

User shared PowerShell output after executing the read-only checks:

- Get-Service postgresql*: returned no service.
- Get-NetTCPConnection port 5432 Listen: returned no listener.
- database_setup.py --check: PostgreSQL ConnectionTimeout at localhost:5432.
- AUTOPOST_START_CHECK_ONLY=1 + Start_AutoPost.bat: PASS; Python 3.9.13, Chrome and profiles detected, app ready for compatibility mode. Durable publishing runtime and real publish execution OFF.
- Preflight check-only did NOT start an actual HTTP server. Do not overclaim UI or full KLCN PASS.
- Read-only local inspection found no usual PostgreSQL/Docker directories, but this does not exclude custom/remote installations.
- Read-only env flag parsing: AUTH_ENFORCE=false; PUBLISH_RUNTIME_ENABLED=false; PUBLISH_EXECUTION_ENABLED=false; GUEST_TOOL_ACCESS_ENABLED not explicitly set in env.
- web/script.js Quet lai uses GET /api/videos. Legacy Smart Batch start has active execution handler; do not click it for safe smoke test.

Artifacts updated:

- docs/evidence/FINAL_QA_OWNER_PREFLIGHT_2026-10-18.md: sanitized owner-reported evidence + checked limitations.
- docs/FINAL_QA_TRACKER.csv: QA-11 remains PENDING, with passed compatibility preflight-only noted; QA-07/08 remain BLOCKED. Other status counts unchanged (6 PASS / 2 BLOCKED / 1 HISTORICAL / 6 PENDING).

Next action: Owner starts Start_AutoPost.bat normally; visits http://127.0.0.1:8000/; checks read-only /api/runtime-info, UI render, and Quet lai. Never click legacy Smart Batch, login channel, or other publishing action; do not run DB setup or modify services without explicit user approval. Full persistent KLCN QA requires isolated authorized PostgreSQL test DB.

No source modifications, no live account/AI calls, no system actions, no data/profile deletions.

---

# 52. LIVE HTTP SMOKE FROM RUNNING AUTOPOST PRO — 18/10/2026

User supplied PowerShell runtime-info output: success=True, app_version=2.7, launch_mode=bat, runtime_token=1018-124738-pid23588. This confirms normal Start_AutoPost.bat launch, not only check-only preflight.

Assistant independently accessed ONLY read-only localhost HTTP endpoints on the already running app:

- GET `/api/runtime-info`: success=True, app_version=2.7, launch_mode=bat;
- GET `/`: HTTP 200, HTML contains persistent publishing health panel marker;
- GET `/login`: HTTP 200;
- GET `/api/videos`: success with `videos` array, count=10;
- no POST, no browser automation, no Gemini, no live publishing or database mutation.

Artifacts:

- `docs/evidence/FINAL_QA_LIVE_HTTP_SMOKE_2026-10-18.md` records exact observations and exclusions;
- `docs/FINAL_QA_TRACKER.csv`: new `QA-16` PASS for live compatibility HTTP. `QA-11` stays PENDING for visual browser + full golden path; `QA-07/08` remain BLOCKED by unavailable PostgreSQL;
- `docs/FINAL_QA_TEST_PLAN_2026-10-18.md` updated with QA-16 scope.

Status counts after this batch: 7 PASS / 2 BLOCKED / 1 HISTORICAL / 6 PENDING, total 16. Earlier 196/196 regression baseline is preserved; no code changes since that pass.

Next step: Ask owner to open dashboard in browser, verify rendered UI, press only `Quet lai` and see all 10 videos; inspect Settings and `/login`, report screenshot or user observation. Do NOT click legacy Smart Batch publish button (persistent execution flag does not guarantee protection of legacy automation). PostgreSQL should be set up separately before claiming any persistent KLCN integration PASS.

---

# 53. OWNER DASHBOARD SCREENSHOT REVIEW — 18/10/2026

Owner uploaded a screenshot after successful live compatibility HTTP smoke.

- Browser dashboard visibly rendered with live runtime OK stamp `v2.7`, PID 23588 and token corresponding to prior `/api/runtime-info`.
- Video list count is 10; visible two-row grid holds 10 video cards, matching independently observed GET `/api/videos` count=10.
- All video cards show `Chờ xử lý`, 0/4 platforms 0%, and platform badges YouTube/TikTok/Meta/X. This is a baseline awaiting processing, not publishing success.
- Video names truncate to `3D_LN_...`; UI header static v3.2 while backend runtime v2.7; potential prompt overlap under sticky header when scrolling, unconfirmed as bug. UI also shows login/support/logout together, investigate RBAC visibility later.
- Screenshot alone does NOT prove `Quét lại` was clicked, item detail opened, Settings works, login succeeds, any Gemini call, durable state, or real publishing.
- QA-17 dashboard visual render PASS was added, QA-11 full demo path remains PENDING; QA-07/08 PostgreSQL BLOCKED.
- Evidence description: `docs/evidence/FINAL_QA_OWNER_DASHBOARD_2026-10-18.md`. Original screenshot is in user conversation, not copied into Git.

Next owner step: click only safe `Quét lại`, open one `Xem chi tiết`, inspect Settings/open-close and console, then report screenshot. Do NOT click `Tiến hành Bắt đầu Lên Lịch Toàn Bộ` or any live publishing/AI before authorization.

After this update tracker 17 gates: 8 PASS / 2 BLOCKED / 1 HISTORICAL / 6 PENDING. No source changes; document-only batch, previous regression 196 PASS retained.

---

# 54. AUTH / SUPPORT CENTER QA AUDIT — 18/10/2026

Owner reports Auth/Support looks unfinished, after dashboard screenshot at checkpoint #53. Read-only source and runtime verification confirmed two distinct issues:

1. PostgreSQL live remains BLOCKED at 127.0.0.1:5432. App running in compatibility mode with AUTH_ENFORCE=false; Auth/Register/Support ticket persistent flows cannot be honestly marked functional until authorized test DB exists and end-to-end flows have run. Auth and Support source routers + portals do exist (login/register/session/logout/change-password/RBAC; ticket/messages/assignment/escalation/status/staff).
2. Confirmed visible UI bug: Guest screenshot shows login/support/logout together. Live GET /api/auth/session => authenticated=false user=null. `web/index.html` sets `[hidden]` for Support and Logout; `web/style.css` `.account-button { display:inline-flex }` overrides hidden; `web/script.js` catch branch does not explicitly reset all three hidden states. This is a visual auth state issue, NOT evidence of authorization bypass: unauthenticated GET /support, /staff/support, /staff/technical, /admin => HTTP 401.

Evidence `docs/evidence/FINAL_QA_AUTH_SUPPORT_GAP_2026-10-18.md` created. Added QA-18 P1 FAIL; QA-07 and QA-08 remain BLOCKED; full demo QA-11 PENDING. Tracker now 8 PASS / 2 BLOCKED / 1 HISTORICAL / 6 PENDING / 1 FAIL across 18 gates.

Proposed fixes when project owner agrees: small CSS `[hidden]` account-action display-none, JS guest catch reset; automated regression and browser visual retest. PostgreSQL installation/setup and test user creation require separate express authorization; isolate QA database, keep PUBLISH_EXECUTION_ENABLED=false, never touch personal platform accounts.

No source code/config/DB/service changes in this audit; documentation only. Next most valuable release gate: fix Auth UI then authorized PostgreSQL test DB E2E.

---

# 55. GUEST AUTH UI FIX + TU SUPPORT DESIGN REVIEW — 18/10/2026

User approved the earlier proposal to fix Guest account visibility and provided the DOCX `Phan_tich_thiet_ke_AutoPost (1).docx`, prepared by Tu. User also requested guidance for a safe isolated PostgreSQL QA environment. No PostgreSQL/service install or mutations were authorized/executed in this session.

## Source change — commit 01140b1

- `web/style.css`: `.account-actions [hidden] { display: none !important; }`, overriding inline-flex button styles while honoring the HTML hidden attribute.
- `web/script.js`: catch branch of loadAccountSession now hides portal, user chip and Logout on session fetch exceptions.
- `tests/test_support_ui_contract.py`: new test covers HTML defaults, author CSS hidden rule and both Guest reset branches.

## Test verification

- Focused Auth + Support + UI-contract tests: 25/25 PASS in 27.405s.
- Full regression: 197/197 PASS in 98.399s on source tree of 01140b1.
- compileall, pip check, JS script/support/admin syntax checks and git diff check PASS.
- Isolated ephemeral Chrome headless browser, localhost only, no existing browser profile: real anonymous session showed Login visible, portal/user chip/Logout hidden; all corresponding computed CSS correct.
- In same isolated browser class, mock intercepted `/api/auth/session` with synthetic USER response and observed Login hidden while portal/user chip/Logout visible. **This is front-end simulation, NOT real login/DB E2E.**
- No platform/network posting, no credentials, no AI provider requests, no service/database or .env changes.

Tracker QA-18 now PASS; QA-02 baseline updated to 197; remaining QA-07/08 BLOCKED by PostgreSQL timeout; QA-11 full demo PENDING. Total 18 QA gates: 9 PASS, 2 BLOCKED, 1 HISTORICAL, 6 PENDING, 0 FAIL.

## Tu DOCX design versus implementation

- Original user-attached DOCX was read only; not overwritten or copied into Git.
- Title is a separate PTTK course assignment for **CSKH system**, not the full KLCN thesis. Has 3 chapters, 9 UC and 3 business actors Customer/CSKH/Admin.
- Design expects floating chatbox bottom-right, CSKH -> Admin -> CSKH routing and a FAQ Template Excel CRUD/search. Current source uses separate support portal, ROLE TECHNICIAN, SupportTicket/SupportMessage and ActivityLog; no dedicated Excel Template workflow identified.
- DOCX source says 7 tables but enumerates six relational tables (3.2.1-3.2.6) plus a Template Excel file (3.2.7); five `[ Chèn hình ... ]` UI figure placeholders (3.2-3.6), unfilled cover names/MSSVs and typo remain.
- `docs/KLCN_TU_SUPPORT_DESIGN_CROSSWALK_2026-10-18.md` provides UC01-09 comparison, data mapping and alignment questions. Do not replace live SQLAlchemy ERD with Tu's proposed ERD without labeling it as design.
- Scope priority: finalize actual KLCN and DB tests, not expand to unimplemented floating chatbox/template close to defense absent explicit advisor instruction.

## New follow-up artifacts

- `docs/evidence/FINAL_QA_AUTH_UI_FIX_2026-10-18.md` records tests and visual conditions.
- `docs/KLCN_POSTGRESQL_QA_SETUP_RUNBOOK_2026-10-18.md` gives owner manual installation/check steps and isolated QA DB safety boundary. No install or DB modifications run.
- `docs/FINAL_QA_TRACKER.csv` and `docs/FINAL_QA_TEST_PLAN_2026-10-18.md` updated.

## Next actions

1. User presses Ctrl+Shift+R on existing dashboard and verifies Guest-only Login link appears.
2. User checks whether PostgreSQL is installed anywhere, and (if not) installs it manually under owner control from official source, then shares read-only service/5432 listener status. **Do not create DB, change .env or run Setup_Database.bat until a separate QA DB target and user authorization are confirmed.**
3. When approved isolated QA DB is present, verify migration+RBAC and Support E2E; ensure PUBLISH_EXECUTION_ENABLED=false, no real posting.
4. Align Tu's PTTK document versus actual source before report finalization; no assertion that Template and floating widget are already done.

# 56. POSTGRESQL 18 INSTALLED — LIVE SERVER OK, APP AUTH BLOCKER — 18/10/2026

Owner installed PostgreSQL 18 and ran the requested read-only PowerShell checks:

- `postgresql-x64-18` status Running, StartType Automatic.
- TCP 5432 is LISTENING at `::` and `0.0.0.0` (consider host firewall restrictions; local QA does not need network exposure).
- Assistant independently executed only `.venv/Scripts/python.exe tools/database_setup.py --check` in repository. Error changed from ConnectionTimeout to `FATAL: password authentication failed for user "autopost"`; server accepted network connection but current .env credentials are invalid for the existing default `autopost_pro` target. Role existence is NOT inferred from generic error.
- **NO DB OR CONFIG CHANGE:** no role created, migration executed, credential reset, service modified, or live platform used.

Evidence: `docs/evidence/FINAL_QA_POSTGRES_RUNNING_AUTH_FAILED_2026-10-18.md`.

Tracker: QA-07 and QA-08 remain BLOCKED, now for missing dedicated QA credentials/database rather than listener; other statuses unchanged. Update `docs/KLCN_POSTGRESQL_QA_SETUP_RUNBOOK_2026-10-18.md` with actual PostgreSQL 18 status.

Next steps: user opens pgAdmin 4 and connects with `postgres` admin user and password they set during PostgreSQL installation (do not share password). With explicit owner action create dedicated non-superuser `autopost_qa` and empty database `autopost_klcn_qa` owned by that role. Do not modify existing `autopost_pro` or `.env`. Later set `DATABASE_URL` session-only, read-only check, and migrate isolated QA DB only with user permission. Keep publishing execution OFF.

# 57. PGADMIN QA ROLE/DB OBJECTS VISIBLE — 18/10/2026

Owner sent a pgAdmin screenshot after manually creating the proposed PostgreSQL QA database/role. Screenshot shows server `PostgreSQL 18`, Databases (2) including `postgres` and one name TRUNCATED to `autopost_klcn...`; Login/Group Roles contains `autopost_qa`.

Do not overclaim: screenshot alone does not prove full name, database OWNER, valid role login/password, privileges, schema emptiness or migration version. QA-07 and QA-08 remain BLOCKED pending verification. Local read-only check confirms PostgreSQL 18 `psql.exe` exists at `C:\Program Files\PostgreSQL\18\bin\psql.exe`.

Next action for owner: check database Properties -> General -> Name=autopost_klcn_qa and Owner=autopost_qa (view only); then `psql -X -h 127.0.0.1 -p 5432 -U autopost_qa -d autopost_klcn_qa -c "SELECT current_user,current_database(),(SELECT pg_get_userbyid(datdba) FROM pg_database WHERE datname=current_database()) AS db_owner;"`. Password entry must be local, not shared. No permission to run migration has been granted yet.

Evidence `docs/evidence/FINAL_QA_PGADMIN_QA_ROLE_DB_VISIBLE_2026-10-18.md`; updated QA-07/08 next actions in `docs/FINAL_QA_TRACKER.csv`. No source/config/db/service change by assistant, no live publishing.

# 58. QA POSTGRES LOGIN/OWNER VERIFIED — 18/10/2026

Owner returned actual psql output from PostgreSQL 18 after setting up isolated QA database:

    current_user = autopost_qa
    current_database = autopost_klcn_qa
    db_owner = autopost_qa

These match the specified QA role, database and owner. This is a **real DB connection**, unlike mocked unittest success. No passwords were shared.

Assistant independently ran only read-only local `python -m alembic heads` against source metadata, confirming source migration head `d91a7c5e4b20`. This does **not** prove current QA database migration state.

Tracker QA-19 PASS (QA login + owner), QA-07 PENDING (needs table count, migration and validation), QA-08 BLOCKED (not migrated/HTTP tested). Overall 19 gates: 10 PASS, 1 BLOCKED, 7 PENDING, 1 HISTORICAL. Evidence `docs/evidence/FINAL_QA_PGSQL_LOGIN_OWNER_PASS_2026-10-18.md`; plan table updated.

Next user step (read-only): run psql -X with dedicated QA role on autopost_klcn_qa and query COUNT(*) FROM information_schema.tables WHERE table_schema='public' AND table_type='BASE TABLE'. Expect 0. If nonzero stop and inspect. **No migration or credential/config changes without explicit consent**, no contact with autopost_pro. If empty and owner approves isolated DB modification, stage a session-only DATABASE_URL without secrets in logs and run Alembic only against verified QA target, then start separate QA app and perform Auth/Support E2E. Publish flags remain OFF.

No code, SQL database, system service or .env changes during this documentation batch.

# 59. ISOLATED QA DATABASE EMPTY BEFORE ALEMBIC — 18/10/2026

User responded to read-only `information_schema.tables` query (against the separately prepared `autopost_klcn_qa` with `autopost_qa`): `public_base_tables = 0` (one row). Earlier QA login/owner already verified in checkpoint #58. Assistant also independently confirmed the **source** Alembic head `d91a7c5e4b20` via `python -m alembic heads` — NOT the QA DB revision.

This establishes empty `public` base table count, not all schemas/objects nor migration PASS. No Alembic DDL has been run. User has not yet expressly approved schema creation; request permission first. Maintain session-scoped DATABASE_URL only, never alter existing .env or autopost_pro; do not print passwords. Publishing execution remains OFF.

Evidence: `docs/evidence/FINAL_QA_PGSQL_EMPTY_SCHEMA_PASS_2026-10-18.md`.

Tracker now 20 gates: 11 PASS / 1 BLOCKED / 7 PENDING / 1 HISTORICAL. QA-20 PASS for public table count 0, QA-07 PENDING until migration verified, QA-08 BLOCKED until authorized isolated QA E2E.

Next owner action: explicitly approve Alembic schema creation exclusively on `autopost_klcn_qa`. If approved, validate exact connection target first and run migration using secure non-persistent credential entry, then verify actual DB Alembic head and table set read-only. Never touch other DBs.

# 60. ISOLATED QA ALEMBIC MIGRATION — GUARDED TOOL READY, NOT RUN — 18/10/2026

Owner explicitly approved Alembic schema creation **only** on `autopost_klcn_qa` after real psql confirmed `current_user=autopost_qa`, `current_database=autopost_klcn_qa`, owner=autopost_qa and `public_base_tables=0`. Need secure local password entry; user did not provide password, assistant did not attempt to read or reuse credentials.

## New source tooling

- Added `tools/migrate_qa_database.py`: interactive, fixed-target, fail-closed migration helper. It checks localhost port 5432, exact QA user/database/owner, no superuser, no user schema or public objects, asks for exact phrase `MIGRATE autopost_klcn_qa`, then invokes Alembic child with `DATABASE_URL` without password and `PGPASSWORD` confined to child environment, and verifies live QA revision and nonempty schema. Uses getpass locally; never writes `.env` or args/secret logs.
- Added `tests/test_isolated_qa_migration.py`: six safety cases including wrong DB/owner/superuser, nonempty state, confirmation gate, credential-free args and already-migrated idempotency.
- Focused migration safety tests: **6/6 PASS**.
- Full regression: **203/203 PASS in 68.940s**. Compileall, pip check, JS syntax for script/support/admin and git diff check PASS.
- Updated `docs/KLCN_POSTGRESQL_QA_SETUP_RUNBOOK_2026-10-18.md` with exact user-facing interactive command and postmigration query; updated `docs/FINAL_QA_TEST_PLAN_2026-10-18.md` and tracker; evidence `docs/evidence/FINAL_QA_MIGRATION_HELPER_READINESS_2026-10-18.md`.

## Critical completion boundary

**NO real migration has been performed yet.** User must run, locally from repo root:

    .\.venv\Scripts\python.exe tools\migrate_qa_database.py

Enter ONLY own local QA password (hidden), then exact confirmation `MIGRATE autopost_klcn_qa`. A pass requires helper output `[PASS] QA migrated to: d91a7c5e4b20` and positive public object count. Send redacted output back to assistant; DO NOT share password. Never run `Setup_Database.bat` (it can alter roles, database and .env) or raw `alembic upgrade head` on the default `.env` target `autopost_pro`.

QA state after batch: 21 gates = 12 PASS (includes helper readiness, not migration), 1 BLOCKED (QA API golden path), 7 PENDING (including real schema migration), 1 HISTORICAL. No real publish, no browser/session/Gemini, no DB/service/profile/config modifications executed by assistant.

Next session must first examine owner migration output and independently verify live QA revision/table count, then and only then mark QA-07 PASS; QA-08 requires separate QA app setup, Auth/RBAC/Support E2E.

# 61. LIVE POSTGRES QA MIGRATION VERIFIED + ISOLATED AUTH/SUPPORT QA LAUNCH PREPARED — 18/10/2026

Owner executed `python tools/migrate_qa_database.py` locally with private password. Owner supplied actual console output:

- destination `autopost_qa@127.0.0.1:5432/autopost_klcn_qa`;
- owner/current_user/non-superuser validated; preflight objects 0 and extra schemas 0;
- exactly 5 Alembic upgrades completed, from initial `a488ab672eba` through `d91a7c5e4b20`;
- `[PASS] QA migrated to: d91a7c5e4b20`, `[PASS] Public schema objects: 21`;
- helper reports no .env/other DB modified. No password shared.

**QA-07 and QA-22 PASS** on owner-supplied real PostgreSQL output. `QA-08` moved BLOCKED -> PENDING; Auth/Support E2E not yet run. Evidence `docs/evidence/FINAL_QA_LIVE_POSTGRES_MIGRATION_PASS_2026-10-18.md`.

Prepared **isolated local QA HTTP launcher** `tools/run_qa_server.py`. Owner must run `.\.venv\Scripts\python.exe -m tools.run_qa_server` in repo root, enter `autopost_qa` password only locally. Script revalidates QA identity/owner + Alembic head before starting a child Uvicorn server bound to **127.0.0.1:8001**, with credential-free `DATABASE_URL` and temporary `PGPASSWORD` child environment, `AUTH_ENFORCE=true`, `GUEST_TOOL_ACCESS_ENABLED=false`, random session secret, `PUBLISH_RUNTIME_ENABLED=false`, `PUBLISH_EXECUTION_ENABLED=false`. No .env or current 8000 server changes. Browser QA URL **http://localhost:8001/login** (distinct cookie host from 127.0.0.1 existing server).

Safety tests: `tests/test_qa_server_isolation.py` added six cases (busy port, blank password, wrong migration head, correct head, fixed env safety, password not in command args/log). Focused six QA launcher + six migration safety cases PASS. Full project regression **209/209 PASS in 94.900s**; compileall, pip check, JS syntax, git diff check PASS.

Artifacts updated:
- `docs/FINAL_QA_TRACKER.csv`: 23 gates = 15 PASS, 7 PENDING, 1 HISTORICAL, 0 BLOCKED; note QA-23 is **launcher readiness** only and QA-08 actual authenticated E2E remains PENDING;
- `docs/FINAL_QA_TEST_PLAN_2026-10-18.md`: updated QA-07/08/22/23 and regression;
- `docs/KLCN_POSTGRESQL_QA_SETUP_RUNBOOK_2026-10-18.md`: marked actual migration PASS, old not-yet-migrated notes historical;
- `docs/KLCN_LIVE_AUTH_SUPPORT_QA_RUNBOOK_2026-10-18.md`: one-step owner launch and read-only HTTP checks;
- `docs/evidence/FINAL_QA_LIVE_POSTGRES_MIGRATION_PASS_2026-10-18.md`: actual observed migration transcript and limits.

Next: owner runs QA server, shares **redacted** console result for startup and read-only `/api/runtime-info`, `/api/auth/session`; only then proceed to create disposable USER/test ticket on QA database with owner's action. No automatic test accounts created by assistant. No live publishing, platform browser access or real Gemini usage.

# 62. REAL AUTH-ENFORCED QA SERVER LIVE HTTP SMOKE — 18/10/2026

Owner launched the isolated QA server with `.venv/Scripts/python.exe -m tools.run_qa_server` and provided the console transcript:

- fixed target `autopost_qa@127.0.0.1:5432/autopost_klcn_qa`; owner and live Alembic revision confirmed, public objects=21;
- `AUTH_ENFORCE=True`, `GUEST_TOOL_ACCESS_ENABLED=False`, durable publishing worker and real publishing OFF;
- Uvicorn started at `127.0.0.1:8001`, PID 28568; app v2.7, `/login` 200;
- startup `[AUTH] RBAC ready | users=0 | enforce=True`. This is a fresh QA DB onboarding state; it is not an error. No users existed at the time of startup;
- Python 3.9 Google Auth EOL warnings are non-blocking, but should be recorded as tech debt.

Assistant independently ran ONLY unauthenticated read-only GET localhost:8001 endpoints:

- `/api/runtime-info` => HTTP 200, app v2.7;
- `/api/auth/session` => HTTP 200, `authenticated=False`;
- `/login` => HTTP 200;
- `/api/auth/me` => HTTP 401 as expected for Guest;
- `/api/support/tickets` => HTTP 401 as expected for Guest.

Do NOT interpret 401 as an app failure or actual authenticated workflow proof. No real register/login/ticket has yet been executed. No credentials/cookies, .env, browser profile or DB records modified by assistant.

Persistent docs updated:

- `docs/evidence/FINAL_QA_LIVE_LOCAL_AUTH_GUEST_2026-10-18.md` (owner log + read-only live GET evidence);
- `docs/FINAL_QA_TRACKER.csv`: `QA-24` PASS for actual auth-enforced server and Guest boundary; `QA-08` remains PENDING for authenticated registration/login/Support;
- `docs/FINAL_QA_TEST_PLAN_2026-10-18.md`: status alignment.

24 gates as of #62: 16 PASS / 7 PENDING / 1 HISTORICAL, zero BLOCKED and zero FAIL. Last full regression 209/209 PASS at checkpoint #61; doc-only checkpoint #62 does not change code.

Next user action: in private/incognito browser open **http://localhost:8001/login** (not old 8000). Use **Tao tai khoan USER** tab, disposable `qa-user-01@example.invalid`, local unique password >=10 characters (not shared). Observe role redirect to `/support` and screenshots only without credentials. Register via UI itself modifies the **isolated QA DB**; owner does the action, not assistant. Later check browser login/session/logout, ticket flow, then safely provision QA ADMIN/SUPPORT/TECHNICIAN and test role boundaries.

# 63. REAL USER SUPPORT TICKET VISIBLE IN QA POSTGRESQL — 18/10/2026

Owner submitted a request in the QA USER Support UI, then used assistant's **read-only** SQL query joining `public.support_tickets` to the initial `public.support_messages` row in pgAdmin on the isolated `autopost_klcn_qa` database. Owner confirmed `có hiện rồi` — their support request appears in the query results.

This is **owner-confirmed live persistence**, not a screenshot or assistant access to ticket contents. The assistant still cannot call the protected ticket API without user's session cookie: unauthenticated GET `/api/support/tickets` returned 401 as expected. Do not bypass Auth/RBAC, request cookies, or claim data was independently read.

Source confirmation: `core/db/models.py` maps `SupportTicket` -> `support_tickets` and `SupportMessage` -> `support_messages`. `core/support/service.py` `create_ticket` atomically commits both the new ticket and its opening message.

QA tracker: new **QA-25 PASS (owner confirmation)**; QA-08 continues PENDING for full login/logout and staff reply/escalation/RBAC. Total 25 gates: 17 PASS / 7 PENDING / 1 HISTORICAL, no FAIL/BLOCKED. Evidence `docs/evidence/FINAL_QA_LIVE_USER_TICKET_OWNER_CONFIRMED_2026-10-18.md` and updated QA test plan. No database, service or .env modifications by assistant in this checkpoint.

Next phase: require explicit owner permission to create a disposable QA ADMIN account via safely guarded, QA-only bootstrap, then use ADMIN to create/support role account through existing role-management UI/API and manually test SUPPORT reply -> USER receives message. No run of `Setup_Database.bat` or legacy batch posting. Preserve current QA ticket and port 8001 server.

# 64. GUARDED QA ADMIN BOOTSTRAP READY; OWNER MUST RUN LOCALLY — 18/10/2026

Owner explicitly agreed to prepare a safe tool for creating one disposable **ADMIN** for testing SUPPORT ticket reply. Scope only `autopost_klcn_qa`; no permission to modify `.env`, `autopost_pro`, existing USER accounts, service passwords or publishing features. No live ADMIN has been created yet.

Created `tools/bootstrap_qa_admin.py` for owner to run from a **new** PowerShell while 8001 server stays running:

    .\.venv\Scripts\python.exe -m tools.bootstrap_qa_admin

The tool only targets `autopost_qa@127.0.0.1:5432/autopost_klcn_qa`, fixed QA ADMIN `qa-admin-01@example.invalid`. Prompts hidden QA database password and new separate ADMIN password twice (min 16 chars), verifies exact PostgreSQL user/database/owner/non-superuser + Alembic current revision + ADMIN role and expected permissions. Refuses another existing ADMIN, duplicate/inactive/wrong-role QA admin email, wrong password confirmation or missing literal `CREATE QA ADMIN`. Calls existing `core.auth.service.create_user` to insert exactly the new ADMIN record; re-queries persisted role. No user promotion, role reseeding, password rotation, .env updates or production DB access. Password is provided via in-memory SQLAlchemy connect args, not saved/logged/CLI.

New tests `tests/test_qa_admin_bootstrap.py`: **9/9 PASS** safety gates. Full regression on this prepared source: **218/218 PASS in 113.677s**; compileall, pip check and JS syntax checks PASS. No database DDL/DML executed by assistant. Added runbook `docs/KLCN_QA_ADMIN_BOOTSTRAP_2026-10-18.md` and evidence `docs/evidence/FINAL_QA_ADMIN_BOOTSTRAP_READINESS_2026-10-18.md`.

Tracker **27 gates: 18 PASS / 8 PENDING / 1 HISTORICAL**. `QA-26` PASS means guarded bootstrap tooling ready only; `QA-27` PENDING until real ADMIN created and logged in. `QA-08` remains PENDING until SUPPORT staff reply and USER observes response, plus Auth/RBAC/Logout checks.

Next owner-led action: new PowerShell at repo root runs the above module, types locally QA PostgreSQL password + new ADMIN password twice, then confirmation phrase. Observe `[PASS] Created QA-only ADMIN account: qa-admin-01@example.invalid`; then open **http://localhost:8001/login** and sign in as ADMIN, expect `/admin`. Existing USER support ticket remains untouched. Do not send credentials/cookies/screenshot showing secrets. Follow with ADMIN UI to create disposable `qa-support-01@example.invalid` role SUPPORT, then manual reply and USER verifies receipt.

# 65. QA ADMIN FIRST RUN ABORTED ON HIDDEN PASSWORD VALIDATION — SAFE DIAGNOSTICS — 18/10/2026

Owner attempted the already-authorized local QA-only `python -m tools.bootstrap_qa_admin`. The output confirmed `autopost_qa@127.0.0.1:5432/autopost_klcn_qa`, live owner+Alembic PASS and `Public objects: 21`. Owner then entered new and confirmed ADMIN password via hidden getpass prompts; **before** reaching `CREATE QA ADMIN` confirmation, script printed `[ABORT] QA-only bootstrap did not complete: ValueError`. The only reachable ValueError at this point is `validate_admin_password`: ADMIN password length must be 16–256 chars, both entries must match, and the new ADMIN secret must differ from the PostgreSQL QA password. Actual failing condition cannot be determined without secrets; do not request them. As no confirmation prompt or create function ran, the failed attempt inserted **zero** ADMIN records.

Improved `tools/bootstrap_qa_admin.py` to catch validation-specific ValueError next to the validation call and print only the fixed safe error reason. SQL/provider exceptions still use generic exception-type output to avoid secret disclosure. New mocked regression case covers all three failure reasons, confirms no secret text in output and no account creation, no `CREATE QA ADMIN` confirmation reached. Focused suite **10/10 PASS**. Full project regression **219/219 PASS in 89.940s**, compileall, pip check, JS syntax and git diff PASS.

Evidence `docs/evidence/FINAL_QA_ADMIN_PASSWORD_ABORT_SAFE_DIAGNOSTIC_2026-10-18.md`; runbook `docs/KLCN_QA_ADMIN_BOOTSTRAP_2026-10-18.md` updated. QA-27 remains **PENDING**, QA-26 still PASS for updated tool readiness, QA-02 updated regression. Overall tracker 27 gates: 18 PASS / 8 PENDING / 1 HISTORICAL. **No DB/server/.env/user account modification by assistant**.

Next owner action: keep `localhost:8001` QA server running, open new PowerShell and rerun `.\.venv\Scripts\python.exe -m tools.bootstrap_qa_admin` from repo root. Enter `autopost_qa` password locally, new **different** ADMIN password 16–256 chars twice identically, and exact phrase `CREATE QA ADMIN` if/only if script prompts. Share sanitized final `[PASS]` or safe `[ABORT]` reason; not passwords, cookies or tokens. On PASS, login at `http://localhost:8001/login` as `qa-admin-01@example.invalid` and verify `/admin` before creating SUPPORT account.

# 66. QA ADMIN CREATED SUCCESSFULLY — AUTHENTICATED LOGIN NEXT — 18/10/2026

Owner retried the previously validated and owner-authorized fixed-target `tools.bootstrap_qa_admin` after earlier password-validation abort. Owner provided real PowerShell transcript:

    Type CREATE QA ADMIN to create one QA account: CREATE QA ADMIN
    [PASS] Created QA-only ADMIN account: qa-admin-01@example.invalid
    [SAFE] No .env, autopost_pro, passwords or other accounts modified.

Evidence `docs/evidence/FINAL_QA_ADMIN_CREATION_OWNER_PASS_2026-10-18.md`. PostgreSQL QA migration/owner/head checks were previously verified by guarded CLI; latest success means exactly the fixed disposable QA ADMIN account was inserted and persisted according to script. No secret credentials/cookies were sent to assistant. Assistant independently checked anonymous GET `http://127.0.0.1:8001/api/runtime-info` returned 200. No actual ADMIN authenticated login has been verified.

Tracker: QA-28 **PASS** (owner-confirmed real QA ADMIN creation), QA-27 **PENDING** (needs browser login `/admin`), QA-08 **PENDING** (needs STAFF SUPPORT → USER response and RBAC). 28 gates: **19 PASS / 8 PENDING / 1 HISTORICAL**. No code changes or QA DB modifications by assistant in this checkpoint; only docs/evidence updated. Last full regression 219/219 PASS at #65.

Owner next: DO NOT rerun bootstrap. Keep QA server `localhost:8001` running. In separate private browser session open `http://localhost:8001/login`, login with `qa-admin-01@example.invalid` and own local ADMIN password, verify landing at `/admin` and visible Admin Console. If PASS, owner can create a distinct SUPPORT QA staff account through existing `Tạo tài khoản nhân sự` UI, using role `SUPPORT` and unique test password. Then staff logs in, sees existing USER ticket, replies; USER logs in again and verifies reply; check internal note invisibility. Avoid port 8000, real accounts, publishing, passwords or cookies in chat.

# 67. BA ROLE USER / SUPPORT / ADMIN-DEVELOPER CHOT — 18/10/2026

Owner confirmed the product support architecture: USER → SUPPORT (CSKH) → ADMIN (Developer). ADMIN is the actual developer, can handle technical issues, post public replies directly to USER when needed, and create INTERNAL notes. Normal flow is USER → SUPPORT → USER; complex technical flow USER → SUPPORT → ADMIN → SUPPORT → USER.

Implementation: new support staff directory and assignees are SUPPORT/ADMIN; new escalation only accepts ADMIN; new Admin API create/role-assignment only permits USER/SUPPORT/ADMIN; admin ticket card deep-links to existing staff support view with ticket_id and Developer can directly reply via CUSTOMER visibility. Legacy TECHNICIAN/EDITOR/PUBLISHER/VIEWER accounts, roles, migrations and technical route stay intact for existing records. No live DB/account/.env/service/publishing mutations.

Docs: docs/SUPPORT_3_ROLE_ARCHITECTURE_DECISION_2026-10-18.md and docs/SUPPORT_3_ROLE_LIVE_QA_RUNBOOK_2026-10-18.md. Tu's source Word remains unchanged; its three analysis actors match the new mapping but floating chatbox and Excel FAQ templates are not falsely claimed implemented.

Automated evidence: focused Auth/Support/Support UI PASS; full regression 225/225 PASS in 67.575s, compileall, pip check, JS syntax, git diff check PASS. Tracker 30 gates: 20 PASS, 9 PENDING, 1 HISTORICAL. QA-29 means automated architecture readiness only; QA-30 needs owner live QA browser roundtrip. QA-27 login and QA-08 full flow still PENDING.

Next: owner manually restarts only isolated QA server 8001 to load updated Python code (old QA cookies expire), signs in as ADMIN, creates disposable SUPPORT in QA UI, triages and transfers USER ticket to ADMIN, verifies Developer public reply and USER-hidden INTERNAL note. Keep legacy port 8000 and database autopost_pro untouched.

# 68. QA ADMIN LOGIN OWNER PASS AND PORTAL NAVIGATION FIX — 18/10/2026

Owner explicitly confirmed successful QA ADMIN login and Developer dashboard access on isolated localhost:8001 after source update. QA-27 is now PASS based on owner-confirmed browser experience only (assistant did not obtain session or inspect private API data). Owner identified navigation bug: Admin ticket link navigates to /staff/support but support portal had no link back to /admin.

Fixed web/admin.html, web/support_staff.html, web/support_user.html, web/technical.html and web/portal.css: consistent role-aware section links and active-route indication, explicit `← Quay lại quản trị` for ADMIN ticket screen, responsive wrapping for narrow displays, no browser-history dependency. Support role has no admin link. ADMIN ticket portal also displays allowed technical statuses; SUPPORT does not. No backend changes or database writes.

New tests/test_portal_navigation.py renders real Jinja templates for ADMIN, SUPPORT, USER and legacy TECHNICIAN: 6 new tests PASS. Focused UI suite 18 PASS and full regression 231/231 PASS in 70.368s, compileall/pip/JS syntax/diff checks PASS. Source and QA tracker updated with QA-31 automated PASS, owner visual navigation confirmation still pending. QA-30 USER/SUPPORT/ADMIN live ticket roundtrip still pending. QA gates 31: 22 PASS, 8 PENDING, 1 HISTORICAL.

Evidence docs/evidence/FINAL_QA_ADMIN_LOGIN_OWNER_AND_NAV_2026-10-18.md. Existing QA Uvicorn on localhost:8001 remains running, untouched. New changes are static HTML and CSS only, so owner can use Ctrl+F5 to reload without restarting server. Need ask owner to verify navigation once new files served.

# 69. SAFE INTERNAL BETA EXE AND GITHUB UPDATE FOUNDATIONS — 18/10/2026

Owner approved preparing Beta EXE for team testers and a GitHub-based release/update path. Scope is non-destructive preparation ONLY; assistant did not run PyInstaller, release/tag/merge, modify .env/database, publish videos, terminate existing QA server or install/updater binaries.

Read-only GitHub CLI check: Hadeverl4/AutoPost-Pro is PRIVATE; default branch master; no Releases. Local project branch klcn-refactor clean before changes. Existing Build_Test_EXE.bat deletes build/test and dist/test and packages tracked developer workbook danh_sach_video.xlsx (risk of exposing working data); DO NOT use for tester distribution without explicit review.

New AutoPost_Pro_Beta.spec references ONLY packaging/danh_sach_video.xlsx (approved blank template) and whitelisted web/ .env.example resources, not repo-root developer workbook or profiles. Updated .gitignore exception so spec is tracked. Created blank template outside Windows repo in assistant container at /mnt/data/AutoPost_Beta_Empty_Template.xlsx, SHA256 578b6d39b4c50b14f5f65b5e8da8570c73fadc7d16f143ea9fe562f5e03a6733, with File Video and Kịch bản headers and no rows. An attempt to transfer via manually reproduced base64 did not work and left NO packaging workbook; correct next action: owner downloads verified assistant artifact, saves to packaging/danh_sach_video.xlsx and validates SHA256, then commit after review. Never overwrite repo-root workbook.

New tools/beta_release_guard.py read-only fail-closed preflight checks approved hash and excludes live workbook/private env/profiles. It intentionally returns BLOCKED if approved template missing. New .github/workflows/beta-windows.yml is manual-only workflow_dispatch with confirmation PREPARE_QA_BETA, Windows CI isolated build/tests/frozen smoke/SHA-256, private Actions artifact for 7 days, no GitHub Release or automatic installation. IMPORTANT GitHub default master must first register the workflow file; no master merge/branch edits performed by assistant.

New core/beta_update_manifest.py is an OFFLINE parser/validator for future beta release metadata (version, HTTPS GitHub download path, sha256, consent flag); it cannot download or install. Private repo means an updater cannot anonymously fetch Releases; collaborator login or separate signed distribution endpoint requires owner decision. No shared hosted Support Center/backend exists; QA DB stays localhost only.

Automated evidence: tests/test_beta_distribution.py 12/12 PASS, full suite 243/243 PASS in 78.983s; compileall, pip check and git diff --check PASS. Updated docs/BETA_EXE_RELEASE_UPDATE_PLAN_2026-10-18.md and packaging/README.md, QA-32 PASS preparatory source, QA-33 PENDING actual EXE build/distribution; QA-10 still PENDING. Gates 33: 23 PASS, 9 PENDING, 1 HISTORICAL.

Owner next: download template, use Test-Path / Get-FileHash for packaging/danh_sach_video.xlsx only, approve separate manual CI workflow registration and CI artifact build after source reviewed. No live distribution, GitHub Releases, persistent support server, auto update behavior or actual frozen EXE PASS claimed. Protect account secrets in .env and browser profiles.

# 70. PUBLIC BINARY RELEASE REPOSITORY CREATED + CONSENT-BASED BETA UPDATE CHECK — 18/10/2026

Owner explicitly requested a separate PUBLIC repository to distribute AutoPost Pro EXEs and support updates. Via the owner's GitHub CLI account Hadeverl4, created PUBLIC https://github.com/Hadeverl4/AutoPost-Pro-Releases, main default branch. Source Hadeverl4/AutoPost-Pro remains PRIVATE on klcn-refactor. Public repo has only a safe README, update/schema.json and update/beta.json with schema_version=1, channel=beta and published=false. Independently verified anonymous GET of the public raw manifest returned HTTP 200 and published=false. No GitHub Release or binary is publicly available yet.

Source: core/beta_update_manifest.py now pins public download URLs and validates schema, channel, publication state, semver, SHA256 and release path; core/beta_update_router.py provides safe GET /api/beta-update/status (local only) and user-click GET /api/beta-update/check (fixed HTTPS manifest; 16 KB limit, timeout, redirect origin/path restrictions; no credentials or executable downloads). core/auth/middleware.py allows these non-sensitive read-only endpoints without QA DB login. web/index.html + web/beta_updates.js adds a manual Check Update button visible only for frozen Beta builds, never checks GitHub automatically, never installs/executes an EXE. main.py mounts the router and includes beta_updates.js in frozen resources smoke. packaging/beta_version.json embeds isolated version 0.1.0-beta.1 in AutoPost_Pro_Beta.spec with PyInstaller destination '.', and tools/beta_release_guard.py enforces exact package version during build.

Found user-provided packaging/AutoPost_Beta_Empty_Template.xlsx on local Windows with SHA256 578B6D39B4C50B14F5F65B5E8DA8570C73FADC7D16F143EA9FE562F5E03A6733, matching the approved safe empty workbook. Copied it read-only to NEW packaging/danh_sach_video.xlsx (no overwrite); the original file and repo-root working Excel untouched. Beta source preflight now PASS. Duplicate named source workbook is ignored by exact .gitignore entry, never deleted.

Evidence: focused 23 public-update tests PASS, full source regression 254/254 PASS in 111.665s; compileall, pip check, JS syntax and git diff --check PASS. New docs/PUBLIC_RELEASE_CHANNEL_2026-10-18.md; QA-34 PUBLIC repo PASS and QA-35 updater source PASS automated only, QA-36 actual public EXE Release still PENDING, as are QA-33 frozen Windows artifact and QA-30 multi-role live support.

Do NOT run PyInstaller/Build_Test_EXE.bat without separate owner approval: old BAT has recursive build/test and dist/test cleanup and may package working Excel. Manual private CI workflow only exists on development branch and requires authorized registration on default master. No public EXE, GitHub Release, tag, CI job, database mutation, server shutdown, change to browser profiles, account secret read or auto-installer action performed.

Next owner decision: approve registering manual CI workflow on private source default branch master (without merging unrelated work) and running an isolated Windows Beta artifact build, then clean-machine test and separate approval to publish the validated binary to public Releases. Public manifest remains published=false until vetted asset is accessible.

QA totals after additions: 36 gates: 25 PASS, 10 PENDING, 1 HISTORICAL.

# 71. FIRST PRIVATE WINDOWS GITHUB ACTIONS BETA EXE BUILD PASS — 18/10/2026

Owner explicitly approved the first Windows CI Beta build. Read-only safety preflight on local Windows returned PASS and current source commit 8482c0bdd18d7853e2ffec3b672e7728e32df2a2 was verified identical to remote klcn-refactor. GitHub Actions was enabled with read-only default token permissions.

Registered **only** .github/workflows/beta-windows.yml on private source repo default master via GitHub Contents API, commit 34884e393aeaa72e4ca3985ce2da0229c0ff0f4a; verified the workflow blob SHA matches klcn-refactor. No source merge into master, no local EXE build, no DB service changes. Dispatched workflow manually with ref klcn-refactor, version 0.1.0-beta.1, acknowledgement PREPARE_QA_BETA.

Run: https://github.com/Hadeverl4/AutoPost-Pro/actions/runs/39137133293, GitHub ID 39137133293, job 117703829958, status SUCCESS. Windows 2022 ephemeral runner 3m59s. Stages PASS: checkout Python 3.9, approved workbook/version guard, locked dependencies and pip check, full 254 tests in 36.925s, PyInstaller AutoPost_Pro_Beta.spec one-file build, isolated frozen HTTP smoke with publishing OFF (runtime-info, dashboard, persistent monitoring and login pages, frozen=True), SHA256, private Actions artifact upload. Minor non-blocking Github Actions Node 20 deprecation warning (Node 24 fallback).

Private artifact ID 12139877572, name AutoPost-Beta-0.1.0-beta.1-8482c0bdd18d7853e2ffec3b672e7728e32df2a2, ZIP bytes 87508739, GitHub expires 2026-10-25 14:45:24 UTC. CI-computed EXE SHA256 32c8132fc9d24c55b1902ec65e3b20d57b466cc16cac1e193341f0333d6a6105. CI archive contains EXE and SHA256 text. The extracted EXE hash has NOT been independently verified on owner/tester hardware.

Evidence docs/evidence/BETA_PRIVATE_GITHUB_ACTIONS_BUILD_PASS_2026-10-18.md; QA-37 PASS for private CI frozen build only. QA-33 remains PENDING full owner/tester clean-machine acceptance, QA-36 remains PENDING public GitHub Release and published manifest. Public repo Hadeverl4/AutoPost-Pro-Releases still has no EXE/tag and update/beta.json published=false. QA totals now 37 gates: 26 PASS, 10 PENDING, 1 HISTORICAL.

Next: owner logs into private GitHub repo, downloads Actions artifact before expiry, extracts in isolated test folder, checks EXE SHA256 using Get-FileHash, performs clean Windows startup/dashboard/update-check and local data isolation check without external posting/real profile/credentials; separately approve public binary Release and update manifest after security/quality review. DO NOT publish the artifact automatically; no production DB, QA server 8001 or app 8000 was touched.

# 72. NATIVE DESKTOP SHELL WITH EXISTING UI — 18/10/2026

Owner explicitly confirmed switching AutoPost Pro to a Windows-native desktop-window experience **without redesigning the current HTML/CSS/JS frontend**. We implemented a separate optional pywebview + Edge WebView2 Windows desktop entrypoint, not a rewrite and not a destructive replacement of the browser-based Beta EXE. Native shell: desktop_native.py; dedicated AutoPost_Pro_Native_Beta.spec, requirements-native.txt pins pywebview 6.2.1. New Native Beta version marker: packaging/beta_version.json version 0.1.0-beta.2. Existing browser-based v0.1.0-beta.1 private CI artifact remains available (run 39137133293); its source SHA is unchanged.

Native entrypoint starts FastAPI via uvicorn.Server on OS-chosen 127.0.0.1:0, obtains actual bound port, launches pywebview's edgechromium renderer on the main thread with a standard resizable Windows titlebar (min/max/close), stores WebView local session data in APP_DATA_ROOT/webview, and stops only its own server when GUI closes. Mutex scoped by data root prevents duplicate Native instances. Read-only localhost runtime probes avoid opening Native simultaneously with legacy app/QA if both point at SAME data directory. Tests use mocks, no GUI started on owner machine.

PUBLISH_RUNTIME_ENABLED=false, PUBLISH_EXECUTION_ENABLED=false, AUTOPOST_DISABLE_BROWSER_OPEN=1 are forced BEFORE importing main in Native Beta mode; existing manual Smart Batch / browser automation actions still require explicit safety isolation. Existing main.py /api/shutdown-app native-mode branch uses webview window close callback, never taskkill or os._exit; old browser/QA paths retain behavior. No changes to web/index.html/web/style.css/web/script.js, auth/RBAC, production/QA PostgreSQL, live publishing or machine services.

New native packaging preflight tools/native_release_guard.py checks both approved empty workbook/spec and new Native spec, version and pinned dependency; PASS with explicit --version 0.1.0-beta.2. Added manual-only GitHub Actions workflow .github/workflows/native-beta-windows.yml (source branch only at this checkpoint) to build private Native EXE and run non-GUI frozen module/resource smoke; nothing published publicly. No WebView2 GUI clean-machine proof yet; requires Edge WebView2 Runtime and isolated Windows QA.

Source evidence: tests/test_desktop_native.py 8/8 PASS, full 262/262 regression PASS in 85.903s, compileall/pip check/JS syntax/diff check PASS. New architecture/runbook docs/NATIVE_DESKTOP_SHELL_IMPLEMENTATION_2026-10-18.md. QA gates after this source change: 40 total, 27 PASS, 12 PENDING, 1 HISTORICAL; QA-38 source implementation PASS, QA-39 Native CI packaging PENDING, QA-40 GUI acceptance PENDING.

Next: commit/push only source, docs and manual workflow to klcn-refactor; privately build Native Beta on an isolated GitHub Windows runner after owner-approved workflow registration on default master. Never overwrite browser-based Beta artifact; no public GitHub Release update until Windows GUI acceptance and additional explicit owner sign-off.

# 73. HARDENED NATIVE BETA PRIVATE WINDOWS CI — VERIFIED — 18/10/2026

User requested continue. At turn start git was already clean and synchronized on klcn-refactor source commit e66d874a0f932eaea497e877f417301b962bd051, which added Native Beta readonly DB/API isolation. Last local comprehensive unittest 264/264 PASS in 75.018s, Python compileall, pip check, Node syntax, git diff --check PASS. Native preflight with --version 0.1.0-beta.2 PASS.

Previously the first Native run 39140585663 source 13b42b9 SUCCESS had NOT blocked default developer DB or mutations; that artifact is SUPERSEDED and must NEVER be distributed/tested. Hardened desktop_native.py now sets DATABASE_URL to loopback port 1 unreachable, AUTH_ENFORCE=false, PUBLISH_RUNTIME_ENABLED=false, PUBLISH_EXECUTION_ENABLED=false; main.py Native middleware rejects non-GET/HEAD/OPTIONS methods (HTTP 403) and skips DB bootstrap/worker at startup. Legacy browser-based app untouched. Security mocked regression included.

The registered native-beta-windows.yml workflow on private source repo master was verified byte-identical to klcn-refactor (via Git hash-object and GitHub Contents sha). Triggered a fresh manual GitHub Actions run 39142838634 from hardened source e66d874, version 0.1.0-beta.2, acknowledgement BUILD_NATIVE_QA. CI SUCCESS, job 117720606002, 3m45s on windows-2022: guard PASS; 264/264 tests PASS (37.128 seconds); PyInstaller Native EXE build PASS; non-GUI frozen modules/resources smoke PASS; SHA256 and private artifact upload PASS.

CI artifact ID 12141344687, name AutoPost-Native-Beta-0.1.0-beta.2-e66d874a0f932eaea497e877f417301b962bd051, ZIP bytes 88808912, expires 2026-10-25 16:01:35 UTC. EXE AutoPost_Pro_Native_Beta.exe CI SHA256 98fed98b9267b1bc28ac7050a92d9b60a7451a4ce005268b003cadbbaef578fd. Evidence docs/evidence/NATIVE_BETA_HARDENED_GITHUB_ACTIONS_PASS_2026-10-18.md. This is runner-computed hash; downloaded EXE on owner/tester has not been independently rehashed.

QA-39 now PASS for private CI frozen packaging only; QA-40 remains PENDING for a real WebView2 Windows GUI smoke and QA-36 public distribution remains PENDING. QA totals: 40 gates, 28 PASS, 11 PENDING, 1 HISTORICAL. Public Hadeverl4/AutoPost-Pro-Releases still has no EXE/tag; update/beta.json published=false.

Important UX limitation: native read-only middleware also rejects POST /api/shutdown-app. Thus current UI button 'Tắt tool' intentionally returns 403, and tester must exit via Windows titlebar X. Do not claim this button works yet. Account/ticket writes/AI/publishing are also intentionally disabled; this is Native UI preview, not the full featured ready-to-ship app. Standard Win titlebar should close the owned window, stopping its internal Uvicorn thread; actual GUI test not run on owner machine.

Next owner action: download NEW artifact from https://github.com/Hadeverl4/AutoPost-Pro/actions/runs/39142838634 before expiry; extract into isolated Windows 10/11 user profile or VM with WebView2 Runtime, independently compare Get-FileHash to SHA256 above, test only window/resize/dashboard/theme/localhost no-impact/close via X, do not press live publishing or enter real credentials. Submit sanitized evidence. NEVER use old Native artifact 39140585663. No further CI/public release without necessity and owner approval.

# 74. NATIVE BETA.3 SAFE IN-APP SHUTDOWN AND OWNER GUI FEEDBACK — 18/10/2026

Owner explicitly reported the hardened Native Beta window operated normally on their Windows machine. This is **owner-reported basic GUI startup PASS**, not independent clean-machine functional acceptance; QA-41 records that, while the broader QA-40 remains PENDING.

Implemented `NativeWindowBridge` in `desktop_native.py` attached to pywebview via `js_api`, exposing exactly one public `request_close()` method; private `_attach/_detach` are not JS API methods. When confirmed, the unchanged-layout button `Tắt tool` in `web/script.js` calls the Native bridge directly; it does **not** call the blocked `POST /api/shutdown-app`. Only its own attached WebView window closes; `run_native_shell()` finally stops its own localhost Uvicorn. Browser-based legacy behavior still uses the existing POST route and rejects explicit HTTP error responses. If the bridge is unavailable or fails, the UI reports the error and can still close via Windows titlebar X.

For binary provenance, bumped `packaging/beta_version.json`, Native CI default and guard default to **0.1.0-beta.3** rather than replacing previously vetted Beta.2 artifact with different bytes. No designer-approved AutoPost Pro `.ico` asset exists in repo; branded taskbar icon deliberately deferred (do not invent branding or reuse unrelated Hyperix art). Read-only API firewall, unreachable PostgreSQL port, no publishing and no auth bootstrap remain unchanged. No local EXE opened or installed by assistant.

Automated focused tests **35/35 PASS**; full source regression **266/266 PASS** in 73.753s, compileall, pip check, Node syntax and diff check PASS. QA-42 safe close bridge source contract PASS, QA-43 private Windows Beta.3 build PENDING and real in-app click verification PENDING. QA gate totals at source commit: 43 gates, 30 PASS, 12 PENDING and 1 HISTORICAL. QA-40 full clean-machine release acceptance remains PENDING.

Next: commit/push source on `klcn-refactor`, manually dispatch existing private GitHub Actions Native workflow with `version=0.1.0-beta.3` and `BUILD_NATIVE_QA`; observe CI and record EXE checksum before owner privately tests in-app close. Do not publish any EXE in public release repository or touch running servers 8000/8001.

# 75. NATIVE BETA.3 PRIVATE CI ARTIFACT VERIFIED — 18/10/2026

After owner confirmed previous Native Beta.2 window worked, implemented isolated `Tắt tool` close via `NativeWindowBridge.request_close()` (pywebview JS bridge) in source commit `baff5465d3df16a66c299c3243247f9c72ccbcb8`. Source fully tested: 266/266 PASS locally, Node checks, compileall, pip check, native packaging guard PASS. Button's Native path bypasses blocked `POST /api/shutdown-app`; all mutation/publication endpoints remain blocked HTTP 403; no DB bootstrap and no automatic publishing.

Manually dispatched existing GitHub Actions Native private workflow from `klcn-refactor`, version `0.1.0-beta.3`. Run https://github.com/Hadeverl4/AutoPost-Pro/actions/runs/39146164810 SUCCESS, job 117730330287, 4m07s: Native preflight PASS, **266 Windows tests PASS** (36.152s), PyInstaller frozen EXE PASS, non-GUI resource/WebView smoke PASS, SHA256 and upload private artifact PASS. No source merge into master or public release.

Private artifact ID **12143313686**, name `AutoPost-Native-Beta-0.1.0-beta.3-baff5465d3df16a66c299c3243247f9c72ccbcb8`, ZIP size **88,809,556 bytes**, expires **2026-10-25 16:45:41 UTC**; EXE `AutoPost_Pro_Native_Beta.exe` SHA256 **f5acded0bd3d6ee703a886db7f10f42d5d8a5e769fbb883eab7c2ab5b9a4a69d**. Evidence docs/evidence/NATIVE_BETA3_INAPP_CLOSE_PRIVATE_CI_PASS_2026-10-18.md.

QA-43 now PASS **for CI build only**; UI click-to-close must still be retested by owner on isolated Windows profile, as must overall QA-40 full clean-machine release acceptance. QA gates total 43: **31 PASS, 11 PENDING, 1 HISTORICAL**. Public repo Hadeverl4/AutoPost-Pro-Releases still has no Release, manifest `published:false`. Do not confuse beta.3 with beta.2 or old superseded beta.2/13b42b9 artifact.

There is a newly appeared unrelated/untracked PNG in local working directory (Vietnamese filename); it was **not** read, deleted, staged or published. Any officially approved AutoPost Pro icon must be supplied or approved before use; do not use Hyperix art or arbitrary user files.

Owner next: download correct Beta.3 artifact directly from private run; compare extracted EXE hash, open it on Windows with WebView2, test **Tắt tool → Xác nhận** and standard X separately, ensure QA 8001/other processes remain running. Report whether both buttons work. No assistant local process termination or public binary publishing occurred.

**END OF AUTHORITATIVE HANDOFF — 2026-10-18**
