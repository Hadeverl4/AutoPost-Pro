# QA ADMIN login confirmed by owner; portal navigation issue reproduced by design review

Date: 2026-10-18; branch: klcn-refactor; isolated QA server localhost:8001.

## Owner-reported browser proof

- After isolated QA server restart, owner explicitly said **`đã vào được rồi`** when asked whether QA ADMIN logged in to the Developer/Admin interface. Owner then reported **cannot navigate back from ticket page to ADMIN page**.
- This is **owner-confirmed authenticated UI success** for QA-27, not assistant access to session cookies, protected private endpoint or personal ticket content.
- Assistant earlier independently checked HTTP 200 on QA `GET /api/runtime-info` and the updated support JS resource, but unauthenticated HTTP does not verify login.

## Navigation defect and safe fix

- Before change, `web/admin.html` links to `/staff/support`, but `web/support_staff.html` had only a link to the general dashboard `/`; no direct `/admin` link.
- Added labeled links for current section, dashboard and `← Quay lại quản trị` for ADMIN in ticket view. SUPPORT users do not receive an admin link; USER sees its own support page nav. Legacy technician pages retain role-aware navigation.
- `web/portal.css` adds navigation treatment, active state and responsive layout. ADMIN ticket panel additionally exposes technical status options already accepted by backend; SUPPORT's technical-only options remain absent.
- Template navigation tests render Jinja for all role-specific pages, verify back links, supported role options and no browser-history dependency.

## Evidence boundary

- Navigation behavior is implemented and tested automatically; owner still needs to hard-refresh browser and visually verify `/admin` → ticket → `/admin` on active QA server.
- No PostgreSQL writes, `.env` reads, credential access, publishing activity, process termination or restart was made by assistant.
- QA-27 PASS (owner confirmation); QA-30 full USER↔SUPPORT↔ADMIN roundtrip remains PENDING.
