import os
import sys
import time
import datetime
import re
import random
from engines.base_engine import BaseEngine
from engines.text_formatter import extract_and_append_hashtags, split_caption_and_hashtags
from engines.human_behavior import HumanBehavior
from core.locator_healer import LocatorHealer, LocatorIntent

if sys.platform.startswith("win"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

class ThreadsEngine(BaseEngine):
    def __init__(self, browser_context=None):
        super().__init__("Threads", browser_context)

    def locator_healer(self):
        return LocatorHealer(self.page, "Threads")

    def click_with_healer(self, intent: LocatorIntent, clicker=None):
        return self.locator_healer().click(intent, clicker=clicker)

    def dismiss_threads_popups(self):
        print("🔍 [Threads] Đang kiểm tra và đóng popup nếu có...")
        try:
            self.page.keyboard.press("Escape")
            time.sleep(0.5)
        except Exception:
            pass

        popup_selectors = [
            "button:has-text('Not now')",
            "button:has-text('Later')",
            "button:has-text('Maybe later')",
            "button:has-text('Got it')",
            "div[role='button']:has-text('Not now')",
            "div[role='button'][aria-label='Close']",
            "div[role='button'][aria-label='Đóng']",
        ]

        for selector in popup_selectors:
            try:
                btn = self.page.locator(selector).first
                if btn.is_visible(timeout=1200):
                    print(f"👉 [Threads] Phát hiện popup, bấm đóng: {selector}")
                    HumanBehavior.click(self.page, btn)
                    time.sleep(random.uniform(0.5, 1.0))
            except Exception:
                pass

    def open_new_thread(self):
        print("📝 [Threads] Đang mở khung tạo bài mới...")

        # Nếu dialog đã mở sẵn, trả về textbox trong dialog luôn
        dialog_text_box = self.page.locator("div[role='dialog'] div[role='textbox'][contenteditable='true'], div[role='dialog'] textarea").first
        if dialog_text_box.is_visible():
            print("✅ [Threads] Khung soạn bài trong dialog đã hiển thị sẵn.")
            return dialog_text_box

        # Thử bấm vào khung "What's new?" / "Bạn đang nghĩ gì?" ở đầu bảng tin trước (nút khoanh đỏ)
        compose_intent = LocatorIntent(
            action="open_compose",
            selectors=[
                'div[role="button"]:has-text("What\'s new?")',
                "div[role='button']:has-text('Bạn đang nghĩ gì?')",
                'span:has-text("What\'s new?")',
                "span:has-text('Bạn đang nghĩ gì?')",
                "div[role='button']:has-text('New thread')",
                "button:has-text('New thread')",
                "svg[aria-label='New thread']",
                "svg[aria-label='Create']",
                "svg[aria-label='Tạo']",
                "a[href*='/intent/post']",
            ],
            texts=["What's new?", "Bạn đang nghĩ gì?", "New thread", "Create", "Tạo"],
            roles=["button"],
            aria_labels=["New thread", "Create", "Tạo"],
            context_terms=["What's new?", "Bạn đang nghĩ gì?", "New thread", "Create"],
            threshold=50,
        )
        if not self.click_with_healer(compose_intent, clicker=lambda locator: HumanBehavior.click(self.page, locator)):
            raise Exception("Không tìm thấy nút mở khung tạo bài viết của Threads.")
        time.sleep(random.uniform(1.5, 2.5))

        text_box = self.page.locator("div[role='dialog'] div[role='textbox'][contenteditable='true'], div[role='dialog'] textarea").first
        try:
            text_box.wait_for(state="visible", timeout=10000)
            print("✅ [Threads] Khung soạn bài đã hiển thị trong dialog.")
            return text_box
        except Exception:
            any_text_box = self.page.locator("div[role='textbox'][contenteditable='true'], textarea").first
            any_text_box.wait_for(state="visible", timeout=5000)
            print("✅ [Threads] Khung soạn bài đã hiển thị (fallback).")
            return any_text_box

    def upload_media_file(self, video_path):
        print(f"⬆️ [Threads] Đang tải file video lên: {video_path}")
        input_selectors = [
            "input[type='file'][accept*='video']",
            "input[type='file'][accept*='image']",
            "input[type='file']",
        ]

        for selector in input_selectors:
            try:
                input_file = self.page.locator(selector).first
                input_file.wait_for(state="attached", timeout=8000)
                input_file.set_input_files(video_path)
                print(f"✅ [Threads] Đã đẩy file qua thẻ input: {selector}")
                return
            except Exception:
                continue

        attach_selectors = [
            "div[role='button'][aria-label*='Attach']",
            "div[role='button'][aria-label*='Media']",
            "div[role='button'][aria-label*='Photo']",
            "div[role='button'][aria-label*='Video']",
            "svg[aria-label*='Attach']",
        ]

        for selector in attach_selectors:
            try:
                btn = self.page.locator(selector).first
                if btn.is_visible(timeout=3000):
                    print(f"👉 [Threads] Đang bấm nút đính kèm media: {selector}")
                    with self.page.expect_file_chooser() as fc_info:
                        HumanBehavior.click(self.page, btn)
                    fc_info.value.set_files(video_path)
                    print("✅ [Threads] Đã đẩy file qua hộp chọn file.")
                    return
            except Exception:
                continue

        raise Exception("Không tìm thấy nút hoặc input tải media của Threads.")

    def fill_threads_text(self, text_box, thread_text):
        print("📝 [Threads] Đang điền nội dung bài đăng...")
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

        description, hashtags = split_caption_and_hashtags(thread_text)
        
        if description:
            print("✍️ [Threads] Đang ghi mô tả và giữ nguyên bố cục xuống dòng...")
            self.page.keyboard.insert_text(description)
            time.sleep(random.uniform(0.8, 1.2))
            
        if hashtags:
            first_tag = hashtags[0]
            if description:
                self.page.keyboard.press("Enter")
                self.page.keyboard.press("Enter")
                time.sleep(random.uniform(0.4, 0.7))
                
            print(f"🏷️ [Threads] Đang gõ hashtag chủ đề/cộng đồng: '{first_tag}'")
            for char in first_tag:
                self.page.keyboard.type(char)
                time.sleep(random.uniform(0.05, 0.15))
            time.sleep(random.uniform(1.2, 1.8))
            self.page.keyboard.press("Enter")
            time.sleep(random.uniform(0.8, 1.2))
            
            # Threads chỉ cần duy nhất 1 hashtag chủ đề/cộng đồng, bỏ qua các hashtag phụ khác
            pass

        print(f"✅ [Threads] Đã điền nội dung và xử lý chủ đề thành công.")
        time.sleep(random.uniform(1.5, 2.5))

    def click_threads_post_button(self, is_scheduled=False):
        dialog = self.page.locator("div").filter(
            has=self.page.locator("div[role='textbox'][contenteditable='true'], textarea")
        )

        if is_scheduled:
            print("⏳ [Threads] Đang chờ nút đăng chuyển sang chế độ hẹn giờ...")
            try:
                dialog.locator("div[role='button']:has-text('Schedule'), button:has-text('Schedule'), div[role='button']:has-text('Lên lịch'), button:has-text('Lên lịch')").wait_for(state="visible", timeout=6000)
                time.sleep(1)
            except Exception:
                print("⚠️ [Threads] Hết thời gian chờ nút chuyển văn bản, tiến hành bấm theo các selector có sẵn...")
                
        if not dialog.first.is_visible():
            dialog = self.page 

        if is_scheduled:
            intent = LocatorIntent(
                action="schedule_post",
                selectors=[
                    "div[role='button']:has-text('Schedule')",
                    "button:has-text('Schedule')",
                    "div[role='button']:has-text('Lên lịch')",
                    "button:has-text('Lên lịch')",
                ],
                texts=["Schedule", "Lên lịch", "Schedule...", "Lên lịch..."],
                roles=["button"],
                aria_labels=["Schedule", "Lên lịch"],
                context_terms=["Schedule", "Lên lịch", "Publishing", "lên lịch"],
                negative_terms=["Post", "Đăng", "Next", "Tiếp"],
                dangerous=True,
                threshold=55,
            )
        else:
            intent = LocatorIntent(
                action="publish_post",
                selectors=[
                    "div[role='button']:has-text('Post')",
                    "button:has-text('Post')",
                    "div[role='button']:has-text('Đăng')",
                    "button:has-text('Đăng')",
                ],
                texts=["Post", "Đăng"],
                roles=["button"],
                aria_labels=["Post", "Đăng"],
                context_terms=["Post", "Đăng", "Share", "Chia sẻ"],
                negative_terms=["Schedule", "Lên lịch", "Draft", "Bản nháp"],
                dangerous=True,
                threshold=55,
            )

        print("🎯 [Threads] Đang xác định nút đăng/lên lịch...")
        if not self.click_with_healer(intent, clicker=lambda locator: HumanBehavior.click(self.page, locator)):
            raise Exception("Không tìm thấy nút Post/Đăng/Lên lịch khả dụng trên Threads.")

    def upload(self, video_filename: str, thread_text: str, schedule_time=None, click_post=False):
        thread_text = extract_and_append_hashtags(thread_text)
        video_path = self.get_video_path(video_filename)

        if not os.path.exists(video_path):
            print(f"❌ [Threads] Không tìm thấy file video: {video_path}")
            return

        self.start_browser(headless=False)

        try:
            print("🌐 [Threads] Đang truy cập Threads...")
            self.page.goto("https://www.threads.net/")
            self.page.wait_for_load_state("domcontentloaded")
            time.sleep(6)

            if "login" in self.page.url.lower():
                raise Exception("Profile Threads chưa đăng nhập hoặc phiên đăng nhập đã hết hạn.")

            self.dismiss_threads_popups()
            text_box = self.open_new_thread()
            self.fill_threads_text(text_box, thread_text)
            self.upload_media_file(video_path)
            print("⏳ [Threads] Đang chờ hệ thống xử lý preview/upload media...")
            time.sleep(10)
            
            if schedule_time:
                print(f"🕒 [Threads] Bắt đầu tiến trình lên lịch cho: {schedule_time}")
                try:
                    target_time = datetime.datetime.strptime(schedule_time, "%Y-%m-%d %H:%M")
                    day_val = str(target_time.day)
                    hour_val = f"{target_time.hour % 12 or 12:02d}"
                    minute_val = f"{target_time.minute:02d}"
                    ampm_val = "AM" if target_time.hour < 12 else "PM"
                    
                    dialog = self.page.locator("div[role='dialog']").last
                    more_btn = dialog.locator("div[role='button']:has(svg[aria-label='More']), div[role='button']:has(svg[aria-label='Khác'])").first
                    more_btn.wait_for(state="visible", timeout=5000)
                    HumanBehavior.click(self.page, more_btn)
                    time.sleep(random.uniform(1.5, 2.5))
                    if True:
                        
                        menu_container = self.page.locator("div[role='menu']").last
                        menu_container.wait_for(state="visible", timeout=5000)
                        schedule_intent = LocatorIntent(
                            action="open_schedule",
                            selectors=[
                                "div[role='menuitem']:has-text('Schedule')",
                                "div[role='button']:has-text('Schedule')",
                                "div[role='menuitem']:has-text('Lên lịch')",
                                "div[role='button']:has-text('Lên lịch')",
                            ],
                            texts=["Schedule", "Lên lịch"],
                            roles=["menuitem", "button"],
                            aria_labels=["Schedule", "Lên lịch"],
                            context_terms=["Schedule", "Lên lịch", "More options", "Khác"],
                            negative_terms=["Post", "Đăng"],
                            threshold=50,
                        )
                        if not self.click_with_healer(schedule_intent, clicker=lambda locator: HumanBehavior.click(self.page, locator, force=True)):
                            raise Exception("Không xác định được mục Lên lịch trong menu Threads.")
                        time.sleep(random.uniform(1.5, 2.5))
                                
                        try:
                            picker_container = self.page.locator("div[role='menu']").filter(
                                has=self.page.locator("input[placeholder='hh']")
                            ).last
                            picker_container.wait_for(state="visible", timeout=5000)
                            
                            target_month = target_time.month
                            target_year = target_time.year
                            target_day = target_time.day
                            
                            def parse_threads_header(header_text):
                                text = header_text.lower().strip()
                                year_match = re.search(r'\b(202\d)\b', text)
                                if not year_match:
                                    return None, None
                                year = int(year_match.group(1))
                                
                                eng_months = ['january', 'february', 'march', 'april', 'may', 'june', 'july', 'august', 'september', 'october', 'november', 'december']
                                for idx, m in enumerate(eng_months):
                                    if m in text: return idx + 1, year
                                    
                                eng_short = ['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec']
                                for idx, m in enumerate(eng_short):
                                    if m in text: return idx + 1, year
                                    
                                m_digits = re.search(r'(?:tháng|thg)\s*(\d+)', text)
                                if m_digits: return int(m_digits.group(1)), year
                                
                                digits = re.findall(r'\b\d+\b', text)
                                for d in digits:
                                    val = int(d)
                                    if 1 <= val <= 12 and val != year:
                                        return val, year
                                return None, year

                            print("📅 [Threads] Đang điều hướng lịch...")
                            for _ in range(12):
                                header_text = ""
                                prev_btn = picker_container.locator("button[aria-label='Previous Month'], button[aria-label='Tháng trước'], button[aria-label*='Prev'], button[aria-label*='trước']").first
                                if prev_btn.is_visible():
                                    h2_el = prev_btn.locator("xpath=../preceding-sibling::div//h2").first
                                    if not h2_el.is_visible():
                                        h2_el = prev_btn.locator("xpath=../../div//h2").first
                                    if h2_el.is_visible():
                                        header_text = h2_el.inner_text()
                                        
                                if not header_text:
                                    h2_el = picker_container.locator("h2").first
                                    if h2_el.is_visible() and h2_el.inner_text().strip() not in ["For you", "Dành cho bạn"]:
                                        header_text = h2_el.inner_text()
                                    else:
                                        for cls in ["xuxw1ft", "xlyipyv"]:
                                            span_el = picker_container.locator(f"span[class*='{cls}']").first
                                            if span_el.is_visible() and span_el.inner_text().strip() not in ["For you", "Dành cho bạn"]:
                                                header_text = span_el.inner_text()
                                                break
                                            
                                if not header_text:
                                    print("⚠️ [Threads] Không tìm thấy tiêu đề tháng/năm trên lịch.")
                                    break
                                    
                                curr_month, curr_year = parse_threads_header(header_text)
                                if not curr_month or not curr_year:
                                    print(f"⚠️ [Threads] Không thể phân tích tiêu đề: '{header_text}'")
                                    break
                                    
                                if curr_month == target_month and curr_year == target_year:
                                    print(f"✅ [Threads] Đã đến tháng mục tiêu: {header_text}")
                                    break
                                    
                                curr_total_months = curr_year * 12 + curr_month
                                target_total_months = target_year * 12 + target_month
                                
                                prev_month_btn = picker_container.locator("button[aria-label='Previous Month'], button[aria-label='Tháng trước'], button[aria-label*='Prev'], button[aria-label*='trước']").first
                                next_month_btn = picker_container.locator("button[aria-label='Next Month'], button[aria-label='Tháng sau'], button[aria-label*='Next'], button[aria-label*='sau']").first
                                
                                if target_total_months > curr_total_months:
                                    if next_month_btn.is_visible():
                                        HumanBehavior.click(self.page, next_month_btn)
                                    else:
                                        break
                                  
                                else:
                                    if prev_month_btn.is_visible():
                                        HumanBehavior.click(self.page, prev_month_btn)
                                    else:
                                        break
                                time.sleep(random.uniform(1.2, 1.8))
                                
                            day_cells = picker_container.locator("div[role='gridcell'], [role='button'][aria-label]").all()
                            day_clicked = False
                            
                            eng_months_short = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
                            eng_months_long = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']
                            target_month_name_en_short = eng_months_short[target_month - 1].lower()
                            target_month_name_en_long = eng_months_long[target_month - 1].lower()
                            target_month_name_vi = f"tháng {target_month}"
                            target_month_name_vi_short = f"thg {target_month}"
                            
                            for cell in day_cells:
                                label = (cell.get_attribute("aria-label") or "").lower()
                                text = (cell.inner_text() or "").lower()
                                combined = f"{label} {text}"
                                if not combined.strip():
                                    continue
                                    
                                has_day = f" {target_day}," in combined or f" {target_day} " in combined or combined.endswith(f" {target_day}") or f"ngày {target_day}" in combined or combined.startswith(f"{target_day} ") or f", {target_day} " in combined or f" {target_day} thg" in combined or f" {target_day} tháng" in combined
                                if not has_day and target_day < 10:
                                    has_day = f" 0{target_day}," in combined or f" 0{target_day} " in combined or combined.endswith(f" 0{target_day}") or f"ngày 0{target_day}" in combined
                                    
                                has_year = str(target_year) in combined
                                has_month = (target_month_name_en_short in combined or 
                                             target_month_name_en_long in combined or 
                                             target_month_name_vi in combined or 
                                             target_month_name_vi_short in combined or
                                             f"/{target_month:02d}/" in combined or
                                             f"/{target_month}/" in combined)
                                             
                                if has_day and has_year and has_month:
                                    print(f"👉 [Threads] Bấm chọn ngày khớp cell: '{cell.inner_text().strip().replace(chr(10), ' ')}'")
                                    HumanBehavior.click(self.page, cell, force=True)
                                    day_clicked = True
                                    break
                                    
                            if not day_clicked:
                                print(f"⚠️ [Threads] Không tìm thấy cell khớp aria-label, dùng fallback get_by_text cho ngày {day_val}...")
                                day_btn = picker_container.get_by_text(day_val, exact=True).last
                                if day_btn.is_visible(timeout=2000):
                                    HumanBehavior.click(self.page, day_btn)
                                    
                            time.sleep(random.uniform(0.8, 1.5))
                        except Exception as day_err:
                            print(f"⚠️ [Threads] Lỗi khi chọn ngày: {day_err}")
                        
                        hh_input = picker_container.locator("input[placeholder='hh']")
                        if hh_input.is_visible(timeout=2000):
                            hh_input.fill(hour_val)
                            time.sleep(random.uniform(0.3, 0.6))
                            
                        mm_input = picker_container.locator("input[placeholder='mm']")
                        if mm_input.is_visible(timeout=2000):
                            mm_input.fill(minute_val)
                            time.sleep(random.uniform(0.3, 0.6))
                        
                        try:
                            ampm_input = None
                            for inp in picker_container.locator("input").all():
                                val = inp.get_attribute("value") or ""
                                if val in ["AM", "PM", "SA", "CH"]:
                                    ampm_input = inp
                                    break
                                    
                            if ampm_input:
                                val_before = (ampm_input.get_attribute("value") or "").upper()
                                print(f"👉 [Threads] Tìm thấy ô AM/PM hiện tại là: '{val_before}'")
                                
                                current_is_am = val_before in ["AM", "SA"]
                                target_is_am = target_time.hour < 12
                                
                                if current_is_am != target_is_am:
                                    HumanBehavior.click(self.page, ampm_input)
                                    time.sleep(random.uniform(0.3, 0.6))
                                    print(f"👉 [Threads] Nhấn ArrowUp để đổi trạng thái AM/PM...")
                                    self.page.keyboard.press("ArrowUp")
                                    time.sleep(random.uniform(0.3, 0.6))
                                    
                                    val_after = (ampm_input.get_attribute("value") or "").upper()
                                    if val_after == val_before:
                                        target_key = "a" if target_is_am else "p"
                                        print(f"👉 [Threads] ArrowUp không đổi được, thử phím chữ '{target_key}'...")
                                        self.page.keyboard.press(target_key)
                                        time.sleep(random.uniform(0.3, 0.6))
                                        
                                        val_after2 = (ampm_input.get_attribute("value") or "").upper()
                                        if val_after2 == val_before:
                                            target_key_vi = "s" if target_is_am else "c"
                                            print(f"👉 [Threads] Thử phím tiếng Việt '{target_key_vi}'...")
                                            self.page.keyboard.press(target_key_vi)
                                            time.sleep(random.uniform(0.3, 0.6))
                                            
                                print(f"✅ [Threads] Trạng thái AM/PM sau khi đổi: '{ampm_input.get_attribute('value')}'")
                            else:
                                print("⚠️ [Threads] Không tìm thấy ô nhập AM/PM")
                        except Exception as ex:
                            print(f"⚠️ [Threads] Lỗi khi đổi AM/PM: {ex}")
                            
                        time.sleep(random.uniform(0.8, 1.5))
                        done_intent = LocatorIntent(
                            action="schedule_done",
                            selectors=[
                                "div[role='button']:has-text('Done')",
                                "div[role='button']:has-text('Xong')",
                                "button:has-text('Done')",
                                "button:has-text('Xong')",
                            ],
                            texts=["Done", "Xong"],
                            roles=["button"],
                            aria_labels=["Done", "Xong"],
                            context_terms=["Done", "Xong", "Confirm"],
                            negative_terms=["Cancel", "Hủy"],
                            dangerous=True,
                            threshold=55,
                        )
                        if not self.click_with_healer(done_intent, clicker=lambda locator: HumanBehavior.click(self.page, locator)):
                            raise Exception("Không xác định được nút Done/Xong khi chọn lịch Threads.")
                        time.sleep(random.uniform(1.5, 2.5))
                        print(f"✅ [Threads] Đã cấu hình lên lịch thành công cho: {target_time.strftime('%Y-%m-%d %H:%M')}")
                except Exception as ex:
                    print(f"❌ [Threads] Lỗi khi cấu hình lên lịch: {ex}")
                    raise ex

            if click_post:
                if schedule_time:
                    print("🚀 [Threads] Đang bấm nút LÊN LỊCH (Schedule)...")
                else:
                    print("🚀 [Threads] Đang bấm nút ĐĂNG (POST)...")
                self.click_threads_post_button(is_scheduled=bool(schedule_time))
                
                # Check for standard overlays/popups after publishing in Threads
                print("⏳ Đang theo dõi tiến trình hoàn tất và các popup đề xuất nếu có (tối đa 10 giây)...")
                start_p = time.time()
                while time.time() - start_p < 10.0:
                    try:
                        dialog = self.page.locator("div[role='dialog'], [class*='modal'], [class*='dialog']").last
                        if dialog.is_visible():
                            print("⚠️ [Threads] Phát hiện popup xuất hiện sau khi click đăng bài.")
                            for kw in ["Not now", "Got it", "Đã hiểu", "Done", "Hoàn tất", "Close", "Đóng", "Skip", "Bỏ qua"]:
                                btn = dialog.locator(f"button:has-text('{kw}'), div[role='button']:has-text('{kw}')").first
                                if btn.is_visible():
                                    print(f"👉 [Threads] Bấm nút đóng popup: '{kw}'")
                                    HumanBehavior.click(self.page, btn)
                                    time.sleep(1)
                                    break
                    except Exception:
                        pass
                    time.sleep(1.0)
                if schedule_time:
                    print("🎉 [Threads] Lên lịch bài THÀNH CÔNG!")
                else:
                    print("🎉 [Threads] Đăng bài THÀNH CÔNG!")
            else:
                print("⚠️ [Threads] [CHẾ ĐỘ THỬ NGHIỆM] click_post=False. Đã điền xong nhưng bỏ qua thao tác click nút Đăng/Lên lịch cuối cùng.")
                screenshot_path = os.path.join(self.project_root, "screenshots", "threads_success_test.png")
                self.page.screenshot(path=screenshot_path)
                print(f"📸 [Threads] Chế độ thử nghiệm: đã chụp màn hình tại: {screenshot_path}")
                self.page.wait_for_timeout(5000)
        except Exception as err:
            print(f"❌ [Threads] Có lỗi xảy ra trong quá trình thao tác: {err}")
            screenshot_path = os.path.join(self.project_root, "screenshots", "threads_error_screenshot.png")
            try:
                self.page.screenshot(path=screenshot_path)
                print(f"📸 [Threads] Đã chụp ảnh màn hình lỗi tại: {screenshot_path}")
            except Exception as img_err:
                pass
            raise
        finally:
            self.close_browser()

def upload_to_threads(video_filename, thread_text, schedule_time=None, click_post=False, browser_context=None):
    engine = ThreadsEngine(browser_context)
    engine.upload(video_filename, thread_text, schedule_time, click_post)

if __name__ == "__main__":
    test_text = "Quick life hack for your day #lifehacks #tips"
    target_time = (datetime.datetime.now() + datetime.timedelta(days=2)).replace(hour=14, minute=30)
    schedule_str = target_time.strftime("%Y-%m-%d %H:%M")
    upload_to_threads("uploads/3D_NTR_The 30-Chew Rule.mp4", test_text, schedule_time=schedule_str, click_post=False)
