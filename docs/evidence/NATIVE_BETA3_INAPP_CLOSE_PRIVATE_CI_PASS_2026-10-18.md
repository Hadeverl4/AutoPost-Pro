# AutoPost Pro Native Beta.3 — safe window-close private Windows CI

**Date:** 2026-10-18. **Scope:** isolated GitHub Windows CI, not clean-machine interactive GUI test.

- Source repository: PRIVATE `Hadeverl4/AutoPost-Pro`; branch `klcn-refactor`.
- Source commit: `baff5465d3df16a66c299c3243247f9c72ccbcb8`.
- Run: https://github.com/Hadeverl4/AutoPost-Pro/actions/runs/39146164810; job ID `117730330287`; conclusion **success**, approximately **4m07s**.
- Native Beta version `0.1.0-beta.3`.
- Approved empty sample workbook/version Native preflight **PASS**.
- Windows CI regression: **266 tests PASS in 36.152 seconds**.
- PyInstaller `AutoPost_Pro_Native_Beta.spec`: **PASS**.
- Frozen module/resource smoke for FastAPI/frontend/pywebview, **without GUI/server/publishing**: **PASS**.
- SHA-256 generated and private artifact uploaded **PASS**.

## Private artifact

- Artifact ID `12143313686`.
- Artifact name `AutoPost-Native-Beta-0.1.0-beta.3-baff5465d3df16a66c299c3243247f9c72ccbcb8`.
- Artifact ZIP size **88,809,556 bytes** (ZIP, not uncompressed EXE).
- Expiry **2026-10-25 16:45:41 UTC**.
- EXE filename `AutoPost_Pro_Native_Beta.exe`.
- **EXE SHA-256** `f5acded0bd3d6ee703a886db7f10f42d5d8a5e769fbb883eab7c2ab5b9a4a69d`.
- `AutoPost_Pro_Native_Beta.exe.sha256.txt` is included in artifact.
- The SHA-256 is runner-computed. Owner has not yet independently downloaded and rehashed this exact EXE.

## Change under test

Owner previously confirmed basic window operation for hardened Beta.2. Beta.3 preserves the existing frontend UI but changes the **Tắt tool** confirmation flow to call pywebview `js_api.request_close()` for the owned window. The Native read-only HTTP firewall still rejects `POST /api/shutdown-app` and all other write requests. The pywebview bridge exposes only one public method. In normal browser mode the existing route remains available. Mocked tests cover the bridge lifecycle, no process-kill invocation and read-only POST rejection.

**The close button has NOT yet been clicked in a real Windows Native Beta.3 window.** A frozen smoke is not a GUI test; QA-40 broader acceptance and beta.3 close button user test remain PENDING.

## Required next step

1. Owner downloads the **Beta.3 artifact** from the private GitHub Actions run and extracts it in an isolated Windows profile/VM. Do not use an older Native ZIP or copy any private .env/browser profiles.
2. Independently compute EXE hash with `Get-FileHash .\\AutoPost_Pro_Native_Beta.exe -Algorithm SHA256`; refuse to run on mismatch.
3. Open Native EXE with WebView2 Runtime installed; click **Tắt tool** and confirm. It should close **only** the owned Native window and backend. Reopen the EXE and close with Windows titlebar X. Check other 8000/8001 processes remain unaffected.
4. Do not submit social credentials, run Smart Batch, publish, send Telegram or mutate tickets: Native Beta is an intentionally read-only UI preview.
5. Report PASS/FAIL and sanitized screenshot or error. If unable to close, the titlebar X remains the supported fallback.

No production/QA DB writes, local process termination, public GitHub Release or silent updater action occurred in this CI run. No approved branded application .ico resource exists yet in repo; do not invent icon artwork.
