# KLCN166 — Measured Evaluation Workspace

Thư mục này dùng cho Week 11/12 measured-evaluation readiness. Các file template **không phải số liệu đo**.

## AI evaluation flow

1. Copy `ai_evaluation_dataset_template.csv` sang file làm việc riêng.
2. Điền toàn bộ sample được chọn trước khi chạy AI.
3. Freeze dataset:
   `python tools/freeze_ai_evaluation_dataset.py <csv> --dataset-name <name> --dataset-version <version> --approved-by <label>`
4. Không sửa frozen manifest sau khi đã bắt đầu experiment. Nếu đổi sample, tạo version mới.
5. Sau khi mỗi sample đã chạy qua persistent AI pipeline, điền `ai_evaluation_run_map_template.csv`:
   - giữ đủ mọi `sample_id` của frozen dataset;
   - map sang `AIRequest.id`;
   - nếu một sample chưa tạo được request, vẫn giữ row và để `ai_request_id` trống.
6. Export metric:
   `python tools/export_ai_evaluation_metrics.py <manifest.json> <run_map.csv>`

Exporter chỉ đọc DB. Nó không gọi Gemini, không chỉnh request, không publish.

Success rate chỉ được xuất khi:

- mọi frozen sample đều có row trong run map;
- mọi mapped request tồn tại;
- mọi request đã terminal, không còn PENDING/PROCESSING.

Nếu thiếu coverage, `measurement_status=INCOMPLETE` và `success_rate=null`.

## Manual-vs-system timing

Copy `manual_vs_system_timing_template.csv` và đo **cùng task set** cho manual và AutoPost Pro.

Định nghĩa:

- `manual_start_iso -> manual_end_iso`: toàn bộ workflow chuẩn bị nội dung bằng tay;
- `system_workflow_start_iso -> system_workflow_end_iso`: toàn bộ workflow dùng AutoPost Pro đến khi có kết quả cuối được chấp nhận/từ chối;
- `review_start_iso -> review_end_iso`: phần human review nằm bên trong system workflow;
- timestamp phải là ISO-8601 có timezone, ví dụ `2026-10-04T09:00:00+07:00`.

Sau khi sheet hoàn tất, nên truyền luôn frozen manifest để bắt buộc đúng cùng sample set:

`python tools/summarize_manual_vs_system.py <timing.csv> --manifest <frozen_manifest.json>`

Không dùng unittest runtime, controlled fixture runtime hoặc thời gian build làm workflow timing.

## Claim boundary

Các template này chỉ chuẩn bị phương pháp đo. Không được ghi vào báo cáo rằng AI success rate, latency, cost hoặc time saving đã được đo cho đến khi có frozen dataset/run thực tế và output exporter tương ứng.
