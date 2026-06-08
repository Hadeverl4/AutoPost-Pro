import os
import sys
import time
from engines.base_engine import BaseEngine
from engines.text_formatter import extract_and_append_hashtags
from engines.human_behavior import HumanBehavior

if sys.platform.startswith('win'):
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

class YouTubeEngine(BaseEngine):
    def __init__(self, browser_context=None):
        super().__init__("YouTube", browser_context)

    def find_visible_dialog(self):
        for dialog in self.page.locator("ytcp-dialog, tp-yt-paper-dialog, [role='dialog']").all():
            try:
                if dialog.is_visible():
                    return dialog
            except Exception:
                pass
        return None

    def click_dialog_button_by_text(self, dialog, keywords):
        try:
            buttons = dialog.locator("button, ytcp-button, [role='button']").all()
            for btn in buttons:
                if not btn.is_visible():
                    continue
                btn_text = (btn.inner_text() or "").strip()
                btn_text_lower = btn_text.lower()
                if any(keyword in btn_text_lower for keyword in keywords):
                    HumanBehavior.click(self.page, btn)
                    time.sleep(2.5)
                    return True
        except Exception as btn_err:
            print(f"⚠️ [YouTube] Lỗi khi quét nút trong popup: {btn_err}")
        return False

    def dialog_has_text(self, dialog, keywords):
        try:
            dialog_text = (dialog.inner_text() or "").lower()
            return any(keyword in dialog_text for keyword in keywords)
        except Exception:
            return False

    def click_got_it_on_still_checking_popup(self, dialog):
        print("👉 [YouTube] Bấm đúng nút 'Got it' để bỏ qua popup still checking.")
        got_it_selectors = [
            "button:has-text('Got it')",
            "ytcp-button:has-text('Got it')",
            "[role='button']:has-text('Got it')",
            "button:has-text('Đã hiểu')",
            "ytcp-button:has-text('Đã hiểu')",
            "[role='button']:has-text('Đã hiểu')",
        ]
        for selector in got_it_selectors:
            try:
                btn = dialog.locator(selector).first
                if btn.is_visible(timeout=1500):
                    btn.click(force=True)
                    time.sleep(2.5)
                    return True
            except Exception:
                continue

        clicked = self.click_dialog_button_by_text(dialog, ["got it", "đã hiểu"])
        if clicked:
            return True

        raise Exception("Không bấm được nút Got it trên popup 'We're still checking'.")

    def wait_before_retry_submit(self, keywords, timeout=45):
        print(f"⏳ [YouTube] Chờ YouTube cập nhật trạng thái trước khi bấm lại Schedule (tối đa {timeout}s)...")
        start_wait = time.time()
        while time.time() - start_wait < timeout:
            try:
                page_text = (self.page.locator("body").inner_text(timeout=3000) or "").lower()
                if not any(keyword in page_text for keyword in keywords):
                    time.sleep(3)
                    return True
            except Exception:
                pass
            time.sleep(5)
        print("⚠️ [YouTube] Hết thời gian chờ, thử bấm lại Schedule một lần nữa.")
        return False

    def wait_for_scheduled_confirmation(self, timeout=60):
        print(f"⏳ [YouTube] Đang chờ xác nhận 'Video scheduled' (tối đa {timeout}s)...")
        start_wait = time.time()
        while time.time() - start_wait < timeout:
            if self.has_scheduled_confirmation():
                return True
            time.sleep(3)
        print("⚠️ [YouTube] Chưa phát hiện được cửa sổ 'Video scheduled' trong thời gian chờ.")
        return False

    def has_scheduled_confirmation(self):
        success_keywords = [
            "video scheduled",
            "scheduled",
            "đã lên lịch",
            "video đã được lên lịch",
        ]
        try:
            body_text = (self.page.locator("body").inner_text(timeout=3000) or "").lower()
            return any(keyword in body_text for keyword in success_keywords)
        except Exception:
            return False

    def upload(self, video_filename: str, title: str, description: str, schedule_time=None, click_publish=False):
        description = extract_and_append_hashtags(description)
        video_path = self.get_video_path(video_filename)
        
        if not os.path.exists(video_path):
            print(f"❌ [YouTube] Không tìm thấy file video: {video_path}")
            return

        self.start_browser(headless=False)
        
        try:
            print("🌐 [YouTube] Đang truy cập YouTube Studio...")
            self.page.goto("https://studio.youtube.com")
            self.page.wait_for_load_state('domcontentloaded')
            time.sleep(2)

            print("👉 [YouTube] Đang tìm nút tải video lên...")
            giant_upload_btn = self.page.locator("#upload-button")
            create_btn = self.page.locator(".ytcpAppHeaderCreateIcon")
            
            try:
                self.page.locator(".ytcpAppHeaderCreateIcon, #upload-button").first.wait_for(state="visible", timeout=20000)
            except Exception as wait_err:
                print("\n🔍 [YouTube] --- BẮT ĐẦU GHI LOG DEBUG ---")
                if "accounts.google.com" in self.page.url:
                    print("❌ [YouTube] CẢNH BÁO: Trình duyệt đang ở trang ĐĂNG NHẬP GOOGLE. Phiên đăng nhập chưa lưu hoặc hết hạn!")
                else:
                    print("❌ [YouTube] LỖI: Trình duyệt đang ở trang YouTube Studio nhưng không tìm thấy nút bấm nào để bắt đầu tải lên.")
                raise Exception("Không tìm thấy giao diện YouTube Studio.")

            if giant_upload_btn.is_visible():
                print("✨ [YouTube] Phát hiện nút tải video khổng lồ ở giữa màn hình, tiến hành bấm...")
                HumanBehavior.click(self.page, giant_upload_btn)
            else:
                print("👉 [YouTube] Đang bấm nút 'Tạo' (Create) ở góc trên bên phải...")
                HumanBehavior.click(self.page, create_btn)
                time.sleep(2)

                print("👉 [YouTube] Đang chọn mục 'Tải video lên' từ menu thả xuống...")
                upload_item = self.page.locator("#text-item-0, tp-yt-paper-item#text-item-0")
                upload_item.wait_for(state="visible", timeout=10000)
                HumanBehavior.click(self.page, upload_item)
            
            time.sleep(3)

            print(f"⬆️ [YouTube] Đang tải file {video_filename} lên...")
            self.page.locator("input[type='file']").set_input_files(video_path)
            time.sleep(5) 

            print("📝 [YouTube] Đang điền Tiêu đề...")
            title_box = self.page.locator("#textbox").nth(0)
            HumanBehavior.type(self.page, title_box, title, clear_first=True)
            time.sleep(1)

            print("📝 [YouTube] Đang điền Mô tả...")
            desc_box = self.page.locator("#textbox").nth(1)
            HumanBehavior.type(self.page, desc_box, description, clear_first=True)
            time.sleep(1)
            self.page.keyboard.press("Escape")
            time.sleep(1)
            HumanBehavior.move_mouse(self.page, 10, 10)
            self.page.mouse.click(10, 10)
            time.sleep(1)

            print("👶 [YouTube] Đang chọn đối tượng người xem (Không dành cho trẻ em)...")
            kids_radio = self.page.locator("tp-yt-paper-radio-button[name='VIDEO_MADE_FOR_KIDS_NOT_MFK']")
            kids_radio.scroll_into_view_if_needed()
            HumanBehavior.click(self.page, kids_radio)
            time.sleep(2)

            print("👉 [YouTube] Bấm Tiếp tục (1/3) - Chi tiết -> Các phần tử...")
            next_button = self.page.locator("#next-button")
            HumanBehavior.click(self.page, next_button)
            time.sleep(2)

            print("👉 [YouTube] Bấm Tiếp tục (2/3) - Các phần tử -> Kiểm tra...")
            HumanBehavior.click(self.page, next_button)
            time.sleep(2)

            print("👉 [YouTube] Bấm Tiếp tục (3/3) - Kiểm tra -> Chế độ hiển thị...")
            HumanBehavior.click(self.page, next_button)
            time.sleep(2)

            if schedule_time:
                import datetime
                print(f"🕒 [YouTube] Bắt đầu tiến trình lên lịch cho: {schedule_time}")
                try:
                    target_time = datetime.datetime.strptime(schedule_time, "%Y-%m-%d %H:%M")
                    time_str = target_time.strftime("%H:%M")
                    
                    schedule_header = self.page.locator("p#visibility-title:has-text('Lên lịch'), p#visibility-title:has-text('Schedule'), #second-container-expand-button").first
                    schedule_header.scroll_into_view_if_needed()
                    HumanBehavior.click(self.page, schedule_header)
                    time.sleep(2)
                    
                    datepicker_trigger = self.page.locator("#datepicker-trigger")
                    datepicker_trigger.scroll_into_view_if_needed()
                    
                    # Read the default date from the trigger element to detect the format
                    default_date_str = ""
                    try:
                        trigger_text_loc = datepicker_trigger.locator("span.dropdown-trigger-text")
                        trigger_text_loc.wait_for(state="visible", timeout=5000)
                        default_date_str = (trigger_text_loc.inner_text() or "").strip()
                        print(f"🔍 [YouTube] Phát hiện định dạng ngày mặc định: '{default_date_str}'")
                    except Exception as detect_err:
                        print(f"⚠️ [YouTube] Không đọc được định dạng ngày mặc định, sử dụng fallback: {detect_err}")
                    
                    # Apply dynamic formatting helper
                    if default_date_str:
                        clean_str = default_date_str.strip()
                        # 1. Vietnamese format: "7 thg 6, 2026"
                        if "thg" in clean_str.lower():
                            date_str = f"{target_time.day} thg {target_time.month}, {target_time.year}"
                        # 2. English (US) format: "Jun 7, 2026"
                        elif clean_str[0].isalpha() and "," in clean_str and clean_str[-4:].isdigit():
                            months_en = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
                            m_abbr = months_en[target_time.month - 1]
                            date_str = f"{m_abbr} {target_time.day}, {target_time.year}"
                        # 3. English (UK/EU/Regional) format: "7 Jun 2026"
                        elif clean_str[0].isdigit() and "," not in clean_str and clean_str[-4:].isdigit():
                            months_en = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
                            m_abbr = months_en[target_time.month - 1]
                            date_str = f"{target_time.day} {m_abbr} {target_time.year}"
                        # Fallback/heuristic based on letter check
                        elif any(c.isalpha() for c in clean_str):
                            months_en = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
                            m_abbr = months_en[target_time.month - 1]
                            if "," in clean_str:
                                date_str = f"{m_abbr} {target_time.day}, {target_time.year}"
                            else:
                                date_str = f"{target_time.day} {m_abbr} {target_time.year}"
                        else:
                            date_str = f"{target_time.day}/{target_time.month}/{target_time.year}"
                    else:
                        # Fallback to standard check using html lang
                        html_lang = self.page.locator("html").get_attribute("lang") or ""
                        is_vi = html_lang.lower().startswith("vi")
                        if is_vi:
                            date_str = f"{target_time.day} thg {target_time.month}, {target_time.year}"
                        else:
                            date_str = f"{target_time.strftime('%b')} {target_time.day}, {target_time.strftime('%Y')}"
                    
                    print(f"📅 [YouTube] Chọn ngày: {date_str}")
                    datepicker_trigger = self.page.locator("#datepicker-trigger")
                    HumanBehavior.click(self.page, datepicker_trigger)
                    time.sleep(1)
                    
                    # Target the actual input element inside the dropdown dialog
                    date_input = self.page.locator("ytcp-free-text-date-picker input, ytcp-datetime-picker input, tp-yt-paper-dialog input").filter(visible=True).first
                    date_input.wait_for(state="visible", timeout=5000)
                    
                    # Clear using Backspace/Delete loop to guarantee empty state
                    date_input.focus()
                    time.sleep(0.3)
                    
                    # 1. Clear backwards
                    for _ in range(25):
                        self.page.keyboard.press("Backspace")
                        time.sleep(0.02)
                        
                    # 2. Clear forwards (in case cursor is at the start)
                    for _ in range(25):
                        self.page.keyboard.press("Delete")
                        time.sleep(0.02)
                    
                    # 3. Type the new date string
                    self.page.keyboard.insert_text(date_str)
                    time.sleep(0.5)
                    self.page.keyboard.press("Enter")
                    time.sleep(1)
                    
                    print(f"⏰ [YouTube] Chọn giờ: {time_str}")
                    timepicker_input = self.page.locator("#time-of-day-container input, input#input-1").last
                    HumanBehavior.click(self.page, timepicker_input)
                    time.sleep(1)
                    try:
                        timepicker_input.fill("")
                        timepicker_input.fill(time_str)
                    except Exception:
                        try:
                            timepicker_input.evaluate("node => node.value = ''")
                            timepicker_input.type(time_str)
                        except Exception:
                            self.page.keyboard.press("Control+A")
                            self.page.keyboard.press("Backspace")
                            self.page.keyboard.insert_text(time_str)
                    self.page.keyboard.press("Enter")
                    time.sleep(2)
                    
                    print(f"✅ [YouTube] Đã cấu hình lên lịch thành công cho: {schedule_time}")
                except Exception as e:
                    print(f"⚠️ [YouTube] Lỗi khi cấu hình lên lịch: {e}")
                    raise
            else:
                visibility_mode = "PUBLIC" if click_publish else "PRIVATE"
                print(f"🔒 [YouTube] Đang chọn chế độ hiển thị: {visibility_mode}...")
                visibility_radio = self.page.locator(f"tp-yt-paper-radio-button[name='{visibility_mode}']")
                visibility_radio.scroll_into_view_if_needed()
                HumanBehavior.click(self.page, visibility_radio)
                time.sleep(2)

            if click_publish:
                if schedule_time:
                    print("🚀 [YouTube] Đang bấm LÊN LỊCH để hoàn tất...")
                else:
                    print("🚀 [YouTube] Đang bấm Đăng để hoàn tất đăng video...")
                    
                # Wait for video checking and processing to complete
                print("⏳ [YouTube] Đang chờ hệ thống kiểm tra bản quyền & xử lý video hoàn tất...")
                start_wait = time.time()
                timeout_limit = 600  # Max 10 minutes
                copyright_found = False
                copyright_warning_logged = False
                while time.time() - start_wait < timeout_limit:
                    status_text = ""
                    try:
                        status_loc = self.page.locator(".left-area-container, ytcp-video-upload-progress, #dialog-footer").first
                        if status_loc.is_visible():
                            status_text = status_loc.inner_text().lower()
                    except Exception:
                        pass

                    has_copyright_warning = (
                        "copyright-protected content found" in status_text
                        or "checks complete. copyright-protected content found" in status_text
                        or "nội dung được bảo vệ bản quyền" in status_text
                        or ("bản quyền" in status_text and "hoàn tất" in status_text)
                    )
                    if has_copyright_warning:
                        copyright_found = True
                        if not copyright_warning_logged:
                            print("⚠️ [YouTube][Batch Warning] Checks complete. Copyright-protected content found.")
                            copyright_warning_logged = True
                        
                    is_checking = False
                    for term in ["checking", "processing", "kiểm tra", "xử lý", "còn lại", "left", "tiến trình"]:
                        if term in status_text:
                            is_checking = True
                            break
                            
                    if is_checking:
                        print(f"⏳ [YouTube] Trạng thái hiện tại: '{status_text.strip().replace(chr(10), ' ')}'. Đợi 15 giây...")
                        time.sleep(15)
                    else:
                        print("✅ [YouTube] Đã hoàn tất xử lý/kiểm tra bản quyền video!")
                        break
                        
                done_button = self.page.locator("#done-button")

                still_checking_keywords = [
                    "still checking",
                    "we're still checking",
                    "we still check",
                    "vẫn đang kiểm tra",
                    "đang kiểm tra",
                ]
                got_it_keywords = ["got it", "đã hiểu", "ok"]
                confirm_keywords = [
                    "publish anyway",
                    "vẫn đăng",
                    "schedule",
                    "lên lịch",
                    "publish",
                    "đăng",
                    "confirm",
                    "xác nhận",
                ]

                max_submit_attempts = 8
                scheduled_confirmed = False
                for submit_attempt in range(1, max_submit_attempts + 1):
                    print(f"🚀 [YouTube] Bấm nút LÊN LỊCH/ĐĂNG lần {submit_attempt}/{max_submit_attempts}...")
                    HumanBehavior.click(self.page, done_button)
                    time.sleep(3)

                    if schedule_time and self.has_scheduled_confirmation():
                        scheduled_confirmed = True
                        break

                    dialog = self.find_visible_dialog()
                    if not dialog:
                        if not schedule_time:
                            print("✅ [YouTube] Không còn popup cảnh báo sau khi bấm ĐĂNG.")
                        break

                    if schedule_time and self.dialog_has_text(dialog, ["video scheduled", "scheduled", "đã lên lịch", "video đã được lên lịch"]):
                        scheduled_confirmed = True
                        break

                    if self.dialog_has_text(dialog, still_checking_keywords):
                        print("⚠️ [YouTube][Batch Warning] Popup 'We're still checking' còn xuất hiện. Bấm Got it rồi thử lại.")
                        self.click_got_it_on_still_checking_popup(dialog)
                        if schedule_time and self.has_scheduled_confirmation():
                            scheduled_confirmed = True
                            break
                        self.wait_before_retry_submit(still_checking_keywords)
                        continue

                    clicked_confirm = self.click_dialog_button_by_text(dialog, got_it_keywords + confirm_keywords)
                    if clicked_confirm:
                        time.sleep(2)
                        if schedule_time and self.has_scheduled_confirmation():
                            scheduled_confirmed = True
                            break
                        dialog_after_confirm = self.find_visible_dialog()
                        if schedule_time and dialog_after_confirm and self.dialog_has_text(dialog_after_confirm, ["video scheduled", "scheduled", "đã lên lịch", "video đã được lên lịch"]):
                            scheduled_confirmed = True
                            break
                        if dialog_after_confirm and self.dialog_has_text(dialog_after_confirm, still_checking_keywords):
                            print("⚠️ [YouTube][Batch Warning] Popup still checking vẫn còn sau xác nhận. Tiếp tục retry.")
                            self.click_got_it_on_still_checking_popup(dialog_after_confirm)
                            if schedule_time and self.has_scheduled_confirmation():
                                scheduled_confirmed = True
                                break
                            self.wait_before_retry_submit(still_checking_keywords)
                            continue
                        self.wait_before_retry_submit(still_checking_keywords)
                        continue

                    print("⚠️ [YouTube] Không tìm thấy nút phù hợp trong popup. Dừng retry để tránh bấm sai.")
                    break
                else:
                    raise Exception("YouTube vẫn hiện popup 'We're still checking' sau nhiều lần thử.")

                if copyright_found:
                    print("⚠️ [YouTube][Batch Warning] Video có nội dung được bảo vệ bản quyền. Hệ thống đã tiếp tục hoàn tất phiên YouTube theo popup hiện có.")
                         
                if schedule_time:
                    if scheduled_confirmed:
                        print("🎉 [YouTube][Batch] HẸN LỊCH THÀNH CÔNG - đã xác nhận 'Video scheduled'.")
                    elif self.wait_for_scheduled_confirmation():
                        print("🎉 [YouTube][Batch] HẸN LỊCH THÀNH CÔNG - đã xác nhận 'Video scheduled'.")
                    else:
                        print("⚠️ [YouTube] Không xác nhận được cửa sổ 'Video scheduled', nhưng không còn popup chặn. Vui lòng kiểm tra lại trong YouTube Studio nếu cần.")
                else:
                    print("⏳ [YouTube] Đang chờ hệ thống xử lý (10 giây)...")
                    time.sleep(10)
                    print("🎉 [YouTube][Batch] ĐĂNG VIDEO THÀNH CÔNG.")
            else:
                screenshot_path = os.path.join(self.project_root, "screenshots", "youtube_success_test.png")
                self.page.screenshot(path=screenshot_path)
                print(f"📸 [YouTube] Chế độ thử nghiệm: đã chụp màn hình tại: {screenshot_path}")
                self.page.wait_for_timeout(5000)

        except Exception as e:
            print(f"❌ [YouTube] Có lỗi xảy ra trong quá trình thao tác: {e}")
            screenshot_path = os.path.join(self.project_root, "screenshots", "youtube_error_screenshot.png")
            try:
                self.page.screenshot(path=screenshot_path)
                print(f"📸 [YouTube] Đã chụp ảnh màn hình lỗi tại: {screenshot_path}")
            except Exception as img_err:
                pass
        finally:
            self.close_browser()

def upload_to_youtube(video_filename, title, description, schedule_time=None, click_publish=False, browser_context=None):
    engine = YouTubeEngine(browser_context)
    engine.upload(video_filename, title, description, schedule_time, click_publish)

if __name__ == "__main__":
    upload_to_youtube(
        "uploads/3D_NTR_The 30-Chew Rule.mp4", 
        "Bí kíp cực đỉnh cho cuộc sống", 
        "Mô tả chi tiết video\n#lifehacks #tips", 
        click_publish=False,
        schedule_time="2026-11-30 08:30"
    )
