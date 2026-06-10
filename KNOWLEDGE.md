# Tài liệu Ghi nhớ Các Lỗi Thường Gặp (Automation Gotchas & Lessons)

Tài liệu này lưu trữ các trường hợp lỗi quan trọng đã xảy ra trong quá trình phát triển và tối ưu hóa hệ thống automation cho Meta Reels và các nền tảng khác, nhằm tránh lặp lại lỗi (tái phạm) khi nâng cấp hoặc chỉnh sửa mã nguồn sau này.

---

## 1. Lỗi Nhầm Lẫn Định Vị Dialog khi Datepicker Mở (Selector Race Condition)
- **Hiện tượng**: Khi bot điền Ngày, một popup lịch chọn ngày (datepicker) mở ra. Datepicker này cũng có thuộc tính `role="dialog"`. Nếu bot sử dụng định vị chung chung như `div[role='dialog'].last`, Playwright sẽ chuyển tham chiếu sang datepicker thay vì hộp thoại hẹn lịch chính. Kết quả là bot không tìm thấy nút **Lưu (Save)** của hộp thoại chính.
- **Bài học kinh nghiệm**: 
  - **KHÔNG** dùng các selector động như `.last` hoặc `.first` trên các class/role chung chung mà không có bộ lọc nội dung.
  - **LUÔN** lọc dialog bằng tiêu đề hoặc từ khóa đặc trưng của nó:
    ```python
    dialog = page.locator("div[role='dialog']").filter(has_text="Lên lịch đăng bài")
    ```

---

## 2. Phím Bấm `Escape` Làm Tắt Toàn Bộ Hộp Thoại Hẹn Lịch
- **Hiện tượng**: Sau khi điền ngày, bot bấm phím `Escape` để tắt lịch chọn ngày (datepicker). Tuy nhiên, sự kiện phím `Escape` này lan truyền lên lớp cha (modal dialog) và kích hoạt tính năng tự đóng của hộp thoại hẹn lịch chính.
- **Bài học kinh nghiệm**:
  - **KHÔNG** sử dụng phím `Escape` để đóng các dropdown hoặc datepicker khi chúng đang nằm bên trong một modal dialog khác.
  - **GIẢI PHÁP**: Chỉ cần click trực tiếp vào ô nhập liệu tiếp theo (ví dụ: ô Giờ/Phút). Tiền trình chuyển đổi tiêu điểm (focus) sẽ tự động đóng datepicker một cách an toàn.

---

## 3. Playwright Báo Input "Không Hiển Thị" (CSS Visibility Mismatch)
- **Hiện tượng**: Một số ô nhập liệu thời gian (giờ/phút) hoặc các widget tùy chỉnh có thể bị Playwright đánh giá là ẩn (`is_visible() == False`) do các thuộc tính CSS ẩn tạm thời hoặc do thẻ bọc bên ngoài. Việc kiểm tra `is_visible()` trước khi điền làm bot bỏ qua không điền các ô này.
- **Bài học kinh nghiệm**:
  - Đối với các input nằm bên trong một dialog cha đã hiển thị, **KHÔNG** cần kiểm tra `is_visible()` quá khắt khe.
  - **GIẢI PHÁP**: Thử thực hiện `click()` và điền trực tiếp, đồng thời bọc trong khối `try-except` để xử lý ngoại lệ nếu có lỗi xảy ra.

---

## 4. Lỗi Mã Hóa Console Emojis trên Windows (`charmap` UnicodeEncodeError)
- **Hiện tượng**: Việc in các ký tự emojis (như `📁`, `⚠️`, `👉`) ra màn hình console bằng hàm `print()` sẽ gây crash chương trình trên hệ điều hành Windows (sử dụng Cmd/PowerShell) nếu stdout chưa được cấu hình lại mã hóa UTF-8.
- **Bài học kinh nghiệm**:
  - Hạn chế sử dụng ký tự emojis hoặc ký tự đặc biệt trong các thông báo log cốt lõi. Dùng các ký tự ASCII an toàn (ví dụ: `[ErrorTracker]`, `[Warning]`).
  - Nếu bắt buộc phải dùng ký tự đặc biệt, hãy thực hiện cấu hình lại `sys.stdout` ngay khi khởi động chương trình:
    ```python
    if sys.platform.startswith('win'):
        try:
            sys.stdout.reconfigure(encoding='utf-8')
        except Exception:
            pass
    ```

---

## 5. Trễ Gợi Ý Hashtag trên TikTok (Hashtag Suggestion Dropdown Latency)
- **Hiện tượng**: Khi gõ hashtag, TikTok cần thời gian nhất định (khoảng 1 - 2 giây hoặc lâu hơn dựa vào tốc độ mạng) để gọi API và hiển thị dropdown gợi ý hashtag. Nếu bot gõ xong và bấm `Enter` ngay lập tức, hashtag sẽ không được hệ thống TikTok nhận diện/format đúng hoặc bị lưu dưới dạng chữ thường thông thường thay vì hashtag liên kết.
- **Bài học kinh nghiệm**:
  - **GIẢI PHÁP**: Cơ chế chờ gợi ý hashtag này chỉ nên áp dụng **RIÊNG cho TikTok** (thông qua thuộc tính `enter_after_hashtag=True`). Tăng thời gian chờ phát hiện dropdown gợi ý tối đa lên **6.0 giây** và tăng thời gian nghỉ sau khi phát hiện gợi ý lên **0.8 giây** (hoặc nghỉ **1.8 giây** làm fallback nếu không tìm thấy gợi ý) trước khi thực hiện phím bấm `Enter` để đảm bảo danh sách gợi ý được vẽ hoàn tất. Các nền tảng khác gõ hashtag trực tiếp và bỏ qua thời gian chờ này để tăng tốc độ.

---

## 6. Lỗi Điền Giờ/Phút bị Reset về 00:00 (React Numeric Spinner Reset)
- **Hiện tượng**: Khi sử dụng lệnh xóa nhanh `.fill("")` rồi mới điền Giờ & Phút trên Meta Reels, các linh kiện React tùy chỉnh sẽ tự động kích hoạt bộ kiểm thử dữ liệu và khôi phục giá trị về mặc định `00:00`.
- **Bài học kinh nghiệm**:
  - Đối với các input dạng spinner số tùy biến của React, **KHÔNG** sử dụng `.fill("")` để xóa.
  - **GIẢI PHÁP**: Thực hiện click -> dùng `select_text()` chọn toàn bộ nội dung -> nhấn phím `Backspace` -> dùng `keyboard.type()` để gõ mô phỏng. Cách này đảm bảo các sự kiện thay đổi (change events) được truyền đạt đúng và không bị reset về `00:00`.

---

## 7. Lỗi Định vị Nút 'Done' & Lên Lịch Threads (Save to drafts Popup)
- **Hiện tượng**: Trong quá trình đặt lịch trên Threads, bot không tìm thấy nút **Done** (Xong) để lưu cấu hình ngày giờ, hoặc bấm trượt, khiến hộp thoại datepicker vẫn mở. Khi đó, bot tiếp tục tiến hành bấm đăng bài hoặc bấm ra ngoài khiến hệ thống Threads hiểu nhầm là hành động hủy soạn thảo và kích hoạt popup xác nhận "Save to drafts?" gây gián đoạn chuỗi đăng bài.
  - **Bài học kinh nghiệm**:
    - **KHÔNG** sử dụng `is_visible(timeout=...)` của Playwright để chờ đợi hiển thị phần tử (vì hàm này kiểm tra trạng thái tức thì và không hỗ trợ thuộc tính timeout, dẫn đến trả về `False` ngay lập tức khi giao diện đang chuyển cảnh/render).
    - **LUÔN LUÔN** chỉ định `no_viewport=True` khi dùng `--start-maximized` trong Playwright. Nếu thiếu thuộc tính này, cửa sổ dù được phóng to nhưng viewport thật của web vẫn bị khóa mặc định ở mức `1280x720`, khiến giao diện bị vỡ layout so với chế độ đăng nhập tay.
    - **LUÔN LUÔN** giới hạn phạm vi tìm kiếm (scoping) các nút bên trong popover/menu chứa nó bằng các container phụ (`menu_container` cho menu lựa chọn, `picker_container` cho lịch hẹn ngày giờ). Tránh gọi thẳng từ cấp độ toàn trang `self.page` vì có thể click nhầm các từ khóa trùng lặp (ví dụ: ngày "11", chữ "Done" ở khung cài đặt bio, bài viết cũ...) xuất hiện ở nền bảng tin phía sau.
  - **GIẢI PHÁP**: 
    1. Thiết lập `no_viewport=True` ở cả `base_engine.py` và `batch_manager.py` khi cấu hình Chrome.
    2. Ưu tiên mở khung soạn thảo qua hộp nhập liệu "What's new?" (khoanh đỏ ở đầu feed) bằng cách sử dụng text selector cho cả tiếng Anh & tiếng Việt.
    3. Định vị menu More/Khác bằng phần tử div cha có `role="button"`, sau đó trỏ `menu_container` làm gốc tìm kiếm nút Schedule/Lên lịch.
    4. Trỏ `picker_container` (lọc theo input giờ/phút `input[placeholder='hh']`) làm gốc tìm kiếm tất cả các thao tác trên lịch hẹn (nút quay lại, tiêu đề tháng, cell chọn ngày, input điền giờ và nút Done/Xong).
    5. Phát hiện lỗi và đẩy (propagate/raise) exception ngay lập tức nếu tiến trình đặt lịch gặp lỗi, ngăn không cho script tiếp tục bấm Post/Đăng bài khi chưa cấu hình lịch thành công.

---

## 8. Thiết lập Thông báo Telegram trên Điện thoại

1. Cài ứng dụng Telegram trên điện thoại và đăng nhập.
2. Tìm tài khoản `@BotFather`, gửi `/newbot`, đặt tên và username cho bot.
3. Sao chép Bot Token mà BotFather trả về.
4. Mở cuộc trò chuyện với bot vừa tạo và bấm **Start**, sau đó gửi một tin nhắn bất kỳ.
5. Trên trình duyệt, mở:
   `https://api.telegram.org/bot<BOT_TOKEN>/getUpdates`
6. Tìm trường `"chat":{"id":...}` và sao chép số Chat ID.
7. Mở AutoPost Pro, nhập Bot Token và Chat ID tại mục **Thông báo Telegram trên điện thoại**.
8. Bật **Bật thông báo**, bấm **Lưu Telegram**, sau đó bấm **Gửi thử**.

Cấu hình được lưu cục bộ tại `core/telegram_settings.json` và đã được đưa vào `.gitignore`, do đó Bot Token không bị commit lên GitHub.

---

## 8. YouTube Popup "We're Still Checking" sau khi phát hiện nội dung bản quyền
- **Hiện tượng**: Sau khi YouTube hoàn tất kiểm tra, một số video hiển thị trạng thái **"Checks complete. Copyright-protected content found."**. Khi bot bấm **Schedule/Lên lịch** hoặc **Publish/Đăng**, YouTube có thể hiện popup kiểu **"We're still checking..."**. Nếu bot chỉ bấm Schedule một lần hoặc chỉ bấm nút xác nhận chung chung, phiên YouTube có thể bị kẹt ở popup và không hoàn tất hẹn lịch.
- **Bài học kinh nghiệm**:
  - Trạng thái có nội dung bản quyền không nhất thiết phải làm dừng batch, nhưng phải log rõ lên terminal ở cấp batch để người vận hành biết video này có cảnh báo.
  - **KHÔNG** giả định popup chỉ xuất hiện một lần. Sau khi bấm `Got it` / `Đã hiểu`, **không được dừng phiên YouTube ngay**, mà bắt buộc phải bấm lại `Schedule/Lên lịch` và quét lại popup.
  - **Nguyên nhân khác biệt giữa thao tác tay và bot**: popup này không được đóng bằng `Escape` hoặc thao tác đóng chung. Nếu bot làm popup biến mất bằng cách khác thay vì bấm đúng nút `Got it`, YouTube có thể không ghi nhận hành động xác nhận, nên khi bấm lại `Schedule/Lên lịch` popup `We're still checking...` sẽ xuất hiện lặp lại.
  - Một biến thể khác: sau khi tắt popup, YouTube có thể đã hiện cửa sổ **`Video scheduled`**, nhưng nếu bot chỉ kiểm tra popup warning mà không kiểm tra trạng thái thành công trước, nó sẽ hiểu nhầm dialog xác nhận là popup cảnh báo và tiếp tục bấm `Schedule/Lên lịch`, tạo vòng lặp sai.
  - **GIẢI PHÁP**: Sau khi bấm nút cuối, nếu popup chứa các cụm như `still checking`, `we're still checking`, `we still check`, `vẫn đang kiểm tra`, `đang kiểm tra`, bot phải:
    1. Bắt buộc bấm đúng nút `Got it` / `Đã hiểu` trong popup; không dùng `Escape` để đóng popup này.
    2. Chờ đủ lâu và quét lại nội dung trang để YouTube cập nhật trạng thái; không retry ngay sau vài giây quá ngắn.
    3. Quay lại vòng lặp và bấm lại `Schedule/Lên lịch` hoặc `Publish/Đăng`; chỉ coi phiên hoàn tất khi bấm nút cuối xong mà không còn popup.
    4. Quét lại popup và lặp đến khi popup không còn xuất hiện.
    5. Trong mỗi vòng retry, kiểm tra **`Video scheduled`** trước khi xử lý popup cảnh báo. Nếu đã thấy xác nhận này thì dừng retry ngay và báo batch là **HẸN LỊCH THÀNH CÔNG**.
    6. Giới hạn số lần thử để tránh vòng lặp vô hạn; nếu vẫn còn popup sau nhiều lần thử thì báo lỗi rõ ràng cho batch.
