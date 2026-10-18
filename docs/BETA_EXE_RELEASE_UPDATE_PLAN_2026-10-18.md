# AutoPost Pro Beta — CI packaging and update preparation (18/10/2026)

## Decision and evidence level

Owner approved **preparing** a desktop Beta EXE + GitHub distribution/update path for group testers. This checkpoint changes source / docs / workflow only. **No local EXE build, GitHub Release, distribution, auto-update installation, migration, or QA account changes were authorized or performed.**

Repository `Hadeverl4/AutoPost-Pro` is **PRIVATE** (checked through GitHub CLI, 18/10). It currently has no GitHub Release; branch `klcn-refactor` is the development branch; GitHub default branch is `master`.

## Phase 1 — Internal Beta artifact

New components:
- `AutoPost_Pro_Beta.spec`: separate one-file console EXE using web resources and dependency hooks. Does not include developer workbook, browser profile, actual .env, or logs.
- `tools/beta_release_guard.py`: **read-only**, fail-closed preflight checks Beta version, spec sources and SHA-256 of approved empty Excel template. Does not read private .env or modify anything.
- `.github/workflows/beta-windows.yml`: **workflow_dispatch only**, manual phrase `PREPARE_QA_BETA`, only from `klcn-refactor`. Uses Windows ephemeral runner, locked dependencies, unittest, PyInstaller, isolated HTTP frozen smoke and SHA-256; uploads **private Actions artifact**, NOT a Release. No push/tag trigger. Retains artifact seven days. A failed safety check stops before package build.
- `packaging/danh_sach_video.xlsx` is **REQUIRED BUT NOT YET IN REPO** until owner downloads the approved empty sheet and puts it there. It must have SHA256:
  `578b6d39b4c50b14f5f65b5e8da8570c73fadc7d16f143ea9fe562f5e03a6733`
  This workbook was independently generated with header row `File Video` / `Kịch bản`, zero video entries. **Do not copy root `danh_sach_video.xlsx`**, which is a tracked developer working spreadsheet of unknown sensitivity. Do not substitute another sheet or change checksum without security review.
- The release gate intentionally remains **BLOCKED** until that safe workbook exists in the repo, is verified and reviewed. Do not bypass the guard or use the legacy `Build_EXE.bat`.

Preflight (read-only):
```powershell
cd 'C:\Users\jony\Documents\Automation Project'
.\.venv\Scripts\python.exe -m tools.beta_release_guard --version 0.1.0-beta.1
```

After template is placed and committed, we must first obtain approval to register the manual workflow on the **default branch `master`** (GitHub `workflow_dispatch` requires the workflow file on the default branch). **Do not merge into `master` automatically.** Owner can then manually run GitHub repository Actions → **Prepare AutoPost Pro Beta (manual and private)** → select branch `klcn-refactor` → enter `0.1.0-beta.1` and `PREPARE_QA_BETA`. A successful run yields a private ZIP artifact (EXE + SHA256). This **does not publish a GitHub Release**, does not notify testers, and does not download/install on any tester device.

Local build `Build_Test_EXE.bat` **must not be executed without separate owner review/approval**: it recursively clears `build\test`, `dist\test`, and temporary smoke data and may terminate its own smoke child. It also packages the *working* `danh_sach_video.xlsx`, making it inappropriate for public beta distribution.

## Phase 2 — Release updates (design / pure validator only)

`core/beta_update_manifest.py` implements an **offline metadata-only validator** for a future beta manifest. It checks pinned GitHub Release path, beta version format, checksum, channel, downgrade prevention, and returns whether a newer release exists. It does not call the network, fetch credentials, download, run an EXE, modify local data, or claim an updater is active.

Before actual update UI/installer:
1. Choose distribution authentication: **private repo** requires GitHub collaborator login; never embed a PAT/token in EXE or distribute plaintext credentials. If using public Releases/manifest later, deliberate privacy/security approval is needed.
2. Add explicit user-initiated check (no silent network call) and version source aligned with frozen EXE (backend version `2.7` and frontend badge `v3.2` currently have different independent meanings). Use channel-specific semver.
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

- [ ] Owner obtains and places the verified empty Beta workbook at `packaging/danh_sach_video.xlsx` (never overwrites root workbook).
- [ ] Approve registering `.github/workflows/beta-windows.yml` on default branch `master` without merging unrelated unreviewed features.
- [ ] Approve a manual CI artifact build; confirm GitHub Actions permission and collaboration access.
- [ ] Validate built binary in an isolated tester machine, including non-privileged installation/startup and local data persistence.
- [ ] Decide GitHub collaborator-only distribution vs dedicated signed distribution endpoint for update manifest.
- [ ] Implement interactive update checker/downloader/rollback only with separate approval after release channel defined.
- [ ] Deploy shared CSKH backend only after defining auth, privacy and secure internet access.

**Status: PREPARED, NOT RELEASED.** The safe gate is intentionally BLOCKED because the template is not yet checked into the repo.
