# AutoPost Pro — Final QA Test Plan & Release Gates

**Ngày lập:** 18/10/2026

**Đề tài:** CNTT-KLCN166 — Ứng dụng AI tạo sinh hỗ trợ viết mô tả sản phẩm và nội dung marketing tự động

**Branch:** `klcn-refactor`

**Baseline source tại lúc kiểm thử:** `a7f6b6b`

**Hạn đề cương:** 03/11/2026
**Trạng thái tổng:** QA baseline PASS, **CHƯA ĐỦ điều kiện tuyên bố Final Release READY**.

## 1. Phạm vi và nguyên tắc

Mục tiêu là xác minh AutoPost Pro KLCN v1.0 ổn định, tái lập được, có bằng chứng dùng trong báo cáo/bảo vệ. Không thêm chức năng mới trừ lỗi blocker (P0/P1), lỗi số liệu hoặc yêu cầu bắt buộc của GVHD.

**Tách ba lớp evidence:**
- **Automated/local controlled:** unit, API integration trên fixture, controlled Worker/Gateway/Adapter E2E, compile/dependency/JS, SQL compilation. Không chứng minh service/nền tảng thật.
- **Runtime integration:** PostgreSQL thực, fresh test DB, migration, startup, auth/import/content/schedule/status qua HTTP thực, QA EXE mới. Chỉ ghi PASS sau khi chạy.
- **External/live:** Gemini experiment trên dataset được phê duyệt; session/platform/browser/real post chỉ với tài khoản và phạm vi được cho phép rõ ràng. Không bypass CAPTCHA/2FA. Không bật publish mặc định.

Quy ước trạng thái tracker trong `docs/FINAL_QA_TRACKER.csv`:
- `PASS`: đã chạy và xác minh trực tiếp trong phiên hoặc có kết quả kiểm chứng được.
- `HISTORICAL`: artifact/bằng chứng từ checkpoint cũ, không thay kết quả QA hiện tại.
- `BLOCKED`: điều kiện ngoại vi chưa đáp ứng.
- `PENDING`: chưa chạy/chưa có bằng chứng, không đánh đồng với lỗi.
- `FAIL`: đã chạy nhưng vi phạm tiêu chí.

## 2. Kết quả đã xác minh — 18/10/2026

| ID | Gate | Trạng thái | Bằng chứng |
|---|---|---|---|
| QA-01 | Git baseline clean | PASS | `a7f6b6b == origin/klcn-refactor`; `git status -sb` sạch trước batch tài liệu |
| QA-02 | Unit + integration regression | PASS | `python -m unittest discover -s tests -q`; **266/266 PASS**, 18/10 including Native WebView2 read-only shell and isolated JS bridge window-close tests |
| QA-03 | Python compileall + import | PASS | `compileall` và `import main` → `AUTOMATED_REGRESSION_IMPORT_OK` |
| QA-04 | Dependency consistency | PASS | `python -m pip check`; `No broken requirements found` |
| QA-05 | JavaScript syntax | PASS | `node --check` cho `web/script.js`, `web/support_portal.js`, `web/admin_portal.js` |
| QA-06 | Controlled E2E/intervention | PASS | Regression bao phủ Worker/Gateway/Adapter + CAPTCHA/2FA/network/selector bằng fixture; KHÔNG phải live publish |
| QA-07 | PostgreSQL QA connection + migration | PASS (owner terminal) | Real guarded Alembic upgrade completed through 5 revisions to `d91a7c5e4b20` against verified `autopost_klcn_qa`; 21 public objects. Evidence `docs/evidence/FINAL_QA_LIVE_POSTGRES_MIGRATION_PASS_2026-10-18.md` |
| QA-08 | Fresh DB + HTTP golden path | PENDING | Owner submitted USER support ticket and confirmed its appearance in pgAdmin query against QA DB; staff reply and full login/logout/RBAC checks still PENDING |
| QA-09 | EXE baseline cũ + integrity | HISTORICAL | `AutoPost-Pro-Test-a9ee294.exe`; **87,402,521 bytes**; SHA-256 `E951022B1A5CD439FEE0A65B58BEE13D4222C2F7DEE107DD0E9E98CD54986BD2` |
| QA-10 | EXE của current source | PENDING | Chưa build/frozen smoke trên `a7f6b6b`; artifact a9ee294 không đại diện code hiện tại |
| QA-11 | QA demo offline/assisted | PENDING | Chưa chạy kiểm thử UI trên máy demo theo kịch bản |
| QA-12 | AI measured experiment | PENDING | Chưa chọn/freeze approved dataset, `M-AI-01..04 = NOT_MEASURED` |
| QA-13 | Manual-vs-system | PENDING | Chưa có manual timing dataset thực, `M-TIME-01..02 = NOT_MEASURED` |
| QA-14 | Final report/slide/backup demo | PENDING | Chưa chốt với evidence final |
| QA-15 | Live platform verification tùy chọn | PENDING | Chưa có explicit authorization, không được mặc định là PASS |
| QA-16 | Live compatibility HTTP startup smoke | PASS | Owner confirmed live app `2.7` from BAT; independent read-only HTTP GET: `/api/runtime-info` OK, `/` 200, `/login` 200, `/api/videos` returned 10. Does not prove browser rendering or persistent DB |
| QA-17 | Browser dashboard visual render | PASS (owner screenshot) | Screenshot shows runtime OK and 10 visible video cards matching GET count=10. Detail/Settings interactions and end-to-end flow are NOT verified. Evidence: `docs/evidence/FINAL_QA_OWNER_DASHBOARD_2026-10-18.md` |
| QA-18 | Account actions in Guest UI | PASS | UI fix source `01140b1`; Guest local headless Chrome shows Login only, simulated authenticated USER shows portal/user/logout. Focused 25/25 PASS and full suite 197/197 PASS. Real PostgreSQL login remains BLOCKED. See `docs/evidence/FINAL_QA_AUTH_UI_FIX_2026-10-18.md`. |
| QA-19 | QA role/database connection and ownership | PASS | Owner's real read-only psql output shows `current_user=autopost_qa`, `current_database=autopost_klcn_qa`, `db_owner=autopost_qa`. Source Alembic head is `d91a7c5e4b20`; DB migration unverified. See `docs/evidence/FINAL_QA_PGSQL_LOGIN_OWNER_PASS_2026-10-18.md`. |
| QA-20 | Fresh QA public schema preflight | PASS | Owner real `public_base_tables=0` read-only psql result on separate QA database. Does not mean migrations have run |
| QA-21 | Guarded migration CLI readiness | PASS | `tools/migrate_qa_database.py` is limited to isolated QA DB and interactive hidden password, with 6/6 isolated safety tests PASS. **No live schema mutation yet**; see `docs/evidence/FINAL_QA_MIGRATION_HELPER_READINESS_2026-10-18.md` |
| QA-22 | Real PostgreSQL migration proof | PASS (owner terminal) | QA target, non-superuser and empty schema checked; actual 5 Alembic revisions executed; head `d91a7c5e4b20`, public objects 21; default DB untouched |
| QA-23 | Isolated authenticated QA HTTP launcher readiness | PASS (automated safety tests) | `tools/run_qa_server.py` prepared for QA database only, localhost 8001, enforced Auth, publishing OFF. **Not a claim of live HTTP PASS**. See `docs/KLCN_LIVE_AUTH_SUPPORT_QA_RUNBOOK_2026-10-18.md` |
| QA-24 | Real isolated QA HTTP Guest access checks | PASS | Owner actual Uvicorn startup on `127.0.0.1:8001` with QA database, auth enforced; assistant read-only GET independently verified `/api/runtime-info` 200, `/api/auth/session` 200 Guest, `/login` 200, `/api/auth/me` 401 and `/api/support/tickets` 401. Authenticated operations still PENDING. Evidence `docs/evidence/FINAL_QA_LIVE_LOCAL_AUTH_GUEST_2026-10-18.md` |
| QA-25 | Real USER ticket saved to QA PostgreSQL | PASS (owner confirmation) | Owner said ticket submitted from USER UI was visible via read-only SQL joining `support_tickets` with `support_messages` in pgAdmin. No contents/screenshots furnished to assistant. Evidence `docs/evidence/FINAL_QA_LIVE_USER_TICKET_OWNER_CONFIRMED_2026-10-18.md` |
| QA-26 | Guarded QA ADMIN bootstrap tool readiness | PASS (automated only) | `tools/bootstrap_qa_admin.py` fixed QA-only destination, owner/revision/RBAC guards and 10/10 safety tests PASS, including safe error reason after owner input validation abort. No real ADMIN created yet. Evidence `docs/evidence/FINAL_QA_ADMIN_PASSWORD_ABORT_SAFE_DIAGNOSTIC_2026-10-18.md` |
| QA-27 | Real QA ADMIN creation + login | PASS (owner browser confirmation) | Owner explicitly confirmed entering Developer/Admin QA portal after successful login at localhost:8001. This confirms user-observed ADMIN UI routing, not independent authenticated API access |
| QA-28 | Live QA ADMIN creation | PASS (owner terminal) | Owner entered `CREATE QA ADMIN` and observed `[PASS] Created QA-only ADMIN account: qa-admin-01@example.invalid` plus SAFE confirmation. No login proof yet; see `docs/evidence/FINAL_QA_ADMIN_CREATION_OWNER_PASS_2026-10-18.md` |
| QA-29 | Chốt ba role USER SUPPORT ADMIN (Developer) trong code | PASS (automated) | API fixture: CSKH chuyển lỗi chỉ ADMIN; Developer trực tiếp phản hồi CUSTOMER; USER không thấy INTERNAL; không cấp mới TECHNICIAN/legacy role; 225/225 PASS. Thiết kế `docs/SUPPORT_3_ROLE_ARCHITECTURE_DECISION_2026-10-18.md` |
| QA-30 | E2E ba role trên PostgreSQL QA thật | PENDING | Chưa có kiểm thử trình duyệt owner trên mã nguồn đã cập nhật; cần ADMIN tạo SUPPORT, escalated_to_role=ADMIN, Developer public reply và USER chỉ thấy CUSTOMER. Runbook `docs/SUPPORT_3_ROLE_LIVE_QA_RUNBOOK_2026-10-18.md` |
| QA-31 | Portal navigation role-aware + quay lại ADMIN từ ticket | PASS (automated) | Owner reported missing return link; updated header navigation and role-gated admin return; six tests render real Jinja templates for ADMIN/SUPPORT/USER/legacy TECHNICIAN and check route links, no JS history dependency; live browser recheck pending |
| QA-32 | Internal Beta source + safety CI groundwork | PASS (automated only) | Read-only `tools.beta_release_guard` blocks developer workbook/missing approved template; Beta PyInstaller spec isolates resources; `workflow_dispatch` CI is manual artifact-only; pure `core.beta_update_manifest` validator cannot download/execute. 12 new tests PASS; GitHub repo is PRIVATE and no Release exists |
| QA-33 | Beta EXE build, checksum and tester delivery | PENDING | **Private CI build and frozen smoke PASS** in run `39137133293`; pending owner downloaded EXE hash verification and clean Windows tester acceptance. See `docs/evidence/BETA_PRIVATE_GITHUB_ACTIONS_BUILD_PASS_2026-10-18.md` |
| QA-34 | Public GitHub binary-only Releases repository | PASS | Created `Hadeverl4/AutoPost-Pro-Releases` PUBLIC, default `main`, README + `update/schema.json` and `update/beta.json` with `published:false`. No actual release asset yet |
| QA-35 | Manual Beta update checker | PASS (automated only) | Pinned public HTTPS URL, strict schema/version/redirect/hash, bounded manifest, no network when source mode, button shown only on frozen Beta; 23 focused and 254 full tests PASS. Frozen UI check pending |
| QA-36 | First vetted EXE Release public | PENDING | Private EXE artifact is built and available, but no QA-approved public GitHub Release exists. Owner must check clean-machine usage, security/SmartScreen and approve public publication |
| QA-37 | GitHub Actions private Windows Beta CI build | PASS (frozen smoke) | Owner approved manual CI. `master` registered only workflow (commit `34884e3`), build source `8482c0b`, run `39137133293` SUCCESS, **254 Windows tests PASS**, PyInstaller PASS, frozen HTTP smoke PASS, private artifact ID `12139877572` and CI SHA256 `32c8132fc9d24c55b1902ec65e3b20d57b466cc16cac1e193341f0333d6a6105`. Owner clean-machine testing still pending |
| QA-38 | Native WebView2 shell (giữ nguyên HTML/CSS/JS) | PASS (mocked/source) | `desktop_native.py` + Native Beta spec separate, singleton mutex, dynamic loopback port, managed shutdown, 403 write blocker and disabled default PostgreSQL; ten Native lifecycle/security tests PASS, full 264 PASS. No real Windows GUI has been launched |
| QA-39 | Private Windows CI build Native Beta | PASS (frozen smoke only) | Hardened source `e66d874`, CI run `39142838634` SUCCESS, **264/264** Windows regression, PyInstaller and non-GUI frozen smoke PASS; private artifact `12141344687`, EXE SHA256 `98fed98b9267b1bc28ac7050a92d9b60a7451a4ce005268b003cadbbaef578fd`. Supersedes prior `39140585663` artifact. See `docs/evidence/NATIVE_BETA_HARDENED_GITHUB_ACTIONS_PASS_2026-10-18.md` |
| QA-40 | Native window GUI clean-machine acceptance | PENDING | Owner reported Native beta.2 window works, but clean-machine acceptance with OS/version/hash/navigation/close/no-impact evidence is not fully verified. Do not equate basic launch to completed release acceptance |
| QA-41 | Native GUI basic launch confirmation by owner | PASS (owner report) | Owner said Native beta.2 `hoạt động ổn rồi` on Windows. Limited to user-reported basic window operation; not independent CI/GUI automation |
| QA-42 | Safe in-app Native shutdown JS bridge | PASS (automated source) | New `NativeWindowBridge.request_close` only closes its attached WebView2 window; existing Tắt tool button uses bridge without enabling POST writes and keeps legacy browser behavior. Native mocked and JS source contract tests PASS; full 266 PASS; real GUI retest pending |
| QA-43 | Native beta.3 frozen CI build and safe-close live QA | PASS (CI only) | GitHub Actions run `39146164810`, source `baff546`, 266 Windows tests PASS, PyInstaller/frozen smoke/upload artifact ID `12143313686` PASS; EXE SHA256 `f5acded0bd3d6ee703a886db7f10f42d5d8a5e769fbb883eab7c2ab5b9a4a69d`. **Actual click Tắt tool remains PENDING**; see `docs/evidence/NATIVE_BETA3_INAPP_CLOSE_PRIVATE_CI_PASS_2026-10-18.md` |

**Lưu ý:** Các dòng `[OK] PostgreSQL connection successful` xuất hiện bên trong unittest `test_database_setup` là **mock/test double**. Không được dùng làm live PostgreSQL PASS. `synthetic platform error`/HTTP 403/500/503 trong test log là fixture lỗi có chủ đích; full test suite vẫn PASS.

Ngoài các gate trên, `git diff --check` đã PASS và **migration head trong source** là `d91a7c5e4b20`. Hai kết quả này không thay thế việc xác minh revision trong PostgreSQL thực.

**Môi trường:** `google-auth` cảnh báo Python 3.9 đã hết vòng đời. Ghi nhận là technical debt; không nâng Python sát deadline mà không có regression/packaging validation.

**Cập nhật live HTTP 18/10:** 4 localhost GET requests were verified directly against the running app, with user-provided matching runtime output. Evidence: `docs/evidence/FINAL_QA_LIVE_HTTP_SMOKE_2026-10-18.md`. Browser UI interactions and persistent DB golden path remain PENDING/BLOCKED; do not treat HTTP 200 as proof of JavaScript rendering or real Login/RBAC.

## 3. Kế hoạch thực thi và tiêu chí PASS

### Gate A — Automated source QA (PASS baseline, chạy lại trước RC/final)

Chạy ở repo root, `.venv` hiện hành:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m compileall -q core engines main.py tests tools migrations
.\.venv\Scripts\python.exe -m pip check
node --check web\script.js
node --check web\support_portal.js
node --check web\admin_portal.js
.\.venv\Scripts\python.exe -c "import main; print('IMPORT_OK')"
git diff --check
```

**PASS:** 0 failed/errors, exit 0 cho mọi command, log gắn commit. **Release blocker:** regression fail, import/compile fail, dependency conflict.

### Gate B — PostgreSQL thật (QA migration PASS)

1. Kiểm tra PostgreSQL Server đã chạy, đúng port/user/database — **không cài hệ thống, không reset mật khẩu, không sửa database đang có bằng automation**.
2. Chạy read-only `tools/database_setup.py --check`; cần kết nối OK và current migration head.
3. Nếu cần test migration, xin xác nhận để tạo **database test riêng**, có tên/credentials riêng. Không chạy `upgrade head` trên DB dữ liệu thật khi chưa đồng ý.
4. Kiểm thử CRUD và transaction trên DB test; không commit credentials, không đưa URL có password vào evidence.

**Hiện tại:** PostgreSQL 18 QA connection/owner + 5 Alembic upgrades to `d91a7c5e4b20` PASS, 21 public objects; localhost:8001 Guest HTTP smoke PASS. USER ticket persistence được owner xác nhận. Auth/RBAC/CSKH hai chiều trên tài khoản thật vẫn PENDING; không coi migration PASS là toàn bộ API E2E PASS.

### Gate C — Clean-start HTTP / demo API (PARTIAL PASS, E2E PENDING)

Tại test DB hoặc QA config cô lập:

```text
Start app -> /api/runtime-info, /, /login
-> Login/RBAC -> Import Excel -> ContentVersion
-> AI stub hoặc approved run -> quality -> Review/Approve
-> Schedule -> PublishTask (controlled/assisted only)
-> Monitoring: attempts/errors/recovery evidence
```

**PASS:** status/persistence/ownership đúng kỳ vọng, không phát sinh publish ngoài ý muốn. Cấm coi `PUBLISHED` của controlled stub là bài đã được đăng thật.

### Gate D — QA EXE/frozen build (PENDING hiện tại)

Có script `Build_Test_EXE.bat` và `AutoPost_Pro_Test.spec`, build venv hiện diện. Tuy nhiên script có thao tác `rmdir /s /q build\test` và `dist\test`, cũng như smoke có quyền dừng **process do chính nó tạo ra**. **Không tự chạy pipeline build khi chưa review đường dẫn / phạm vi dọn build và đồng ý cho thao tác**.

Khi được duyệt:
- Build từ commit feature-frozen mới nhất.
- Verify frozen import/resources, HTTP `/api/runtime-info`, dashboard, `/login` tại data dir test độc lập.
- Hash SHA-256, bytes, filename có Git SHA; giữ nguyên artifact và log.
- Thử trên cấu hình QA/máy thử; không dùng browser profile người dùng thật.

**PASS:** cả 6 gate build + không còn process treo; hash xác nhận được. **Không đánh PASS chỉ từ binary cũ.**

### Gate E — Demo path + recovery (PENDING)

Checklist thực hành: Login → Import → Generate → Quality → Review → Approve → Schedule → controlled/Assisted state → Monitoring; thêm nhánh lỗi network/retry, expired-auth, CAPTCHA/2FA `USER_ACTION_REQUIRED`, selector mismatch; ghi screenshot/video với dữ liệu demo không nhạy cảm.

**PASS:** không lỗi P0/P1, trạng thái được lưu và hiển thị đúng, mọi external publish vẫn OFF. Browser live / platform post chỉ tiến hành khi được cấp phép riêng.

### Gate F — Evaluation + report evidence (PENDING)

- Chọn 12 sample đại diện, review với chủ project; chưa mặc định lấy Excel hiện có làm approved dataset.
- Freeze `dataset v1` + hash; đo manual trước khi đọc AI result.
- Run mọi sample, giữ cả failed rows, map `sample_id -> AIRequest.id`.
- Export metrics từ persistent DB, không tạo giá trị giả.
- Export timed manual-vs-system trên **cùng sample set**.
- Sử dụng bảng `docs/evidence/week11_metric_table.csv` để phân biệt `CONTROLLED_MEASURED` / `NOT_MEASURED`.

**PASS:** dataset frozen/approved, full coverage, metric có thể audit, report results có chú thích phương pháp/giới hạn.

## 4. Điều kiện tuyên bố AutoPost Pro KLCN v1.0 DONE

Phải có:
- Automated source QA PASS tại final commit;
- PostgreSQL real integration PASS **hoặc** giới hạn được chấp thuận rõ trong báo cáo (không gọi là đã kiểm thử);
- QA build khớp final commit, frozen smoke PASS;
- demo path + backup demo đã rehearsal;
- evaluation measured results hoặc báo cáo trung thực phần chưa đo;
- tài liệu báo cáo/slide/evidence khớp implementation và không phóng đại Official API/Redis-Celery/real publish.

**Không thể cam kết 10/10 rubric chỉ bằng automated test.** Điểm cuối phụ thuộc yêu cầu GVHD, báo cáo và bảo vệ.

## 5. Timeline đến hạn 03/11/2026

| Thời điểm | Ưu tiên | Deliverable |
|---|---|---|
| **18–20/10** | Baseline QA + gỡ blocker PostgreSQL, xác nhận dataset candidate | QA tracker + DB check + danh sách candidate để duyệt |
| **21–24/10** | Fresh DB/API smoke, frozen dataset, bắt đầu experiment | DB evidence + dataset SHA-256 + run map |
| **25–28/10** | Measured metrics, lỗi blocker, QA RC EXE | AI/manual metrics + RC hash + demo screenshots |
| **29–31/10** | Final QA/frozen smoke, report/slide/backup demo | Release candidate + final report evidence |
| **01–02/11** | Rehearsal và chốt submission | Golden path + backup demo + defense Q&A |
| **03/11** | Hạn đề cương | Nộp theo yêu cầu chính thức của GVHD |

Nếu không đủ điều kiện làm live, **không tự bật publishing** để chạy cho đủ checklist. Chuyển sang controlled/Assisted và trình bày giới hạn đúng sự thật.

## 6. Cách cập nhật để chủ project theo dõi

- **Bảng trạng thái gọn:** `docs/FINAL_QA_TRACKER.csv` (mở trực tiếp bằng Excel).
- **Test plan + pass criteria:** tài liệu này.
- **Baseline 18/10:** `docs/evidence/FINAL_QA_BASELINE_2026-10-18.md`.
- **Handoff kỹ thuật liên phiên:** `docs/HANDOFF_CHECKPOINT_KLCN_2026-09-20.md`, checkpoint #49 trở đi.

Sau mỗi batch: đổi đúng dòng trạng thái, ghi commit/ngày/lệnh/evidence/blocker/next step; không ghi PASS cho việc chỉ mới lên kế hoạch. Mỗi lần thay đổi nguồn/code/tooling cần full hoặc focused regression phù hợp, cập nhật handoff và push branch khi có quyền.
