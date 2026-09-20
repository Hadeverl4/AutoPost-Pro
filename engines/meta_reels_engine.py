import os
import sys
import time
import datetime
import random
from engines.base_engine import BaseEngine
from engines.text_formatter import extract_and_append_hashtags
from engines.human_behavior import HumanBehavior
from core.error_tracker import log_error, check_mitigation
from core.locator_healer import LocatorHealer, LocatorIntent

if sys.platform.startswith('win'):
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

class MetaReelsEngine(BaseEngine):
    META_SCHEDULE_MAX_DAYS_AHEAD = 28

    def __init__(self, browser_context=None):
        super().__init__("Meta Reels", browser_context)

    def locator_healer(self):
        return LocatorHealer(self.page, "Meta")

    def is_footer_button(self, box, viewport_width, viewport_height):
        if not box:
            return False
        return box["y"] > viewport_height * 0.65 and box["x"] > viewport_width * 0.35

    def browser_viewport(self):
        try:
            return self.page.evaluate(
                "() => ({ width: window.innerWidth, height: window.innerHeight })"
            )
        except Exception:
            return self.page.viewport_size or {"width": 1280, "height": 720}

    def validate_schedule_time(self, schedule_time: str):
        target_time = datetime.datetime.strptime(schedule_time, "%Y-%m-%d %H:%M")
        now = datetime.datetime.now()
        max_allowed = now + datetime.timedelta(days=self.META_SCHEDULE_MAX_DAYS_AHEAD)

        if target_time < now:
            raise Exception(
                f"Thoi gian len lich phai lon hon thoi diem hien tai. Gia tri hien tai: {schedule_time}"
            )

        if target_time > max_allowed:
            raise Exception(
                "Meta chi cho hen lich toi da "
                f"{self.META_SCHEDULE_MAX_DAYS_AHEAD} ngay tinh tu hien tai. "
                f"Thoi gian da chon: {target_time.strftime('%Y-%m-%d %H:%M')}, "
                f"gioi han toi da: {max_allowed.strftime('%Y-%m-%d %H:%M')}."
            )

        return target_time

    def click_visible_next_button(self):
        next_btn_selector = (
            "button:has-text('Next'):not([disabled]), "
            "button:has-text('Tiếp'):not([disabled]), "
            "div[role='button']:has-text('Next'):not([aria-disabled='true']):not([aria-disabled='disabled']), "
            "div[role='button']:has-text('Tiếp'):not([aria-disabled='true']):not([aria-disabled='disabled'])"
        )
        viewport = self.browser_viewport()
        candidates = []
        for button in self.page.locator(next_btn_selector).all():
            try:
                if not button.is_visible() or not button.is_enabled():
                    continue
                box = button.bounding_box()
                if (
                    self.is_footer_button(box, viewport["width"], viewport["height"])
                    and box["x"] < viewport["width"]
                    and box["y"] < viewport["height"]
                ):
                    candidates.append((box["x"] + box["y"], box, button))
            except Exception:
                continue

        candidates.sort(key=lambda item: item[0], reverse=True)
        if candidates:
            _, box, button = candidates[0]
            text = button.inner_text().strip().replace(chr(8203), "")
            print(f"👉 [Meta] Nút Next footer '{text}' tại {box}")
            HumanBehavior.click(self.page, button)
            return True

        intent = LocatorIntent(
            action="next",
            selectors=[next_btn_selector, "button", "div[role='button']"],
            texts=["Next", "Tiếp", "Tiếp tục"],
            roles=["button"],
            aria_labels=["Next", "Tiếp", "Tiếp tục"],
            region="footer-right",
            negative_terms=["Back", "Quay lại", "Cancel", "Hủy"],
            threshold=55,
        )
        return self.locator_healer().click(
            intent,
            clicker=lambda locator: HumanBehavior.click(self.page, locator),
        )

    def wait_and_click_next(self, step_name, timeout_ms=120000):
        print(f"⏳ Đang chờ nút '{step_name}' sẵn sàng...")
        start_time = time.time()
        while time.time() - start_time < (timeout_ms / 1000):
            if self.click_visible_next_button():
                print(f"✅ Đã bấm nút '{step_name}'.")
                return True
            time.sleep(2)
        raise Exception(f"❌ Quá thời gian chờ nút '{step_name}' sẵn sàng.")

    def wait_for_video_processing(self, timeout_ms=20000):
        checking_terms = [
            "đang kiểm tra nội dung có bản quyền",
            "checking for copyrighted content",
            "checking your video for copyrighted content",
        ]
        success_terms = [
            "video của bạn an toàn để đăng",
            "your video is safe to post",
            "không phát hiện vấn đề nào về bản quyền",
            "no copyright issues",
        ]
        print("⏳ [Meta] Đang chờ xử lý video và kiểm tra bản quyền hoàn tất...")
        start_time = time.time()
        checking_seen = False
        stable_count = 0

        while time.time() - start_time < (timeout_ms / 1000):
            try:
                body_text = self.page.locator("body").inner_text().lower()
            except Exception:
                body_text = ""

            is_checking = any(term in body_text for term in checking_terms)
            is_complete = any(term in body_text for term in success_terms)
            checking_seen = checking_seen or is_checking

            if is_complete:
                print("✅ [Meta] Video đã vượt qua bước kiểm tra bản quyền.")
                return True
            if checking_seen and not is_checking:
                stable_count += 1
                if stable_count >= 3:
                    print("✅ [Meta] Trạng thái kiểm tra bản quyền đã kết thúc.")
                    return True
            else:
                stable_count = 0

            time.sleep(2)

        print("⚠️ [Meta] Kiểm tra bản quyền vẫn đang chạy nhưng được đánh dấu không bắt buộc; tiếp tục an toàn.")
        return False

    def wait_for_step(self, step_name_en, step_name_vi, timeout=20000):
        if step_name_en == "Edit":
            step_selectors = [
                "button:has-text('Tối ưu hóa')",
                "button:has-text('Optimize')",
                "button:has-text('Cắt')",
                "button:has-text('Crop')",
                "input[placeholder*='âm thanh']",
                "input[placeholder*='audio']",
            ]
        elif step_name_en == "Share":
            step_selectors = [
                "text='Lựa chọn lịch đăng'",
                "text='Publishing options'",
                "button:has-text('Chia sẻ ngay')",
                "button:has-text('Publish now')",
                "button:has-text('Lưu làm bản nháp')",
                "button:has-text('Save as draft')",
            ]
        else:
            step_selectors = [
                f"div:has-text('{step_name_vi}'), "
                f"div:has-text('{step_name_en}')"
            ]

        viewport = self.page.viewport_size
        viewport_width = viewport["width"] if viewport else 1280
        deadline = time.time() + (timeout / 1000)

        while time.time() < deadline:
            for selector in step_selectors:
                try:
                    for candidate in self.page.locator(selector).all():
                        if not candidate.is_visible():
                            continue
                        box = candidate.bounding_box()
                        if box and box["x"] < viewport_width * 0.65:
                            print(f"✅ Đã chuyển sang bước: {step_name_vi}/{step_name_en}")
                            return True
                except Exception:
                    continue
            time.sleep(0.5)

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

    def checkbox_label_text(self, locator):
        try:
            return locator.evaluate(
                """(el) => {
                    const ownText = [
                        el.getAttribute("aria-label") || "",
                        el.innerText || ""
                    ].join(" ").trim();
                    if (ownText) return ownText;
                    let node = el.parentElement;
                    for (let i = 0; i < 3 && node; i += 1, node = node.parentElement) {
                        const text = (node.innerText || "").trim();
                        const lower = text.toLowerCase();
                        const hasFacebook = lower.includes("facebook");
                        const hasInstagram = lower.includes("instagram");
                        if (hasFacebook !== hasInstagram) return text;
                    }
                    return "";
                }"""
            )
        except Exception:
            return ""

    def checkbox_is_checked(self, locator):
        aria_checked = locator.get_attribute("aria-checked")
        if aria_checked in ("true", "false"):
            return aria_checked == "true"
        try:
            return locator.is_checked()
        except Exception:
            return False

    def configure_publish_targets(self, combobox, publish_facebook, publish_instagram):
        requested = []
        if publish_facebook:
            requested.append("Facebook")
        if publish_instagram:
            requested.append("Instagram")
        print(f"[Meta] Tài khoản đích: {' + '.join(requested)}")

        current_platforms = set()
        try:
            for image in combobox.locator("img[alt]").all():
                alt_text = (image.get_attribute("alt") or "").strip().lower()
                if alt_text in ("facebook", "instagram"):
                    current_platforms.add(alt_text)
        except Exception:
            pass

        requested_platforms = set()
        if publish_facebook:
            requested_platforms.add("facebook")
        if publish_instagram:
            requested_platforms.add("instagram")

        if current_platforms == requested_platforms:
            print(f"[Meta] Tài khoản hiện tại đã đúng: {', '.join(sorted(current_platforms))}")
            return

        HumanBehavior.click(self.page, combobox)
        time.sleep(random.uniform(1.5, 2.5))

        found = {"facebook": False, "instagram": False}
        checkboxes = self.page.locator("div[role='checkbox'], input[type='checkbox']").all()
        for checkbox in checkboxes:
            try:
                if not checkbox.is_visible():
                    continue
                label_text = self.checkbox_label_text(checkbox).lower()
                platform = None
                if "facebook" in label_text and "instagram" not in label_text:
                    platform = "facebook"
                elif "instagram" in label_text and "facebook" not in label_text:
                    platform = "instagram"
                if not platform:
                    continue

                found[platform] = True
                desired = publish_facebook if platform == "facebook" else publish_instagram
                current = self.checkbox_is_checked(checkbox)
                if current != desired:
                    action = "chọn" if desired else "bỏ chọn"
                    print(f"[Meta] Đang {action} {platform.title()}...")
                    HumanBehavior.click(self.page, checkbox)
                    time.sleep(random.uniform(1.0, 1.5))
            except Exception:
                continue

        HumanBehavior.click(self.page, combobox)
        time.sleep(random.uniform(1.2, 1.8))

        missing = [
            name.title()
            for name, was_found in found.items()
            if name in requested_platforms and not was_found
        ]
        if missing:
            raise Exception(f"Không xác định được tài khoản Meta: {', '.join(missing)}")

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

    def bring_custom_caption_toggle_into_view(self):
        print("🔎 [Meta] Đưa toggle tùy chỉnh caption vào vùng nhìn thấy...")
        anchor_selectors = [
            "input[role='switch'][aria-label*='Tùy chỉnh']",
            "input[role='switch'][aria-label*='Customize']",
            "[role='switch'][aria-label*='Tùy chỉnh']",
            "[role='switch'][aria-label*='Customize']",
            "text='Tùy chỉnh bài viết cho Facebook và Instagram'",
            "text='Customize posts for Facebook and Instagram'",
            "text='Facebook và Instagram'",
            "text='Facebook and Instagram'",
        ]

        for selector in anchor_selectors:
            try:
                locator = self.page.locator(selector).first
                if locator.count() == 0:
                    continue
                locator.scroll_into_view_if_needed(timeout=2000)
                time.sleep(0.6)
                return True
            except Exception:
                continue

        try:
            self.page.mouse.wheel(0, 900)
            time.sleep(0.8)
        except Exception:
            pass
        return False

    def enable_custom_platform_captions(self):
        self.bring_custom_caption_toggle_into_view()

        direct_selectors = [
            "input[role='switch'][aria-label*='Tùy chỉnh']",
            "input[role='switch'][aria-label*='Customize']",
            "[role='switch'][aria-label*='Tùy chỉnh']",
            "[role='switch'][aria-label*='Customize']",
        ]

        for selector in direct_selectors:
            try:
                toggle = self.page.locator(selector).first
                if not toggle.is_visible(timeout=1500):
                    continue
                toggle.scroll_into_view_if_needed(timeout=2000)
                aria_checked = toggle.get_attribute("aria-checked")
                if aria_checked != "true":
                    print(f"👉 [Meta] Bật toggle tùy chỉnh bằng selector trực tiếp: {selector}")
                    HumanBehavior.click(self.page, toggle, force=True)
                    time.sleep(2)
                print("✅ [Meta] Đã bật toggle tách caption Facebook/Instagram.")
                return True
            except Exception:
                continue

        intent = LocatorIntent(
            action="customize-captions-toggle",
            selectors=[
                "input[role='switch'][aria-label*='Tùy chỉnh']",
                "input[role='switch'][aria-label*='Customize']",
                "[role='switch'][aria-label*='Tùy chỉnh']",
                "[role='switch'][aria-label*='Customize']",
                "[role='switch']",
            ],
            texts=[
                "Tùy chỉnh bài viết cho Facebook và Instagram",
                "Customize posts for Facebook and Instagram",
                "Facebook và Instagram",
                "Facebook and Instagram",
                "Tùy chỉnh",
                "Customize",
            ],
            roles=["switch", "button"],
            aria_labels=[
                "Tùy chỉnh bài viết cho Facebook và Instagram",
                "Customize posts for Facebook and Instagram",
                "Tùy chỉnh",
                "Customize",
            ],
            region="content",
            context_terms=["facebook", "instagram", "tùy chỉnh", "customize", "caption"],
            negative_terms=["đăng", "publish", "chia sẻ", "share"],
            threshold=52,
        )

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
                    print("✅ [Meta] Đã bật toggle tách caption bằng context scan.")
                    return True
            except Exception:
                continue

        if self.locator_healer().click(
            intent,
            clicker=lambda locator: HumanBehavior.click(self.page, locator, force=True),
        ):
            time.sleep(2)
            print("✅ [Meta] Đã bật toggle tách caption bằng self-healing.")
            return True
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

    def upload(
        self,
        video_filename: str,
        caption_text: str,
        caption_text_ig=None,
        schedule_time=None,
        click_publish=False,
        publish_facebook=True,
        publish_instagram=True,
    ):
        if not publish_facebook and not publish_instagram:
            raise ValueError("Meta requires at least one publish target.")

        caption_text = extract_and_append_hashtags(caption_text)
        if caption_text_ig:
            caption_text_ig = extract_and_append_hashtags(caption_text_ig)
            
        video_path = self.get_video_path(video_filename)
        
        if not os.path.exists(video_path):
            print(f"❌ [Meta] Không tìm thấy file video: {video_path}")
            return

        self.start_browser(headless=False)
        
        try:
            # Self-healing mitigation check
            has_blank_page_history = check_mitigation("Meta Reels", "blank page") or check_mitigation("Meta Reels", "trắng trang") or check_mitigation("Meta Reels", "timeout")
            extra_delay = 5.0 if has_blank_page_history else 0.0
            
            if has_blank_page_history:
                print("⚠️ [Self-Healing] Phát hiện lịch sử có lỗi trắng trang hoặc timeout gần đây. Sẽ áp dụng các biện pháp giảm thiểu...")

            print("🌐 Đang truy cập Meta Business Suite Reels Composer...")
            self.page.goto("https://business.facebook.com/latest/reels_composer/")
            self.page.wait_for_load_state("domcontentloaded")
            
            if has_blank_page_history:
                print("🔄 [Self-Healing] Thực hiện reload trang phòng ngừa chống trắng trang...")
                self.page.reload()
                self.page.wait_for_load_state("domcontentloaded")
                
            print(f"⏳ Chờ trang ổn định ({8 + extra_delay} giây)...")
            time.sleep(8 + extra_delay)

            
            if "loginpage" in self.page.url:
                print("❌ CẢNH BÁO: Bạn chưa đăng nhập tài khoản Meta Business Suite trên profile này!")
                raise Exception("Chưa đăng nhập Meta Business Suite.")

            print("👉 Đang kiểm tra danh sách tài khoản đăng (Facebook & Instagram)...")
            try:
                combobox = self.page.locator("div[role='combobox'], div[aria-haspopup='listbox']").first
                combobox.wait_for(state="visible", timeout=10000)
                
                current_selection = combobox.inner_text().strip()
                print(f"📊 Tài khoản đang chọn mặc định: '{current_selection}'")
                self.configure_publish_targets(combobox, publish_facebook, publish_instagram)
            except Exception as cb_err:
                raise Exception(f"Không thể cấu hình tài khoản Meta: {cb_err}")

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

            use_separate_captions = publish_facebook and publish_instagram and bool(caption_text_ig)
            if use_separate_captions:
                print("🔀 Đang bật toggle 'Tùy chỉnh bài viết cho Facebook và Instagram'...")
                try:
                    if not self.enable_custom_platform_captions():
                        raise Exception("Không xác định được toggle tách caption Facebook/Instagram.")
                except Exception as toggle_err:
                    print(f"⚠️ Không tìm thấy toggle tùy chỉnh: {toggle_err}")
                    use_separate_captions = False

            if use_separate_captions:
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
                target_name = "Facebook" if publish_facebook else "Instagram"
                target_caption = caption_text if publish_facebook else (caption_text_ig or caption_text)
                print(f"📝 [Meta] Đang điền mô tả cho {target_name}...")
                HumanBehavior.type(self.page, desc_box, target_caption, clear_first=True)
                print(f"✅ [Meta] Đã điền mô tả {target_name}: '{target_caption[:50]}...'")
            time.sleep(random.uniform(1.5, 2.5))

            self.page.keyboard.press("Escape")
            time.sleep(1)
            self.wait_for_video_processing()
            self.wait_and_click_next("Tiếp tục (1/2) - Chi tiết -> Chỉnh sửa", timeout_ms=120000)
            if not self.wait_for_step("Edit", "Chỉnh sửa"):
                print("⚠️ [Meta] Tab Chỉnh sửa chưa mở, thử bấm Next thêm một lần...")
                self.wait_and_click_next("Tiếp tục (retry) - Chuyển sang Chỉnh sửa", timeout_ms=60000)
                if not self.wait_for_step("Edit", "Chỉnh sửa"):
                    raise Exception("Không thể chuyển sang tab Chỉnh sửa sau khi bấm Next.")
            print("⏳ [Meta] Chờ trình chỉnh sửa tải đầy đủ trước khi đi tiếp...")
            time.sleep(15)
            
            self.wait_and_click_next("Tiếp tục (2/2) - Chỉnh sửa -> Đăng tải", timeout_ms=120000)
            if not self.wait_for_step("Share", "Chia sẻ"):
                print("⚠️ [Meta] Chưa chuyển sang tab Chia sẻ, thử bấm Next thêm một lần...")
                self.wait_and_click_next("Tiếp tục (retry) - Chuyển sang Chia sẻ", timeout_ms=60000)
                if not self.wait_for_step("Share", "Chia sẻ"):
                    raise Exception("Không thể chuyển sang tab Chia sẻ sau khi bấm Next.")
            time.sleep(3)

            if schedule_time:
                print(f"🕒 Bắt đầu tiến trình lên lịch cho: {schedule_time}")
                try:
                    target_time = self.validate_schedule_time(schedule_time)
                    date_str = target_time.strftime("%d/%m/%Y")
                    hour_str = f"{target_time.hour:02d}"
                    minute_str = f"{target_time.minute:02d}"
                    
                    schedule_intent = LocatorIntent(
                        action="schedule-method",
                        selectors=[
                            "div[role='button']:has-text('Lên lịch')",
                            "div[role='button']:has-text('Schedule')",
                            "button:has-text('Lên lịch')",
                            "button:has-text('Schedule')",
                            "div[role='button']",
                            "button",
                        ],
                        texts=["Lên lịch", "Schedule"],
                        roles=["button"],
                        aria_labels=["Lên lịch", "Schedule"],
                        region="content",
                        negative_terms=["Share", "Chia sẻ", "Publish", "Đăng ngay"],
                        threshold=55,
                    )
                    print("👉 [Meta] Đang xác định phương thức Lên lịch/Schedule...")
                    if not self.locator_healer().click(
                        schedule_intent,
                        clicker=lambda locator: locator.click(force=True),
                    ):
                        raise Exception("Không xác định an toàn được phương thức Lên lịch/Schedule.")
                    time.sleep(1)
                            
                    # Always open the active times panel/dialog to schedule
                    active_times_btn_sel = (
                        "button:has-text('Thời điểm hoạt động tích cực'), button:has-text('Active times'), "
                        "div[role='button']:has-text('Thời điểm hoạt động tích cực'), div[role='button']:has-text('Active times'), "
                        "span:has-text('Thời điểm hoạt động tích cực'), span:has-text('Active times')"
                    )
                    
                    print("⏳ Đang chờ nút 'Thời điểm hoạt động tích cực' hiển thị...")
                    try:
                        self.page.locator(active_times_btn_sel).last.wait_for(state="attached", timeout=15000)
                    except Exception:
                        pass
                    active_times_btn = self.page.locator(active_times_btn_sel).last
                    if active_times_btn.is_visible():
                        print("👉 [Meta] Đang click 'Thời điểm hoạt động tích cực' để mở Popup lên lịch...")
                        active_times_btn.scroll_into_view_if_needed()
                        active_times_btn.click(force=True)
                        time.sleep(random.uniform(2.5, 3.5))
                    else:
                        raise Exception("Không tìm thấy nút 'Thời điểm hoạt động tích cực' (Active times) để thực hiện hẹn lịch an toàn.")
                        
                    dialog_sel = "div[role='dialog']"
                    dialog = self.page.locator(dialog_sel).filter(has_text="Lên lịch đăng bài")
                    if not dialog.is_visible():
                        dialog = self.page.locator(dialog_sel).filter(has_text="Schedule post")
                    if not dialog.is_visible():
                        dialog = self.page.locator(dialog_sel).last
                        
                    try:
                        dialog.wait_for(state="visible", timeout=10000)
                    except Exception:
                        pass
                        
                    if not dialog.is_visible():
                        raise Exception("Không mở được hộp thoại Popup hẹn lịch 'Thời điểm hoạt động tích cực'.")
                        
                    date_sel = "input[placeholder*='/'], input[placeholder*='-'], input[placeholder*='yyyy'], input[placeholder*='YYYY']"
                    date_inputs = dialog.locator(date_sel).all()
                    hour_inputs = dialog.locator("input[aria-valuemax='23'], input[aria-label*='giờ'], input[aria-label*='hour']").all()
                    min_inputs = dialog.locator("input[aria-valuemax='59'], input[aria-label*='phút'], input[aria-label*='minute']").all()
                    
                    print(f"📅 Tìm thấy {len(date_inputs)} ô ngày, {len(hour_inputs)} ô giờ, {len(min_inputs)} ô phút trong popup")
                    
                    for i in range(len(date_inputs)):
                        print(f"👉 [Meta] Đang điền Ngày (ô {i+1})...")
                        try:
                            date_inputs[i].click()
                            date_inputs[i].select_text(timeout=2000)
                            self.page.keyboard.press("Backspace")
                            time.sleep(0.1)
                            self.page.keyboard.type(date_str, delay=50)
                        except Exception:
                            try:
                                date_inputs[i].fill("")
                                date_inputs[i].fill(date_str)
                            except Exception:
                                try:
                                    self.page.keyboard.press("Control+A")
                                    time.sleep(0.1)
                                    self.page.keyboard.press("Backspace")
                                    time.sleep(0.1)
                                    self.page.keyboard.type(date_str, delay=150)
                                except Exception as date_err:
                                    print(f"⚠️ Lỗi điền ngày ô {i+1}: {date_err}")
                        time.sleep(random.uniform(0.5, 0.8))
                        
                        if i < len(hour_inputs):
                            print(f"👉 [Meta] Đang điền Giờ (ô {i+1})...")
                            try:
                                hour_inputs[i].click()
                                hour_inputs[i].select_text(timeout=2000)
                                self.page.keyboard.press("Backspace")
                                time.sleep(0.1)
                                self.page.keyboard.type(hour_str)
                            except Exception:
                                try:
                                    hour_inputs[i].fill("")
                                    hour_inputs[i].fill(hour_str)
                                except Exception:
                                    try:
                                        self.page.keyboard.press("Control+A")
                                        time.sleep(0.1)
                                        self.page.keyboard.press("Backspace")
                                        time.sleep(0.1)
                                        self.page.keyboard.type(hour_str)
                                    except Exception as hr_err:
                                        print(f"⚠️ Lỗi điền giờ ô {i+1}: {hr_err}")
                            time.sleep(random.uniform(0.4, 0.6))
                            
                        if i < len(min_inputs):
                            print(f"👉 [Meta] Đang điền Phút (ô {i+1})...")
                            try:
                                min_inputs[i].click()
                                min_inputs[i].select_text(timeout=2000)
                                self.page.keyboard.press("Backspace")
                                time.sleep(0.1)
                                self.page.keyboard.type(minute_str)
                            except Exception:
                                try:
                                    min_inputs[i].fill("")
                                    min_inputs[i].fill(minute_str)
                                except Exception:
                                    try:
                                        self.page.keyboard.press("Control+A")
                                        time.sleep(0.1)
                                        self.page.keyboard.press("Backspace")
                                        time.sleep(0.1)
                                        self.page.keyboard.type(minute_str)
                                    except Exception as min_err:
                                        print(f"⚠️ Lỗi điền phút ô {i+1}: {min_err}")
                            time.sleep(random.uniform(0.4, 0.6))
                            
                    # Click Save/Lưu button
                    save_btn_sel = "button:has-text('Lưu'), button:has-text('Save'), div[role='button']:has-text('Lưu'), div[role='button']:has-text('Save')"
                    try:
                        # Attempt to locate by the specific tracked dialog
                        save_btn = dialog.locator(save_btn_sel).last
                        if save_btn.is_visible() and save_btn.is_enabled():
                            print("👉 [Meta] Đang bấm Lưu (Save) Popup lên lịch...")
                            save_btn.click(force=True)
                            time.sleep(random.uniform(1.5, 2.5))
                        else:
                            # Fallback: check visible dialogs on page
                            page_save_btn = self.page.locator(dialog_sel).locator(save_btn_sel).last
                            if page_save_btn.is_visible():
                                print("👉 [Meta] Đang bấm Lưu (Save) qua selector dự phòng...")
                                page_save_btn.click(force=True)
                                time.sleep(random.uniform(1.5, 2.5))
                    except Exception as btn_err:
                        print(f"⚠️ Lỗi click nút Lưu: {btn_err}")

                    print(f"✅ Đã cấu hình lên lịch thành công cho: {target_time.strftime('%Y-%m-%d %H:%M')}")
                    time.sleep(2)
                except Exception as ex:
                    raise Exception(f"Không thể thiết lập lịch đăng an toàn: {ex}") from ex

 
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
                publish_intent = LocatorIntent(
                    action="publish",
                    selectors=[publish_btn_selector, "button", "div[role='button']"],
                    texts=["Share", "Chia sẻ", "Publish", "Đăng", "Lên lịch", "Schedule"],
                    roles=["button"],
                    aria_labels=["Share", "Chia sẻ", "Publish", "Đăng", "Lên lịch", "Schedule"],
                    region="footer-right",
                    negative_terms=["Back", "Quay lại", "Cancel", "Hủy", "Save", "Lưu"],
                    dangerous=True,
                    threshold=55,
                )
                if not self.locator_healer().click(
                    publish_intent,
                    clicker=lambda locator: HumanBehavior.click(self.page, locator),
                ):
                    raise Exception("Không xác định đủ an toàn nút đăng/chia sẻ cuối cùng.")
                    
                time.sleep(2)
                published_targets = []
                if publish_facebook:
                    published_targets.append("Facebook")
                if publish_instagram:
                    published_targets.append("Instagram")
                print(f"🎉 [Meta] Đăng Reels lên {' + '.join(published_targets)} THÀNH CÔNG!")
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
            log_error("Meta Reels", str(e), context={"video": video_filename, "schedule_time": schedule_time})
            screenshot_path = os.path.join(self.project_root, "screenshots", "meta_error_screenshot.png")
            try:
                self.page.screenshot(path=screenshot_path)
                print(f"📸 Đã chụp ảnh màn hình lỗi tại: {screenshot_path}")
            except Exception as img_err:
                pass
            raise
        finally:
            self.close_browser()

def upload_to_meta_reels(
    video_filename,
    caption_text,
    caption_text_ig=None,
    schedule_time=None,
    click_publish=False,
    browser_context=None,
    publish_facebook=True,
    publish_instagram=True,
):
    engine = MetaReelsEngine(browser_context)
    engine.upload(
        video_filename,
        caption_text,
        caption_text_ig,
        schedule_time,
        click_publish,
        publish_facebook,
        publish_instagram,
    )

if __name__ == "__main__":
    test_caption_fb = "Bí kíp sống sót mỗi ngày cực chất #reels #lifehacks #tips #vietnam"
    test_caption_ig = "Life hacks cực đỉnh cho cuộc sống hàng ngày 🌟 #reels #lifehacks #tips"
    target_time = (datetime.datetime.now() + datetime.timedelta(days=2)).replace(hour=14, minute=30)
    schedule_str = target_time.strftime("%Y-%m-%d %H:%M")
    upload_to_meta_reels("uploads/3D_NTR_The 30-Chew Rule.mp4", test_caption_fb, caption_text_ig=test_caption_ig, schedule_time=schedule_str, click_publish=False)
