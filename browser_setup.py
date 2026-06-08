# pyrefly: ignore [missing-import]
from playwright.sync_api import sync_playwright
import os
import sys

# Thiết lập encoding UTF-8 cho console Windows để in ký tự Tiếng Việt không bị lỗi
if sys.platform.startswith('win'):
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

def setup_browser_profile():
    # 1. Tạo một thư mục có tên "browser_profile" nằm chung chỗ với file code 
    # để lưu toàn bộ dữ liệu đăng nhập (giống như 1 bản clone của Chrome)
    current_dir = os.path.dirname(os.path.abspath(__file__))
    profile_name = os.environ.get("ACTIVE_BROWSER_PROFILE", "browser_profile")
    user_data_dir = os.path.join(current_dir, profile_name)
    
    print(f"📂 Dữ liệu đăng nhập sẽ được lưu tại: {user_data_dir}")
    print("⏳ Đang khởi động trình duyệt...")

    with sync_playwright() as p:
        # 2. Khởi chạy Chrome ở chế độ Persistent (Có lưu trữ)
        browser_context = p.chromium.launch_persistent_context(
            user_data_dir=user_data_dir,
            headless=False,         # False nghĩa là HIỂN THỊ giao diện để bạn thao tác
            channel="chrome",       # Sử dụng thẳng nhân Chrome thật có trên máy bạn
            no_viewport=True,       # Mở full màn hình
            args=[
                "--start-maximized",
                "--disable-blink-features=AutomationControlled",
                "--disable-background-networking",
                "--disable-component-update",
                "--disable-default-apps",
                "--disable-sync",
                "--disable-features=Translate,MediaRouter,OptimizationHints"
            ],
            ignore_default_args=["--enable-automation"] # Ẩn thanh cảnh báo tự động hóa và thuộc tính webdriver
        )
        
        # 3. Tạo các tab đăng nhập cho từng nền tảng
        page = browser_context.pages[0]
        page.set_default_navigation_timeout(0)
        page.set_default_timeout(0)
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
