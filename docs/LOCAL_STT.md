# AutoPost Pro — STT local (Const-me Whisper)

## 2026-10-22 — STT hàng loạt gom nhóm ngôn ngữ

Nút STT hàng loạt dùng một hàng đợi nhận diện CPU và một hàng đợi chép lời GPU. Ngôn ngữ đầu tiên nhận diện thành công được xử lý trước; các nhóm còn lại theo thứ tự xuất hiện, thứ tự video trong mỗi nhóm được giữ nguyên. CPU tiếp tục nhận diện khi nhóm đầu đang chép lời. Khi nhóm đầu tạm hết video, GPU chờ nhận diện hết danh sách trước khi chuyển nhóm, bảo đảm không quay lại cùng ngôn ngữ nhiều lần.

`POST /api/local-stt/prepare` chỉ nhận diện, trả kết quả kèm bằng chứng có chữ ký của phiên server. `POST /api/local-stt/transcribe` nhận trường `preparation` tùy chọn để tái sử dụng kết quả đã dò, không nhận diện lần hai. Bằng chứng ràng buộc đường dẫn đã xác thực, kích thước và mtime của video, hết hạn sau 24 giờ hoặc khi server khởi động lại. File đổi sau khi dò phải chuẩn bị lại; không tự dùng kết quả cũ hay ngôn ngữ do client sửa.

Video đã có script bị bỏ qua; nếu người dùng nhập script hoặc tải lại danh sách trong khi STT chạy, đầu ra đang chờ không ghi đè phần mới. Mỗi video lỗi được báo riêng và phần còn lại tiếp tục; không tự thử lại hoặc tự sửa transcript. STT riêng lẻ vẫn hoạt động như trước. Giao diện hiển thị số đã dò, nhóm đang xử lý, hoàn tất/lỗi/bỏ qua; mọi chép lời WhisperPS vẫn dùng một worker và lock hiện có.

Đã kiểm tra thuật toán gom nhóm, thứ tự ổn định, chồng thời gian CPU/GPU bằng tác vụ giả lập, một consumer, lỗi cục bộ, token sai/file đổi/hết hạn, API và bảo vệ chỉnh sửa UI. Chưa benchmark tốc độ hoặc kiểm tra batch GPU thật; gom nhóm không được coi là bảo đảm transcript chính xác hơn.


## 2026-10-22 — Tự nhận diện ngôn ngữ riêng cho từng video

Đã bỏ ép `vi` ở WhisperPS và whisper-cli. Mỗi video được giải mã tối đa 90 giây đầu, lọc đoạn có giọng nói rồi nhận diện bằng faster-whisper tiny đa ngôn ngữ trên CPU int8. Chỉ model được nạp lại sử dụng trong phiên; ngôn ngữ luôn tính lại theo âm thanh của từng file. Kết quả truyền qua `language` của từng request worker; `Translate` luôn tắt. Hỗ trợ các ngôn ngữ của model, không giới hạn Việt/Anh.

Const-me hỗ trợ nhiều ngôn ngữ qua `TranscribeBase.language`, nhưng [README mục Missing Features](https://github.com/Const-me/Whisper#missing-features) xác nhận chưa triển khai tự nhận diện ngôn ngữ. Vì vậy giữ Const-me/WhisperPS để chép lời GPU, thêm detector CPU phía trước. Source tham khảo: [TranscribeBase.cs](https://github.com/Const-me/Whisper/blob/master/WhisperPS/Commands/TranscribeBase.cs), [faster-whisper 1.2.1 detect_language](https://github.com/SYSTRAN/faster-whisper/blob/v1.2.1/faster_whisper/transcribe.py).

Chuẩn bị môi trường source hoặc build (không tự build EXE):

```powershell
.venv/Scripts/python.exe -m pip install faster-whisper==1.2.1
.venv/Scripts/python.exe tools/prepare_stt_language_model.py
# Chỉ chuẩn bị build environment, không tạo EXE:
.build-venv/Scripts/python.exe -m pip install faster-whisper==1.2.1
```

Script setup tải model công khai `Systran/faster-whisper-tiny`, revision `d90ca5fe260221311c53c58e660288d3deb8d356`, vào `models/stt-language/` (gitignored, khoảng 78 MB); `source.json` lưu SHA256. Native/Beta spec đóng gói thư mục này và các thư viện đi kèm. Không đóng gói model GGML cá nhân. Có thể đặt `AUTOPOST_STT_LANGUAGE_MODEL` để trỏ detector đã chuẩn bị. Runtime dùng `local_files_only=True`, không tự tải model và không gửi audio ra mạng.

Nếu không có lời nói trong 90 giây đầu hoặc độ tin cậy dưới 50%, STT báo lỗi để người dùng kiểm tra âm thanh, không đoán `vi`. Một video có nhiều ngôn ngữ xen kẽ vẫn dùng ngôn ngữ chính nhận diện từ phần mẫu; chưa triển khai chuyển ngôn ngữ theo từng câu. Các transcript sai đã có được giữ nguyên; cần bấm STT lại từng video để thay thế sau khi kiểm tra.

Đã kiểm tra offline mẫu Google FLEURS tiếng Việt và mẫu TTS tiếng Anh: chuỗi vi/en/vi đúng, confidence khoảng 99%. Test hồi quy dùng mock kiểm tra cả WhisperPS/CLI với vi/en/ja/vi. Chất lượng transcript Native đầy đủ còn cần QA; không coi kiểm tra nhận diện là xác nhận toàn bộ pipeline chép lời.


## Cập nhật mới: quản lý model trong Settings

Trong app Native, mở **Cài đặt → Whisper STT · Model cục bộ → Chọn model…** rồi chọn tệp GGML `.bin` đã tải. Nhấn **Lưu model** để xác thực đường dẫn và lưu tham chiếu vào dữ liệu cục bộ (`core/stt_model_settings.json` dưới thư mục data của app). Không sao chép model, không tải file lên backend bên ngoài. Bản web cho phép nhập đường dẫn tuyệt đối và nhấn Lưu model; chọn file hệ thống chỉ hỗ trợ Native.

Lựa chọn đã lưu được ưu tiên hơn `WHISPER_MODEL_PATH` trong môi trường; nếu chưa lưu, ứng dụng dùng biến môi trường hoặc đường dẫn mặc định cũ. Worker STT sẽ nạp lại model **chỉ khi chuyển model**, các video tiếp theo tái sử dụng model trong phiên. Hộp thoại chỉ chọn file; không thực hiện nhận dạng cho tới khi người dùng upload video hoặc bấm STT.

Mã liên quan: `core/stt_model_settings.py`, `core/local_stt.py`, `desktop_native.py`, `main.py`, `web/index.html`, `web/script.js`. API: `GET/POST /api/local-stt/model-settings`, quyền `settings.manage`; file `.bin` phải tồn tại và có kích thước hợp lý. Bản EXE QA cũ chưa chứa tính năng này, cần lệnh build mới khi người dùng yêu cầu.

## Trạng thái xác minh (2026-10-19)

- Phát hiện video trực tiếp trong `uploads/`, không cần thêm `File Video` vào Excel trước; các kịch bản đã có được giữ nguyên.
- Nút **STT** trong chi tiết video gọi `POST /api/local-stt/transcribe` theo yêu cầu, chỉ hiển thị transcript để duyệt, không tự ghi Excel/video hay xuất bản.
- Model GGML `ggml-medium.bin` được dùng trực tiếp từ đường dẫn đã chọn trên máy thử. App không sao chép model vào gói.
- **WhisperPS 1.12.0** từ GitHub Release chính thức đã được giải nén vào thư mục riêng `%LOCALAPPDATA%\AutoPostPro\stt-modules\WhisperPS\WhisperPS\`. Các lệnh `Import-WhisperModel`, `Transcribe-File`, `Export-Text` đã được import thành công.
- `core.local_stt.stt_status()` đã xác nhận `model_found=True`, `backend='whisperps'`, `ready=True`.
- **Chưa chạy transcription với video thật**: đây chỉ là kiểm thử mức engine discovery/import; chức năng cần QA với video mẫu sau khi được người dùng cho phép.

## Thiết kế

Nguồn tham khảo: https://github.com/Const-me/Whisper (MPL-2.0). API `WhisperPS` sử dụng `Whisper.dll` trên Windows x64, tăng tốc qua DirectCompute (D3D11), xử lý media qua Media Foundation. Không cần FFmpeg cho đường đi WhisperPS.

`core/local_stt.py` tự tìm module đã giải nén trong thư mục riêng; có thể ghi đè bằng `AUTOPOST_WHISPERPS_MODULE_DIR`. Module được import theo đường dẫn manifest `WhisperPS.psd1`, không thay đổi `PSModulePath` toàn hệ thống. `tools/whisperps_transcribe.ps1` chỉ đọc video/model và xuất văn bản ra thư mục tạm; Python gọi `powershell.exe` với `subprocess.run` (`shell=False`, có timeout) trên tác vụ người dùng đã nhấn nút. Kiểm tra video theo basename, phần mở rộng và thư mục uploads.

Không tự cài module mỗi lần chạy, không tải model và không thực hiện STT tự động. Việc khởi tạo model medium mỗi lần bấm có thể tốn thời gian; tối ưu bộ nhớ đệm model là bước sau nếu QA xác nhận cần thiết.

## Cài module trên máy QA khác (chỉ khi người dùng yêu cầu)

Từ https://github.com/Const-me/Whisper/releases/tag/1.12.0 tải `WhisperPS.zip`, giải nén trong `%LOCALAPPDATA%\AutoPostPro\stt-modules\WhisperPS\`, sao cho tìm thấy `WhisperPS.psd1`. Không cần quyền admin. Phiên bản gói này đã được import thành công trên máy hiện tại, nhưng chưa xác nhận chạy inference.

## Phương án dự phòng

Nếu không tìm thấy WhisperPS, hỗ trợ whisper.cpp CLI + FFmpeg khi cấu hình:

```dotenv
WHISPER_MODEL_PATH=C:\path\to\ggml-medium.bin
WHISPER_CLI_PATH=C:\path\to\whisper-cli.exe
FFMPEG_PATH=C:\path\to\ffmpeg.exe
```

API `GET /api/local-stt/status` để xem khả năng hoạt động, `POST /api/local-stt/transcribe` với body `{"filename":"video.mp4"}` để thực hiện theo yêu cầu. Chưa chạy test xử lý media thực tế nên chưa được xác nhận end-to-end.
