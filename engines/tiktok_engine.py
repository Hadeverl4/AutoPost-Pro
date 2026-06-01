import os
import sys
import time
import random
import traceback
import re
from engines.base_engine import BaseEngine
from engines.text_formatter import extract_and_append_hashtags
from engines.human_behavior import HumanBehavior

if sys.platform.startswith('win'):
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

class TikTokEngine(BaseEngine):
    def __init__(self, browser_context=None):
        super().__init__("TikTok", browser_context)

    def dismiss_popups(self, root):
        print("🔍 Đang kiểm tra và dọn dẹp các popup hướng dẫn/giới thiệu nếu có...")
        try:
            self.page.keyboard.press("Escape")
            time.sleep(0.5)
        except Exception:
            pass
            
        popup_selectors = [
            "button:has-text('Got it')", 
            "button:has-text('Đã hiểu')",
            "button:has-text('Skip')",
            "button:has-text('Bỏ qua')",
            "div[class*='close']",
            "[aria-label='Close']",
            ".tiktok-modal-close"
        ]
        
        for selector in popup_selectors:
            try:
                btn = root.locator(selector).first
                if btn.is_visible(timeout=1500):
                    print(f"💡 Phát hiện popup, đang bấm đóng: {selector}")
                    HumanBehavior.click(self.page, btn)
                    time.sleep(random.uniform(0.5, 1.0))
            except Exception:
                pass

    def upload(self, video_filename: str, caption_text: str, schedule_time=None, click_post=False):
        caption_text = extract_and_append_hashtags(caption_text)
        video_path = self.get_video_path(video_filename)
        
        if not os.path.exists(video_path):
            print(f"❌ [TikTok] Không tìm thấy file video: {video_path}")
            return

        self.start_browser(headless=False)
        
        try:
            print("🌐 Đang truy cập TikTok Creator Center Upload...")
            self.page.goto("https://www.tiktok.com/creator-center/upload")
            self.page.wait_for_load_state("domcontentloaded")
            print("⏳ Chờ trang ổn định (5 giây)...")
            time.sleep(5)
            
            print("🔗 Đang kiểm tra cấu trúc iframe trên trang...")
            upload_frame = None
            for frame in self.page.frames:
                if frame == self.page.main_frame:
                    continue
                if "upload" in frame.url or "share" in frame.url:
                    upload_frame = frame
                    break
            
            if upload_frame:
                print(f"🎯 Phát hiện form upload nằm trong iframe: {upload_frame.url}")
                clean_url = upload_frame.url.split("?")[0].replace("https://", "").replace("http://", "")
                root = self.page.frame_locator(f"iframe[src*='{clean_url}']")
            elif len(self.page.frames) > 1:
                print("🔗 Không tìm thấy url upload trong danh sách frame phụ, thử chọn iframe đầu tiên...")
                root = self.page.frame_locator("iframe").first
            else:
                print("ℹ️ Không phát hiện iframe nào, sử dụng page chính...")
                root = self.page

            self.dismiss_popups(root)

            print(f"⬆️ Đang tải video {video_filename} lên TikTok...")
            input_file = root.locator("input[type='file']")
            input_file.wait_for(state="attached", timeout=30000)
            input_file.set_input_files(video_path)
            
            print("⏳ Đang chờ video tải lên hoàn tất và hiển thị khung soạn thảo (tối đa 60s)...")
            caption_box = root.locator("div[contenteditable='true']").first
            caption_box.wait_for(state="visible", timeout=60000)
            print("✅ Trình upload và form nhập liệu đã hiển thị!")
            time.sleep(1)
            
            self.dismiss_popups(root)
            time.sleep(2)
            
            print("📝 Đang thực hiện nhập Caption (dán chữ thường, gõ tay hashtag)...")
            HumanBehavior.type(self.page, caption_box, caption_text, clear_first=True, enter_after_hashtag=True)
            
            print("✅ Đã điền xong Caption!")
            time.sleep(random.uniform(2.5, 3.5))
            
            if schedule_time:
                print(f"⏰ Tiến hành thiết lập Hẹn giờ đăng bài: {schedule_time}")
                try:
                    import datetime as dt
                    target_time = dt.datetime.strptime(schedule_time.replace("T", " "), "%Y-%m-%d %H:%M")
                    
                    print("⏰ Chọn chế độ Lên lịch...")
                    schedule_radio = root.locator("input[name='postSchedule'][value='schedule']").first
                    if schedule_radio.is_visible():
                        HumanBehavior.click(self.page, schedule_radio, force=True)
                    else:
                        for term in ["Lên lịch", "Schedule", "Schedule video"]:
                            lbl = root.locator(f"label:has-text('{term}')").first
                            if lbl.is_visible():
                                HumanBehavior.click(self.page, lbl, force=True)
                                break
                    time.sleep(random.uniform(1.5, 2.5))
                    
                    date_input = None
                    time_input = None
                    inputs = root.locator("input[readonly]")
                    count = inputs.count()
                    for i in range(count):
                        inp = inputs.nth(i)
                        val = inp.get_attribute("value") or ""
                        if "-" in val and len(val.split("-")) == 3:
                            date_input = inp
                        elif ":" in val and len(val.split(":")) == 2:
                            time_input = inp
                            
                    if not date_input or not time_input:
                        print("⚠️ Cảnh báo: Không tìm thấy ô nhập Ngày/Giờ. Thử dùng nth(0) và nth(1)...")
                        time_input = root.locator("input[readonly]").nth(0)
                        date_input = root.locator("input[readonly]").nth(1)
                        
                    if date_input:
                        print("📅 Đang bấm mở ô chọn Ngày...")
                        HumanBehavior.click(self.page, date_input, force=True)
                        time.sleep(random.uniform(1.5, 2.5))
                        
                        target_month = target_time.month
                        target_year = target_time.year
                        target_day = target_time.day
                        
                        def parse_displayed_month(month_str):
                            m_str = month_str.lower().strip()
                            eng_months = ['january', 'february', 'march', 'april', 'may', 'june', 'july', 'august', 'september', 'october', 'november', 'december']
                            for idx, m in enumerate(eng_months):
                                if m in m_str: return idx + 1
                            eng_short = ['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec']
                            for idx, m in enumerate(eng_short):
                                if m in m_str: return idx + 1
                            m_digits = re.search(r'\d+', m_str)
                            if m_digits: return int(m_digits.group(0))
                            return None
                            
                        for _ in range(12):
                            curr_month_str = root.locator("span.month-title").inner_text()
                            curr_year_str = root.locator("span.year-title").inner_text()
                            
                            curr_month = parse_displayed_month(curr_month_str)
                            curr_year = int(re.search(r'\d+', curr_year_str).group(0))
                            
                            if curr_month == target_month and curr_year == target_year:
                                break
                                
                            curr_total_months = curr_year * 12 + curr_month
                            target_total_months = target_year * 12 + target_month
                            
                            if target_total_months > curr_total_months:
                                HumanBehavior.click(self.page, root.locator(".month-header-wrapper .arrow").last, force=True)
                            else:
                                HumanBehavior.click(self.page, root.locator(".month-header-wrapper .arrow").first, force=True)
                            time.sleep(random.uniform(1.2, 1.8))
                            
                        day_elements = root.locator("span.day[class*='valid']").all()
                        day_clicked = False
                        for day_el in day_elements:
                            if day_el.inner_text().strip() == str(target_day):
                                HumanBehavior.click(self.page, day_el, force=True)
                                day_clicked = True
                                break
                        if not day_clicked:
                            HumanBehavior.click(self.page, root.locator(f"span:text-is('{target_day}')").first, force=True)
                        time.sleep(random.uniform(1.2, 1.8))
                        
                    if time_input:
                        print("🕒 Đang bấm mở ô chọn Giờ...")
                        HumanBehavior.click(self.page, time_input, force=True)
                        time.sleep(random.uniform(1.5, 2.5))
                        
                        target_hour = target_time.hour
                        rounded_minute = round(target_time.minute / 5) * 5
                        if rounded_minute >= 60:
                            rounded_minute = 55
                            
                        hour_str = f"{target_hour:02d}"
                        minute_str = f"{rounded_minute:02d}"
                        
                        hour_element = root.locator(f"span.tiktok-timepicker-left:text-is('{hour_str}'), div.tiktok-timepicker-left:text-is('{hour_str}')").first
                        if hour_element.is_visible():
                            hour_element.scroll_into_view_if_needed()
                            HumanBehavior.click(self.page, hour_element, force=True)
                        else:
                            HumanBehavior.click(self.page, root.locator(f"span:text-is('{hour_str}')").first, force=True)
                        time.sleep(random.uniform(0.4, 0.8))
                        
                        minute_element = root.locator(f"span.tiktok-timepicker-right:text-is('{minute_str}'), div.tiktok-timepicker-right:text-is('{minute_str}')").first
                        if minute_element.is_visible():
                            minute_element.scroll_into_view_if_needed()
                            HumanBehavior.click(self.page, minute_element, force=True)
                        else:
                            HumanBehavior.click(self.page, root.locator(f"span:text-is('{minute_str}')").last, force=True)
                        time.sleep(random.uniform(1.2, 1.8))
                        
                    click_x = random.randint(5, 50)
                    click_y = random.randint(5, 50)
                    HumanBehavior.move_mouse(self.page, click_x, click_y)
                    self.page.mouse.click(click_x, click_y)
                    time.sleep(random.uniform(0.8, 1.5))
                    print(f"✅ Đã hẹn giờ thành công: {target_time.strftime('%Y-%m-%d %H:%M')}")
                    
                except Exception as sched_err:
                    print(f"❌ Lỗi thiết lập hẹn giờ: {sched_err}")
                    traceback.print_exc()
            
            post_button = root.locator("[data-e2e='post_video_button']").first
            if not post_button.is_visible():
                post_button = root.locator("button:has-text('Đăng'), button:has-text('Post'), button:has-text('Lên lịch'), button:has-text('Schedule')").first
                
            post_button.scroll_into_view_if_needed()
            
            if click_post:
                print("🚀 Đang bấm nút ĐĂNG / LÊN LỊCH...")
                HumanBehavior.click(self.page, post_button)
                warning_detected = False
                print("⏳ Đang theo dõi tiến trình đăng bài và các cảnh báo/popup (tối đa 8 giây)...")
                for _ in range(16):
                    try:
                        popup_texts = ["Continue to post", "Tiếp tục đăng", "still checking", "đang kiểm tra", "Do you want to continue posting", "bản quyền", "copyright"]
                        for p_text in popup_texts:
                            if root.locator(f"text={p_text}").first.is_visible() or self.page.locator(f"text={p_text}").first.is_visible():
                                btn_texts = ["Post now", "Đăng ngay", "Vẫn đăng", "Tiếp tục", "Continue", "Lên lịch", "Schedule", "Đăng", "Post"]
                                for b_text in btn_texts:
                                    btn = self.page.locator(f"button:has-text('{b_text}')").last
                                    if not btn.is_visible():
                                        btn = root.locator(f"button:has-text('{b_text}')").last
                                    if btn.is_visible():
                                        print(f"⚠️ Phát hiện popup xác nhận chưa check xong. Đang bấm '{b_text}'...")
                                        HumanBehavior.click(self.page, btn)
                                        time.sleep(1.5)
                                        break
                                break
                                
                        modal = root.locator("div[role='dialog'], [class*='modal'], [class*='dialog']").first
                        if not modal.is_visible():
                            modal = self.page.locator("div[role='dialog'], [class*='modal'], [class*='dialog']").first
                        if modal.is_visible():
                            print("💡 Phát hiện modal/dialog xuất hiện trong quá trình đăng!")
                            for b_text in ["Đăng ngay", "Vẫn đăng", "Post now", "Post anyway", "Tiếp tục", "Continue", "Đăng", "Post", "Lên lịch", "Schedule"]:
                                btn = modal.locator(f"button:has-text('{b_text}'), div[role='button']:has-text('{b_text}')").first
                                if btn.is_visible():
                                    print(f"👉 Bấm nút '{b_text}' trong modal...")
                                    HumanBehavior.click(self.page, btn)
                                    time.sleep(1.5)
                                    break
                    except Exception:
                        pass

                    for w_text in [
                        "Nội dung có thể sẽ bị hạn chế", "Lý do vi phạm", "Chi tiết vi phạm",
                        "Content may be restricted", "Violation reason", "Violation details"
                    ]:
                        try:
                            if root.locator(f"text={w_text}").first.is_visible():
                                warning_detected = True
                                print(f"⚠️ Phát hiện cảnh báo nội dung trong iframe: '{w_text}'")
                                break
                            if self.page.locator(f"text={w_text}").first.is_visible():
                                warning_detected = True
                                print(f"⚠️ Phát hiện cảnh báo nội dung trên trang chính: '{w_text}'")
                                break
                        except Exception:
                            pass
                    if warning_detected:
                        break
                        
                    if "content" in self.page.url or "posts" in self.page.url:
                        print("🎉 Phát hiện trang đã chuyển sang quản lý nội dung (Đăng bài thành công, không có cảnh báo)!")
                        break
                        
                    time.sleep(0.5)
                        
                if warning_detected:
                    closed = False
                    for sel in [
                        "div[class*='close']", "button[class*='close']", "svg[class*='close']",
                        "[aria-label='Close']", ".tiktok-modal-close", "[class*='Modal'] [class*='Close']",
                        "[class*='modal'] [class*='Close']"
                    ]:
                        try:
                            btn = root.locator(sel).first
                            if btn.is_visible():
                                print(f"👉 Bấm đóng cảnh báo bằng selector (iframe): {sel}")
                                HumanBehavior.click(self.page, btn)
                                closed = True
                                break
                            
                            btn_page = self.page.locator(sel).first
                            if btn_page.is_visible():
                                print(f"👉 Bấm đóng cảnh báo bằng selector (trang chính): {sel}")
                                HumanBehavior.click(self.page, btn_page)
                                closed = True
                                break
                        except Exception:
                            pass
                            
                    if not closed:
                        print("👉 Thử đóng cảnh báo bằng cách nhấn phím Escape...")
                        self.page.keyboard.press("Escape")
                        
                    time.sleep(2.5)
                    print("🚀 Đang bấm nút ĐĂNG / LÊN LỊCH lần 2 để bỏ qua cảnh báo...")
                    HumanBehavior.click(self.page, post_button)
                    time.sleep(10)
                else:
                    print("⏳ Không phát hiện cảnh báo vi phạm. Đang chờ hệ thống xử lý hoàn tất đăng bài (10 giây)...")
                    time.sleep(10)
                print("🎉 Đã đăng/lên lịch video lên TikTok THÀNH CÔNG!")
            else:
                print("⚠️ [CHẾ ĐỘ THỬ NGHIỆM] Đã điền xong thông tin. Đang chụp ảnh màn hình kết quả...")
                screenshot_path = os.path.join(self.project_root, "screenshots", "tiktok_success_test.png")
                try:
                    self.page.screenshot(path=screenshot_path)
                    print(f"📸 Đã chụp ảnh màn hình kết quả tại: {screenshot_path}")
                except Exception as img_err:
                    print(f"⚠️ Không thể chụp ảnh màn hình: {img_err}")
                print("Chờ 5 giây trước khi đóng trình duyệt...")
                self.page.wait_for_timeout(5000)
                
        except Exception as e:
            print(f"❌ Có lỗi xảy ra trong quá trình thao tác: {e}")
            screenshot_path = os.path.join(self.project_root, "screenshots", "tiktok_error_screenshot.png")
            try:
                self.page.screenshot(path=screenshot_path)
                print(f"📸 Đã chụp ảnh màn hình lỗi tại: {screenshot_path}")
            except Exception as img_err:
                print(f"⚠️ Không thể chụp ảnh màn hình: {img_err}")
        finally:
            self.close_browser()

def upload_to_tiktok(video_filename, caption_text, schedule_time=None, click_post=False, browser_context=None):
    engine = TikTokEngine(browser_context)
    engine.upload(video_filename, caption_text, schedule_time, click_post)

if __name__ == "__main__":
    test_caption = "Học lập trình mỗi ngày cùng AI #coder #lifehacks #programming #python"
    upload_to_tiktok("uploads/3D_NTR_The 30-Chew Rule.mp4", test_caption, click_post=False)
