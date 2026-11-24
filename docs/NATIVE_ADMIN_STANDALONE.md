# AutoPost Pro — Legacy standalone ADMIN window (superseded)

**Đã thay thế ngày 2026-10-29.** Không còn mở cửa sổ WebView2 thứ hai. Xem `docs/NATIVE_ADMIN_IN_WINDOW.md` để biết kiến trúc hiện tại, trong đó nút Quản trị chuyển toàn bộ màn hình trong cùng cửa sổ và bảo toàn trạng thái video. Các mô tả bên dưới chỉ là lịch sử của bản trước.

Updated: 2026-10-29
Status: implemented in Windows source and QA Native Preview. **Owner live WebView2 login/open confirmation pending.** Native EXE has not been rebuilt.

## Behavior
- The main AutoPost Pro window header account action shows the central role ADMIN / SUPPORT / USER once logged in. Before login or after logout it shows Đăng nhập / Hỗ trợ.
- Native ADMIN sees Quản trị on header and Mở quản trị within the account dialog.
- Clicking either opens a **separate OS-level WebView2 window** titled AutoPost Pro — Quản trị, loading the standalone HTML route /native-admin. The main video app remains open and its in-memory selections/tab state are not reloaded.
- Dedicated HTML/CSS/JS assets: web/native_admin_standalone.html, native_admin_standalone.css, native_admin_standalone.js, and shared native_admin_portal.js. This has an independently styled header/metrics/user and ticket management sections. Removed old ADMIN overlay from main web/index.html.
- The ADMIN window can view users and roles, change status/roles with explicit confirmation, create accounts by submitting form, view tickets and diagnostic context, reply, and set ticket status. No account/ticket writes happen just by opening it.
- Clicking Đóng quản trị · Về ứng dụng closes only the child window.
- Logout or beginning a different central login/registration closes any owned ADMIN window and invalidates the old view.

## Security
- The main NativeWindowBridge verifies a current central ADMIN role over HTTPS before opening the child.
- A separate NativeAdminWindowBridge exposes ONLY central-account ADMIN read/write, central support request, central status and close_admin_window. It does NOT expose request_close, open_video_folder, video or publishing APIs, nor login or password extraction.
- On each ADMIN request, existing Python methods verify the remote ADMIN session and the server enforces permissions. The child has no Local app RBAC authority.
- /native-admin serves only static HTML and scripts, no account data. It is 404 outside opt-in Native mode. When native_full Local authorization is enforced, the middleware permits only this HTML shell with Native+central enabled (no Local login required); privileged actions remain centralized.
- Page bootstrap checks fresh remote role. Direct browser access without pywebview is inert.
- JS uses textContent for data from the server; no raw HTML injection.

## Validation
- 62 relevant Python tests PASS (including new Native admin child window/route/permission tests, central auth, support, diagnostics, staging and Native).
- Separate-document Chromium fake bridge ADMIN UI PASS, SUPPORT/USER denied in launcher, Native login role button updates and logout resets it. Main video marker preserved.
- Native central login and Native support mock UI PASS; old Local account modal smoke PASS at 1440/900/390/320px.
- Added Native Full AuthEnforcementMiddleware route exception and targeted 11 tests PASS.
- No production EXE rebuilt, no real user/ticket modifications, no Ubuntu/Cloudflare service changes.

## Owner manual check
- Close old Native Preview and reopen tools/start_native_central_preview.bat.
- Sign in using ADMIN app password through one primary account form; observe top right account button reads ADMIN.
- Click Quản trị. Expect separate OS window with title AutoPost Pro — Quản trị and full-screen management page; the main app window should remain unchanged.
- View 3 migrated accounts, ticket metrics, and click Đóng quản trị · Về ứng dụng; confirm the video window is still present.
- Log out; button should revert to Đăng nhập / Hỗ trợ. SUPPORT/USER should show their roles but no Quản trị.
- Do not test account creation or change rights without authorizing writes.
