# AutoPost Pro — Kênh phát hành EXE công khai (18/10/2026)

## Repository

- **Source / phát triển (PRIVATE):** https://github.com/Hadeverl4/AutoPost-Pro
- **EXE / cập nhật (PUBLIC):** https://github.com/Hadeverl4/AutoPost-Pro-Releases
- Trang tải chính thức: https://github.com/Hadeverl4/AutoPost-Pro-Releases/releases
- Manifest Beta: https://raw.githubusercontent.com/Hadeverl4/AutoPost-Pro-Releases/main/update/beta.json
- Manifest schema: https://github.com/Hadeverl4/AutoPost-Pro-Releases/blob/main/update/schema.json

Repository `AutoPost-Pro-Releases` đã được tạo công khai bằng quyền GitHub `Hadeverl4`, chỉ có README/JSON và **chưa có bất kỳ EXE hay GitHub Release nào**. Source code vẫn private.

## Quy trình phiên bản

1. Chọn bản code đã test trên nhánh `klcn-refactor`; nâng `packaging/beta_version.json` đúng phiên bản `0.x.y-beta.N`.
2. Đặt workbook trắng có checksum phê duyệt vào `packaging/danh_sach_video.xlsx`; **không sao chép file Excel làm việc ở repo root**. Guard `python -m tools.beta_release_guard --version 0.1.0-beta.1` phải PASS.
3. Chỉ chạy build Windows/PyInstaller trong QA sau khi được owner duyệt rõ, với các bước regression → frozen resource smoke → HTTP smoke (publishing OFF) → kiểm tra file không chứa secrets → SHA256.
4. Chủ project duyệt changelog, checksum, thử EXE trên máy Windows sạch. Chỉ khi đủ bằng chứng mới tạo **Release công khai trong repo Releases**, tag dạng `v0.1.0-beta.1`, asset tên chính xác `AutoPost_Pro_Beta.exe`, checksum file đi kèm.
5. Sau khi Release thực sự có sẵn, xuất bản `update/beta.json` với `published: true`, `schema_version: 1`, `channel: beta`, `version`, URL asset chính thức khớp tag, `sha256` từ binary và `notes`. **Thực hiện theo thứ tự Release trước, manifest sau**; không phát thông báo cập nhật trước khi tệp đã sẵn sàng.
6. Người dùng Beta nhấn `Kiểm tra cập nhật` trong ứng dụng: local service GET manifest cố định qua HTTPS, chặn URL/manifest lạ, kiểm tra phiên bản, chỉ mở trang Release trên GitHub nếu có bản mới. Không tải, thực thi, thay file hoặc chạy PowerShell tự động.

Manifest **ban đầu** đã được đăng công khai ở trạng thái khóa:
```json
{
  "schema_version": 1,
  "channel": "beta",
  "published": false,
  "message": "Chưa có bản AutoPost Pro Beta EXE được phát hành công khai."
}
```

Manifest cho một phiên bản thật, **chỉ dùng sau khi EXE được phát hành**:
```json
{
  "schema_version": 1,
  "channel": "beta",
  "published": true,
  "version": "0.1.0-beta.1",
  "download_url": "https://github.com/Hadeverl4/AutoPost-Pro-Releases/releases/download/v0.1.0-beta.1/AutoPost_Pro_Beta.exe",
  "sha256": "<64 ký tự hexadecimal thực tế của EXE>",
  "notes": "Tóm tắt các thay đổi đã được kiểm chứng."
}
```

**Không** dùng đoạn minh họa có `<64 ký tự...>` làm manifest thật. Hash phải tính từ chính binary đã được QA/duyệt.

## Hạn chế cần biết

- Repository public giải quyết **phân phối file và nhận thông báo có bản mới**, không tự tạo hệ thống CSKH. PostgreSQL QA `localhost` trên máy developer không được mở ra Internet.
- Ứng dụng hiện dùng phiên bản cũ `main.APP_VERSION=2.7`, badge UI `v3.2`. Phiên bản phát hành Beta là **riêng biệt**, được đóng gói vào `beta_version.json` và chỉ kích hoạt check-update khi chạy bản Beta frozen có marker đúng.
- Kiểm tra update **không tự động**; cần người dùng chủ động nhấn. Không yêu cầu người dùng cài Git, Python hay truy cập repo source.
- SHA256 giúp kiểm tra tính toàn vẹn; để chống giả mạo mạnh hơn cần quy trình phát hành tin cậy, code signing/manifest signature. Không xem checksum công khai là đảm bảo an toàn tuyệt đối.
- GitHub Actions trước đó chỉ trên nhánh `klcn-refactor`, workflow_dispatch cần đăng ký trên default branch `master` và duyệt riêng; chưa có permission/token triển khai tự động qua repo public. Không mở rộng write tokens trước khi thống nhất.
- Không chạy `Build_Test_EXE.bat` tùy tiện: nó có lệnh xóa `build\test`, `dist\test` và đóng gói file Excel làm việc.

## Trạng thái

- Repo public: **CREATED**
- README + schema + manifest đóng: **PUBLISHED**
- Mã ứng dụng Beta checker: **SOURCE IMPLEMENTED / TESTED**
- Phát hành EXE public đầu tiên: **PENDING build/QA/owner approval**
- Silent/one-click binary self-updater: **NOT IMPLEMENTED**, cố ý tránh thay EXE và dữ liệu không được phép.
