# pyrefly: ignore [missing-import]
from playwright.sync_api import sync_playwright
import os
import sys

from core.runtime_paths import CHROME_LAUNCH_ARGS, profile_path

# Thiết lập encoding UTF-8 cho console Windows để in ký tự Tiếng Việt không bị lỗi
if sys.platform.startswith('win'):
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

PLATFORM_SETUP_URLS = {
    "youtube": "https://studio.youtube.com",
    "tiktok": "https://www.tiktok.com/creator-center/upload",
    "facebook": "https://business.facebook.com/latest/reels_composer/",
    "instagram": "https://business.facebook.com/latest/reels_composer/",
    "x": "https://x.com/compose/post",
    "threads": "https://www.threads.net/",
}


def setup_browser_profile(platform=None):
    url = PLATFORM_SETUP_URLS[platform] if platform is not None else None
    # 1. Tạo một thư mục có tên "browser_profile" nằm chung chỗ với file code 
    # để lưu toàn bộ dữ liệu đăng nhập (giống như 1 bản clone của Chrome)
    profile_name = os.environ.get("ACTIVE_BROWSER_PROFILE", "browser_profile")
    user_data_dir = profile_path(profile_name)
    
    print(f"📂 Dữ liệu đăng nhập sẽ được lưu tại: {user_data_dir}")
    print("⏳ Đang khởi động trình duyệt...")

    with sync_playwright() as p:
        # 2. Khởi chạy Chrome ở chế độ Persistent (Có lưu trữ)
        browser_context = p.chromium.launch_persistent_context(
            user_data_dir=user_data_dir,
            headless=False,         # False nghĩa là HIỂN THỊ giao diện để bạn thao tác
            channel="chrome",       # Sử dụng thẳng nhân Chrome thật có trên máy bạn
            no_viewport=True,       # Mở full màn hình
            args=list(CHROME_LAUNCH_ARGS),  # Same flags as posting (core/runtime_paths.py)
            ignore_default_args=["--enable-automation"] # Ẩn thanh cảnh báo tự động hóa và thuộc tính webdriver
        )
        
        # 3. Tạo các tab đăng nhập cho từng nền tảng
        page = browser_context.pages[0]
        page.set_default_navigation_timeout(0)
        page.set_default_timeout(0)
        if url:
            from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
            try:
                page.goto(url, wait_until="domcontentloaded", timeout=45000)
            except PlaywrightTimeoutError:
                print("Trang đang tải chậm. Bạn có thể tiếp tục thao tác trong trình duyệt.")
            from core.account_identity import capture_connection
            print("Đăng nhập đúng tài khoản rồi dùng bảng Kết nối với AutoPost Pro để hoàn tất.")
            identity = capture_connection(browser_context, platform)
            browser_context.close()
            return identity
        print("🌐 Đang mở tab YouTube Studio...")
        page.goto("https://studio.youtube.com")
        
        # Mở các tab cho các nền tảng khác để đăng nhập đồng thời
        print("🌐 Đang mở các tab đăng nhập cho TikTok, Meta Business Suite, X, Threads...")
        
        try:
            tiktok_page = browser_context.new_page()
            tiktok_page.set_default_navigation_timeout(0)
            tiktok_page.goto("https://www.tiktok.com/creator-center/upload")
            
            meta_page = browser_context.new_page()
            meta_page.set_default_navigation_timeout(0)
            meta_page.goto("https://business.facebook.com/latest/reels_composer/")
            
            x_page = browser_context.new_page()
            x_page.set_default_navigation_timeout(0)
            x_page.goto("https://x.com/compose/post")
            
            threads_page = browser_context.new_page()
            threads_page.set_default_navigation_timeout(0)
            threads_page.goto("https://www.threads.net/")
        except Exception as e:
            print(f"⚠️ Có lỗi khi mở các tab phụ: {e}")

        print("\n🌐 Trình duyệt đã mở đầy đủ các tab đăng nhập!")
        print("👉 NHIỆM VỤ CỦA BẠN BÂY GIỜ:")
        print("1. Hãy đăng nhập thủ công vào tài khoản Google/YouTube của bạn trên cửa sổ vừa hiện ra.")
        print("2. (Tùy chọn) Mở tab mới đăng nhập luôn TikTok, Facebook, X nếu muốn.")
        print("3. Sau khi đăng nhập xong, HÃY TỰ TAY BẤM NÚT [X] ĐỂ TẮT TRÌNH DUYỆT ĐI.")
        print("Trình duyệt sẽ tự động lưu lại toàn bộ trạng thái...\n")
        
        # Lệnh này giúp treo trình duyệt, giữ nó mở cho đến khi bạn chủ động tắt cửa sổ
        try:
            page.wait_for_timeout(999999999) 
        except Exception:
            pass
            
        print("✅ Đã đóng trình duyệt và LƯU TRỮ PROFILE ĐĂNG NHẬP THÀNH CÔNG!")

if __name__ == "__main__":
    setup_browser_profile()
