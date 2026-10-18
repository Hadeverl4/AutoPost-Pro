# Final QA — Owner Dashboard Screenshot Review (18/10/2026)

Source: image submitted directly by project owner in conversation after requested safe dashboard scan/UI check. Screenshot itself is conversation attachment, not copied into repo; review observations are archived here.

## Verified in screenshot

- AutoPost Pro dashboard rendered in dark theme with header, prompt editor and video list.
- Runtime label reads `Runtime OK: v2.7 | PID 23588 | 2026-10-18T12:47:38 | 1018-124738-pid23588`, matching previous independently checked live `/api/runtime-info` response.
- Video counter displays **10** and visible grid has **10 cards** (2 rows x 5); matches earlier `/api/videos` count **10**.
- Cards show `Chờ xử lý`, `0/4 nền tảng - 0%`, and badges YouTube / TikTok / Meta / X.
- Video names are visually clipped to `3D_LN_...` due to available card width; full filename not legible from overview.
- Main header says `v3.2` while runtime/backend reports `v2.7`. In source `web/index.html` has a fixed v3.2 label and main runtime reports 2.7. Treat as release-presentation consistency issue, not proof of API defect.
- Sticky header appears in front of part of prompt while scrolled; verify in browser before calling it a layout bug.
- UI simultaneously displays `Đăng nhập / Hỗ trợ`, `Support`, and `Đăng xuất`. Investigate session/visibility logic when PostgreSQL is available; screenshot does not prove authentication behavior.

## Scope and exclusions

- **PASS:** visually rendered dashboard with count and cards matching live GET result; no blank/failed page.
- **NOT YET PROVEN:** whether `Quét lại` click caused a fresh refresh; card details panel functionality; opening Settings; theme switching; console errors; responsive behavior; persistence/RBAC, AI and social publishing.
- **BLOCKED:** full KLCN persistent business-flow without PostgreSQL service.
- Do not press legacy `Tiến hành Bắt đầu Lên Lịch Toàn Bộ` during no-live QA; code binds it to legacy Smart Batch.

## Next user manual checks

1. Click `Quét lại` (safe GET `/api/videos`) and ensure the counter remains 10 and cards remain visible.
2. Click `Xem chi tiết` for one test card; verify full filename/media/script/metadata in detail view if shown.
3. Open and close `Cài đặt`; check basic interaction and console F12 errors. Avoid saving/changing API keys.
4. If possible send screenshot of video detail or report which interaction fails.

Tracker mapping: QA-17 visual render PASS; QA-11 full demo remains PENDING. Fix suggestions should be triaged after actual workflow testing.
