# KLCN166 — Week 11/12 Measured Evaluation Readiness

## 1. Scope

Milestone này chuẩn bị phương pháp và tooling đo thật cho phần đánh giá KLCN mà không tự tạo số liệu.

Đã thêm:

- AI evaluation dataset template;
- hash-locked dataset freeze tool;
- sample -> AIRequest run-map template;
- read-only AIRequest/quality metric exporter;
- manual-vs-system timing template;
- timing summarizer;
- regression bảo vệ chống bỏ sample/cherry-pick.

Milestone này không chạy Gemini thật, không mở browser, không login platform, không publish và không coi template là measured evidence.

## 2. Vì sao cần freeze dataset trước

Các metric như AI success rate, latency, retry và quality chỉ có ý nghĩa nếu tập sample được xác định trước khi xem kết quả.

Quy trình bắt buộc:

~~~text
choose approved samples
    -> fill dataset CSV
    -> freeze + SHA-256
    -> run every frozen sample
    -> map every sample_id to AIRequest.id
    -> export DB metrics
    -> only then compute/report aggregate values
~~~

Không được:

- bỏ row thất bại khỏi run map;
- thay sample sau khi xem kết quả mà vẫn giữ cùng dataset version;
- chọn AIRequest đẹp nhất trong nhiều lần chạy mà không có run policy được định trước.

## 3. Dataset template

File:

docs/evaluation/ai_evaluation_dataset_template.csv

Columns:

| Column | Meaning |
|---|---|
| sample_id | ID ổn định của sample |
| source_filename | video/media source |
| source_text | script/source text dùng làm input |
| target_keywords | keywords, phân cách bằng dấu chấm phẩy |
| target_platforms | target platforms, phân cách bằng dấu chấm phẩy |
| notes | ghi chú |

Required khi freeze:

- sample_id;
- source_filename;
- source_text;
- target_platforms.

sample_id phải unique.

Template hiện chỉ có header. Chưa có approved dataset nào được freeze ở checkpoint này.

## 4. Freeze tool

Tool:

tools/freeze_ai_evaluation_dataset.py

Ví dụ:

~~~powershell
.\.venv\Scripts\python.exe tools\freeze_ai_evaluation_dataset.py docs\evaluation\my_dataset.csv --dataset-name "KLCN AI Evaluation" --dataset-version "v1" --approved-by "approval-label"
~~~

Output mặc định:

docs/evaluation/frozen/ai_evaluation_dataset.json

Schema:

autopost.evaluation.ai_dataset.v1

Manifest chứa:

- normalized rows;
- dataset name/version;
- SHA-256 trên canonical dataset payload;
- approved_by label do người chạy cung cấp;
- frozen timestamp;
- measurement_state = FROZEN_NOT_MEASURED.

Lưu ý: approved_by là audit label do người dùng nhập, không phải chữ ký số và không tự chứng minh giáo viên đã duyệt.

Nếu frozen rows bị sửa sau đó, exporter sẽ reject vì SHA-256 mismatch.

## 5. Run map

Template:

docs/evaluation/ai_evaluation_run_map_template.csv

Columns:

- sample_id;
- ai_request_id.

Rule:

- phải có mọi sample_id của frozen dataset;
- không được có sample lạ;
- không được duplicate sample;
- ai_request_id phải là UUID nếu có;
- nếu sample chưa tạo được request, vẫn giữ row và để request ID trống.

Điều này ngăn việc vô tình xóa các sample lỗi khỏi mẫu đánh giá.

## 6. Read-only AI metrics exporter

Core:

core/evaluation/metrics.py

CLI:

tools/export_ai_evaluation_metrics.py

Ví dụ:

~~~powershell
.\.venv\Scripts\python.exe tools\export_ai_evaluation_metrics.py docs\evaluation\frozen\ai_evaluation_dataset.json docs\evaluation\ai_run_map.csv
~~~

Tool chỉ:

- connect DB;
- SELECT AIRequest;
- SELECT GeneratedContent;
- SELECT ContentQualityResult;
- tạo JSON/CSV report.

Tool không:

- gọi Gemini;
- thay đổi AIRequest;
- evaluate lại content;
- dispatch schedule;
- chạy worker;
- publish.

Output mặc định:

- docs/evaluation/results/ai_metrics.json;
- docs/evaluation/results/ai_metrics_samples.csv.

Schema:

autopost.evaluation.ai_metrics_export.v1

## 7. Anti-cherry-pick rule trong exporter

Success rate chỉ có giá trị khi:

1. run map có đủ mọi frozen sample;
2. mapped AIRequest thực sự tồn tại;
3. tất cả request đã terminal;
4. không còn PENDING / PROCESSING.

Nếu không:

- measurement_status = INCOMPLETE;
- success_rate = null.

Missing sample/request không bị drop.

Formula khi complete:

~~~text
AI success rate = SUCCESS requests / frozen dataset sample count
~~~

Failure denominator vì vậy vẫn bao gồm các request terminal không SUCCESS.

## 8. AI metrics exported

Per sample:

- sample ID;
- source filename;
- target platforms;
- AIRequest ID;
- request found;
- status;
- model;
- prompt hash;
- started/completed time;
- latency;
- attempt count;
- input/output tokens;
- estimated cost;
- error;
- content/version IDs;
- quality result;
- relevance;
- keyword coverage;
- platform compliance;
- overall score.

Exporter không export prompt_text.

Aggregate:

- status counts;
- success/failure;
- success rate nếu dataset complete;
- latency mean/median/min/max nếu coverage complete;
- attempts mean/median/max;
- token totals trên successful requests khi token coverage complete;
- estimated cost total trên successful requests khi cost coverage complete;
- quality aggregate khi mọi successful request có quality result.

## 9. Quality-result selection policy

Một ContentVersion có thể có nhiều quality evaluation nếu user chạy lại với keyword/config khác.

Để tránh việc một manual re-check sau đó silently thay baseline:

~~~text
AI experiment quality
    = first persisted ContentQualityResult
      for the ContentVersion produced by that AIRequest
~~~

Exporter không chọn score cao nhất và không chọn latest manual score.

Thuật toán vẫn được mô tả là:

TFIDF_COSINE_CONTENT_RELEVANCE v1.0

với lexical/textual relevance + keyword coverage + platform compliance.

## 10. Manual-vs-system timing template

File:

docs/evaluation/manual_vs_system_timing_template.csv

Columns:

- sample_id;
- source_filename;
- target_platforms;
- manual_start_iso;
- manual_end_iso;
- system_workflow_start_iso;
- system_workflow_end_iso;
- review_start_iso;
- review_end_iso;
- final_status;
- retry_count;
- error_notes.

Timestamp phải ISO-8601 có timezone.

Ví dụ:

2026-10-04T09:00:00+07:00

## 11. Timing definitions

Manual:

~~~text
manual_start -> manual_end
= full manual content-preparation workflow
~~~

System:

~~~text
system_workflow_start -> system_workflow_end
= AutoPost Pro workflow until final accepted/rejected result
~~~

Human review:

~~~text
review_start -> review_end
~~~

Review interval phải nằm bên trong system workflow interval.

Không dùng:

- unittest duration;
- build duration;
- controlled fixture runtime;
- PyInstaller time;

làm workflow timing.

## 12. Timing summarizer

Core:

core/evaluation/timing.py

CLI:

tools/summarize_manual_vs_system.py

Output mặc định:

docs/evaluation/results/manual_vs_system_summary.json

Aggregate hiện gồm:

- median manual duration;
- median system workflow duration;
- median review duration;
- median time saved;
- median-based time reduction percent.

Formula:

~~~text
median-based reduction %
= (median_manual - median_system) / median_manual * 100
~~~

Chỉ chạy summarizer sau khi timing sheet đã được điền bằng số đo thật trên cùng task set.

## 13. Source fields already available

Không cần migration mới.

AIRequest hiện đã persist:

- status;
- model_name;
- prompt_hash;
- started_at / completed_at;
- latency_ms;
- attempt_count;
- input_tokens;
- output_tokens;
- estimated_cost;
- error_message.

GeneratedContent đã nối:

AIRequest -> ContentVersion.

ContentQualityResult đã persist:

- algorithm/version;
- relevance;
- keyword coverage;
- platform compliance;
- overall;
- status.

Vì vậy batch này chỉ thêm evaluation tooling read-only.

## 14. Current measured-state boundary

Tại checkpoint này:

- dataset template: READY;
- freeze tool: READY;
- run-map template: READY;
- AI DB exporter: READY;
- timing template: READY;
- timing summarizer: READY;
- actual approved AI dataset: NOT FROZEN;
- actual AI experiment: NOT MEASURED;
- actual manual-vs-system experiment: NOT MEASURED.

Không được populate các ô M-AI-01..04 hoặc M-TIME-01..02 trong report bằng test fixture numbers.

## 15. Next human input required

Để chuyển từ readiness sang measured evidence cần:

1. xác định sample nào được phép dùng làm evaluation dataset;
2. xác nhận tập sample đó là tập chính thức cho lần đo;
3. freeze thành dataset version;
4. chạy từng sample bằng persistent AI pipeline;
5. ghi AIRequest IDs vào run map;
6. đo manual/system bằng cùng task set;
7. export và kiểm tra completeness;
8. sau đó mới merge số đo vào final KLCN result tables.

Live browser/session/post không cần cho AI/manual timing experiment này và vẫn giữ boundary riêng.
