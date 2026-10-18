# AutoPost Pro Beta — CI packaging and update preparation (18/10/2026)

## Decision and evidence level

Owner approved **preparing** a desktop Beta EXE + GitHub distribution/update path for group testers. This checkpoint changes source / docs / workflow only. **No local EXE build, GitHub Release, distribution, auto-update installation, migration, or QA account changes were authorized or performed.**

Repository `Hadeverl4/AutoPost-Pro` is **PRIVATE** (source, branch `klcn-refactor`, default `master`). A separate **PUBLIC** binary-only repository `https://github.com/Hadeverl4/AutoPost-Pro-Releases` has now been created (default `main`). It currently has no GitHub Release. Public Beta manifest `update/beta.json` exists with `published: false`. See `docs/PUBLIC_RELEASE_CHANNEL_2026-10-18.md`.

## Phase 1 — Internal Beta artifact

New components:
- `AutoPost_Pro_Beta.spec`: separate one-file console EXE using web resources and dependency hooks. Does not include developer workbook, browser profile, actual .env, or logs.
- `tools/beta_release_guard.py`: **read-only**, fail-closed preflight checks Beta version, spec sources and SHA-256 of approved empty Excel template. Does not read private .env or modify anything.
- `.github/workflows/beta-windows.yml`: **workflow_dispatch only**, manual phrase `PREPARE_QA_BETA`, only from `klcn-refactor`. Uses Windows ephemeral runner, locked dependencies, unittest, PyInstaller, isolated HTTP frozen smoke and SHA-256; uploads **private Actions artifact**, NOT a Release. No push/tag trigger. Retains artifact seven days. A failed safety check stops before package build.
- `packaging/danh_sach_video.xlsx` has now been **copied locally from the owner-provided checksum-approved blank sheet**, without overwriting the original file. It must have SHA256:
  `578b6d39b4c50b14f5f65b5e8da8570c73fadc7d16f143ea9fe562f5e03a6733`
  This workbook was independently generated with header row `File Video` / `Kịch bản`, zero video entries. **Do not copy root `danh_sach_video.xlsx`**, which is a tracked developer working spreadsheet of unknown sensitivity. Do not substitute another sheet or change checksum without security review.
- The read-only source safety guard is **PASS** because the blank workbook checksum and bundled Beta version marker match. Owner-approved private Windows CI **subsequently built** the EXE successfully with frozen HTTP smoke PASS. This **does not establish clean-machine tester acceptance or authorize public release**. Do not use the legacy `Build_EXE.bat`.

Preflight (read-only):
```powershell
cd 'C:\Users\jony\Documents\Automation Project'
.\.venv\Scripts\python.exe -m tools.beta_release_guard --version 0.1.0-beta.1
```

**Registration and first private CI build completed with owner approval.** The workflow was registered on default `master` as a standalone workflow file commit `34884e393aeaa72e4ca3985ce2da0229c0ff0f4a`, without merging unrelated application code. The owner-approved manual run selected `klcn-refactor` source `8482c0b`, version `0.1.0-beta.1` and acknowledgement `PREPARE_QA_BETA`. GitHub Actions run `39137133293` **SUCCESS**, generated EXE with SHA256 `32c8132fc9d24c55b1902ec65e3b20d57b466cc16cac1e193341f0333d6a6105` and uploaded **private ZIP artifact ID `12139877572`** (expires 25/10/2026). Evidence: `docs/evidence/BETA_PRIVATE_GITHUB_ACTIONS_BUILD_PASS_2026-10-18.md`. This **did not publish a GitHub Release**, notify testers, download or install on owner machine.

Local build `Build_Test_EXE.bat` **must not be executed without separate owner review/approval**: it recursively clears `build\test`, `dist\test`, and temporary smoke data and may terminate its own smoke child. It also packages the *working* `danh_sach_video.xlsx`, making it inappropriate for public beta distribution.

## Phase 2 — Release updates (design / pure validator only)

`core/beta_update_manifest.py` implements the **offline metadata validator** for the public release repo. `core/beta_update_router.py` adds a separate **on-demand HTTPS lookup** of the fixed manifest, with response-size limit, redirect validation and no account token; `web/beta_updates.js` exposes the check button **only in frozen Beta EXE**. A click may retrieve update metadata, then open the official Release page; nothing downloads/executes/installs/replaces binaries automatically. The bundled `packaging/beta_version.json` distinguishes Beta release version from legacy backend/UI version.

Before actual update UI/installer:
1. **Public release repository created:** downloads will be anonymous after a real EXE is published. The app never embeds GitHub PAT or plaintext credentials; source repo remains private.
2. **User-initiated check and packaged Beta version implemented:** backend version `2.7` and frontend badge `v3.2` are separate legacy values and must not be confused with bundled `0.1.0-beta.1`.
3. Verify strong HTTPS origin, SHA-256 and ideally code signing; downloads land in a staging area, with no executable auto-run. Request user consent before replacing anything, prefer separate updater after process exit with backup/rollback.
4. Never overwrite `%LOCALAPPDATA%\AutoPostPro` user data, `.env`, Excel contents, platform browser profiles or cookies. Reject downgrade and immutable installed build paths.
5. Publish only after Windows clean-machine smoke, malware scan / publisher certificate evaluation and real tester approval.

## Phase 3 — Support Center for distributed testers

Current `autopost_klcn_qa` is on the developer machine and localhost:8001 only; distributed EXE instances cannot reach it. For multi-machine ticketing, choose separately managed authenticated HTTPS backend, dedicated test database and TLS/authorization. No direct external access to QA PostgreSQL or developer localhost should be enabled. Optional feedback UI must ask consent before uploading logs and redact credentials/cookies/tokens. Exact deployment remains **PENDING**.

## Tester restrictions and smoke acceptance

- Phase-1 beta is for **local desktop compatibility/basic UI and frozen resource tests**, not proof that full PostgreSQL/RBAC/AI/cloud publishing works.
- Chrome compatible with Playwright remains needed for browser-automation paths; no guarantee on machines without browser resources.
- Do not press legacy `Tiến hành Bắt đầu Lên Lịch Toàn Bộ`, `Đăng nhập Kênh`, Telegram send or live platform publishing in uncontrolled tester sessions: legacy Smart Batch may bypass publishing flags.
- For controlled testing, avoid real platform credentials, do not share .env, video/private workbooks or session profiles.
- Require evidence: Git SHA, beta version, EXE SHA256, frozen HTTP smoke, test machine Windows version, browser version, data isolation and screenshot of a safe UI flow.
- Owner checks EXE on a separate clean Windows tester profile before announcing Beta readiness.

## Follow-up decision gates

- [x] Owner-provided approved empty Beta workbook SHA256 confirmed and committed at `packaging/danh_sach_video.xlsx` (root workbook untouched).
- [x] Owner approved registering `.github/workflows/beta-windows.yml` on default `master` as single workflow file without merging unrelated code.
- [x] Owner approved manual private Windows CI artifact build; CI completed successfully, with hash logged and private artifact available.
- [ ] Validate built binary in an isolated tester machine, including non-privileged installation/startup and local data persistence.
- [x] Use a separate PUBLIC GitHub Release repository with pinned update manifest and no personal access token inside EXE.
- [x] Implement interactive, **metadata-only** update checker with manual link to official Release.
- [ ] Implement actual download/installer/rollback only after separate owner approval and code signing strategy.
- [ ] Deploy shared CSKH backend only after defining auth, privacy and secure internet access.

**Status: PRIVATE CI BUILD PASS, PUBLIC RELEASE PENDING.** Verified frozen CI smoke and SHA256 generation; owner/tester clean-machine acceptance, independent EXE hash check and explicit public release approval remain pending.
