# Owner Preflight & PostgreSQL Evidence — 18/10/2026

Source: user-provided PowerShell transcript during current QA session; project read-only confirmation. No screenshot of started app was provided.

## Verified by owner transcript

- Windows `Get-Service -Name 'postgresql*'` returned no entries.
- `Get-NetTCPConnection -LocalPort 5432 -State Listen` returned no listener.
- `.venv\Scripts\python.exe tools\database_setup.py --check`: PostgreSQL URL redacted password; target `127.0.0.1:5432/autopost_pro`; `psycopg.errors.ConnectionTimeout`.
- `$env:AUTOPOST_START_CHECK_ONLY='1'; cmd /c Start_AutoPost.bat`: reported Python 3.9.13, Chrome path found, two browser profiles found, DB-backed startup features disabled, publishing runtime OFF, real publish OFF; `[OK] Core environment is ready` and `[OK] Start preflight thanh cong`. Server was NOT launched (check-only).
- User removed only temporary environment variable `AUTOPOST_START_CHECK_ONLY` afterward.

## Read-only local project confirmation

- Default .env flags read by project parser (no secrets output): `AUTH_ENFORCE=false`, `PUBLISH_RUNTIME_ENABLED=false`, `PUBLISH_EXECUTION_ENABLED=false`; `GUEST_TOOL_ACCESS_ENABLED` not explicitly present.
- The conventional directories `C:\Program Files\PostgreSQL`, `C:\PostgreSQL`, `C:\Program Files\Docker\Docker`, `C:\Program Files\pgAdmin 4` were not found in a non-mutating presence check. This is not proof that PostgreSQL is not installed elsewhere.
- `Start_AutoPost.bat` has a check-only branch, which exits before running main.py.
- `main.py` default local address is `http://127.0.0.1:8000/`; read-only endpoint is `/api/runtime-info`.
- `web/script.js` legacy `Quét lại` GETs `/api/videos`. Legacy `btn-start-batch` has an active POST/event path and must not be triggered in no-live smoke tests.

## Accurate QA labels

- **PASS (owner-reported):** compatibility START preflight-only, Python/Chrome presence, legacy compatibility safety flag report.
- **BLOCKED:** live PostgreSQL connection + PostgreSQL-dependent KLCN persistence integration.
- **PENDING:** HTTP runtime-info, actual UI render, video scanning test, actual AI call, persistent KLCN golden path, EXE final frozen smoke.
- Profile folder presence is NOT proof of a valid authenticated platform session.
- No social network posting, browser automation, Gemini call, database mutation, migration, installer or Windows service start happened.

## Next safe action

Owner manually starts `Start_AutoPost.bat` with normal mode; verifies dashboard at `http://127.0.0.1:8000/` and read-only `/api/runtime-info` in another terminal; reports whether the view and `Quét lại` work. Do not click Smart Batch or publishing controls. PostgreSQL installation/QA DB provision only after explicit approval.
