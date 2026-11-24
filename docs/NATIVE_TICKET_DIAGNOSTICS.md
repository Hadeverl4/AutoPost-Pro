# AutoPost Pro — Gói chẩn đoán tự nguyện đính kèm ticket (Native QA)

Updated: 2026-10-29
Status: implemented in the Windows source/Native Preview, NOT rebuilt into an EXE. No live ticket has been created by the assistant.

## User experience
1. Sign in using the unified AutoPost Pro Native login, then open Hỗ trợ/CSKH.
2. Expand "+ Gửi yêu cầu hỗ trợ".
3. The **Gửi kèm thông tin chẩn đoán ứng dụng** checkbox is checked by default and explicitly discloses the scope. The application prepares an in-memory snapshot locally, not an upload.
4. "Xem trước dữ liệu đính kèm" displays the exact allowed JSON snapshot. The user can uncheck to submit only the typed ticket.
5. On the user's click "Gửi ticket", Native passes a single-use, 10-minute, account-bound opaque snapshot token to Python. The Python bridge attaches the corresponding JSON to the pre-existing `diagnostic_context` field of POST /api/support/tickets over authenticated HTTPS.
6. Ticket details include a "Thông tin chẩn đoán ứng dụng được người dùng gửi" expandable viewer for the ticket's authorized user and support staff. The existing portal already supports displaying `diagnostic_context`.

## Strict payload allowlist (schema `autopost.native-diagnostics.v1`)
- Snapshot UTC timestamp (not activity history).
- Application: AutoPost Pro, the UI version (3.2 currently), Native vs Native Full mode, packaged EXE boolean, Python major/minor.
- Host environment, **generalized**: OS family, Windows major kernel release (not full build), 32/64-bit architecture, coarse CPU-count band, coarse memory usage of the AutoPost Python process if psutil is available.
- Boolean **configuration** flags for publishing worker, publishing execution, centralized login and preview mode. These are not exhaustive runtime health probes.
- Up to five recent **uncaught frontend error categories**: allowlisted error class, coarse classification (network, timeout, authorization, rate limiting, missing element or other), and an allowlisted JavaScript module name.
- Catch-and-handle errors, native Playwright/browser/profile issues and backend exceptions do not always generate frontend events; this v1 diagnostic is **not** complete crash reporting.

## Excluded by design
- Passwords, OTPs, cookies, authorization headers, API/Cloudflare tokens.
- Hostname, account OS username, device ID, serial, MAC/IP addresses, precise location, absolute paths, browser profiles, command lines, other process names or machine inventory.
- Full exception messages/stack traces, raw log contents, screenshots, uploaded video, video thumbnails, prompts, social account information, raw spreadsheets/credentials.
- No persistent local diagnostic history, background monitoring, or periodic uploads.

## Security / scope
- Only the owner's explicit ticket submission causes a write. Preview itself never uploads.
- A Native Bridge validates central session, role, preview token expiry, and user ID. The server separately enforces ticket auth and visibility. Token is used once, cleared on logout or session switch.
- A user can turn off diagnostics; in that case only ticket subject/category/priority/description are sent.
- No server database migration is needed; FastAPI already accepts `diagnostic_context` and stores it with ticket data. This has the **same retention lifecycle as the ticket**, and no new automatic deletion policy has been added.
- No service or Cloudflare change performed.

## Validation
- 57 targeted Python unit/integration tests PASS; Native support role mocked Chromium smoke PASS including attaching, opt-out and viewing diagnostics; Native ADMIN UI smoke PASS; old Local modal smoke PASS for 1440, 900, 390, 320 px.
- No real USER/SUPPORT tickets or databases modified during QA tests.
