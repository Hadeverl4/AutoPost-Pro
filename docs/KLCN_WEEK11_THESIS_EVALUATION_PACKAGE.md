# KLCN166 — Week 11 Thesis Evaluation Package

## 1. Mục tiêu

Week 11 không tạo thêm một lớp publishing mới. Mục tiêu là biến các evidence đã có thành **gói đánh giá có thể dùng trực tiếp khi viết báo cáo KLCN**, đồng thời phân biệt rõ:

- evidence đã đo được trong controlled environment;
- evidence chỉ mới có hạ tầng thu thập;
- evidence bắt buộc phải đo sau bằng dataset/account được phép;
- những kết luận tuyệt đối chưa được phép ghi vào báo cáo.

Nguồn chính của package:

- Week 8 controlled BrowserAutomationAdapter evidence;
- Week 10 controlled persistent monitoring evidence;
- Week 1–7 rubric/metric closure.

## 2. Artifact đầu vào được khóa bằng hash

### Week 8

- file: `docs/evidence/week8_controlled_adapter_evidence.json`;
- schema: `autopost.week8.controlled_adapter_evidence.v1`;
- SHA-256: `27FFE4039B49418C54039FBE3B7FECF9C505A3E91F9776414934AAF644867667`;
- controlled cases: **11**.

### Week 10

- file: `docs/evidence/week10_controlled_monitoring_evidence.json`;
- schema: `autopost.week10.controlled_monitoring_evidence.v1`;
- SHA-256: `486C31D92507C3ACFC823409899AB9D478B20EDC6CEB1389E5A6F43D14B2F4DC`.

Package Week 11 luôn đọc trực tiếp hai artifact trên, không nhập tay lại số liệu.

## 3. Artifact Week 11

Generator:

`tools/build_week11_evaluation_package.py`

Outputs:

- `docs/evidence/week11_thesis_evaluation_package.json`;
- `docs/evidence/week11_metric_table.csv`;
- `docs/evidence/week11_test_case_table.csv`.

Schema JSON:

`autopost.week11.thesis_evaluation_package.v1`

SHA-256 của JSON package tại checkpoint này:

`A4CCFFD5FA1D38ABE4C4C8F424E25169F20560466AE348A7209BBCD19B0119C8`

Mục đích:

- JSON là nguồn machine-readable;
- metric CSV dùng cho bảng kết quả trong báo cáo;
- test-case CSV dùng cho bảng kiểm thử/đánh giá.

## 4. Controlled evidence summary

### 4.1 BrowserAutomationAdapter — Week 8

11 controlled cases:

- 5 mapping-success cases:
  - YouTube;
  - TikTok;
  - Meta;
  - X;
  - Threads.
- 6 intervention/error cases:
  - CAPTCHA -> USER_ACTION_REQUIRED;
  - 2FA -> USER_ACTION_REQUIRED;
  - expired auth -> AUTH_REQUIRED;
  - transient network -> RETRY;
  - selector contract mismatch -> FAILED/BROWSER_SELECTOR_ERROR;
  - generic browser error -> FAILED/BROWSER_AUTOMATION_ERROR.

Outcome counts:

| Outcome | Count |
|---|---:|
| PUBLISHED | 5 |
| USER_ACTION_REQUIRED | 2 |
| AUTH_REQUIRED | 1 |
| RETRY | 1 |
| FAILED | 2 |

Trong bảng này, `PUBLISHED` chỉ là **controlled adapter outcome** từ injected stub. Nó không chứng minh bài đã được đăng thật lên nền tảng.

### 4.2 Persistent monitoring — Week 10

Controlled DB fixture:

- 2 PlatformAccount;
- 5 PublishTask;
- 4 PublishAttempt;
- 3 Schedule.

Measured controlled values:

| Metric | Value | Meaning |
|---|---:|---|
| Terminal PUBLISHED ratio | 0.5 | PUBLISHED / (PUBLISHED + FAILED) trên persistent terminal task |
| Attempts with errors | 3/4 | attempt có error_code hoặc error_message |
| Attention signals | 5 | tổng controlled account/task/schedule attention signals |
| YouTube selector-category filter | 1 task | DB filter evidence |
| TikTok transient-category filter | 1 task | DB filter evidence |
| September YouTube schedule filter | 1 schedule | DB schedule filter evidence |

**Terminal PUBLISHED ratio không phải live-platform publish success rate.**

## 5. Metric table cho báo cáo

### 5.1 Metric đã đo bằng controlled evidence

| ID | Area | Metric | Value | Status |
|---|---|---|---:|---|
| M-PUB-01 | Publishing | Controlled adapter contract cases | 11 | CONTROLLED_MEASURED |
| M-PUB-02 | Publishing | Controlled platform mapping coverage | 5 platforms | CONTROLLED_MEASURED |
| M-PUB-03 | Publishing | Controlled intervention/error classification cases | 6 | CONTROLLED_MEASURED |
| M-MON-01 | Monitoring | Terminal PUBLISHED ratio | 0.5 | CONTROLLED_MEASURED |
| M-MON-02 | Monitoring | Attempts with errors | 3/4 | CONTROLLED_MEASURED |
| M-MON-03 | Monitoring | Attention signals | 5 | CONTROLLED_MEASURED |

Các số này có thể đưa vào phần **controlled verification / technical validation**, với nhãn scope tương ứng.

### 5.2 Metric bắt buộc nhưng chưa đo

| ID | Metric | Current state |
|---|---|---|
| M-AI-01 | AI generation success/failure | NOT_MEASURED |
| M-AI-02 | AI generation latency | NOT_MEASURED |
| M-AI-03 | AI retry/attempt count | NOT_MEASURED |
| M-AI-04 | Token usage / estimated cost | NOT_MEASURED |
| M-TIME-01 | System end-to-end duration | NOT_MEASURED |
| M-TIME-02 | Manual-vs-system time | NOT_MEASURED |

Lý do không điền số:

- chưa có approved evaluation dataset cho batch AI;
- chưa có manual baseline được đo;
- không được suy diễn test runtime thành user workflow runtime;
- không được lấy controlled stub làm live-platform performance.

## 6. Test-case table

Package hiện hợp nhất **14 controlled test cases**, tất cả PASS:

- 11 Week 8 adapter/error-classification cases;
- 3 Week 10 persistent DB filter cases.

Scope chỉ gồm:

- `CONTROLLED_STUB`;
- `CONTROLLED_IN_MEMORY_DB`.

Không có test case nào trong package được gắn nhãn LIVE.

File authoritative:

`docs/evidence/week11_test_case_table.csv`

## 7. Mapping sang kiến trúc để viết báo cáo

Luồng kiến trúc có thể mô tả:

```text
Input / Excel / Media
    -> Product + MediaAsset
    -> AIRequest + GeneratedContent
    -> ContentVersion
    -> TF-IDF Cosine + keyword coverage + platform compliance
    -> Human Review / Approval
    -> Schedule + ScheduleTarget
    -> durable PublishTask
    -> DatabasePublishQueue
    -> PublishWorker
    -> PublishingGateway
    -> OFFICIAL_API / ASSISTED / BROWSER_AUTOMATION
    -> PublishAttempt + PublishResult
    -> Persistent Monitoring Dashboard
```

Evidence liên quan:

- Week 1–7: domain, DB, AI persistence, quality, scheduler, queue, gateway;
- Week 8: Gateway -> BrowserAutomationAdapter controlled contract and error classification;
- Week 9: intervention/recovery workflow;
- Week 10: persistent monitoring, filtering, attempt/evidence history, calendar;
- Week 11: consolidation thành bảng kết quả/report evidence.

## 8. Thuật toán chất lượng nội dung

Tên nên dùng trong báo cáo:

`TFIDF_COSINE_CONTENT_RELEVANCE v1.0`

Vai trò:

- đo **textual/lexical relevance**;
- kết hợp keyword coverage;
- kết hợp platform compliance;
- persist kết quả theo ContentVersion.

Không mô tả thuật toán này là:

- deep semantic similarity;
- embedding similarity;
- LLM semantic scoring.

Cách diễn đạt phù hợp:

> Hệ thống sử dụng TF-IDF và cosine similarity để đánh giá mức độ liên quan từ vựng giữa nội dung nguồn và nội dung sinh, sau đó kết hợp độ bao phủ từ khóa và điều kiện tuân thủ theo nền tảng thành kết quả đánh giá chất lượng có thể lưu vết theo phiên bản nội dung.

## 9. Publishing reliability / recovery

Các cơ chế đã có bằng source và regression evidence:

- durable DB queue;
- idempotency key;
- conditional task claim;
- bounded retry;
- exponential backoff;
- stale PROCESSING recovery;
- explicit AUTH_REQUIRED;
- explicit USER_ACTION_REQUIRED;
- account circuit breaker;
- schedule blocking/recovery;
- persisted attempt/error evidence.

Không dùng các thuật ngữ sai:

- không ghi Redis/Celery;
- implementation hiện tại là `DatabasePublishQueue`.

## 10. Protocol cho AI experiment tiếp theo

Khi có approved evaluation dataset:

1. freeze danh sách input;
2. ghi model/config/version;
3. chạy generation bằng persistent AI pipeline;
4. export:
   - request count;
   - success/failure;
   - latency_ms;
   - attempt_count;
   - input/output tokens;
   - estimated cost nếu pricing config hợp lệ;
   - quality score/result;
5. giữ raw request/result IDs để audit;
6. không xóa failed rows khỏi mẫu;
7. tính aggregate sau khi dataset đã freeze.

Không được tự chọn lại chỉ các case thành công để báo cáo.

## 11. Protocol cho manual-vs-system comparison

Cần cùng một tập công việc.

Mỗi sample nên ghi:

- sample ID;
- input video/script;
- số platform cần nội dung;
- manual start/end;
- system start/end;
- human review/edit duration;
- final accepted/rejected status;
- lỗi/retry nếu có.

Khuyến nghị báo cáo ít nhất:

- median manual duration;
- median system duration;
- median human review duration;
- total elapsed duration;
- percentage time reduction chỉ khi dữ liệu đủ và công thức được ghi rõ.

Không dùng full unittest runtime hoặc controlled fixture runtime làm manual-vs-system metric.

## 12. Live evidence protocol — chỉ khi được explicit authorize

Live evidence nằm ngoài package này.

Nếu sau này được phép:

- dùng test/authorized account;
- ưu tiên read-only session/navigation evidence trước;
- ghi platform, account type, date, UI version/context;
- không bypass CAPTCHA/2FA;
- nếu CAPTCHA/2FA xuất hiện -> USER_ACTION_REQUIRED và dừng;
- chỉ test post khi user cho phép rõ ràng;
- không dùng developer/private profile hoặc cookie chưa được phép.

## 13. Claim boundary cho báo cáo

Có thể ghi:

- durable publishing architecture đã được controlled E2E test;
- adapter mapping contracts đã được controlled test cho 5 platform groups;
- auth/intervention/transient/selector failure classification đã được controlled test;
- persistent monitoring/filtering đã được kiểm thử bằng deterministic DB fixture;
- controlled evidence có artifact/hash để tái tạo.

Chưa được ghi:

- “tỷ lệ đăng bài thực tế là 50%”;
- “đã đăng thành công trên 5 nền tảng”;
- “selector hiện tại của nền tảng đã được xác minh”;
- “PostgreSQL live đã validated trên máy dev”;
- “Official API publishing hoàn tất”;
- “hệ thống nhanh hơn manual X%”;
- bất kỳ AI success rate/latency/cost nào chưa đo trên approved dataset.

## 14. Report-ready reference map

| Báo cáo | Nguồn kỹ thuật chính |
|---|---|
| Phân tích yêu cầu / Use Case | `docs/KLCN_WEEK1_7_CLOSURE.md` |
| Kiến trúc / class / workflow | `docs/KLCN_SYSTEM_ANALYSIS_DESIGN_SYNC.md` |
| Controlled Browser Adapter evaluation | `docs/KLCN_WEEK8_CONTROLLED_ADAPTER_EVIDENCE.md` |
| Intervention / recovery | `docs/KLCN_WEEK9_PUBLISHING_ATTENTION_RECOVERY.md` |
| Persistent monitoring | `docs/KLCN_WEEK10_PERSISTENT_MONITORING_DRILLDOWN.md` |
| Week 11 aggregate evidence | `docs/evidence/week11_thesis_evaluation_package.json` |
| Metric table | `docs/evidence/week11_metric_table.csv` |
| Test-case table | `docs/evidence/week11_test_case_table.csv` |

## 15. Week 11 status

Hoàn thành trong controlled/no-live scope:

- evidence consolidation;
- metric table;
- test-case table;
- report claim boundaries;
- architecture/algorithm/result reference map;
- protocol cho AI metrics;
- protocol cho manual comparison.

Chưa hoàn thành và không được đánh dấu hoàn thành:

- approved-dataset AI experiment;
- manual-vs-system timed experiment;
- live PostgreSQL integration validation;
- live browser/session/selector validation;
- real publish/platform verification;
- Official API publishing.

## 16. Measured-evaluation readiness extension

Phần protocol ở Week 11 hiện đã có implementation riêng:

- dataset template: `docs/evaluation/ai_evaluation_dataset_template.csv`;
- dataset freeze/hash tool: `tools/freeze_ai_evaluation_dataset.py`;
- run-map template: `docs/evaluation/ai_evaluation_run_map_template.csv`;
- read-only AI metric exporter: `tools/export_ai_evaluation_metrics.py`;
- manual/system timing template: `docs/evaluation/manual_vs_system_timing_template.csv`;
- timing summarizer: `tools/summarize_manual_vs_system.py`.

Exporter khong tinh AI success rate neu frozen dataset chua duoc cover day du boi terminal AIRequest.

Checkpoint nay van **NOT MEASURED** cho M-AI-01..04 va M-TIME-01..02 vi chua co approved frozen dataset/run thuc.

Tai lieu chi tiet:

`docs/KLCN_WEEK11_12_MEASURED_EVALUATION_READINESS.md`
