# AutoPost Pro Native Desktop Shell (Windows) — QA decision, 18/10/2026

## User decision and scope

Owner confirmed **keep AutoPost Pro HTML/CSS/JavaScript interface unchanged**, with a real desktop window instead of an external Chrome/Edge tab. We selected **pywebview 6.2.1 + Microsoft Edge WebView2**. This is a **native window with embedded web rendering**, not a rewrite in WinUI 3 or native controls. Current FastAPI endpoints/business logic remain intact.

- Old browser EXE QA build `AutoPost_Pro_Beta.exe` v0.1.0-beta.1, source commit `8482c0b`, CI run `39137133293` remains available privately as a fallback. **Do not overwrite or withdraw** it.
- New entrypoint `desktop_native.py`, independent spec `AutoPost_Pro_Native_Beta.spec`, Windows executable `AutoPost_Pro_Native_Beta.exe`. The owner confirmed basic Native Beta **0.1.0-beta.2** window operation on Windows. Subsequent **0.1.0-beta.3** adds a safe in-app close bridge; its private Windows CI build is **PASS** from commit `baff546` (run `39146164810`), but interactive close remains unverified.
- `requirements-native.txt` pins `pywebview==6.2.1` for Python 3.9 Windows; native EXE requires **Microsoft Edge WebView2 Runtime** installed on tester PC. Native window uses standard Windows caption/titlebar and min/max/close buttons. No changes to `web/index.html`, `web/style.css` or `web/script.js`.
- The native shell creates one **internal uvicorn FastAPI server on 127.0.0.1 with OS-selected port 0**, reads real bound socket, starts WebView2 pointing at local origin. Window runs on main GUI thread and backend on a dedicated daemon thread. On user close, the shell asks only its own server to shut down; it does not kill other Python processes.
- WebView2 local cookies/theme cache in `%LOCALAPPDATA%\\AutoPostPro\\webview` (or `AUTOPOST_DATA_DIR\\webview` when QA explicitly isolates the data root). Existing backend app data still under `%LOCALAPPDATA%\\AutoPostPro`; no migration or user data rewrite.
- A Windows named mutex scoped to the data directory prevents two Native windows sharing the same profile. Read-only localhost probes of ports 8000 and 8001 reject concurrent legacy instances **only if** they report the **same** application data root. No automatic closure of existing app/QA. An isolated QA data dir can be supplied without altering source.
- Native launch forces `AUTOPOST_DISABLE_BROWSER_OPEN=1`, `PUBLISH_RUNTIME_ENABLED=false`, `PUBLISH_EXECUTION_ENABLED=false` **before loading core.config**. No scheduled worker starts automatically. In hardened Beta.2 the HTTP 403 guard additionally prevents Smart Batch, browser-profile actions and all other mutating requests.
- **Safety hardening for beta.2:** Native preview also forces an unreachable loopback-only database URL at `127.0.0.1:1`, disables account enforcement for UI preview, and skips all database auth bootstrap at FastAPI startup. A Native-only middleware **rejects every non-read-only HTTP method** (POST/PUT/PATCH/DELETE) with HTTP 403. Therefore even if testers click Smart Batch, AI generation, channel login, Telegram test or support write actions, none will execute. These functions are intentionally unavailable in this first Native UX preview; full features must be re-enabled later only after isolated support/storage architecture and authorization QA. The legacy browser/QA app is unaffected.
- Native `/api/shutdown-app` still rejects POST (HTTP 403), preserving read-only safety. For **beta.3** the existing dashboard **Tắt tool** button uses the pywebview `js_api` bridge instead: after user confirmation, a single whitelisted `request_close()` call destroys only the owned window and the shell finally block shuts down its own Uvicorn server. This does **not** add an API endpoint, grant permission to post, call `taskkill` or change backend/database. Non-Native browser execution continues using the original POST route. The bridge is unit-tested but still needs a real frozen Native GUI test.
- No untrusted web pages are loaded as main window. HTTP API remains loopback only, and existing auth/CSKH constraints remain; service/data for multi-machine CSKH is still future work.

## Native build preparation — safe and separate

- `tools/native_release_guard.py` checks existing approved sample workbook SHA-256 plus both Beta and Native PyInstaller specs, version match and safe source declarations, fail closed.
- `.github/workflows/native-beta-windows.yml` is **manual-only**. It was registered on private source default branch `master` and run against hardened source commit `e66d874` as run `39142838634`: **264 Windows tests PASS, PyInstaller PASS, non-GUI frozen smoke PASS**, SHA256 recorded, private artifact `12141344687`. No public Release, GitHub manifest change, user update or upload of secrets. Earlier Native run `39140585663` is **superseded and must not be used**. See `docs/evidence/NATIVE_BETA_HARDENED_GITHUB_ACTIONS_PASS_2026-10-18.md`.
- Native EXE PyInstaller `console=False`, Windows system titlebar. Without WebView2 the launcher shows a generic user-facing error dialog; no silent fallback to external browser.
- The `AUTOPOST_NATIVE_SMOKE_TEST=1` path inspects packaged FastAPI/web/WebView modules without starting GUI/backend or changing publishing state.
- **Actual GUI run, taskbar icon polish, installer, SmartScreen/signature check, standalone support backend and binary auto-updater** remain separately gated and unverified. Windows CI frozen import smoke is not a clean machine Native UI test.

## Tester acceptance (after a vetted private CI artifact exists)

1. Use an isolated Windows 10/11 user profile or VM with WebView2 Runtime. Do not stop localhost 8000/8001 or modify developer PostgreSQL.
2. Extract private EXE artifact to a new test folder, compare `Get-FileHash` output to CI-computed SHA256 before launching. Never copy private `.env`, session profiles or live Excel into tester folder.
3. Run Native Beta. Confirm dedicated window with Windows min/max/close; no Chrome/Edge browser launched, same Dashboard visual layout and workflows, responsive resizing, live runtime status.
4. Check page navigation, theme persistence and WebView2 window sizing. Account login, ticket mutation, AI generation and publishing are **intentionally disabled by Native Beta read-only middleware**; do not evaluate them as functioning Native features.
5. On **beta.3**, test **Tắt tool → xác nhận** and verify only the Native preview and its local backend exit. Separately retest titlebar X, and verify QA localhost:8001 and any other process remain untouched. On earlier **beta.2**, only X is supported because the POST is deliberately rejected with HTTP 403.
6. Run second EXE instance to verify single-instance protection. With existing app using **same data root**, verify it refuses safe concurrent access. Record any WebView2 missing runtime error.
7. Verify Beta update check shows no published version while public `update/beta.json` is `published:false`. POST tests should return HTTP 403 without side effects. Do not enter real platform credentials or send live messages.
8. Mark GUI acceptance PASS only with user-provided screenshots/logs redacted; do not publish public GitHub Release until approved.

## Evidence levels

**SOURCE/MOCKED lifecycle checks** and **Windows CI PyInstaller/frozen resource smoke** PASS for both hardened beta.2 commit `e66d874` and beta.3 `baff546`. Owner reported basic beta.2 window operation; this is **owner-reported GUI launch evidence**, not clean-machine acceptance for all features. In-app close for beta.3 is source-tested and CI-packaged but still needs real owner confirmation. Taskbar branding is pending because no approved AutoPost Pro `.ico` logo asset is in this repository.
