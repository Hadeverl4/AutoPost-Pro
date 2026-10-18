# Verified Auth Account Controls UI Fix — 18/10/2026

Source code commit: 01140b1 (Fix guest account controls visibility). Test performed on source tree matching this commit; no database or social account operations.

## Changes

- web/style.css: `.account-actions [hidden] { display: none !important; }` prevents account buttons using inline-flex from overriding the HTML hidden attribute.
- web/script.js: on account-session request exception, reset portal, user chip and logout visibility as well as showing the login link.
- tests/test_support_ui_contract.py: new regression contract confirms HTML hidden defaults, CSS override and both Guest reset paths.

## Test results

- Focused tests: `python -m unittest tests.test_support_ui_contract tests.test_auth tests.test_support_center -v` => 25/25 PASS (27.405s).
- Full regression: `python -m unittest discover -s tests -v` => 197/197 PASS (98.399s).
- `compileall`, `pip check`, `node --check` for script/support_portal/admin_portal and `git diff --check`: PASS.
- Isolated temporary headless Chrome local-only guest mode at 127.0.0.1:8000/: login link visible, Support portal hidden, user chip hidden, Logout hidden; computed CSS for hidden controls `display=none` => PASS.
- Isolated headless Chrome synthetic mocked session USER (no DB, no login credentials): login link hidden; Hỗ trợ portal, QA USER chip, Logout visible => PASS.

## Limits

- Mock USER browser case validates only front-end role display; DOES NOT verify real PostgreSQL login, cookie signing, password hashing or ticket persistence.
- PostgreSQL remains unavailable at localhost:5432; full Auth/Support persistent E2E is BLOCKED.
- Browser UI is loaded from already running server; user should press Ctrl+Shift+R before taking the final screenshot to avoid cache.
- No production browser profiles, real platform accounts, Gemini generation, social publishing, DB schema or user .env were modified.

Status: QA-18 PASS (previously FAIL); QA-07/QA-08 still BLOCKED, QA-11 demo flow PENDING.
