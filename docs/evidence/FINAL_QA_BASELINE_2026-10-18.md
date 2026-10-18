# Final QA Baseline — 18/10/2026

**Phạm vi:** read-only/controlled checks; không dùng browser thật, không gọi social platform network, không publish.

**Branch/commit tại thời điểm chạy:** `klcn-refactor` / `a7f6b6b`; clean, synced với `origin/klcn-refactor` trước khi tạo QA docs.

**Người chạy:** automated project QA session (ChatGPT qua connected local coder).
**Nguồn:** stdout/stderr quan sát trực tiếp trong phiên 18/10; **raw full transcript chưa được lưu thành file riêng**. Không trình bày đây là full raw CI artifact.

| Check | Kết quả |
|---|---|
| `.venv\Scripts\python.exe -m unittest discover -s tests -v` | **PASS**, 196 tests, 150.995s, OK |
| `python -m compileall -q core engines main.py tests tools migrations` | PASS |
| `python -m pip check` | PASS — No broken requirements found |
| `node --check web/script.js` | PASS |
| `node --check web/support_portal.js` | PASS |
| `node --check web/admin_portal.js` | PASS |
| `python -c "import main"` | PASS, `AUTOMATED_REGRESSION_IMPORT_OK` |
| `git diff --check` | PASS |
| Local Alembic head metadata | `d91a7c5e4b20`, **not live DB proof** |
| `python tools/database_setup.py --check` | **BLOCKED**: ConnectionTimeout, exit=2 |
| Old EXE integrity read-only check | `a9ee294` EXE exists; bytes=87,402,521; SHA-256 `E951022B1A5CD439FEE0A65B58BEE13D4222C2F7DEE107DD0E9E98CD54986BD2` |
| Current `a7f6b6b` QA EXE smoke | NOT RUN |

## Cảnh báo cần giữ nguyên

- `test_database_setup` mocks database; chuỗi `PostgreSQL connection successful` trong unit test không phải PostgreSQL thật.
- Mocked `synthetic platform error` tạo traceback theo chủ đích; test đó PASS.
- Google Auth phát cảnh báo Python 3.9 EOL; không làm regression FAIL.
- Controlled adapter outcome `PUBLISHED` chỉ xác nhận adapter/worker state contract, không phải real-platform publish.
- Official API adapter vẫn là safe placeholder; Redis/Celery chưa được triển khai.
- AI experiment và manual-vs-system vẫn `NOT_MEASURED`; không lấy fixture value vào báo cáo.
- Artifact a9ee294 là **bản cũ**, không đại diện current source hoặc Final QA candidate.

## Việc chưa làm trong phiên này

Không chạy:
- Alembic `upgrade head` trên DB thật;
- create/modify users/database hoặc `.env`;
- build EXE pipeline (có lệnh dọn thư mục build cần review);
- live browser/session/Gemini;
- thực hiện đăng bài, vượt CAPTCHA/2FA;
- demo path UI thật hoặc clean-machine build test.

**Next:** gỡ PostgreSQL connection timeout theo hướng read-only trước; xác nhận phạm vi test DB, sau đó QA API golden path trên DB test. Song song chọn và freeze dataset **sau khi được duyệt**.
