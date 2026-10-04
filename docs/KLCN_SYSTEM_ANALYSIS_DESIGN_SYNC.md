# AutoPost Pro KLCN166 - System Analysis & Design Sync

> Living technical sync cho branch `klcn-refactor`. Handoff authoritative moi nhat van la `docs/HANDOFF_CHECKPOINT_KLCN_2026-09-20.md`; traceability theo de cuong chinh thuc nam tai `docs/KLCN_WEEK1_7_CLOSURE.md`.
>
> Tai lieu nay duoc tao tu code hien co trong repository va cac quyet dinh kien truc da duoc freeze cho KLCN. File Word master `AutoPost_Pro_System_Analysis_Design_Spec_v1.2_GVHD.docx` hien khong nam trong workspace, vi vay tai lieu nay la ban dong bo ky thuat de sau do merge vao ban Word chinh thuc, khong thay the ban Word da duoc GVHD phe duyet.

## 1. De tai va muc tieu he thong

**CNTT-KLCN166 - Ung dung AI tao sinh ho tro viet mo ta san pham va noi dung marketing tu dong.**

Muc tieu ky thuat cua AutoPost Pro la chuyen prototype tu mo hinh thao tac truc tiep tren Excel + browser automation thanh mot he thong co du lieu nghiep vu, phan quyen, theo doi AI, lap lich, queue/worker va publishing state ro rang.

Excel chi con la **nguon import**, khong con la runtime database.

## 2. Van de cua prototype cu

Prototype hien tai co uu diem la da co luong AI va Playwright da nen tang, nhung ton tai cac diem yeu kien truc:

1. Du lieu nghiep vu chu yeu den tu file Excel, khong co persistence domain ro rang.
2. Khong co User/Auth/RBAC nen moi thao tac cua dashboard deu co quyen nhu nhau.
3. Noi dung AI, version noi dung, schedule va ket qua publishing chua co lifecycle persistent day du.
4. Publishing engine gan chat voi browser automation; chua co Gateway/Adapter abstraction.
5. Retry/crash recovery/idempotency chua duoc quan ly boi persistent task state.
6. Kho danh gia latency, failure rate, token usage va cost AI mot cach co he thong.
7. Browser profile/session cu co the mat hieu luc khi thay doi Windows/browser environment.

## 3. Kien truc muc tieu

```mermaid
flowchart LR
    UI[Dashboard / Desktop UI] --> API[FastAPI Application]
    API --> AUTH[Auth + RBAC]
    API --> DOMAIN[Product / Media / Content Services]
    API --> AI[AI Service]
    API --> SCHED[Scheduler]
    API --> DB[(PostgreSQL)]
    AI --> DB
    SCHED --> DB
    SCHED --> QUEUE[PublishTask durable queue]
    QUEUE --> WORKER[Worker]
    WORKER --> GATEWAY[Publishing Gateway]
    GATEWAY --> OFFICIAL[Official API Adapter]
    GATEWAY --> ASSISTED[Assisted Adapter]
    GATEWAY --> BROWSER[Browser Automation Adapter]
    OFFICIAL --> PLATFORM[Social Platforms]
    ASSISTED --> PLATFORM
    BROWSER --> PLATFORM
    WORKER --> DB
```

### 3.1 Thanh phan va trach nhiem

- **FastAPI Application**: API boundary, validation, dependency injection, RBAC enforcement.
- **PostgreSQL**: runtime source of truth cho users, products, content, AI requests, schedules, tasks va results.
- **Auth/RBAC**: signed session cookie, Argon2 password hash, role/permission enforcement.
- **Product/Media/Content domain**: mo hinh hoa du lieu dau vao va lifecycle noi dung.
- **AI Service**: tao noi dung tu Product/Media, ghi AIRequest va GeneratedContent.
- **Scheduler**: chuyen content da approved thanh task can xu ly vao thoi diem phu hop.
- **Queue abstraction**: baseline hien tai la `DatabasePublishQueue` tren `PublishTask`; Redis/Celery chua duoc trien khai va chi la broker option neu GVHD yeu cau dung dung technology stack trong de cuong.
- **Worker**: nhan PublishTask, retry, crash recovery, cap nhat attempt/result.
- **Publishing Gateway**: interface chung de lua chon mode phu hop theo platform/account.
- **Adapters**: Official API / Assisted / Browser Automation.

## 4. Pham vi da trien khai

### 4.1 PostgreSQL persistence foundation - DA CO BASELINE

Initial Alembic revision:

`a488ab672eba_initial_klcn_schema.py`

Initial schema baseline gom 16 bang. Migration `c9f42a1e7b11` bo sung bang thu 17 cho ket qua thuat toan danh gia noi dung:

- RBAC: `users`, `roles`, `permissions`, `role_permissions`
- Product/Content: `products`, `media_assets`, `content_items`, `content_versions`
- Content quality: `content_quality_results`
- AI tracking: `ai_requests`, `generated_contents`
- Publishing: `platform_accounts`, `schedules`, `publish_tasks`, `publish_attempts`, `publish_results`
- Audit: `activity_logs`

### 4.2 Auth/RBAC - DA CO BASELINE

Authentication:

- signed session cookie
- Argon2 password hash
- login/logout
- change password
- bootstrap admin
- user enable/disable
- role assignment

Roles:

| Role | Quyen chinh |
|---|---|
| `ADMIN` | Tat ca permission |
| `EDITOR` | Doc/sua/duyet content, AI generation, doc publish/report |
| `PUBLISHER` | Doc content, doc/chay publishing, quan ly platform account |
| `VIEWER` | Chi doc content, publishing status va report |

Permission baseline:

- `content.read`
- `content.write`
- `content.approve`
- `ai.generate`
- `publish.read`
- `publish.execute`
- `platform.manage`
- `settings.manage`
- `users.manage`
- `reports.read`

### 4.3 Compatibility mode - DA CO

Khi PostgreSQL chua duoc provision va `AUTH_ENFORCE=false`, prototype cu van khoi dong ma khong bi block boi database connection.

Runtime cung da co single-instance guard cho localhost port 8000:

- Neu AutoPost Pro da chay: mo lai dashboard hien co.
- Neu port 8000 bi app khac chiem: bao loi ro rang.
- Browser chi mo khi server thuc su ready.

## 5. Mo hinh du lieu nghiep vu

```mermaid
erDiagram
    ROLE ||--o{ USER : assigned
    USER ||--o{ PRODUCT : creates
    PRODUCT ||--o{ MEDIA_ASSET : owns
    PRODUCT ||--o{ CONTENT_ITEM : generates
    CONTENT_ITEM ||--o{ CONTENT_VERSION : versions
    CONTENT_ITEM ||--o{ CONTENT_QUALITY_RESULT : evaluated
    CONTENT_VERSION ||--o{ CONTENT_QUALITY_RESULT : scores
    CONTENT_ITEM ||--o{ AI_REQUEST : requests
    AI_REQUEST ||--o{ GENERATED_CONTENT : returns
    CONTENT_ITEM ||--o{ SCHEDULE : scheduled
    USER ||--o{ PLATFORM_ACCOUNT : owns
    CONTENT_ITEM ||--o{ PUBLISH_TASK : publishes
    PLATFORM_ACCOUNT ||--o{ PUBLISH_TASK : target
    SCHEDULE ||--o{ PUBLISH_TASK : creates
    PUBLISH_TASK ||--o{ PUBLISH_ATTEMPT : attempts
    PUBLISH_TASK ||--o| PUBLISH_RESULT : result
```

### 5.1 Product

`Product` la aggregate goc cho san pham/doi tuong marketing:

- `id`
- `sku` unique neu co
- `name`
- `description`
- `source_data` JSON de giu du lieu import chua duoc map het
- `created_by_user_id`

### 5.2 MediaAsset

Media tach khoi Product de co the quan ly nhieu image/video/file:

- `product_id`
- `kind`
- `file_path`
- `source_url`
- `mime_type`
- `sha256`
- `asset_metadata`

`sha256` dung cho dedup/identity o lop file; unique policy se duoc quyet dinh khi trien khai import service.

### 5.3 ContentItem

`ContentItem` la logical content entity cua Product:

- `title`
- `source_text`
- `status`
- `approved_by_user_id`
- `approved_at`

No lien ket voi AI requests, versions, schedules va publish tasks.

### 5.4 ContentVersion

Khong ghi de noi dung cu. Moi lan sua/generate tao version:

- `(content_item_id, version_number)` unique
- `body` JSON
- `prompt_snapshot`
- `model_name`
- `is_current`
- `created_by_user_id`

Muc tieu: audit, rollback, so sanh AI/manual edit va ho tro hoi dong danh gia tinh truy vet.

## 6. Content state machine

Code baseline hien khai bao cac state:

```text
DRAFT
  -> GENERATED
  -> VALIDATED
  -> NEEDS_REVIEW
  -> APPROVED
  -> SCHEDULED
  -> PUBLISHED
```

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> GENERATED: AI generation
    GENERATED --> VALIDATED: schema/business validation pass
    GENERATED --> NEEDS_REVIEW: validation uncertain/manual review
    VALIDATED --> NEEDS_REVIEW: policy requires human review
    VALIDATED --> APPROVED: approved path
    NEEDS_REVIEW --> APPROVED: editor approves
    APPROVED --> SCHEDULED: create schedule
    SCHEDULED --> PUBLISHED: publish result verified
```

**Trang thai hien tai:** transition service va invariant enforcement da co baseline trong Product/Content milestone: version current, review/approval, edit-after-approval va khoa edit voi content da SCHEDULED/PUBLISHED.

## 7. PublishTask state machine

Code baseline hien co:

```text
PENDING
PROCESSING
RETRYING
PUBLISHED
FAILED
AUTH_REQUIRED
USER_ACTION_REQUIRED
```

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> PROCESSING: worker lock
    PROCESSING --> PUBLISHED: verified success
    PROCESSING --> RETRYING: transient failure
    RETRYING --> PROCESSING: retry due
    PROCESSING --> AUTH_REQUIRED: credential/session invalid
    PROCESSING --> USER_ACTION_REQUIRED: CAPTCHA/2FA/manual action
    PROCESSING --> FAILED: terminal failure/max attempts
```

`AUTH_REQUIRED` va `USER_ACTION_REQUIRED` la intentional terminal/wait states cho cac truong hop can nguoi dung. He thong khong bypass CAPTCHA/2FA.

### Idempotency/crash recovery foundation

`publish_tasks` da co:

- unique `idempotency_key`
- `attempt_count`
- `max_attempts`
- `next_attempt_at`
- `locked_at`
- `locked_by`
- `last_error`

Worker locking/retry/crash-recovery policy da duoc trien khai trong milestone Tuan 6; phan nay khong con chi la persistence foundation.

## 8. Luong nghiep vu chinh

### 8.1 Import va tao noi dung

```mermaid
sequenceDiagram
    actor User
    participant UI
    participant API
    participant Import as Excel Import Service
    participant DB as PostgreSQL
    participant AI

    User->>UI: Import Excel
    UI->>API: upload/import request
    API->>Import: validate + normalize rows
    Import->>DB: upsert Product / MediaAsset
    User->>UI: Generate content
    UI->>API: generate(Product)
    API->>DB: create AIRequest
    API->>AI: structured generation
    AI-->>API: generated payload
    API->>DB: GeneratedContent + ContentVersion
    API->>DB: ContentItem status update
    API-->>UI: generated content
```

### 8.2 Review, schedule va publish

```mermaid
sequenceDiagram
    actor Editor
    participant UI
    participant API
    participant DB as PostgreSQL
    participant Scheduler
    participant Queue
    participant Worker
    participant Gateway

    Editor->>UI: Review / Approve
    UI->>API: approve content
    API->>DB: APPROVED + audit
    Editor->>UI: Schedule
    UI->>API: create schedule
    API->>DB: Schedule + SCHEDULED
    Scheduler->>DB: find due schedules
    Scheduler->>DB: create idempotent PublishTask
    Scheduler->>Queue: enqueue task id
    Queue->>Worker: deliver task
    Worker->>DB: lock PROCESSING
    Worker->>Gateway: publish
    Gateway-->>Worker: result
    Worker->>DB: PublishAttempt + PublishResult
```

## 9. Excel trong kien truc moi

Excel **khong** con la source of truth runtime.

Luong dung:

```text
Excel
  -> validate
  -> normalize
  -> deduplicate/upsert
  -> Product + MediaAsset in PostgreSQL
```

Sau import, tat ca AI/content/schedule/publishing se doc tu PostgreSQL.

Excel van co gia tri trong de tai vi:

- phu hop input hien tai cua nguoi dung
- minh hoa migration tu legacy workflow sang persistent domain model
- co the do import success rate, invalid row rate, duplicate rate

## 10. AI pipeline muc tieu

Prototype hien tai da co Gemini generation nhung chua duoc refactor hoan toan vao persistent domain.

Pipeline muc tieu:

```text
Product + MediaAsset
  -> prompt builder
  -> AIRequest
  -> Gemini/API call
  -> GeneratedContent
  -> validation
  -> ContentVersion
  -> ContentItem status
```

Tracking du kien:

- model
- prompt hash/text snapshot
- started/completed time
- latency
- attempt count
- input/output tokens
- estimated cost
- error

## 11. Publishing strategy

He thong khong xem Browser Automation la cach duy nhat.

`PublishingMode` baseline:

1. `OFFICIAL_API`
2. `ASSISTED`
3. `BROWSER_AUTOMATION`

Gateway se chon adapter theo capability cua platform/account.

### Ly do

- Official API: on dinh, compliance tot nhat khi co san.
- Assisted: cho phep user tham gia buoc ma API/automation khong an toan.
- Browser Automation: tan dung engine Playwright hien co cho platform khong co API phu hop.

Cac Playwright engine hien co se duoc **wrap thanh Adapter**, khong rewrite neu khong co ly do ky thuat.

## 12. Security va phan quyen

### Da co

- Argon2 password hash
- signed session cookie
- active user check
- role/permission enforcement
- admin khong duoc tu disable tai khoan dang login
- admin khong duoc tu go role ADMIN cua chinh minh

### Can tiep tuc

- ActivityLog da co baseline cho Product/Media/Content mutation; can mo rong tiep sang AI/publishing/settings
- CSRF strategy neu mo app qua browser/public deployment
- secure cookie bat buoc khi HTTPS
- credential/session reference encryption/secret storage
- rate limit/login hardening neu trien khai network-accessible

## 13. Use case baseline

### ADMIN

- Dang nhap/dang xuat
- Doi mat khau
- Quan ly user/role
- Quan ly Product/Media/Content
- Cau hinh AI/platform
- Approve/schedule/publish
- Xem report/audit

### EDITOR

- Xem Product/Content
- Tao/sua noi dung
- Goi AI generation
- Review/approve
- Xem publishing/report

### PUBLISHER

- Xem content da san sang
- Quan ly platform account
- Tao/chay publishing workflow
- Theo doi publishing status/report

### VIEWER

- Xem content
- Xem publishing status
- Xem report

## 14. Ke hoach trien khai tiep theo

Thu tu freeze:

1. ~~Git checkpoint~~
2. ~~PostgreSQL/Alembic foundation~~
3. ~~Auth/RBAC baseline~~
4. ~~Product / MediaAsset / ContentItem / ContentVersion CRUD + invariants baseline~~
5. ~~Excel Import -> PostgreSQL baseline~~
6. ~~AI service refactor tren persistent domain baseline~~
7. ~~AI usage tracking baseline~~
8. ~~PublishTask service + transition/idempotency baseline~~
8b. ~~TF-IDF/Cosine Content Quality scoring + persistence/UI integration baseline~~
9. **Worker/queue integration + scheduler orchestration**
10. Publishing Gateway
11. Wrap Playwright engines thanh Adapter
12. Dashboard/report
13. E2E + evaluation
14. Desktop packaging sau khi core KLCN on dinh

## 15. Milestone da trien khai baseline - Product/Media/Content

### Problem

Prototype doc du lieu truc tiep tu Excel/file va AI request payload, nen khong co domain object de trace lifecycle.

### Weakness cu

- Khong version noi dung co he thong.
- Khong co owner/audit identity.
- Khong co state invariant ro rang.
- AI output kho lien ket voi product goc.

### Thiet ke moi

- Product la entity goc.
- MediaAsset la child/reference asset.
- ContentItem la logical content object.
- ContentVersion la immutable-ish revision history.
- Mutation API duoc bao ve boi `content.write`.
- Approval duoc bao ve boi `content.approve`.
- Product delete bi chan neu da co ContentItem; neu chua co content thi MediaAsset con duoc xoa cung Product de tranh orphan.

### Implementation baseline hien tai

- Product list/detail/create/update/delete.
- SKU normalize va duplicate guard.
- MediaAsset add/delete, yeu cau `file_path` hoac `source_url`.
- Media SHA-256 duplicate guard trong pham vi mot Product.
- ContentItem tao kem ContentVersion so 1.
- Moi ContentVersion moi lam version cu `is_current=false` va version moi `is_current=true`.
- Approved content neu bi sua metadata/them version se quay ve `NEEDS_REVIEW` va xoa approval metadata.
- `SCHEDULED`/`PUBLISHED` content bi khoa edit-in-place.
- Approval yeu cau chinh xac mot current version.
- Mutation ghi ActivityLog.
- `content.read`, `content.write`, `content.approve` duoc enforce o API khi Auth bat.
- SQLAlchemy detail query dung `populate_existing` de tranh stale relationship khi `expire_on_commit=False`.

### Ly do chon

Tach logical content khoi version giup:

- audit AI/manual edit
- rollback
- human-in-the-loop review
- experiment/evaluation
- publishing reproducibility

### Trade-off

- Schema phuc tap hon mot bang content duy nhat.
- Can transaction de giu `is_current` va `version_number` nhat quan.
- Can service layer thay vi CRUD truc tiep vao ORM.

## 16. Milestone da trien khai baseline - Excel Import

### Schema nguon thuc te

Workbook legacy hien tai `danh_sach_video.xlsx` chi co 2 cot:

- `File Video`
- `Kich ban`

Khong co business SKU, product code, product description hoac metadata san pham rieng. Vi vay importer khong tu suy dien/sinh SKU de tranh lam sai semantics du lieu nguon.

### Mapping legacy -> persistent domain

- `Product.name`: lay tu ten file video bo phan mo rong.
- `Product.sku`: giu `NULL` vi Excel khong cung cap SKU.
- `Product.source_data.file_video`: gia tri goc cua `File Video`.
- `Product.source_data.script`: gia tri goc cua `Kich ban`.
- `Product.source_data.import_kind/import_key`: provenance key phuc vu upsert idempotent.
- `MediaAsset`: tao `kind=video` neu file tuong ung ton tai trong `uploads`.
- `MediaAsset.file_path`: luu duong dan tuong doi `uploads/...` de khong khoa vao mot Windows install path cu.

### Validation va idempotency

- Thieu `File Video` -> skip row + issue `MISSING_FILE_VIDEO`.
- Trung `File Video` trong cung workbook -> dong sau bi skip + `DUPLICATE_FILE_VIDEO`.
- File media khong ton tai -> van import Product, report `MEDIA_FILE_MISSING`, khong tao MediaAsset gia.
- Co `dry_run` de preview create/update/missing truoc khi ghi DB.
- Import batch commit mot lan; exception bat ngo rollback ca batch.
- Re-import cung workbook khong tao duplicate Product/MediaAsset.
- Workbook SHA-256 chi dung cho audit batch, khong chen vao tung Product de tranh false-update toan bo khi chi mot dong Excel thay doi.
- Query existing import records filter theo JSON `import_kind`, khong scan toan bo domain object trong Python.

### Ket qua integration voi du lieu hien tai

- Excel rows: 10.
- Valid rows: 10.
- Matching media trong `uploads`: 10/10.
- Lan import dau tren DB test: 10 Product + 10 MediaAsset.
- Lan import thu hai: 10 Product unchanged + 10 MediaAsset unchanged.
- Khong phat sinh duplicate.

### Trade-off hien tai

`import_key` dang nam trong JSON provenance thay vi cot unique rieng. Dieu nay phu hop baseline desktop/single-writer hien tai, nhung neu sau nay import concurrent/network multi-user thi nen nang cap thanh source identity co unique constraint o database.

## 17. Milestone da trien khai baseline - Persistent AI Pipeline

### Flow moi

`Product/ContentItem -> AIRequest -> Gemini -> GeneratedContent -> ContentVersion -> NEEDS_REVIEW`

Hai entry point:

- `POST /api/products/{product_id}/ai-generate`: tao ContentItem draft lam target, sau do generate version dau tien.
- `POST /api/contents/{content_item_id}/ai-generate`: regenerate content co san va tao version tiep theo.

Lich su AI theo content:

- `GET /api/contents/{content_item_id}/ai-requests`

### Persist truoc khi goi API

`AIRequest` duoc ghi DB voi `PROCESSING` truoc khi goi Gemini. Muc dich:

- process crash trong luc cho API van con dau vet request;
- co the do latency/retry/failure tren cung identity;
- khong phu thuoc RAM de biet AI operation nao da bat dau.

Neu AI fail/timeout:

- AIRequest -> `FAILED`;
- luu `attempt_count`, `latency_ms`, `error_message`;
- khong tao ContentVersion gia.

Neu user stop:

- AIRequest -> `STOPPED`.

Neu AI thanh cong nhung ghi DB downstream that bai:

- AIRequest -> `PERSISTENCE_FAILED` neu co the cap nhat request;
- khong coi operation la publishable success.

### Structured validation va human-in-the-loop

Gemini van phai tra `SocialContent` theo Pydantic schema gom YouTube/TikTok/Facebook/Instagram/X/Threads.

Sau khi parse/validate thanh cong:

- tao `GeneratedContent.validation_status=VALIDATED`;
- tao ContentVersion moi;
- version cu `is_current=false`;
- version moi `is_current=true`;
- ContentItem -> `NEEDS_REVIEW`;
- approval cu bi xoa neu regenerate content da APPROVED.

`GENERATED` va `VALIDATED` la cac buoc trong AI operation; persistent ContentItem ket thuc synchronous pipeline o `NEEDS_REVIEW`, con validation evidence duoc luu tai `GeneratedContent`.

### Prompt provenance

AIRequest luu:

- `model_name`;
- full rendered `prompt_text`;
- SHA-256 `prompt_hash`;
- thoi diem start/complete.

Prompt template moi ho tro:

- `{video_script}`
- `{product_name}`
- `{product_description}`
- `{sku}`
- `{video_filename}`

Voi Product import tu workbook legacy, `{video_script}` lay tu `source_data.script` neu ContentItem chua co `source_text` rieng.

### Usage/experiment metrics

AIRequest baseline luu:

- attempt count;
- latency ms;
- input tokens;
- output tokens;
- estimated cost.

Token count duoc doc tu Gemini response usage metadata neu SDK/provider tra ve.

Chi phi khong hard-code theo mot bang gia provider co the thay doi. Hai bien moi truong:

- `AI_INPUT_COST_USD_PER_1M_TOKENS`
- `AI_OUTPUT_COST_USD_PER_1M_TOKENS`

Neu khong cau hinh don gia hoac provider khong tra token usage thi `estimated_cost` de NULL, khong tao so lieu gia.

### Provider resilience / model fallback

AI service khong con gom moi loi provider thanh mot thong bao `timeout` chung.

- SDK HTTP timeout: 35 giay; outer stop-aware timeout: 40 giay.
- Tat retry an cua `google-genai` (`attempts=1`) de AutoPost tu quan ly retry va tranh request bi retry long nhau.
- Tong so lan thu cua AutoPost: toi da 3.
- Model mac dinh moi: `gemini-3.5-flash`.
- Model du phong mac dinh: `gemini-3.1-flash-lite` (co the override bang `GEMINI_FALLBACK_MODEL`).
- Model du phong thu ba: `gemini-3.8-flash` (co the override bang `GEMINI_TERTIARY_MODEL`).
- Neu primary trung fallback thi service tu chon model con lai trong cap mac dinh.
- Moi model co cooldown mac dinh 60 giay sau timeout/5xx/rate-limit; co the doi bang `GEMINI_MODEL_COOLDOWN_SECONDS`.
- Cooldown duoc giu o muc process, nen video ke tiep trong cung batch se bo qua model vua qua tai thay vi request lai ngay.
- Het cooldown, model tu dong duoc dua vao danh sach ung vien lai; khong can restart app.

Phan loai loi:

- `401/403`: key/quyen -> dung ngay, khong retry/fallback.
- `404`: model khong kha dung -> thu model du phong neu co.
- `429`: rate limit/quota -> dua model vao cooldown va cho truoc khi retry, tranh spam request.
- `408/500/502/503/504` hoac timeout -> dua model hien tai vao cooldown va chuyen sang model khoe tiep theo neu co.
- JSON/schema invalid -> retry co gioi han, khong tu doi model chi vi output sai cau truc.

Muc tieu la phan biet ro loi cau hinh/key voi loi tam thoi phia provider, dong thoi khong tao nhieu request AI chong nhau khi mot request cu chua ket thuc.

Smart Batch cung duoc doi de khong lam dung ca chuoi chi vi mot video gap loi Gemini tam thoi:

- loi provider/timeout/rate-limit cua mot video -> bo qua video do, khong dua sang buoc dang;
- cac video da du noi dung van tiep tuc;
- neu gap loi key/quyen hoac request bi tu choi co tinh xac dinh -> dung ca batch ngay;
- sau loi provider tam thoi, batch nghi ngan truoc khi xu ly video ke tiep de tranh tiep tuc tao tai len provider;
- neu khong con video nao du noi dung thi batch fail thay vi mo browser va dang du lieu thieu.

### RBAC

Generate/regenerate yeu cau dong thoi:

- `ai.generate`
- `content.write`

Xem history AI chi can `content.read`.

### Invariant

- `SCHEDULED`/`PUBLISHED` content khong duoc regenerate.
- AI success luon tao mot ContentVersion moi; khong overwrite version cu.
- AI output chi vao review workflow sau structured validation.
- Legacy `/api/generate-content` duoc giu lai de compatibility, nhung KLCN persistent flow dung route moi.

## 17.1. Milestone bo sung theo rubric - Content Quality Algorithm

### Bai toan

LLM co the tra dung schema va van tao noi dung troi chay nhung chua chac bam sat kich ban/nguon dau vao. De co mot buoc xu ly du lieu doc lap voi viec goi Gemini va de ho tro human review, he thong bo sung thuat toan danh gia muc do lien quan van ban.

Day la **lexical relevance scoring**, khong tuyen bo la semantic embedding/deep semantic similarity.

### Ky thuat chon

1. Tokenize + normalize van ban nguon va noi dung sinh.
2. Tinh Term Frequency (TF):

`TF(t,d) = count(t,d) / |d|`

3. Tinh smoothed Inverse Document Frequency (IDF) tren cap source/generated:

`IDF(t) = ln((1 + N) / (1 + df(t))) + 1`

4. Tao vector TF-IDF:

`TFIDF(t,d) = TF(t,d) * IDF(t)`

5. Tinh Cosine Similarity:

`cos(A,B) = (A . B) / (||A|| * ||B||)`

Ket qua cosine duoc quy doi ve `0..100`. He thong tinh rieng theo tung platform co noi dung va lay trung binh lam `relevance_score`.

### Quality score tong hop

Baseline dung trong so:

- relevance: 70%
- keyword coverage: 20%
- internal platform compliance: 10%

Neu input khong co keyword thi thanh phan keyword **khong duoc gan diem gia**; cac trong so con lai duoc normalize lai theo tong trong so dang active.

`overall = sum(metric_i * normalized_weight_i)`

Threshold baseline:

- `overall >= 60`: `PASS`
- `< 60`: `NEEDS_REVIEW`

Ket qua chi ho tro nguoi dung review. No khong tu approve va khong tu publish.

### Keyword coverage

Neu co target keyword:

`coverage = matched_keywords / total_keywords * 100`

Keyword co the den tu request review hoac `Product.source_data.keywords/target_keywords`.

### Platform compliance baseline

Day la rule noi bo phuc vu review, khong duoc mo ta nhu mot bang gioi han chinh thuc co dinh cua cac nen tang. Baseline kiem tra co noi dung text va gioi han review noi bo; rule co the version hoa/mo rong sau nay.

### Persistence va idempotency

Bang `content_quality_results` luu theo tung `ContentVersion`:

- algorithm name/version;
- relevance score;
- keyword coverage neu co;
- platform compliance;
- overall score;
- status;
- keywords/detail evidence;
- actor/time.

`evaluation_key` la SHA-256 cua version + source + body + keyword + threshold + algorithm version. Chay lai cung input/config tra lai ket qua cu thay vi tao record trung.

### Tich hop vao workflow

Persistent flow:

`Gemini -> GeneratedContent -> ContentVersion -> Quality Evaluation -> NEEDS_REVIEW`

- AI generation thanh cong se tu dong chay quality evaluation best-effort.
- Loi quality evaluation khong bien mot AI request hop le thanh AI failure.
- `GET /api/contents/{id}` nhung quality summary vao tung version.
- `POST /api/contents/{id}/quality-check` cho phep danh gia lai va luu history.
- `GET /api/contents/{id}/quality-results` tra history.

Legacy batch UI cung dung cung mot implementation thuat toan qua:

- `POST /api/content-quality/evaluate`
- moi video card hien Relevance / Keywords / Platform / Overall;
- tu dong danh gia sau khi AI sinh xong;
- neu user sua title/caption, score duoc danh dau stale va can bam `Danh gia lai`.

Nhu vay ket qua thuat toan khong chi nam trong test/API ma duoc tich hop truc tiep vao buoc review cua ung dung.

### Anh xa vao thang diem de cuong

- Lua chon ky thuat khoa hoc du lieu va giai thich ly do: TF-IDF + Cosine Similarity cho bai toan van ban, deterministic, explainable, khong can training dataset lon.
- Cai dat thuat toan: code TF/IDF/vector/cosine tu Python, khong uy quyen phep tinh cho mot ML library black-box.
- Tich hop ket qua: persistence theo ContentVersion + API + Quality Analysis tren UI review.

### Gioi han va huong danh gia

- TF-IDF cosine phan anh overlap/trong so tu vung, khong hieu dong nghia/sac thai sau nhu embedding model.
- Score khong thay the human judgment.
- Tuan 11 co the so sanh score voi human relevance rating tren bo du lieu thu nghiem de bao cao muc do phu hop va cac truong hop that bai.

## 18. Milestone da trien khai baseline - PublishTask lifecycle

### Muc tieu

Moi lan dang bai duoc bieu dien bang mot `PublishTask` co trang thai rieng thay vi chi chay mot ham Playwright trong RAM.

### Trang thai

`PENDING -> PROCESSING -> PUBLISHED`

Nhanh loi co the chuyen sang:

- `RETRYING`: loi tam thoi, hen gio thu lai;
- `FAILED`: het so lan thu hoac loi khong the tiep tuc;
- `AUTH_REQUIRED`: can dang nhap/xac thuc lai;
- `USER_ACTION_REQUIRED`: can nguoi dung xu ly CAPTCHA/2FA/hanh dong bat buoc.

### Chong tao tac vu trung

Idempotency key duoc tao tu:

- content item;
- current content version;
- platform account;
- schedule hoac che do dang ngay.

Neu cung logical publish operation duoc tao lai, service tra lai task cu thay vi tao task moi.

### Dong bang noi dung can dang

Khi tao task, payload luu snapshot cua `ContentVersion` dang duoc duyet. Worker khong doc lai noi dung moi nhat mot cach mu quang, nen mot bai da xep hang se khong bi thay doi neu content sau do bi sua.

### Claim va attempt history

Worker nhan task bang thao tac claim co dieu kien:

- chi lay `PENDING/RETRYING` da den gio;
- tang `attempt_count`;
- gan `locked_at/locked_by`;
- tao `PublishAttempt` moi.

### Retry

Loi tam thoi dung exponential backoff baseline:

`base_delay * 2^(attempt_count - 1)`

Khi cham `max_attempts`, task chuyen `FAILED` thay vi retry vo han.

### Crash recovery

Task `PROCESSING` co lock qua cu duoc xem la worker da bi dung/crash:

- dong attempt dang mo voi `WORKER_INTERRUPTED`;
- neu con luot thu -> `RETRYING` ngay;
- neu het luot -> `FAILED`;
- xoa worker lock de worker moi co the tiep quan.

### Ket qua dang bai

Khi thanh cong, `PublishTask=PUBLISHED` va `PublishResult` duoc ghi trong cung transaction. Result co the luu external post id/url, published time va verification data.

### API baseline

- tao/list/detail PublishTask;
- claim task cho worker;
- mark published/retry/failed;
- mark auth required/user action required;
- resume sau can thiep nguoi dung;
- recover stale processing tasks.

### Trang thai sau khi hoan tat Tuan 6

Milestone tiep theo da duoc noi vao flow:

- `ScheduleTarget` chuan hoa quan he giua mot lich va cac `PlatformAccount` dich;
- scheduler chi dispatch lich da den gio va claim `SCHEDULED -> DISPATCHING` bang conditional update de tranh hai scheduler tao task trung;
- tat ca target cua cung mot schedule duoc tao trong mot transaction: mot target loi thi rollback ca batch task cua schedule do;
- `DatabasePublishQueue` dung `PublishTask` lam durable queue, worker claim task va tao `PublishAttempt`;
- `PublishWorker` chuyen ket qua adapter ve cac state `PUBLISHED/RETRYING/FAILED/AUTH_REQUIRED/USER_ACTION_REQUIRED`;
- `PublishingGateway` tach worker khoi implementation cu, co adapter baseline cho Assisted Mode va Browser Automation;
- Browser Automation adapter boc cac Playwright engine hien tai thay vi viet lai engine;
- cac engine cu da propagate loi ra Gateway de worker khong danh dau thanh cong khi automation that bai;
- payload task snapshot them media/video path va schedule metadata de worker khong phu thuoc vao Excel/runtime RAM;
- schedule status duoc tong hop tu task con: `QUEUED/PROCESSING/BLOCKED/COMPLETED/FAILED`;
- API co create/list/detail schedule, dispatch due va runtime status/tick;
- RBAC: `publish.read` cho xem, `publish.execute` cho tao/dispatch; Publisher chi duoc schedule PlatformAccount cua chinh ho, Admin co the thao tac cross-user.

### Lua chon queue cho pham vi hien tai

Baseline Tuan 6 dung database-backed durable queue thay vi ep Redis/Celery vao ngay. Ly do:

- state task, attempt, retry va lock da nam trong PostgreSQL domain model;
- conditional claim + idempotency + stale-lock recovery da giai quyet cac yeu cau durability can cho do an;
- giam them mot infrastructure dependency khi PostgreSQL production tren may dev chua provision;
- `DatabasePublishQueue` la abstraction rieng, nen co the thay broker bang Redis/Celery sau nay ma khong doi service state machine, worker hay Publishing Gateway.

### Safety gate cho runtime

Hai co moi mac dinh `false`:

- `PUBLISH_RUNTIME_ENABLED`: co khoi dong scheduler/worker loop nen hay khong;
- `PUBLISH_EXECUTION_ENABLED`: co cho worker thuc thi adapter dang bai that hay khong.

Ngay ca khi runtime duoc bat, browser automation van khong tu chay neu `PUBLISH_EXECUTION_ENABLED=false`. Day la kill switch rieng cho thao tac co side effect.

### Trang thai baseline Tuan 7 - PlatformAccount health va circuit breaker

PlatformAccount hien co them state machine suc khoe:

`ACTIVE -> AUTH_REQUIRED / USER_ACTION_REQUIRED / BLOCKED / DISABLED -> ACTIVE`

Y nghia:

- `ACTIVE`: worker/scheduler duoc phep dung account;
- `AUTH_REQUIRED`: session/login het han hoac can xac thuc lai;
- `USER_ACTION_REQUIRED`: CAPTCHA/2FA/checkpoint hoac can user can thiep;
- `BLOCKED`: circuit breaker mo sau nhieu loi tam thoi lien tiep;
- `DISABLED`: user/admin chu dong tat account.

PlatformAccount luu them:

- `health_reason`;
- `health_details`;
- `consecutive_failures`;
- `health_checked_at`;
- `blocked_at`.

Migration chain hien tai:

`a488ab672eba -> c9f42a1e7b11 -> f2d8a4b7c901 -> b7e31f4a920d`

Tai milestone PlatformAccount health, revision `b7e31f4a920d` chi bo sung health columns vao `platform_accounts`, nen luc do tong so bang van la **19**. Sau module Support Center o revision `d91a7c5e4b20`, schema hien tai la **21 bang**.

Circuit breaker baseline:

- worker chi claim task neu PlatformAccount dang `ACTIVE`;
- Browser Automation tra ve auth error -> account `AUTH_REQUIRED`;
- CAPTCHA/2FA/checkpoint -> account `USER_ACTION_REQUIRED`;
- retryable failure tang `consecutive_failures`; den nguong `PUBLISH_ACCOUNT_FAILURE_THRESHOLD` (default 3) -> `BLOCKED`;
- khi circuit mo, cac task `PENDING/RETRYING` cua account do bi pause, worker khong claim them;
- schedule den han nhung co target account khong ACTIVE chuyen `BLOCKED` thay vi tao task that bai;
- resume account sau can thiep -> account ACTIVE, task dang doi ve `RETRYING` neu con attempt, schedule BLOCKED chua tao task co the quay lai `SCHEDULED`;
- `DISABLED` phai qua enable, khong cho resume truc tiep;
- Assisted Mode tra `USER_ACTION_REQUIRED` la hanh vi binh thuong cua mode, nen khong mo account circuit;
- successful publish reset transient failure counter neu account van ACTIVE.

API health baseline:

- `GET /api/platform-accounts/health`;
- `GET /api/platform-accounts/{id}/health`;
- `POST /api/platform-accounts/{id}/resume`;
- `POST /api/platform-accounts/{id}/disable`;
- `POST /api/platform-accounts/{id}/enable`.

RBAC:

- `publish.read` de xem health;
- `platform.manage` de resume/disable/enable;
- non-admin chi xem/thao tac PlatformAccount cua chinh user;
- Admin co the quan ly cross-user.

Publishing Gateway da co route baseline cho du 3 mode:

1. `ASSISTED`: tra user-action-required theo thiet ke;
2. `BROWSER_AUTOMATION`: boc legacy Playwright engine;
3. `OFFICIAL_API`: **fail-safe placeholder**, tra `OFFICIAL_API_NOT_CONFIGURED` va khong goi network neu chua co adapter duoc uy quyen.

Khong duoc mo ta placeholder nay nhu official API integration da hoan tat.

Validation baseline Tuan 7:

- focused health/runtime suite: PASS;
- full regression: **130/130 PASS**;
- Alembic SQLite upgrade tai milestone Week 7: PASS, 19 bang, head `b7e31f4a920d`; schema hien tai sau Support Center duoc validate rieng o head `d91a7c5e4b20` voi 21 bang;
- PostgreSQL offline migration compile: PASS;
- compile/import/pip check/diff check: PASS.

Chua live-validated:

- session health probe tren tai khoan platform that;
- Browser Automation E2E qua worker moi;
- Official API publish that;
- PostgreSQL live tren may dev.

### Buoc tiep theo

- hoan thien session/account health probe theo tung platform ma khong bypass CAPTCHA/2FA;
- noi UI/dashboard voi PlatformAccount health, resume/disable/enable va trang thai schedule/task ben;
- bo sung Official API adapter that chi voi platform/authorization cho phep;
- E2E co kiem soat voi browser profile da dang nhap, CAPTCHA/2FA -> intervention state;
- dashboard approval/calendar/status se doc truc tiep Schedule/PublishTask thay vi chi dua vao batch state RAM.

## 19. Milestone da trien khai - Scheduler, Worker va Publishing Gateway

Flow thuc thi moi:

`APPROVED Content -> Schedule + ScheduleTarget -> due dispatcher -> PublishTask queue -> Worker -> Publishing Gateway -> Adapter -> PublishResult/Retry/User intervention`

Muc dich kien truc la tach ba trach nhiem:

1. scheduler quyet dinh **khi nao** task den han;
2. worker quan ly **vong doi thuc thi/retry/recovery**;
3. adapter quyet dinh **cach dang len tung platform**.

Do do thay doi Playwright/CDP/Official API sau nay khong can viet lai scheduler va state machine.

### Team reproducibility / deployment baseline

De thanh vien khac co the kiem thu doc lap tren may rieng, source workflow da co baseline:

`clone repo -> Setup_AutoPost.bat -> Start_AutoPost.bat`

- `Setup_AutoPost.bat` tim Python 3.9-3.12 ma khong hard-code user/path cua may phat trien;
- tao `.venv` rieng cho project;
- uu tien cai `requirements.lock.txt` da duoc regression-test, fallback ve `requirements.txt` neu lock file khong ton tai;
- Playwright la runtime dependency chinh thuc;
- `pip check` duoc chay sau setup;
- tao `.env` local neu chua co va sinh `AUTH_SESSION_SECRET` rieng, khong commit secret;
- preflight phan biet blocker/warning/info cho Python dependency, Chrome, Gemini key, browser profile va PostgreSQL;
- Chrome/Gemini/profile thieu khong chan dashboard khoi dong; tinh nang tuong ung moi bi gioi han;
- PostgreSQL chi la startup blocker khi user bat auth enforcement hoac durable publishing runtime;
- `Start_AutoPost.bat` chi dung Python trong `.venv`, khong con phu thuoc environment cua mot thanh vien cu the;
- browser profile/cookie/API key van phai tao rieng tren tung may va duoc gitignore.

Baseline nay da duoc kiem tra bang mot `.venv` moi do chinh setup script tao, sau do import app, `pip check` va full regression suite. Day la bang chung cho muc kiem thu/khai trien va cung tao nen de Son thuc hien QA/E2E tren mot moi truong doc lap.

### Database setup cho full persistent test

De thanh vien QA test day du Login/RBAC, persistent Content, Schedule, PublishTask va Worker, source co them flow:

`Setup_AutoPost.bat -> cai PostgreSQL Server -> Setup_Database.bat -> Start_AutoPost.bat`

- `Setup_Database.bat` khong tu cai PostgreSQL he thong va khong download software ngam;
- neu PostgreSQL chua reachable, script dung o blocker va khong sua `.env`;
- tool dung `psycopg` de provision role `autopost` + database `autopost_pro`, khong bat user tu go SQL;
- mat khau PostgreSQL admin chi dung trong process setup va khong duoc luu;
- mat khau role ung dung duoc sinh ngau nhien va chi luu trong `.env` local da gitignore;
- migration chay bang Alembic va sau do doi chieu current revision voi migration head;
- RBAC duoc seed va tao tai khoan ADMIN AutoPost dau tien; password app duoc Argon2 hash trong database, khong luu plaintext;
- chi sau khi DB + migration + ADMIN deu hop le moi bat `AUTH_ENFORCE=true` va `PUBLISH_RUNTIME_ENABLED=true`;
- `PUBLISH_EXECUTION_ENABLED` luon bi giu `false` trong setup database, nen full persistent test khong dong nghia voi cho phep app tu dang bai that;
- Start preflight kiem tra ca PostgreSQL connectivity va migration revision, tranh truong hop server DB song nhung schema stale.

Hai tang test nhom:

1. compatibility test: UI / Excel / AI / Quality Analysis / legacy browser automation;
2. full persistent test: bo sung Login/RBAC / persistence / Schedule / PublishTask / worker state-retry-recovery.

### Reproducible single-file QA Test Build

De QA tren may khac khong bi phu thuoc Python/pip cua may phat trien, project da co them mot tang Test Build theo huong phat hanh giong desktop app:

`source + .venv -> regression gate -> PyInstaller one-file -> frozen smoke -> HTTP smoke -> SHA-256 artifact`

Ba tang duoc tach ro:

1. DEV: source + `.venv` de lap trinh/debug;
2. TEST BUILD: mot file `AutoPost-Pro-Test-<git-sha>.exe` de thanh vien QA chay ma khong can Python/pip/source;
3. RELEASE: installer chinh thuc se lam sau khi kien truc on dinh hon.

Build tooling dung `.build-venv` rieng, khong cai PyInstaller vao runtime `.venv`; `requirements.lock.txt` vi vay van la baseline dependency cua app. `Setup_Build_Environment.bat` tao build environment, con `Build_Test_EXE.bat` thuc hien cac gate:

- full regression tests;
- compile/import source;
- PyInstaller single-file build;
- frozen import/resource smoke tren chinh EXE;
- HTTP startup smoke tren cong localhost tam, kiem tra `/api/runtime-info` va dashboard `/`, sau do tu dung process;
- tao SHA-256 va thong tin kich thuoc artifact.

Frozen runtime tach read-only resource va writable user data:

`PyInstaller bundle -> web/migrations/alembic/.env.example/workbook template`

`%LOCALAPPDATA%/AutoPostPro -> .env/uploads/logs/screenshots/settings/browser_profile*`

Dieu nay tranh ghi API settings/profile vao thu muc tam `_MEIPASS`. Moi may tu sinh local session secret va co profile/session rieng; secret/cookie/profile cua may dev khong duoc bundle.

Test Build baseline hien tai bundle Python interpreter va Python packages, nen tester khong can Python/pip. Tuy nhien no **chua phai installer self-contained hoan toan**:

- Google Chrome van la dependency ngoai cho Browser Automation vi engine hien dung `channel="chrome"`;
- PostgreSQL Server van la dependency ngoai cho full persistent/RBAC QA;
- Gemini key va platform login la cau hinh rieng cua tung tester;
- Browser Automation E2E va PostgreSQL persistent flow tren frozen EXE chua duoc xem la live-validated chi tu smoke test packaging.

Packaging smoke da xac minh one-file EXE co the import runtime, load web/workbook resource, dung `psycopg` binary backend, khoi dong FastAPI, tra runtime-info va render dashboard HTML. Full source regression sau batch packaging dat **119/119 PASS**.

Chi tiet van hanh build nam trong `TEST_BUILD.md`.

## 20. Cau hoi hoi dong co the hoi

### Tai sao khong dung Excel lam database?

Vi Excel phu hop input/import nhung khong dam bao concurrency, relationship, transaction, audit, retry state va query/metrics can cho he thong KLCN.

### Tai sao can ContentVersion?

De truy vet moi lan AI generate/manual edit, rollback, danh gia output AI va dam bao content duoc publish co the xac dinh lai nguon/version.

### Tai sao can queue/worker thay vi FastAPI BackgroundTasks?

Publishing la long-running, co failure/retry va can survive process restart. Persistent queue/worker phu hop hon request-local background execution.

### Tai sao van dung Playwright?

Playwright prototype da co gia tri va mot so platform khong co official API phu hop. Kien truc moi khong loai bo Playwright ma giam coupling bang Publishing Gateway/Adapter.

### Neu gap CAPTCHA/2FA thi sao?

Khong bypass. Task chuyen sang `USER_ACTION_REQUIRED` hoac `AUTH_REQUIRED`, de nguoi dung can thiep va tiep tuc workflow an toan.

### Idempotency giai quyet van de gi?

Khi worker retry hoac crash/restart, cung mot logical publish operation khong duoc tao bai dang trung. `idempotency_key` la identity persistent de chan duplicate task/operation.

### Tai sao RBAC hien co ca role nghiep vu cu va role van hanh moi?

Baseline KLCN ban dau dung `ADMIN / EDITOR / PUBLISHER / VIEWER` de tach quan tri, bien tap noi dung, van hanh publishing va chi doc. Khi bo sung Support Center, he thong giu cac role nay de tuong thich va them `USER / SUPPORT / TECHNICIAN`; `ADMIN` la role quan tri chung. `USER` la tai khoan tuy chon cua nguoi dung cuoi de chat/ticket, `SUPPORT` tiep nhan-va-phan-loai su co, `TECHNICIAN` xu ly su co logic/selector/platform UI. Quyen van duoc enforcement theo permission thay vi hard-code giao dien, nen van giu least privilege.

### Tai sao importer khong tu tao SKU tu ten file?

Vi SKU la business identifier. Workbook nguon khong cung cap SKU, nen sinh gia tri gia tu filename se lam sai semantics va co the gay conflict khi sau nay nhap du lieu san pham that. Importer chi tao provenance key ky thuat rieng cho idempotency.

### Tai sao luu media path dang tuong doi?

De du lieu khong bi khoa vao `C:\\Users\\...` cua mot lan cai Windows cu; runtime co the resolve path dua tren project/data root hien tai.

### Tai sao AIRequest phai persist truoc khi goi Gemini?

De request van truy vet duoc neu API timeout, process crash hoac user stop. Neu chi tao record sau khi AI thanh cong thi cac request that bai/treo se khong co du lieu de danh gia do on dinh.

### Tai sao khong hard-code chi phi Gemini trong source code?

Bang gia la external configuration co the thay doi theo model/thoi diem. He thong luu token usage thuc te va nhan don gia qua environment de tinh estimated cost, tranh bao cao chi phi dua tren gia stale.

### Tai sao AI output khong publish ngay?

De dam bao human-in-the-loop. Structured validation chi xac nhan dung schema, khong dam bao noi dung marketing dung ngu canh/chat luong. Vi vay ket qua vao `NEEDS_REVIEW`, can approval truoc scheduling/publishing.

### Tai sao chon TF-IDF + Cosine Similarity thay vi hoi quy/K-Means?

Bai toan can do muc lien quan giua hai van ban, khong co bien muc tieu so de hoi quy va khong co nhu cau nghiep vu can chia cum. TF-IDF + cosine phu hop truc tiep voi dau vao text, chay local nhanh, deterministic, de giai thich va co the tich hop vao review ma khong phu thuoc them mot AI provider.

### Quality score co thay nguoi dung quyet dinh noi dung nao duoc dang khong?

Khong. Score la decision-support evidence. Content van vao `NEEDS_REVIEW`; user/editor sua, regenerate hoac approve. Dieu nay giu human-in-the-loop va cho phep phan tich false-positive/false-negative cua thuat toan trong phan thuc nghiem.

## 21. Tinh trang artifact can bo sung vao ban de cuong/bao cao Word

Khi file Word master duoc dua vao workspace, can dong bo cac muc sau tu tai lieu nay:

1. Architecture diagram.
2. ERD 21 bang (bo sung `support_tickets` va `support_messages` ben canh `content_quality_results` va `schedule_targets`).
3. Use-case by role.
4. Content state machine.
5. PublishTask state machine.
6. Sequence: Import -> AI -> Review -> Schedule -> Publish.
7. Security/RBAC design.
8. Retry/idempotency explanation.
9. Publishing Gateway + 3 modes.
10. Implementation status va roadmap.
11. Content Quality Algorithm: TF-IDF, cosine similarity, quality score, experiment va UI integration.
12. Deployment/test reproducibility: Team Setup, Database Setup, dependency lock, preflight va quy trinh QA tren may thanh vien khac.

## 22. Support Center / ho tro van hanh - EXTENSION DA CO BASELINE

Day la **module mo rong ho tro van hanh**, khong thay doi muc tieu loi cua de tai:

`AI -> Review -> Schedule -> Publish -> Monitor`.

### Guest va tai khoan tuy chon

- `GUEST_TOOL_ACCESS_ENABLED=true` mac dinh: nguoi dung van dung dashboard va legacy automation nhu truoc ma khong can dang nhap.
- Public registration chi tao role `USER`; client khong duoc tu chon role.
- `USER` dang nhap de tao ticket va chat voi CSKH.
- `SUPPORT` va `TECHNICIAN` chi do Admin tao/phan quyen.
- Neu tat guest mode, dashboard va legacy API quay ve strict authentication behavior.

### Workflow ho tro

```text
USER
  -> OPEN ticket + public chat
SUPPORT
  -> IN_PROGRESS / WAITING_USER
  -> reply customer
  -> internal note
  -> ESCALATED -> TECHNICIAN / ADMIN
TECHNICIAN
  -> FIX_IN_PROGRESS
  -> FIX_READY
  -> VERIFYING
  -> RESOLVED
USER/SUPPORT
  -> CLOSED
```

Category baseline:

- `GENERAL_HELP`
- `ACCOUNT_SESSION`
- `AI_GENERATION`
- `SCHEDULER`
- `PUBLISHING`
- `PLATFORM_UI_CHANGED`
- `SELECTOR_FAILURE`
- `SYSTEM_LOGIC`
- `PERFORMANCE`
- `OTHER`

Ticket co the dinh kem `related_entity_type/id` va `diagnostic_context` (app version, runtime token, browser user-agent, error/evidence) de CSKH co context dieu tra ngay tu dau.

### Public chat va internal note

- `CUSTOMER`: user va staff deu thay.
- `INTERNAL`: chi `SUPPORT / TECHNICIAN / ADMIN` thay.
- User gui visibility `INTERNAL` bi server ep ve `CUSTOMER`, nen user khong the tu tao internal note.

### UI rieng theo role

- `/support`: User Support portal.
- `/staff/support`: CSKH queue, assignment, chat, escalation, status.
- `/staff/technical`: ticket ky thuat, diagnostic context, fix-state.
- `/admin`: user/role management + support overview.
- `/login`: Login + public USER registration + nut tiep tuc Guest.
- Dashboard `/`: nut account thay doi theo session/role, nhung Guest van dung tool binh thuong.

Role route duoc gate o backend bang dependency, khong chi an/hien frontend.

### Persistence

Migration moi:

`d91a7c5e4b20_add_support_center.py`

Chain hien tai:

`a488ab672eba -> c9f42a1e7b11 -> f2d8a4b7c901 -> b7e31f4a920d -> d91a7c5e4b20`

Tables moi:

- `support_tickets`
- `support_messages`

Schema hien tai: **21 tables** tinh ca `alembic_version` trong SQLite migration validation.

Validation milestone:

- SQLite real `upgrade head`: PASS, 21 tables;
- `support_tickets` + `support_messages`: PASS;
- PostgreSQL offline SQL compile: PASS;
- single Alembic head: `d91a7c5e4b20`;
- focused Auth/Support/Guest/UI/schema/packaging regression: **39/39 PASS**;
- full regression final checkpoint: **147/147 PASS**;
- JS syntax (`script.js`, `support_portal.js`, `admin_portal.js`): PASS.

### Scope caveat

Support Center bo sung cho user management/RBAC, security va monitoring/error workflow, nhung **khong phai requirement loi bat buoc cua de cuong**. Khi bao cao, trinh bay no la module mo rong van hanh giup xu ly su co khi logic tool/selector/session/platform UI thay doi.

## 23. PlatformAccount local health probe + persistent publishing dashboard

Milestone nay quay lai truc Week 7-9 cua de tai: session/account health va monitoring persistent. Muc tieu la dua trang thai tu `PlatformAccount / Schedule / PublishTask` len dashboard ma khong bien mot phep kiem tra local thanh tuyen bo sai rang session platform dang login hop le.

### Local health probe an toan

Route:

- `GET /api/platform-accounts/{account_id}/probe`.

Probe chi doc:

- circuit status da persist;
- publishing mode;
- co/khong `session_ref` hoac `credential_ref`;
- voi Browser Automation: thu muc persistent profile va mot so marker local nhu `Local State`, `Default`, `First Run`.

Probe **khong**:

- mo Chrome;
- doc/chinh sua cookie;
- goi network den platform;
- thuc hien login;
- xac nhan login/session con hop le.

Evidence tra ve luon ghi ro `browser_opened=false`, `network_accessed=false`, `login_verified=false`. Vi vay `PROFILE_PRESENT_UNVERIFIED` chi co nghia profile ton tai tren may, khong co nghia YouTube/TikTok/Facebook dang authenticated.

Profile root dung cung `PROJECT_ROOT = APP_DATA_ROOT` voi Browser Automation hien tai, nen source mode va frozen EXE deu kiem tra cung writable runtime location ma engine se dung.

### Owner isolation truoc khi noi UI

De dashboard persistent khong lam lo du lieu giua cac tai khoan, API da duoc siết owner scope khi Auth dang enforced:

- PlatformAccount: non-Admin chi xem/thao tac account cua chinh minh;
- PublishTask list/detail/create/claim/transition/recover-stale: non-Admin chi tren account/content cua chinh minh;
- Schedule list/detail/create/dispatch-due: non-Admin chi tren schedule do chinh user tao va target account cua chinh minh;
- Admin van co cross-user scope;
- service/worker internal goi voi `user_id=None`, nen durable worker van xu ly queue toan he thong nhu kien truc ban dau.

`GET /api/publishing-runtime` duoc redacted cho non-Admin: chi tra runtime summary, khong tra `worker_id`, `last_result` hay `last_error` toan cuc. `POST /api/publishing-runtime/tick` chi Admin duoc phep khi Auth enforced; compatibility mode cu khi Auth tat van duoc giu.

### Persistent dashboard

Dashboard `/` co panel `Trạng thái xuất bản bền`, mac dinh hidden. Panel chi hien khi session co `publish.read` va doc:

- `/api/platform-accounts/health`;
- `/api/publish-schedules?limit=12`;
- `/api/publish-tasks?limit=12`;
- `/api/publishing-runtime`.

Panel hien:

- so PlatformAccount trong owner scope;
- Schedule gan day;
- PublishTask gan day, attempt/max-attempt va error state;
- runtime RUNNING/STOPPED + EXEC ON/OFF;
- local readiness evidence cua tung PlatformAccount.

UI co nut `Probe cục bộ`, va neu role co `platform.manage` thi co cac action circuit `Tạm dừng / Bật lại / Resume`. Panel **khong co** nut `/api/publishing-runtime/tick` va khong co action bat `PUBLISH_EXECUTION_ENABLED`.

Guest / `USER` / `SUPPORT` khong co `publish.read` thi panel khong hien, nen luong tool Guest va Support Center khong bi thay doi.

### Security/monitoring rationale

Milestone tach hai khai niem:

1. **local readiness evidence**: co profile/config/circuit hay khong;
2. **live session health**: chi co the xac nhan bang controlled platform-specific probe hoac lan publish that/sandbox sau nay.

Dieu nay tranh false-positive “session healthy” chi vi thu muc profile ton tai. Controlled live probe van la cong viec tiep theo va se phai dung official/session endpoint neu co, hoac read-only Playwright navigation theo policy; gap CAPTCHA/2FA thi dung va yeu cau user intervention.

Validation cua milestone:

- focused ownership/probe/API/UI/runtime: **45/45 PASS**;
- focused runtime-redaction/owner-boundary sau hardening: **25/25 PASS**;
- full regression: **164/164 PASS**;
- `node --check` cho `script.js`, Support va Admin portal: PASS;
- compileall + `import main`: PASS (`PERSISTENT_HEALTH_MAIN_IMPORT_OK`);
- `pip check`: no broken requirements;
- `git diff --check`: PASS;
- Alembic single head van la `d91a7c5e4b20`; batch nay khong them migration va schema van **21 tables**.

## 24. Week 8 controlled BrowserAutomationAdapter evidence

Milestone nay dung harness side-effect-free de kiem chung duong:

`Schedule -> PublishTask -> DatabasePublishQueue -> PublishWorker -> PublishingGateway -> BrowserAutomationAdapter -> PublishAttempt/PublishResult`

khong mo browser that, khong login, khong network den platform va khong real-post.

### Evidence context

`BrowserAutomationAdapter` hien ghi them context:

- adapter/platform;
- browser profile da sanitize;
- runner kind;
- video path/scheduled time;
- native schedule requested.

Controlled harness gan:

- `runner_kind=controlled_stub`;
- `verification_level=controlled_stub_completion`.

Production default van la:

- `runner_kind=legacy_playwright_engine`;
- `verification_level=engine_completion`.

### Error categories

- CAPTCHA/2FA/checkpoint -> `USER_ACTION_REQUIRED`, category `USER_INTERVENTION`;
- login/session/auth -> `AUTH_REQUIRED`, category `AUTHENTICATION`;
- timeout/network/temporary -> `RETRY`, code `BROWSER_TEMPORARY`, category `TRANSIENT`;
- selector/locator/UI contract -> `FAILED`, code `BROWSER_SELECTOR_ERROR`, category `SELECTOR_OR_UI_CONTRACT`;
- browser error khac -> `FAILED`, code `BROWSER_AUTOMATION_ERROR`.

Success evidence cung duoc persist vao `PublishAttempt.evidence`; truoc milestone nay success chi persist verification data trong `PublishResult`.

### Reproducible artifact

- generator: `tools/controlled_adapter_evidence.py`;
- artifact: `docs/evidence/week8_controlled_adapter_evidence.json`;
- schema: `autopost.week8.controlled_adapter_evidence.v1`;
- 11 controlled cases;
- SHA-256: `27FFE4039B49418C54039FBE3B7FECF9C505A3E91F9776414934AAF644867667`.

Artifact ghi ro:

- `browser_opened=false`;
- `network_accessed=false`;
- `login_performed=false`;
- `real_post_performed=false`;
- `captcha_or_2fa_bypassed=false`.

Focused validation gom publishing runtime + evidence tool + locator healer: **27/27 PASS**.

Milestone nay la **controlled adapter E2E evidence**, khong phai live platform E2E. Chua duoc suy dien rang session live, selector production, upload/post that hay Official API da duoc xac minh.

## 25. Week 9 persistent publishing attention + safe recovery

Dashboard persistent duoc nang tu passive monitoring thanh owner-scoped attention queue.

Attention signal:

- PlatformAccount: `AUTH_REQUIRED`, `USER_ACTION_REQUIRED`, `BLOCKED`, `DISABLED`;
- PublishTask: `AUTH_REQUIRED`, `USER_ACTION_REQUIRED`, `RETRYING`, `FAILED`;
- Schedule: `BLOCKED`, `FAILED`.

PublishTask API payload co them:

- `platform_account_status`;
- `platform_account_health_reason`;
- `latest_attempt` gom error/evidence cua attempt gan nhat.

UI hien error code, normalized `failure_category`, account circuit state va guidance theo tung loai intervention.

Recovery actions:

- PlatformAccount Resume / Enable;
- PublishTask Resume khi account da ACTIVE.

UI **khong** goi worker, adapter hay runtime tick. Recovery guard fail-closed:

- chi cho Resume/Enable khi dashboard da xac nhan `execution_enabled === false`;
- execution ON hoac runtime state chua xac minh -> recovery bi khoa;
- task `FAILED` khong auto-resume;
- selector/UI contract failure yeu cau sua adapter/selector va tao/schedule lai.

Controlled E2E cover hai recovery flow:

1. synthetic CAPTCHA qua BrowserAutomationAdapter controlled stub
   -> task/account `USER_ACTION_REQUIRED`
   -> API expose latest attempt evidence
   -> account Resume
   -> waiting task `RETRYING`
   -> khong chay worker lan hai;
2. Assisted mode
   -> task `USER_ACTION_REQUIRED`, account van `ACTIVE`
   -> individual task Resume
   -> task `RETRYING`
   -> khong chay adapter.

Tai lieu chi tiet: `docs/KLCN_WEEK9_PUBLISHING_ATTENTION_RECOVERY.md`.

Milestone nay van la controlled/persistent-state evidence, khong phai live platform validation.

## 26. Week 10 persistent monitoring drill-down

Dashboard persistent tiep tuc duoc mo rong theo huong monitoring owner-scoped co the doi chieu tu DB.

### Monitoring aggregate API

Them:

`GET /api/publishing-monitoring`

Snapshot gom:

- PlatformAccount status/unhealthy counts;
- Schedule status/attention counts;
- PublishTask status/platform counts;
- terminal/published/failed task counts;
- `terminal_published_ratio`;
- intervention/retrying task counts;
- PublishAttempt total/error counts;
- persisted error-code va `evidence.failure_category` counts;
- available filter values.

`terminal_published_ratio = PUBLISHED / (PUBLISHED + FAILED)` chi la ty le trang thai terminal persistent. No **khong** duoc dien giai thanh live-platform publish success rate.

Attempt metrics duoc tinh bang SQL aggregate thay vi materialize toan bo PublishAttempt ORM objects trong moi dashboard poll.

### DB-side filters

`GET /api/publish-tasks` co them:

- `platform`;
- `failure_category`.

`failure_category` match persisted JSON `PublishAttempt.evidence.failure_category`.

`GET /api/publish-schedules` co them:

- `platform`;
- `scheduled_from`;
- `scheduled_to`.

Owner scope cu van giu nguyen.

### UI drill-down

Dashboard co:

- monitoring metrics;
- platform/task-status/attempt-category/schedule-status filters;
- month calendar filter;
- request sequence guard de response poll cu khong overwrite filter response moi;
- expandable Attempt/evidence history;
- PublishResult summary;
- Schedule calendar group theo ngay local.

Tat ca API-derived text moi van render bang DOM `textContent`.

Calendar khong co dispatch/worker/execution action.

### Controlled evidence

- generator: `tools/controlled_monitoring_evidence.py`;
- artifact: `docs/evidence/week10_controlled_monitoring_evidence.json`;
- schema: `autopost.week10.controlled_monitoring_evidence.v1`;
- SHA-256: `486C31D92507C3ACFC823409899AB9D478B20EDC6CEB1389E5A6F43D14B2F4DC`.

Fixture:

- 2 PlatformAccount;
- 5 PublishTask;
- 4 PublishAttempt;
- 3 Schedule.

Expected controlled metrics:

- terminal PUBLISHED ratio = 0.5;
- intervention task = 1;
- retrying task = 1;
- attempts with errors = 3/4;
- attention signals = 5.

Filter evidence:

- YouTube + `SELECTOR_OR_UI_CONTRACT` -> 1 task;
- TikTok + `TRANSIENT` -> 1 task;
- September + YouTube -> 1 schedule.

Safety flags trong artifact:

- browser/network/login/post/worker execution deu false;
- CAPTCHA/2FA bypass false.

Tai lieu chi tiet: `docs/KLCN_WEEK10_PERSISTENT_MONITORING_DRILLDOWN.md`.

Milestone nay van la controlled/persistent monitoring evidence, khong phai live platform verification.

## 27. Week 11 thesis evaluation package

Week 11 khong mo rong publishing runtime. Muc tieu la consolidate evidence thanh package co the dung khi viet bao cao ma khong overclaim.

### Source evidence

Package doc truc tiep:

- Week 8 controlled adapter artifact:
  - `docs/evidence/week8_controlled_adapter_evidence.json`;
  - SHA-256 `27FFE4039B49418C54039FBE3B7FECF9C505A3E91F9776414934AAF644867667`;
  - 11 controlled cases.
- Week 10 monitoring artifact:
  - `docs/evidence/week10_controlled_monitoring_evidence.json`;
  - SHA-256 `486C31D92507C3ACFC823409899AB9D478B20EDC6CEB1389E5A6F43D14B2F4DC`.

Generator:

`tools/build_week11_evaluation_package.py`

Outputs:

- `docs/evidence/week11_thesis_evaluation_package.json`;
- `docs/evidence/week11_metric_table.csv`;
- `docs/evidence/week11_test_case_table.csv`.

### Controlled test-case consolidation

Package hien co 14 controlled test cases:

- 11 Week 8 adapter/intervention/error-classification cases;
- 3 Week 10 DB filter cases.

Tat ca row deu co scope ro rang:

- `CONTROLLED_STUB`;
- `CONTROLLED_IN_MEMORY_DB`.

Khong co row nao duoc gan LIVE.

### Metric separation

Controlled metrics co the bao cao trong technical validation:

- 11 adapter contract cases;
- 5 platform mapping groups;
- 6 controlled intervention/error cases;
- terminal PUBLISHED ratio = 0.5 tren fixture;
- attempts with errors = 3/4;
- attention signals = 5.

Metric bat buoc nhung **NOT_MEASURED**:

- AI success/failure;
- AI latency;
- AI retry/attempt count;
- token usage / estimated cost;
- system end-to-end duration;
- manual-vs-system time.

Khong duoc dien so cho cac metric nay neu chua co approved evaluation dataset/run.

### Report wording boundary

`terminal_published_ratio` khong phai live-platform success rate.

Week 8 `PUBLISHED` outcome la controlled stub completion, khong phai proof bai da duoc dang that.

TF-IDF/cosine duoc mo ta la lexical/textual relevance, khong phai deep semantic similarity.

Current queue la `DatabasePublishQueue`, khong phai Redis/Celery.

Official API adapter van fail-safe placeholder neu chua co integration/authorization hop le.

### Next measured experiment boundary

AI evaluation va manual-vs-system comparison can:

- dataset freeze;
- request/sample IDs co the audit;
- khong bo failed rows;
- cung task set cho manual/system;
- elapsed/review duration ro rang;
- cong thuc aggregate duoc ghi ro.

Live browser/session/selector/post evidence van can explicit authorization va test/authorized account.

Tai lieu chi tiet:

`docs/KLCN_WEEK11_THESIS_EVALUATION_PACKAGE.md`

## 28. Week 11/12 measured evaluation readiness

Milestone nay chi them evaluation tooling read-only, khong them migration/schema va khong chay live experiment.

### Dataset freeze

Template:

- `docs/evaluation/ai_evaluation_dataset_template.csv`.

Freeze tool:

- `tools/freeze_ai_evaluation_dataset.py`.

Frozen dataset dung schema:

`autopost.evaluation.ai_dataset.v1`

SHA-256 duoc tinh tren canonical normalized dataset payload. Neu frozen row bi sua sau freeze, exporter reject hash mismatch.

Checkpoint nay **chua co approved dataset nao duoc freeze**.

### Run map

Template:

- `docs/evaluation/ai_evaluation_run_map_template.csv`.

Moi frozen `sample_id` bat buoc phai co trong run map. Missing sample khong duoc silently drop. `ai_request_id` co the de trong neu request chua duoc tao de evidence van giu sample failure/incomplete.

### Read-only AI metric export

Core:

- `core/evaluation/metrics.py`.

CLI:

- `tools/export_ai_evaluation_metrics.py`.

Exporter chi SELECT:

- `AIRequest`;
- `GeneratedContent`;
- `ContentQualityResult`.

Khong goi Gemini, khong mutate DB, khong evaluate lai content, khong dispatch/worker/publish.

Success rate chi duoc tinh khi:

- run map cover day du frozen dataset;
- moi mapped AIRequest ton tai;
- moi request da terminal;
- khong con PENDING/PROCESSING.

Neu khong:

- `measurement_status=INCOMPLETE`;
- `success_rate=null`.

Formula khi complete:

`SUCCESS / frozen dataset sample count`

### Quality baseline selection

Neu mot generated ContentVersion co nhieu ContentQualityResult, exporter dung **first persisted quality result** cua version do lam experiment baseline.

Khong chon score cao nhat va khong de later manual re-evaluation silently thay baseline.

### Manual-vs-system measurement

Template:

- `docs/evaluation/manual_vs_system_timing_template.csv`.

Core:

- `core/evaluation/timing.py`.

CLI:

- `tools/summarize_manual_vs_system.py`.

Timestamp phai ISO-8601 co timezone. Review interval phai nam trong system workflow interval.

Aggregate:

- median manual duration;
- median system workflow duration;
- median review duration;
- median time saved;
- median-based time reduction percent.

Khong dung unittest/build/fixture runtime lam workflow timing.

### Current measurement state

- dataset template: READY;
- freeze tool: READY;
- run-map template: READY;
- AI DB exporter: READY;
- timing template/summarizer: READY;
- approved AI dataset: NOT FROZEN;
- AI experiment: NOT MEASURED;
- manual-vs-system experiment: NOT MEASURED.

Khong populate Week 11 metric placeholders bang controlled fixture numbers.

Tai lieu:

`docs/KLCN_WEEK11_12_MEASURED_EVALUATION_READINESS.md`
