# AutoPost Pro — Live Compatibility HTTP Smoke (18/10/2026)

## Source and scope

- User shared PowerShell Invoke-RestMethod `/api/runtime-info`: `success=True`, `app_version=2.7`, `launch_mode=bat`, runtime_token of the live 18/10 local process.
- Assistant independently verified via **read-only localhost HTTP GET** against currently running AutoPost Pro on Windows connected local coder.
- Git branch `klcn-refactor`; HEAD before writing documentation `e7265dd` (runtime code matches automated baseline `a7f6b6b`; intervening commits were documentation only).
- No server launch/terminate, file upload, database writes, browser automation, AI generation, token/platform login, social publishing, or settings changes were performed.

## Observed results

| Endpoint | Outcome | Meaning |
|---|---|---|
| `GET http://127.0.0.1:8000/api/runtime-info` | PASS; `success=True`; `app_version=2.7`; `launch_mode=bat` | Live FastAPI process responds |
| `GET http://127.0.0.1:8000/` | HTTP 200; HTML contains `publishing-health-panel` marker | Dashboard HTML is served; not proof of JS render |
| `GET http://127.0.0.1:8000/login` | HTTP 200 | Login HTML page served; does not verify auth/session |
| `GET http://127.0.0.1:8000/api/videos` | 200; `videos` collection found; count=10 | Backend reads existing video entries; not proof all 10 render in browser |

## Boundaries / missing evidence

- UI/browser rendering, `Quét lại` manual action, Settings interaction, JavaScript console, responsive layout: **PENDING** until owner's screenshot or observation.
- Persistent KLCN Auth/RBAC, AIRequest, ContentVersion, scheduling/monitoring: **BLOCKED** while PostgreSQL at localhost:5432 remains unavailable.
- Do **not** press legacy `Tiến hành Bắt đầu Lên Lịch Toàn Bộ`; its handler may run real automation despite current persistent publish flag OFF.
- Real publishing, Gemini live evaluation and final-source QA EXE have not been run.

## Next user-visible check

Owner opens `http://127.0.0.1:8000/` in browser, checks dashboard/runtime stamp and list count, presses **Quét lại** (GET `/api/videos`) only, opens/closes Settings and optionally `/login`, then shares screenshot (with secrets hidden) and whether there are console errors.
