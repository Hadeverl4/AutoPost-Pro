import os
import sys
import time
import datetime
import random
from engines.base_engine import BaseEngine
from engines.text_formatter import extract_and_append_hashtags
from engines.human_behavior import HumanBehavior

if sys.platform.startswith("win"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

class XEngine(BaseEngine):
    def __init__(self, browser_context=None):
        super().__init__("X", browser_context)

    def dismiss_x_popups(self):
        print("🔍 [X] Đang kiểm tra và đóng popup nếu có...")
        try:
            self.page.keyboard.press("Escape")
            time.sleep(0.5)
        except Exception:
            pass

        popup_selectors = [
            "button:has-text('Not now')",
            "button:has-text('Maybe later')",
            "button:has-text('Skip for now')",
            "button:has-text('Got it')",
            "button:has-text('Close')",
            "div[role='button'][aria-label='Close']",
            "div[role='button'][aria-label='Dismiss']",
        ]

        for selector in popup_selectors:
            try:
                btn = self.page.locator(selector).first
                if btn.is_visible(timeout=1200):
                    print(f"👉 [X] Phát hiện popup, bấm đóng: {selector}")
                    HumanBehavior.click(self.page, btn)
                    time.sleep(random.uniform(0.5, 1.0))
            except Exception:
                pass

    def ensure_compose_open(self):
        print("📝 [X] Đang kiểm tra khung soạn bài...")
        text_box = self.page.locator(
            "div[data-testid='tweetTextarea_0'], div[role='textbox'][contenteditable='true']"
        ).first

        try:
            text_box.wait_for(state="visible", timeout=10000)
            print("✅ [X] Khung soạn bài đã hiển thị sẵn.")
            return text_box
        except Exception:
            pass

        compose_selectors = [
            "a[data-testid='SideNav_NewTweet_Button']",
            "a[href='/compose/post']",
            "div[role='button']:has-text('Post')",
            "span:has-text('Post')",
        ]

        for selector in compose_selectors:
            try:
                btn = self.page.locator(selector).first
                if btn.is_visible(timeout=2500):
                    print(f"👉 [X] Đang bấm nút mở khung soạn bài: {selector}")
                    HumanBehavior.click(self.page, btn)
                    time.sleep(random.uniform(1.5, 2.5))
                    break
            except Exception:
                continue

        text_box.wait_for(state="visible", timeout=20000)
        print("✅ [X] Khung soạn bài đã hiển thị.")
        return text_box

    def upload_media_file(self, video_path):
        print(f"⬆️ [X] Đang tải file video lên: {video_path}")
        input_selectors = [
            "input[type='file'][accept*='video']",
            "input[type='file'][data-testid='fileInput']",
            "input[type='file']",
        ]

        for selector in input_selectors:
            try:
                input_file = self.page.locator(selector).first
                input_file.wait_for(state="attached", timeout=8000)
                input_file.set_input_files(video_path)
                print(f"✅ [X] Đã đẩy file qua thẻ input: {selector}")
                return
            except Exception:
                continue

        media_button_selectors = [
            "div[aria-label='Add photos or video']",
            "div[data-testid='attachments']",
            "div[role='button'][aria-label*='Media']",
        ]

        for selector in media_button_selectors:
            try:
                btn = self.page.locator(selector).first
                if btn.is_visible(timeout=3000):
                    print(f"👉 [X] Đang bấm nút Media: {selector}")
                    with self.page.expect_file_chooser() as fc_info:
                        HumanBehavior.click(self.page, btn)
                    fc_info.value.set_files(video_path)
                    print("✅ [X] Đã đẩy file qua hộp chọn file.")
                    return
            except Exception:
                continue

        raise Exception("Không tìm thấy nút hoặc input tải media của X.")

    def fill_x_text(self, text_box, post_text):
        print("📝 [X] Đang điền nội dung bài đăng...")
        HumanBehavior.click(self.page, text_box)
        time.sleep(random.uniform(0.4, 0.8))
        try:
            text_box.fill("")
        except Exception:
            try:
                text_box.evaluate("el => el.textContent = ''")
            except Exception:
                self.page.keyboard.press("Control+A")
                self.page.keyboard.press("Backspace")
        time.sleep(random.uniform(0.4, 0.8))
        
        self.page.keyboard.insert_text(post_text)
            
        print(f"✅ [X] Đã điền nội dung: '{post_text[:80]}...'")
        time.sleep(random.uniform(0.8, 1.2))
        self.page.keyboard.press("Escape")
        time.sleep(random.uniform(0.8, 1.2))

    def click_x_post_button(self, is_schedule=False):
        if is_schedule:
            post_selectors = [
                "div[data-testid='tweetButtonSchedule']",
                "button:has-text('Schedule')",
                "div[role='button']:has-text('Schedule')",
                "button:has-text('Lên lịch')",
                "div[role='button']:has-text('Lên lịch')",
            ]
        else:
            post_selectors = [
                "div[data-testid='tweetButton']",
                "div[data-testid='tweetButtonInline']",
                "button:has-text('Post')",
                "div[role='button']:has-text('Post')",
                "button:has-text('Đăng')",
                "div[role='button']:has-text('Đăng')",
            ]

        for selector in post_selectors:
            try:
                btn = self.page.locator(selector).first
                if btn.is_visible(timeout=3000) and btn.is_enabled():
                    print(f"🚀 [X] Đang bấm nút Post/Đăng: {selector}")
                    HumanBehavior.click(self.page, btn, force=True)
                    return
            except Exception:
                continue

        raise Exception("Không tìm thấy nút Post/Đăng khả dụng trên X.")

    def upload(self, video_filename: str, post_text: str, schedule_time=None, click_post=False):
        post_text = extract_and_append_hashtags(post_text)
        
        if len(post_text) > 280:
            print(f"⚠️ [CẢNH BÁO X] Nội dung dài {len(post_text)} ký tự (>280). Hệ thống sẽ tự động cắt bớt để nút Đăng/Lên lịch không bị khóa!")
            post_text = post_text[:277] + "..."
            
        video_path = self.get_video_path(video_filename)

        if not os.path.exists(video_path):
            print(f"❌ [X] Không tìm thấy file video: {video_path}")
            return

        self.start_browser(headless=False)

        try:
            print("🌐 [X] Đang truy cập trang soạn bài...")
            self.page.goto("https://x.com/compose/post")
            self.page.wait_for_load_state("domcontentloaded")
            time.sleep(5)

            if "login" in self.page.url.lower():
                raise Exception("Profile X chưa đăng nhập hoặc phiên đăng nhập đã hết hạn.")

            self.dismiss_x_popups()
            text_box = self.ensure_compose_open()
            self.upload_media_file(video_path)
            print("⏳ [X] Đang chờ hệ thống xử lý preview/upload media...")
            time.sleep(8)
            self.fill_x_text(text_box, post_text)
            
            if schedule_time:
                print(f"🕒 [X] Bắt đầu tiến trình lên lịch cho: {schedule_time}")
                try:
                    target_time = datetime.datetime.strptime(schedule_time, "%Y-%m-%d %H:%M")
                    month_val = str(target_time.month)
                    day_val = str(target_time.day)
                    year_val = str(target_time.year)
                    hour_val = str(target_time.hour % 12 or 12)
                    minute_val = str(target_time.minute)
                    ampm_val = "am" if target_time.hour < 12 else "pm"
                    
                    schedule_btn = self.page.locator("button[data-testid='scheduleOption']").first
                    if schedule_btn.is_visible(timeout=5000):
                        HumanBehavior.click(self.page, schedule_btn)
                        time.sleep(2)
                        
                        self.page.locator("#SELECTOR_1").select_option(value=month_val)
                        self.page.locator("#SELECTOR_2").select_option(value=day_val)
                        self.page.locator("#SELECTOR_3").select_option(value=year_val)
                        self.page.locator("#SELECTOR_4").select_option(value=hour_val)
                        self.page.locator("#SELECTOR_5").select_option(value=minute_val)
                        self.page.locator("#SELECTOR_6").select_option(value=ampm_val)
                        time.sleep(1)
                        
                        confirm_btn = self.page.locator("button[data-testid='scheduledConfirmationPrimaryAction']")
                        HumanBehavior.click(self.page, confirm_btn)
                        time.sleep(2)
                        print(f"✅ [X] Đã cấu hình lên lịch thành công cho: {target_time.strftime('%Y-%m-%d %H:%M')}")
                    else:
                        print("⚠️ [X] Không tìm thấy nút Lên lịch (Schedule Option).")
                except Exception as ex:
                    print(f"⚠️ [X] Lỗi khi cấu hình lên lịch: {ex}")

            if click_post:
                if schedule_time:
                    print("🚀 [X] Đang bấm nút LÊN LỊCH...")
                    self.click_x_post_button(is_schedule=True)
                else:
                    print("🚀 [X] Đang bấm nút ĐĂNG (POST)...")
                    self.click_x_post_button(is_schedule=False)
                    
                # Check for standard overlays/popups after publishing in X
                print("⏳ Đang theo dõi tiến trình hoàn tất và các popup đề xuất nếu có (tối đa 10 giây)...")
                start_p = time.time()
                while time.time() - start_p < 10.0:
                    try:
                        dialog = self.page.locator("div[role='dialog'], [class*='modal'], [class*='dialog']").last
                        if dialog.is_visible():
                            print("⚠️ [X] Phát hiện popup xuất hiện sau khi click đăng bài.")
                            for kw in ["Not now", "Got it", "Đã hiểu", "Done", "Hoàn tất", "Close", "Đóng", "Skip", "Bỏ qua"]:
                                btn = dialog.locator(f"button:has-text('{kw}'), div[role='button']:has-text('{kw}')").first
                                if btn.is_visible():
                                    print(f"👉 [X] Bấm nút đóng popup: '{kw}'")
                                    HumanBehavior.click(self.page, btn)
                                    time.sleep(1)
                                    break
                    except Exception:
                        pass
                    time.sleep(1.0)
                if schedule_time:
                    print("🎉 [X] Lên lịch bài THÀNH CÔNG!")
                else:
                    print("🎉 [X] Đăng bài THÀNH CÔNG!")
            else:
                screenshot_path = os.path.join(self.project_root, "screenshots", "x_success_test.png")
                self.page.screenshot(path=screenshot_path)
                print(f"📸 [X] Chế độ thử nghiệm: đã chụp màn hình tại: {screenshot_path}")
                self.page.wait_for_timeout(5000)
        except Exception as err:
            print(f"❌ [X] Có lỗi xảy ra trong quá trình thao tác: {err}")
            screenshot_path = os.path.join(self.project_root, "screenshots", "x_error_screenshot.png")
            try:
                self.page.screenshot(path=screenshot_path)
                print(f"📸 [X] Đã chụp ảnh màn hình lỗi tại: {screenshot_path}")
            except Exception as img_err:
                pass
        finally:
            self.close_browser()

def upload_to_x(video_filename, post_text, schedule_time=None, click_post=False, browser_context=None):
    engine = XEngine(browser_context)
    engine.upload(video_filename, post_text, schedule_time, click_post)

if __name__ == "__main__":
    test_text = "Thử nghiệm lên lịch thật 1 video từ hệ thống AutoPost! #test #automation"
    target_time = (datetime.datetime.now() + datetime.timedelta(hours=2)).replace(minute=30)
    schedule_str = target_time.strftime("%Y-%m-%d %H:%M")
    upload_to_x("uploads/3D_NTR_The 30-Chew Rule.mp4", test_text, schedule_time=schedule_str, click_post=False)
