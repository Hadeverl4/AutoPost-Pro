import os
import sys
import time
import random
import traceback
import re
from engines.base_engine import BaseEngine
from engines.text_formatter import extract_and_append_hashtags
from engines.human_behavior import HumanBehavior
from core.locator_healer import LocatorHealer, LocatorIntent

if sys.platform.startswith('win'):
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

class TikTokEngine(BaseEngine):
    def __init__(self, browser_context=None):
        super().__init__("TikTok", browser_context)

    def locator_healer(self, target=None):
        return LocatorHealer(target or self.page, "TikTok")

    def click_with_healer(self, intent: LocatorIntent, clicker=None, target=None):
        return self.locator_healer(target).click(intent, clicker=clicker)

    def _target_clock_parts(self, target_time):
        hour_24 = target_time.hour
        hour_12 = hour_24 % 12 or 12
        ampm = "AM" if hour_24 < 12 else "PM"
        return hour_24, hour_12, ampm

    def click_schedule_mode(self, root):
        direct_selectors = [
            "input[name='postSchedule'][value='schedule']",
            "label:has-text('Lên lịch')",
            "label:has-text('Schedule')",
            "button:has-text('Lên lịch')",
            "button:has-text('Schedule')",
        ]
        for selector in direct_selectors:
            try:
                locator = root.locator(selector).first
                if locator.is_visible(timeout=1500):
                    print(f"👉 [TikTok] Chọn chế độ Schedule bằng selector trực tiếp: {selector}")
                    HumanBehavior.click(self.page, locator, force=True)
                    return True
            except Exception:
                continue

        intent = LocatorIntent(
            action="schedule_mode",
            selectors=[
                "label:has-text('Lên lịch')",
                "label:has-text('Schedule')",
                "button:has-text('Lên lịch')",
                "button:has-text('Schedule')",
                "div[role='radio']",
                "label",
                "button",
            ],
            texts=["Lên lịch", "Schedule", "Schedule video"],
            roles=["radio", "button"],
            aria_labels=["Lên lịch", "Schedule", "Schedule video"],
            context_terms=["schedule", "lên lịch", "post schedule"],
            negative_terms=["post now", "đăng ngay", "draft", "bản nháp"],
            threshold=50,
        )
        print("🎯 [TikTok] Đang xác định chế độ hẹn lịch...")
        return self.click_with_healer(
            intent,
            clicker=lambda locator: HumanBehavior.click(self.page, locator, force=True),
            target=root,
        )

    def click_publish_button(self, root, is_schedule=False):
        if is_schedule:
            intent = LocatorIntent(
                action="publish_schedule",
                selectors=[
                    "[data-e2e='post_video_button']",
                    "button:has-text('Lên lịch')",
                    "button:has-text('Schedule')",
                    "div[role='button']:has-text('Lên lịch')",
                    "div[role='button']:has-text('Schedule')",
                ],
                texts=["Lên lịch", "Schedule"],
                roles=["button"],
                aria_labels=["Lên lịch", "Schedule"],
                region="footer-right",
                context_terms=["schedule", "lên lịch", "post"],
                negative_terms=["draft", "bản nháp", "cancel", "hủy"],
                dangerous=True,
                threshold=55,
            )
        else:
            intent = LocatorIntent(
                action="publish_post",
                selectors=[
                    "[data-e2e='post_video_button']",
                    "button:has-text('Đăng')",
                    "button:has-text('Post')",
                    "div[role='button']:has-text('Đăng')",
                    "div[role='button']:has-text('Post')",
                ],
                texts=["Đăng", "Post"],
                roles=["button"],
                aria_labels=["Đăng", "Post"],
                region="footer-right",
                context_terms=["post", "đăng"],
                negative_terms=["schedule", "lên lịch", "draft", "bản nháp"],
                dangerous=True,
                threshold=55,
            )

        print("🎯 [TikTok] Đang xác định nút đăng/lên lịch cuối cùng...")
        return self.click_with_healer(
            intent,
            clicker=lambda locator: HumanBehavior.click(self.page, locator, force=True),
            target=root,
        )

    def _click_timepicker_value(self, root, selector_candidates, value_text, fallback_texts=None):
        fallback_texts = fallback_texts or []
        for selector in selector_candidates:
            try:
                candidate = root.locator(selector).filter(has_text=value_text).first
                if candidate.is_visible(timeout=1500):
                    candidate.scroll_into_view_if_needed()
                    HumanBehavior.click(self.page, candidate, force=True)
                    return True
            except Exception:
                pass

        for text in [value_text, *fallback_texts]:
            try:
                candidate = root.locator(f"span:text-is('{text}')").first
                if candidate.is_visible(timeout=1500):
                    candidate.scroll_into_view_if_needed()
                    HumanBehavior.click(self.page, candidate, force=True)
                    return True
            except Exception:
                pass
        return False

    def _set_tiktok_ampm(self, root, target_is_am):
        try:
            for inp in root.locator("input").all():
                value = (inp.get_attribute("value") or "").strip().upper()
                if value in ["AM", "PM", "SA", "CH"]:
                    current_is_am = value in ["AM", "SA"]
                    if current_is_am == target_is_am:
                        print(f"✅ [TikTok] AM/PM đã đúng sẵn: {value}")
                        return True

                    print(f"👉 [TikTok] Đang đổi AM/PM từ {value} sang {'AM' if target_is_am else 'PM'}...")
                    HumanBehavior.click(self.page, inp, force=True)
                    time.sleep(random.uniform(0.2, 0.5))

                    for key in ["ArrowUp", "a", "p", "s", "c"]:
                        self.page.keyboard.press(key)
                        time.sleep(random.uniform(0.15, 0.3))
                        new_value = (inp.get_attribute("value") or "").strip().upper()
                        if (new_value in ["AM", "SA"]) == target_is_am:
                            print(f"✅ [TikTok] AM/PM sau khi đổi: {new_value}")
                            return True
                    print(f"⚠️ [TikTok] Không xác nhận được AM/PM sau khi đổi, giá trị hiện tại: {inp.get_attribute('value')}")
                    return False
        except Exception as e:
            print(f"⚠️ [TikTok] Lỗi khi xử lý AM/PM: {e}")
        return False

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
                root = upload_frame
            elif len(self.page.frames) > 1:
                print("🔗 Không tìm thấy url upload trong danh sách frame phụ, thử chọn frame phụ đầu tiên...")
                root = self.page.frames[1]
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
                    hour_24, hour_12, ampm = self._target_clock_parts(target_time)
                    
                    print("⏰ Chọn chế độ Lên lịch...")
                    if not self.click_schedule_mode(root):
                        raise Exception("Không xác định được chế độ Lên lịch/Schedule của TikTok.")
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
                        
                        rounded_minute = round(target_time.minute / 5) * 5
                        if rounded_minute >= 60:
                            rounded_minute = 55
                            
                        hour_str = f"{hour_12:02d}"
                        minute_str = f"{rounded_minute:02d}"
                        print(f"🕒 [TikTok] Mục tiêu giờ/phút theo 12h: {hour_str}:{minute_str} {ampm} (từ giờ 24h {hour_24:02d})")
                        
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

                        self._set_tiktok_ampm(root, target_time.hour < 12)
                        time.sleep(random.uniform(0.5, 1.0))
                        print(f"✅ [TikTok] Đã chọn giờ mục tiêu: {hour_str}:{minute_str} {ampm}")
                        
                    click_x = random.randint(5, 50)
                    click_y = random.randint(5, 50)
                    HumanBehavior.move_mouse(self.page, click_x, click_y)
                    self.page.mouse.click(click_x, click_y)
                    time.sleep(random.uniform(0.8, 1.5))
                    print(f"✅ Đã hẹn giờ thành công: {target_time.strftime('%Y-%m-%d %H:%M')}")
                    
                except Exception as sched_err:
                    print(f"❌ Lỗi thiết lập hẹn giờ: {sched_err}")
                    traceback.print_exc()
            
            if click_post:
                from engines.publish_receipt import notices, read_receipt
                before = notices(self.page)
                print("🚀 Đang bấm nút ĐĂNG / LÊN LỊCH...")
                if not self.click_publish_button(root, is_schedule=bool(schedule_time)):
                    raise Exception("Không tìm thấy nút Đăng/Lên lịch khả dụng trên TikTok.")
                warning_detected = False
                print("⏳ Đang theo dõi tiến trình đăng bài và các cảnh báo/popup (tối đa 8 giây)...")
                for _ in range(16):
                    receipt = read_receipt(self.page, before, bool(schedule_time), timeout=0)
                    if receipt != "submitted_unverified":
                        return receipt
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
                        
                receipt = read_receipt(self.page, before, bool(schedule_time), timeout=0)
                if receipt != "submitted_unverified":
                    return receipt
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
                    if not self.click_publish_button(root, is_schedule=bool(schedule_time)):
                        raise Exception("Không thể bấm lại nút Đăng/Lên lịch sau cảnh báo của TikTok.")
                else:
                    print("⏳ Đang chờ TikTok xác nhận kết quả.")
                return read_receipt(self.page, before, bool(schedule_time))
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
            raise
        finally:
            self.close_browser()

def upload_to_tiktok(video_filename, caption_text, schedule_time=None, click_post=False, browser_context=None):
    engine = TikTokEngine(browser_context)
    return engine.upload(video_filename, caption_text, schedule_time, click_post)

if __name__ == "__main__":
    test_caption = "Học lập trình mỗi ngày cùng AI #coder #lifehacks #programming #python"
    upload_to_tiktok("uploads/3D_NTR_The 30-Chew Rule.mp4", test_caption, click_post=False)
