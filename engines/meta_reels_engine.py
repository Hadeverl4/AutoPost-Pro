import os
import sys
import time
import datetime
import random
from engines.base_engine import BaseEngine
from engines.text_formatter import extract_and_append_hashtags
from engines.human_behavior import HumanBehavior

if sys.platform.startswith('win'):
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

class MetaReelsEngine(BaseEngine):
    def __init__(self, browser_context=None):
        super().__init__("Meta Reels", browser_context)

    def click_visible_next_button(self):
        next_btn_selector = (
            "button:has-text('Next'):not([disabled]), "
            "button:has-text('Tiếp'):not([disabled]), "
            "div[role='button']:has-text('Next'):not([aria-disabled='true']):not([aria-disabled='disabled']), "
            "div[role='button']:has-text('Tiếp'):not([aria-disabled='true']):not([aria-disabled='disabled'])"
        )
        
        buttons = self.page.locator(next_btn_selector).all()
        viewport = self.page.viewport_size
        viewport_width = viewport['width'] if viewport else 1280
        viewport_height = viewport['height'] if viewport else 720
        
        for btn in buttons:
            if btn.is_visible() and btn.is_enabled():
                box = btn.bounding_box()
                if box:
                    if box['x'] > viewport_width * 0.7 and box['y'] > viewport_height * 0.7:
                        text = btn.inner_text().strip().replace(chr(8203), '')
                        print(f"👉 Tìm thấy nút Next thật: '{text}' tại tọa độ: {box}")
                        HumanBehavior.click(self.page, btn)
                        return True
        return False

    def wait_and_click_next(self, step_name, timeout_ms=120000):
        print(f"⏳ Đang chờ nút '{step_name}' sẵn sàng...")
        start_time = time.time()
        while time.time() - start_time < (timeout_ms / 1000):
            if self.click_visible_next_button():
                print(f"✅ Đã bấm nút '{step_name}'.")
                return True
            time.sleep(2)
        raise Exception(f"❌ Quá thời gian chờ nút '{step_name}' sẵn sàng.")

    def wait_for_step(self, step_name_en, step_name_vi, timeout=20000):
        tab_selector = (
            f"div[role='button']:has-text('{step_name_vi}')[aria-current='step'], "
            f"div[role='button']:has-text('{step_name_en}')[aria-current='step']"
        )
        try:
            self.page.locator(tab_selector).wait_for(state="visible", timeout=timeout)
            print(f"✅ Đã chuyển sang bước: {step_name_vi}/{step_name_en}")
            return True
        except Exception as e:
            print(f"⚠️ Đợi chuyển sang bước {step_name_vi} bị timeout.")
            return False

    def element_context_text(self, locator):
        try:
            return locator.evaluate(
                """(el) => {
                    const parts = [];
                    let node = el;
                    for (let i = 0; i < 5 && node; i += 1, node = node.parentElement) {
                        parts.push(node.innerText || "");
                        parts.push(node.getAttribute("aria-label") || "");
                    }
                    return parts.join("\\n");
                }"""
            )
        except Exception:
            return ""

    def visible_caption_boxes(self):
        boxes = []
        for box in self.page.locator("div[role='textbox'], div[contenteditable='true'], textarea").all():
            try:
                if not box.is_visible():
                    continue
                rect = box.bounding_box()
                if not rect or rect["width"] < 120:
                    continue

                viewport = self.page.viewport_size
                viewport_width = viewport["width"] if viewport else 1280
                if rect["x"] > viewport_width * 0.65:
                    continue

                label_text = " ".join([
                    box.get_attribute("aria-label") or "",
                    box.get_attribute("placeholder") or "",
                    self.element_context_text(box),
                ]).lower()
                priority = 0 if (
                    "content" in label_text
                    or "caption" in label_text
                    or "text" in label_text
                    or "nội dung" in label_text
                    or "noi dung" in label_text
                    or "văn bản" in label_text
                    or "van ban" in label_text
                ) else 1
                boxes.append((priority, rect["y"], rect["x"], box))
            except Exception:
                continue

        boxes.sort(key=lambda item: (item[0], item[1], item[2]))
        return [item[3] for item in boxes]

    def find_caption_box(self):
        direct_selectors = [
            "textarea[placeholder*='Cho người xem']", "textarea[placeholder*='thước phim']", "textarea[placeholder*='reel']",
            "textarea[aria-label*='Cho người xem']", "textarea[aria-label*='thước phim']", "textarea[aria-label*='reel']",
            "div[role='textbox'][aria-label*='Cho người xem']", "div[role='textbox'][aria-label*='thước phim']", "div[role='textbox'][aria-label*='reel']",
            "div[contenteditable='true'][aria-label*='Cho người xem']", "div[contenteditable='true'][aria-label*='thước phim']", "div[contenteditable='true'][aria-label*='reel']",
        ]

        viewport = self.page.viewport_size
        viewport_width = viewport["width"] if viewport else 1280

        for selector in direct_selectors:
            for candidate in self.page.locator(selector).all():
                try:
                    if not candidate.is_visible():
                        continue
                    rect = candidate.bounding_box()
                    if rect and rect["x"] <= viewport_width * 0.65:
                        return candidate
                except Exception:
                    continue

        boxes = self.visible_caption_boxes()
        if boxes:
            return boxes[0]

        fallback = self.page.locator("textarea, div[role='textbox'], div[contenteditable='true']").first
        fallback.wait_for(state="visible", timeout=10000)
        return fallback

    def fill_current_caption(self, text, platform_name):
        box = self.find_caption_box()
        rect = box.bounding_box()
        print(f"Found {platform_name} caption box at: {rect}")
        HumanBehavior.type(self.page, box, text, clear_first=True)
        print(f"Filled {platform_name} caption: '{text[:50]}...'")

    def enable_custom_platform_captions(self):
        switches = self.page.locator("[role='switch']").all()
        for switch in switches:
            try:
                if not switch.is_visible():
                    continue
                context_text = self.element_context_text(switch).lower()
                if (
                    ("facebook" in context_text and "instagram" in context_text)
                    or "customize" in context_text
                    or "tuy chinh" in context_text
                ):
                    aria_checked = switch.get_attribute("aria-checked")
                    if aria_checked != "true":
                        HumanBehavior.click(self.page, switch)
                        time.sleep(2)
                    print("Enabled separate Facebook/Instagram captions.")
                    return True
            except Exception:
                continue
        return False

    def click_platform_caption_tab(self, platform_name):
        candidates = self.page.locator(
            f"div[role='tab']:has-text('{platform_name}'), "
            f"button:has-text('{platform_name}'), "
            f"div[role='button']:has-text('{platform_name}')"
        ).all()

        viewport = self.page.viewport_size
        viewport_width = viewport["width"] if viewport else 1280

        for candidate in candidates:
            try:
                if candidate.is_visible() and candidate.is_enabled():
                    rect = candidate.bounding_box()
                    if not rect or rect["x"] > viewport_width * 0.65:
                        continue
                    HumanBehavior.click(self.page, candidate)
                    time.sleep(1.5)
                    print(f"Selected {platform_name} caption tab.")
                    return True
            except Exception:
                continue
        return False

    def upload(self, video_filename: str, caption_text: str, caption_text_ig=None, schedule_time=None, click_publish=False):
        caption_text = extract_and_append_hashtags(caption_text)
        if caption_text_ig:
            caption_text_ig = extract_and_append_hashtags(caption_text_ig)
            
        video_path = self.get_video_path(video_filename)
        
        if not os.path.exists(video_path):
            print(f"❌ [Meta] Không tìm thấy file video: {video_path}")
            return

        self.start_browser(headless=False)
        
        try:
            print("🌐 Đang truy cập Meta Business Suite Reels Composer...")
            self.page.goto("https://business.facebook.com/latest/reels_composer/")
            self.page.wait_for_load_state("domcontentloaded")
            print("⏳ Chờ trang ổn định (8 giây)...")
            time.sleep(8)
            
            if "loginpage" in self.page.url:
                print("❌ CẢNH BÁO: Bạn chưa đăng nhập tài khoản Meta Business Suite trên profile này!")
                raise Exception("Chưa đăng nhập Meta Business Suite.")

            print("👉 Đang kiểm tra danh sách tài khoản đăng (Facebook & Instagram)...")
            try:
                combobox = self.page.locator("div[role='combobox'], div[aria-haspopup='listbox']").first
                combobox.wait_for(state="visible", timeout=10000)
                
                current_selection = combobox.inner_text().strip()
                print(f"📊 Tài khoản đang chọn mặc định: '{current_selection}'")
                
                if "và" not in current_selection.lower() and "and" not in current_selection.lower():
                    print("🔄 Đang bấm mở rộng danh sách tài khoản...")
                    HumanBehavior.click(self.page, combobox)
                    time.sleep(random.uniform(1.5, 2.5))
                    
                    checkboxes = self.page.locator("div[role='checkbox'], input[type='checkbox']").all()
                    for idx, cb in enumerate(checkboxes):
                        aria_checked = cb.get_attribute("aria-checked")
                        label = cb.inner_text().strip().split("\n")[0]
                        if aria_checked == "false":
                            print(f"➕ Bấm chọn thêm tài khoản: '{label}'")
                            HumanBehavior.click(self.page, cb)
                            time.sleep(random.uniform(1.2, 1.8))
                    
                    HumanBehavior.click(self.page, combobox)
                    time.sleep(random.uniform(1.2, 1.8))
                else:
                    print("✅ Cả Facebook và Instagram đã được chọn sẵn từ trước!")
            except Exception as cb_err:
                print(f"⚠️ Lỗi khi cấu hình chọn tài khoản đăng: {cb_err}")

            print(f"⬆️ Đang tải video {video_filename} lên Reels...")
            try:
                with self.page.expect_file_chooser() as fc_info:
                    add_video_btn = self.page.locator("div[role='button']:has-text('Thêm video'), button:has-text('Thêm video'), div[role='button']:has-text('Add video'), button:has-text('Add video')").first
                    add_video_btn.wait_for(state="visible", timeout=15000)
                    HumanBehavior.click(self.page, add_video_btn)
                
                file_chooser = fc_info.value
                file_chooser.set_files(video_path)
                print("✅ Đã đẩy file video vào hệ thống chọn file!")
            except Exception as upload_err:
                raise Exception("Không thể tải video lên Reels.")
            
            print("⏳ Đang chờ video tải lên hoàn tất và hiển thị khung soạn thảo (tối đa 90s)...")
            desc_box = self.page.locator("div[role='textbox'], div[contenteditable='true']").first
            desc_box.wait_for(state="visible", timeout=90000)
            print("✅ Trình upload và form nhập liệu đã hiển thị!")
            time.sleep(random.uniform(2.5, 3.5))

            if caption_text_ig:
                print("🔀 Đang bật toggle 'Tùy chỉnh bài viết cho Facebook và Instagram'...")
                try:
                    toggle = self.page.locator("input[role='switch'][aria-label*='Tùy chỉnh'], input[role='switch'][aria-label*='Customize']").first
                    toggle.wait_for(state="attached", timeout=10000)
                    aria_checked = toggle.get_attribute("aria-checked")
                    
                    if aria_checked == "false":
                        HumanBehavior.click(self.page, toggle, force=True)
                        print("✅ Đã bật toggle tùy chỉnh bài viết!")
                        time.sleep(random.uniform(1.5, 2.5))
                except Exception as toggle_err:
                    print(f"⚠️ Không tìm thấy toggle tùy chỉnh: {toggle_err}")
                    caption_text_ig = None

            if caption_text_ig:
                print("📝 Đang điền mô tả cho Facebook...")
                if not self.click_platform_caption_tab("Facebook"):
                    raise Exception("Khong the chuyen sang tab Facebook de dien mo ta.")
                self.fill_current_caption(caption_text, "Facebook")
                time.sleep(random.uniform(0.8, 1.5))
                
                print("📝 Đang chuyển sang tab Instagram...")
                try:
                    if not self.click_platform_caption_tab("Instagram"):
                        raise Exception("Khong the chuyen sang tab Instagram de dien mo ta.")
                    self.fill_current_caption(caption_text_ig, "Instagram")
                    time.sleep(random.uniform(0.8, 1.5))
                except Exception as ig_err:
                    print(f"⚠️ Không thể chuyển sang tab Instagram: {ig_err}")
            else:
                print("📝 Đang điền mô tả Reels (chung cho cả 2 nền tảng)...")
                HumanBehavior.type(self.page, desc_box, caption_text, clear_first=True)
                print(f"✅ Đã điền mô tả chung: '{caption_text[:50]}...'")
            time.sleep(random.uniform(1.5, 2.5))
            
            self.wait_and_click_next("Tiếp tục (1/2) - Chi tiết -> Chỉnh sửa", timeout_ms=120000)
            self.wait_for_step("Edit", "Chỉnh sửa")
            time.sleep(3)
            
            self.wait_and_click_next("Tiếp tục (2/2) - Chỉnh sửa -> Đăng tải", timeout_ms=30000)
            self.wait_for_step("Share", "Chia sẻ")
            time.sleep(3)

            if schedule_time:
                print(f"🕒 Bắt đầu tiến trình lên lịch cho: {schedule_time}")
                try:
                    target_time = datetime.datetime.strptime(schedule_time, "%Y-%m-%d %H:%M")
                    date_str = target_time.strftime("%d/%m/%Y")
                    hour_str = f"{target_time.hour:02d}"
                    minute_str = f"{target_time.minute:02d}"
                    
                    schedule_opts = self.page.locator("span:text-is('Lên lịch'), span:text-is('Schedule'), div:text-is('Lên lịch'), div:text-is('Schedule')").all()
                    for opt in schedule_opts:
                        if opt.is_visible():
                            HumanBehavior.click(self.page, opt, force=True)
                            time.sleep(random.uniform(1.5, 2.5))
                            break
                            
                    active_times_btn = self.page.locator("div[role='button']:has-text('Thời điểm hoạt động tích cực'), div[role='button']:has-text('Active times'), span:has-text('Thời điểm hoạt động tích cực'), span:has-text('Active times')").last
                    if active_times_btn.is_visible():
                        print("👉 [Meta] Đang mở Popup Thời điểm hoạt động tích cực...")
                        HumanBehavior.click(self.page, active_times_btn)
                        time.sleep(random.uniform(1.5, 2.5))
                    
                    dialog = self.page.locator("div[role='dialog']").last
                    if dialog.is_visible():
                        date_inputs = dialog.locator("input[placeholder='dd/mm/yyyy']").all()
                        hour_inputs = dialog.locator("input[aria-label='giờ'], input[aria-label='hours'], input[aria-label='hour']").all()
                        min_inputs = dialog.locator("input[aria-label='phút'], input[aria-label='minutes'], input[aria-label='minute']").all()
                    else:
                        date_inputs = self.page.locator("input[placeholder='dd/mm/yyyy']").all()
                        hour_inputs = self.page.locator("input[aria-label='giờ'], input[aria-label='hours'], input[aria-label='hour']").all()
                        min_inputs = self.page.locator("input[aria-label='phút'], input[aria-label='minutes'], input[aria-label='minute']").all()
                    
                    print(f"📅 Tìm thấy {len(date_inputs)} ô ngày, {len(hour_inputs)} ô giờ, {len(min_inputs)} ô phút")
                    
                    for i in range(len(date_inputs)):
                        if date_inputs[i].is_visible():
                            print(f"👉 [Meta] Đang điền Ngày (ô {i+1})...")
                            HumanBehavior.click(self.page, date_inputs[i])
                            self.page.keyboard.press("Control+A")
                            time.sleep(0.1)
                            self.page.keyboard.press("Backspace")
                            time.sleep(0.1)
                            self.page.keyboard.type(date_str, delay=150)
                            time.sleep(random.uniform(0.8, 1.2))
                            self.page.keyboard.press("Tab")
                            time.sleep(random.uniform(0.3, 0.6))
                            
                            if i < len(hour_inputs) and hour_inputs[i].is_visible():
                                print(f"👉 [Meta] Đang điền Giờ (ô {i+1})...")
                                HumanBehavior.click(self.page, hour_inputs[i])
                                self.page.keyboard.press("Control+A")
                                time.sleep(0.1)
                                self.page.keyboard.press("Backspace")
                                time.sleep(0.1)
                                self.page.keyboard.type(hour_str)
                                time.sleep(random.uniform(0.4, 0.6))
                                
                            if i < len(min_inputs) and min_inputs[i].is_visible():
                                print(f"👉 [Meta] Đang điền Phút (ô {i+1})...")
                                HumanBehavior.click(self.page, min_inputs[i])
                                self.page.keyboard.press("Control+A")
                                time.sleep(0.1)
                                self.page.keyboard.press("Backspace")
                                time.sleep(0.1)
                                self.page.keyboard.type(minute_str)
                                time.sleep(random.uniform(0.4, 0.6))
                                
                    if dialog.is_visible():
                        print("👉 [Meta] Đang bấm Lưu (Save) Popup lên lịch...")
                        save_btn = dialog.locator("div[role='button']:has-text('Lưu'), div[role='button']:has-text('Save'), button:has-text('Lưu'), button:has-text('Save')").last
                        if save_btn.is_visible() and save_btn.is_enabled():
                            HumanBehavior.click(self.page, save_btn)
                            time.sleep(random.uniform(1.5, 2.5))
                            
                    print(f"✅ Đã cấu hình lên lịch thành công cho: {target_time.strftime('%Y-%m-%d %H:%M')}")
                except Exception as ex:
                    print(f"⚠️ Lỗi khi lên lịch: {ex}")
 
            if click_publish:
                if schedule_time:
                    print("🚀 Đang bấm nút LÊN LỊCH REELS...")
                else:
                    print("🚀 Đang bấm nút ĐĂNG REELS...")
                publish_btn_selector = (
                    "button:has-text('Share'), button:has-text('Chia sẻ'), button:has-text('Publish'), button:has-text('Đăng'), button:has-text('Lên lịch'), button:has-text('Schedule'), "
                    "div[role='button']:has-text('Share'), div[role='button']:has-text('Chia sẻ'), div[role='button']:has-text('Publish'), div[role='button']:has-text('Đăng'), div[role='button']:has-text('Lên lịch'), div[role='button']:has-text('Schedule')"
                )
                self.page.locator(publish_btn_selector).first.wait_for(state="visible", timeout=15000)
                
                buttons = self.page.locator(publish_btn_selector).all()
                viewport = self.page.viewport_size
                viewport_width = viewport['width'] if viewport else 1280
                viewport_height = viewport['height'] if viewport else 720
                
                publish_btn = None
                for btn in buttons:
                    if btn.is_visible() and btn.is_enabled():
                        box = btn.bounding_box()
                        if box and box['x'] > viewport_width * 0.7 and box['y'] > viewport_height * 0.7:
                            publish_btn = btn
                            break
                            
                if publish_btn:
                    print(f"👉 Bấm nút Chia sẻ tại tọa độ: {publish_btn.bounding_box()}")
                    HumanBehavior.click(self.page, publish_btn)
                else:
                    print("⚠️ Không tìm thấy nút Chia sẻ ở góc dưới bên phải, click mặc định...")
                    HumanBehavior.click(self.page, self.page.locator(publish_btn_selector).first)
                    
                print("⏳ Đang chờ hệ thống xử lý đăng bài (15 giây)...")
                time.sleep(15)
                print("🎉 Đăng Reels lên Facebook & Instagram THÀNH CÔNG!")
            else:
                print("⚠️ [CHẾ ĐỘ THỬ NGHIỆM] Đã điền xong thông tin và bấm Next đến màn hình cuối.")
                screenshot_path = os.path.join(self.project_root, "screenshots", "meta_success_test.png")
                try:
                    self.page.screenshot(path=screenshot_path)
                    print(f"📸 Đã chụp ảnh màn hình kết quả tại: {screenshot_path}")
                except Exception as img_err:
                    print(f"⚠️ Không thể chụp ảnh màn hình: {img_err}")
                print("Chờ 5 giây trước khi đóng trình duyệt...")
                self.page.wait_for_timeout(5000)
 
        except Exception as e:
            print(f"❌ Có lỗi xảy ra trong quá trình thao tác: {e}")
            screenshot_path = os.path.join(self.project_root, "screenshots", "meta_error_screenshot.png")
            try:
                self.page.screenshot(path=screenshot_path)
                print(f"📸 Đã chụp ảnh màn hình lỗi tại: {screenshot_path}")
            except Exception as img_err:
                pass
        finally:
            self.close_browser()

def upload_to_meta_reels(video_filename, caption_text, caption_text_ig=None, schedule_time=None, click_publish=False, browser_context=None):
    engine = MetaReelsEngine(browser_context)
    engine.upload(video_filename, caption_text, caption_text_ig, schedule_time, click_publish)

if __name__ == "__main__":
    test_caption_fb = "Bí kíp sống sót mỗi ngày cực chất #reels #lifehacks #tips #vietnam"
    test_caption_ig = "Life hacks cực đỉnh cho cuộc sống hàng ngày 🌟 #reels #lifehacks #tips"
    target_time = (datetime.datetime.now() + datetime.timedelta(days=2)).replace(hour=14, minute=30)
    schedule_str = target_time.strftime("%Y-%m-%d %H:%M")
    upload_to_meta_reels("uploads/3D_NTR_The 30-Chew Rule.mp4", test_caption_fb, caption_text_ig=test_caption_ig, schedule_time=schedule_str, click_publish=False)
