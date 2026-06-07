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
                while time.time() - start_wait < timeout_limit:
                    status_text = ""
                    try:
                        status_loc = self.page.locator(".left-area-container, ytcp-video-upload-progress, #dialog-footer").first
                        if status_loc.is_visible():
                            status_text = status_loc.inner_text().lower()
                    except Exception:
                        pass
                        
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
                HumanBehavior.click(self.page, done_button)
                time.sleep(3)
                
                # Check for copyright check / warning popup (scanning for the active visible dialog)
                dialog = None
                for d in self.page.locator("ytcp-dialog, tp-yt-paper-dialog, [role='dialog']").all():
                    try:
                        if d.is_visible():
                            dialog = d
                            break
                    except Exception:
                        pass
                        
                if dialog:
                    print("⚠️ [YouTube] Phát hiện popup cảnh báo xuất hiện.")
                    clicked_confirm = False
                    
                    # Search for any button inside the visible dialog
                    try:
                        buttons = dialog.locator("button, ytcp-button, [role='button']").all()
                        for btn in buttons:
                            if btn.is_visible():
                                btn_text = (btn.inner_text() or "").strip().lower()
                                print(f"🔍 [YouTube] Phát hiện nút trong popup: '{btn_text}'")
                                if btn_text in ["got it", "đã hiểu", "publish anyway", "vẫn đăng", "đăng", "công khai", "schedule", "lên lịch", "publish", "xác nhận", "confirm"]:
                                    print(f"👉 [YouTube] Bấm nút xác nhận trong popup: '{btn.inner_text().strip()}'")
                                    HumanBehavior.click(self.page, btn)
                                    clicked_confirm = True
                                    time.sleep(2.5)
                                    break
                    except Exception as btn_err:
                        print(f"⚠️ [YouTube] Lỗi khi quét nút trong popup: {btn_err}")
                        
                    if clicked_confirm:
                        print("🚀 [YouTube] Bấm lại nút LÊN LỊCH/ĐĂNG một lần nữa...")
                        HumanBehavior.click(self.page, done_button)
                        
                print("⏳ [YouTube] Đang chờ hệ thống xử lý (10 giây)...")
                time.sleep(10)
                print("🎉 [YouTube] Tải video lên YouTube ĐĂNG/LÊN LỊCH THÀNH CÔNG!")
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
