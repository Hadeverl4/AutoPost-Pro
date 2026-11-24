# ACTIVE CHECKPOINT
Updated: 2026-11-24 23:16 +07:00
Scope: Snapshot mã nguồn AutoPost Pro cho nhánh klcn-refactor
State: TESTED
Policy: EDIT ONLY; NO BUILD/COMMIT/PUSH/CI unless explicitly authorized

## Working tree
- Snapshot giữ source, UI, migration, test, lockfile, spec QA, tài liệu và tài nguyên thiết kế.
- Workbook làm việc, hồ sơ đăng nhập, model và bản build nằm ngoài snapshot.

## Confirmed
- 593 unittest PASS trên cây xuất từ index, với dữ liệu test cách ly.
- 50 kiểm thử setup/STT/workbook và guard Beta/Native PASS.
- App từ bản xuất sạch tạo workbook làm việc từ mẫu đã kiểm duyệt.
- Detector nhận diện ngôn ngữ có script tải lại ghim revision; quy trình Windows nằm trong TEAM_SETUP.md.
- git diff --cached --check PASS; GitHub workflows build chạy theo workflow_dispatch.

## In progress / Blockers
- Video, phiên đăng nhập, cấu hình cá nhân và các bản build cũ cần quản lý tại máy nguồn hoặc bản sao lưu riêng.

## Next actions
- Khi clone lại, làm theo TEAM_SETUP.md, sau đó cấu hình model, tài khoản và dữ liệu cá nhân cần dùng.

## Read on demand
- TEAM_SETUP.md, docs/LOCAL_STT.md và AutoPost_Pro_Native_QA.spec.
