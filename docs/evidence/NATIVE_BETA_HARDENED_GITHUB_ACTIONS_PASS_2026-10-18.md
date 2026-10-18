# AutoPost Pro Native Beta 0.1.0-beta.2 — hardened CI build evidence

**Date:** 18 October 2026. **Evidence level:** private GitHub Actions Windows packaging + frozen resource smoke, **not** real Windows GUI acceptance.

## Identity

- Private source: `Hadeverl4/AutoPost-Pro`, branch `klcn-refactor`, source commit **`e66d874a0f932eaea497e877f417301b962bd051`**.
- Explicit native QA workflow: `.github/workflows/native-beta-windows.yml`, registered independently on source default `master` without merging application code.
- Run: https://github.com/Hadeverl4/AutoPost-Pro/actions/runs/39142838634, job **117720606002**; conclusion **success** (3m45s).
- Previous native artifact from run `39140585663`, source `13b42b9`, is **SUPERSEDED** because it predated DB/mutating API isolation. Do **not** download/use the old artifact to perform this round of testing.

## Runner results

- Approved empty workbook / Native spec / Beta version **preflight PASS**.
- Windows CI: **264/264 tests PASS** in 37.128 seconds.
- `AutoPost_Pro_Native_Beta.spec` PyInstaller frozen build **PASS**.
- `AUTOPOST_NATIVE_SMOKE_TEST=1` reports packaged FastAPI/frontend/WebView2 modules **PASS** and `frozen=True`. The smoke starts **neither** a real window nor a server or publishing worker.
- SHA-256 computed by runner **PASS**; private artifact uploaded **PASS**.
- Nonfatal GitHub Actions Node 20 deprecation warning; no job failures.

## Artifact provenance

- GitHub Actions artifact ID **12141344687**.
- Name: `AutoPost-Native-Beta-0.1.0-beta.2-e66d874a0f932eaea497e877f417301b962bd051`.
- Artifact ZIP size: **88,808,912 bytes**. This is **not** the EXE's uncompressed size.
- Expires **2026-10-25 16:01:35 UTC**.
- Frozen EXE file: `AutoPost_Pro_Native_Beta.exe`.
- **EXE SHA-256:** `98fed98b9267b1bc28ac7050a92d9b60a7451a4ce005268b003cadbbaef578fd`.
- `AutoPost_Pro_Native_Beta.exe.sha256.txt` is packaged alongside EXE in the private Actions artifact.
- Hash was verified in CI logs, **not independently rehashed on owner/tester machine**.

## Safety and limitations

The hardened `desktop_native.py` forces an unreachable `127.0.0.1:1` DB URL, turns off publish runtime/execution, skips authentication DB bootstrap, and `main.py` rejects mutating HTTP methods with **403** in native mode. This is a **UI-only QA preview**. No real accounts, CSKH workflow, AI generation, platform posting or scheduled publishing can be validated with this EXE.

The original interface HTML/CSS/JavaScript is unchanged. The legacy **Tắt tool** control issues a blocked POST request under the read-only restriction; **close the window using the Windows titlebar X** instead. Do not mark this control PASS until a subsequent safe Native close implementation is tested.

This build has **not** been launched with WebView2 GUI on a tester PC. A successful frozen smoke is not evidence of window rendering, titlebar behavior or production readiness. Public `Hadeverl4/AutoPost-Pro-Releases` still contains no published EXE/tag and the Beta manifest remains `published:false`.

## Next acceptance steps (owner action required)

1. Download artifact ZIP from the private Actions run with GitHub account access; extract to an isolated Windows 10/11 test folder/VM. Keep real `.env`, cookies, browser profiles and live Excel files out of the test folder.
2. Verify the extracted EXE's SHA-256 with `Get-FileHash .\\AutoPost_Pro_Native_Beta.exe -Algorithm SHA256`. Stop if mismatch.
3. Check Microsoft Edge WebView2 Runtime is installed; run the EXE in a disposable Windows profile and verify a dedicated `AutoPost Pro` window, unchanged dashboard, system titlebar/snap/resizing and no external Chrome/Edge browser tab.
4. Try theme switch, UI responsive layout, opening a second instance (should refuse while first is running), and closing via the titlebar X; confirm localhost QA at 8001 and legacy app at 8000 remain unaffected.
5. Do **not** enter real accounts, run batches/publishing, use Telegram or mutate tickets. Disabled buttons may show API 403 by design.
6. Record sanitized screenshot/observations and machine Windows/WebView2 versions. QA-40 remains PENDING until this is done.

**No installer, public binary release, auto-install update, PostgreSQL mutation or GUI test on owner's machine performed here.**
