# Kết nối YouTube và Facebook Page qua API chính thức

Đăng qua API không mở trình duyệt nên không bị hỏi xác minh đăng nhập như cách tự động hóa trình duyệt. Cả hai cách dưới đây dùng **chế độ thử nghiệm** (Google: Testing, Meta: Development), không cần doanh nghiệp hay xác minh doanh nghiệp. Bí mật (client secret, app secret, token) được mã hóa bằng Windows DPAPI trên máy và không hiển thị lại.

**Một ứng dụng dùng cho nhiều thương hiệu:** chỉ cần tạo một ứng dụng Google và một ứng dụng Meta. Mỗi kênh YouTube và mỗi fanpage được kết nối riêng, có token riêng.

Tên mục trong trang quản trị của Google và Meta có thể khác một chút so với hướng dẫn, vì giao diện của họ thay đổi theo thời gian.

## 1. YouTube (YouTube Data API v3)

1. Vào <https://console.cloud.google.com>, tạo một project (ví dụ `AutoPost Pro`).
2. **APIs & Services → Library**: tìm và bật **YouTube Data API v3**.
3. **OAuth consent screen** (hoặc **Google Auth Platform**):
   - User type: **External**. Điền tên ứng dụng và email liên hệ.
   - Publishing status: để **Testing**.
   - **Test users**: thêm từng tài khoản Google sở hữu các kênh cần đăng (tối đa 100 tài khoản).
4. **Credentials / Clients → Create OAuth client ID**, loại **Desktop app**. Sao chép **Client ID** (dạng `….apps.googleusercontent.com`) và **Client secret**.
5. Trong AutoPost Pro: bấm ô **YouTube** trên Map → **Tài khoản** → khối **Đăng qua YouTube Data API** → dán Client ID, Client secret → **Lưu thông tin ứng dụng**.
6. Bấm **Kết nối kênh YouTube qua API**. Trình duyệt mặc định mở ra:
   - Chọn tài khoản Google, rồi chọn kênh nếu tài khoản có nhiều kênh (brand account).
   - Màn hình "Google hasn't verified this app": bấm **Advanced → Go to … (unsafe)**. Cảnh báo này là bình thường với ứng dụng ở chế độ Testing.
   - Cho phép quyền tải video lên và xem kênh, rồi quay lại app.
7. Muốn thêm kênh khác thì bấm lại nút kết nối và chọn kênh đó.

**Giới hạn ở chế độ Testing:**
- Quyền cấp cho ứng dụng Testing thường hết hạn sau **7 ngày**; khi đó app báo "Hãy Kết nối lại".
- Tài liệu YouTube hiện ghi hạn mức **100 lượt tải lên mỗi ngày**. Nên tải thử 1 video trước khi đăng hàng loạt.
- Lịch đăng được đặt trên YouTube: video ở chế độ riêng tư và tự công khai đúng giờ hẹn (`publishAt`).

## 2. Facebook Page (Graph API, Reels)

1. Vào <https://developers.facebook.com>, đăng ký tài khoản nhà phát triển bằng tài khoản Facebook quản trị các fanpage.
2. **Create App**: chọn trường hợp sử dụng quản lý Trang (Page). Ứng dụng để ở **Development mode**.
3. **App settings → Basic**: sao chép **App ID** và **App secret**.
4. **App roles**: thêm những người quản trị các fanpage làm Admin, Developer hoặc Tester, và họ phải chấp nhận lời mời. Ở Development mode, chỉ người có vai trò trên ứng dụng mới cấp quyền được.
5. Mở **Graph API Explorer** (<https://developers.facebook.com/tools/explorer>):
   - Chọn ứng dụng vừa tạo, loại **User Token**.
   - Thêm quyền `pages_show_list`, `pages_read_engagement`, `pages_manage_posts`.
   - Bấm **Generate Access Token**, chọn các fanpage cho phép, rồi sao chép token.
6. Trong AutoPost Pro: bấm ô **Facebook** trên Map → **Tài khoản** → khối **Đăng qua Facebook Graph API** → dán App ID, App secret → **Lưu thông tin ứng dụng**.
7. Dán token ở bước 5 → **Lấy danh sách trang** → bấm **Kết nối** ở từng trang cần dùng. Trang mà bạn không có quyền tạo nội dung sẽ bị khóa nút.

App đổi token ở bước 5 sang token dài hạn, rồi lấy token của từng trang. Token trang lấy theo cách này thường không hết hạn, trừ khi bạn đổi mật khẩu, gỡ quyền, hoặc mất vai trò quản trị trang.

**Giới hạn:**
- Tối đa **30 Reels mỗi trang trong 24 giờ** qua API.
- Hẹn giờ phải cách hiện tại hơn 10 phút và không quá 29 ngày. Nếu giờ đăng chỉ còn dưới 10 phút, Reels được đăng ngay.

## 3. Đưa vào báo cáo khóa luận

- **Kiến trúc**: đăng qua API chính thức trước (YouTube, Facebook Page); tự động hóa trình duyệt làm dự phòng cho TikTok, X, Threads và các tài khoản chưa kết nối API.
- **Giới hạn đã biết**: ứng dụng đang ở chế độ thử nghiệm, chỉ dùng cho tài khoản của mình hoặc tài khoản được thêm làm Test user / có vai trò trên ứng dụng.
- **Hướng phát triển** để dùng cho người dùng bất kỳ:
  - Google: xác minh ứng dụng cho phạm vi nhạy cảm `youtube.upload`.
  - Meta: App Review cho `pages_manage_posts`, và xác minh doanh nghiệp nếu cần Advanced Access.

## Tham khảo

- YouTube Data API – Videos: insert: <https://developers.google.com/youtube/v3/docs/videos/insert>
- Meta – Build and Test (Development mode): <https://developers.facebook.com/docs/development/build-and-test>
- Meta – Reels Publishing API: <https://developers.facebook.com/docs/video-api/guides/reels-publishing>
