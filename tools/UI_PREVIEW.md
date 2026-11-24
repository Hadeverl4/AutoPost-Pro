# Source UI preview

Run `tools/start_ui_preview.bat`, then open http://127.0.0.1:8765.
The home URL now shows the isolated custom-map prototype in `tools/preview_assets/`.
`/classic` retains the previous preview of current files under `web/` with memory-only mock APIs.
Refresh after source UI changes; no EXE packaging required.
Prototype configuration is stored under its own localStorage key `autopost-map-prototype-v1`.
Use “Khôi phục mẫu” to reset. Sample library: 8 video records/illustrated thumbnails, 9 accounts, 3 source nodes and 4 configured connections.
Right click creates a source; open its modal to select videos. Drag source port to a platform or click the port then the destination.
The two-column modal maps selected videos to accounts and provides sequential, day-spaced and per-target custom schedules.
Click a wire to edit the mapping; “Chạy mô phỏng” animates progress and adds fake log events.
Local file selection retains filename/illustrated preview metadata only; it does not upload, decode, or persist video bytes.
No app worker/database/profile import; login/capture/posting are simulations. Unsupported API actions return an error.
Use this for map/modal/layout review, not provider integration or backend ticket QA. Prototype routes are not connected to production schedule data or the worker.
The server binds only 127.0.0.1; Ctrl+C stops it. If already running, open its existing URL.

## Simplified configuration (2026-11-09)
Source modal: Video -> Accounts -> Schedule. Check accounts grouped by platform; every selected video goes to each checked account by default. Saving creates map connections automatically.
Independent platform schedules; per-video account/time exceptions are collapsed. Partial accounts show indeterminate checkboxes and counts. Existing exceptions survive cancel/reload.
New videos expand normal all-video destinations; custom subsets keep existing rows for explicit assignment. Wire editor defaults to simple checkboxes, with advanced two-column mapping optional. No product worker integration.

## Four-sided map ports
Each source/platform node has top, right, bottom and left ports. Drag or click source port then target port. Saved links retain both selected sides across reload and node movement. Dropping onto a platform body chooses its nearest edge. Existing links without side metadata keep right-to-left routing. Automatic wizard links still work without drawing wires.

## Platform account entry (2026-11-09)
Platform buttons now open only platform-scoped sample account management (add, mock relogin, delete). The old source-group picker is removed. Source wizard configures video/destinations/schedule; clicking a wire edits that connection. Platform ports still accept connections from a selected source.
Preview account changes persist under the existing isolated state key. Deletion prunes only that account's rows/empty links. Reset restores sample accounts. No real platform login is performed.

## List / Map views
Use the switch at top of Upload page. List offers group video previews, selected accounts, schedule summaries and ordinary setup actions, without wire drawing. Both views share the same configuration/modals/progress. Switching does not copy or reset data. List search filters display only; view preference uses separate autopost-map-preview-view key. Map refits if window size changed while hidden.
