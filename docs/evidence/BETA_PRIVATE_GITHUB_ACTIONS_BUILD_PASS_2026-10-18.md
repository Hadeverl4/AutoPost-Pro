# Windows GitHub Actions Beta EXE — first successful private artifact (18/10/2026)

**Classification:** Verified GitHub Actions build and frozen HTTP smoke PASS. **Not** evidence of installation on an independent tester Windows machine, real platform publishing or CSKH multi-machine backend.

## GitHub execution identity

- Source repository (PRIVATE): `Hadeverl4/AutoPost-Pro`, target branch `klcn-refactor`, source SHA `8482c0bdd18d7853e2ffec3b672e7728e32df2a2`.
- Default `master` branch registered **only** `.github/workflows/beta-windows.yml`, content SHA verified against the development branch; workflow registration commit `34884e393aeaa72e4ca3985ce2da0229c0ff0f4a`. No source-branch merge.
- CI run: `https://github.com/Hadeverl4/AutoPost-Pro/actions/runs/39137133293`, workflow **Prepare AutoPost Pro Beta (manual and private)**, manually dispatched with `version=0.1.0-beta.1`, acknowledgement phrase. Run conclusion `success`.
- CI job ID `117703829958`, Windows Server 2022 ephemeral runner, total wall-clock time approximately **3m59s**.

## Verified CI checks

- `actions/checkout`, Python 3.9 setup and checksum-pinned approved empty workbook / bundled Beta-version guard **PASS**.
- Locked requirements + build dependencies installed and `pip check` **PASS**.
- Test suite on Windows CI: **254 tests, 36.925 s, OK**.
- PyInstaller `AutoPost_Pro_Beta.spec` Windows one-file EXE build **PASS**.
- Frozen HTTP smoke (isolated temporary data directory; `PUBLISH_RUNTIME_ENABLED=false`, `PUBLISH_EXECUTION_ENABLED=false`, `AUTH_ENFORCE=false`, random localhost port): `runtime-info OK`, dashboard HTML, persistent monitoring panel, login/register HTML, `frozen=True` **PASS**.
- CI runner wrote SHA-256 and uploaded private QA artifact **PASS**.
- GitHub warning: some Actions on Node.js 20 are being forced onto Node.js 24. This was **not** a job failure; update Actions versions separately after review.

## QA artifact provenance

- Artifact ID: `12139877572`.
- Artifact name: `AutoPost-Beta-0.1.0-beta.1-8482c0bdd18d7853e2ffec3b672e7728e32df2a2`.
- GitHub artifact archive bytes: **87,508,739** (archive size; **not** necessarily uncompressed EXE size).
- GitHub expiry: **2026-10-25 14:45:24 UTC**. Download from the GitHub Actions **Artifacts** section with authorized access to private source repository.
- EXE SHA-256 from CI log: `32c8132fc9d24c55b1902ec65e3b20d57b466cc16cac1e193341f0333d6a6105`.
- CI-generated checksum text file: `AutoPost_Pro_Beta.exe.sha256.txt` stored inside the artifact ZIP.
- This hash was logged by CI; **downloaded binary has not yet been independently rehashed on the owner/tester machine**.

## Release boundary

- Public release repository: `https://github.com/Hadeverl4/AutoPost-Pro-Releases` remains `PUBLIC` but has **NO EXE Release asset**, and `update/beta.json` is still `published: false`.
- No public release, tag, user notification, installation, auto-updater, source production DB mutation or local EXE build was executed.
- Clean-machine user acceptance and unauthorized-data leakage review remain **PENDING**; signing and SmartScreen checks need separate owner decision.
- Earlier QA-33 includes tester delivery, so it remains **PENDING**. QA-37 tracks the **successful private CI build only**.

## Next safe owner-led Windows test

1. Owner downloads GitHub Actions artifact ZIP directly from the CI run (GitHub login required); do not run untrusted external download scripts.
2. Extract to a separate test folder with no real browser profiles, videos or private `.env`.
3. Verify SHA256 of **the extracted EXE** using `Get-FileHash .\AutoPost_Pro_Beta.exe -Algorithm SHA256` and compare to CI value above. Stop if mismatched.
4. Evaluate antivirus/SmartScreen, startup, dashboard, Beta check-update button, persistence isolation, port conflict behavior and safe shutdown on a clean Windows test profile or VM. DO NOT log in to live social accounts, trigger publishing/Smart Batch, or send Telegram tests.
5. Report PASS/FAIL and screenshot with sensitive data redacted; owner then chooses whether to publish a controlled public Beta Release.

**No assumptions of full product portability: CSKH login/ticket persistence still needs a separate hosted backend, and browser automation requires Chrome/authorized browser resources.**
