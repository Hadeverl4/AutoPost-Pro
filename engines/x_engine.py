import os
import sys
import time
import datetime
import random
from engines.base_engine import BaseEngine
from engines.text_formatter import extract_and_append_hashtags
from engines.human_behavior import HumanBehavior
from core.locator_healer import LocatorHealer, LocatorIntent

if sys.platform.startswith("win"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

class XEngine(BaseEngine):
    def __init__(self, browser_context=None):
        super().__init__("X", browser_context)

    def locator_healer(self):
        return LocatorHealer(self.page, "X")

    def click_with_healer(self, intent: LocatorIntent, clicker=None):
        return self.locator_healer().click(intent, clicker=clicker)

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

        compose_intent = LocatorIntent(
            action="open_compose",
            selectors=[
                "a[data-testid='SideNav_NewTweet_Button']",
                "a[href='/compose/post']",
                "div[role='button']:has-text('Post')",
                "button:has-text('Post')",
                "div[role='button']:has-text('Đăng')",
                "button:has-text('Đăng')",
            ],
            texts=["Post", "Đăng"],
            roles=["button", "link"],
            aria_labels=["Post", "Đăng", "New post", "Compose post"],
            context_terms=["Post", "Đăng", "compose"],
            threshold=50,
        )

        if not self.click_with_healer(compose_intent, clicker=lambda locator: HumanBehavior.click(self.page, locator)):
            raise Exception("Không tìm thấy nút mở khung soạn bài của X.")
        time.sleep(random.uniform(1.5, 2.5))

        text_box.wait_for(state="visible", timeout=20000)
        print("✅ [X] Khung soạn bài đã hiển thị.")
        return text_box

    def upload_media_file(self, video_path):
        print(f"⬆️ [X] Đang tải file video lên: {video_path}")
        media_button_selectors = [
            "button[aria-label*='Media']",
            "div[role='button'][aria-label*='Media']",
            "button[aria-label*='Add photos or video']",
            "div[aria-label='Add photos or video']",
            "div[data-testid='attachments']",
            "div[role='button'][aria-label*='Photo']",
            "div[role='button'][aria-label*='Photo or video']",
            "div[role='button'][aria-label*='Add photos or video']",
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
            intent = LocatorIntent(
                action="publish_schedule",
                selectors=[
                    "div[data-testid='tweetButtonSchedule']",
                    "button[data-testid='tweetButtonSchedule']",
                    "button:has-text('Schedule')",
                    "div[role='button']:has-text('Schedule')",
                    "button:has-text('Lên lịch')",
                    "div[role='button']:has-text('Lên lịch')",
                ],
                texts=["Schedule", "Lên lịch"],
                roles=["button"],
                aria_labels=["Schedule", "Lên lịch"],
                context_terms=["Schedule", "Lên lịch", "Publish", "Đăng"],
                negative_terms=["Draft", "Bản nháp", "Cancel", "Hủy"],
                dangerous=True,
                threshold=55,
            )
        else:
            intent = LocatorIntent(
                action="publish_post",
                selectors=[
                    "div[data-testid='tweetButton']",
                    "div[data-testid='tweetButtonInline']",
                    "button:has-text('Post')",
                    "div[role='button']:has-text('Post')",
                    "button:has-text('Đăng')",
                    "div[role='button']:has-text('Đăng')",
                ],
                texts=["Post", "Đăng"],
                roles=["button"],
                aria_labels=["Post", "Đăng"],
                context_terms=["Post", "Đăng", "Publish", "Đăng bài"],
                negative_terms=["Schedule", "Lên lịch", "Draft", "Bản nháp"],
                dangerous=True,
                threshold=55,
            )

        print("🎯 [X] Đang xác định nút đăng/lên lịch...")
        if self.click_with_healer(intent, clicker=lambda locator: HumanBehavior.click(self.page, locator, force=True)):
            return

        raise Exception("Không tìm thấy nút Post/Đăng khả dụng trên X.")

    def click_schedule_icon(self):
        direct_selectors = [
            "button[data-testid='scheduleOption']",
            "div[data-testid='scheduleOption']",
            "button[aria-label='Schedule post']",
            "div[role='button'][aria-label='Schedule post']",
        ]
        for selector in direct_selectors:
            try:
                button = self.page.locator(selector).first
                if button.is_visible(timeout=2500) and button.is_enabled():
                    print(f"👉 [X] Mở modal hẹn lịch bằng selector trực tiếp: {selector}")
                    HumanBehavior.click(self.page, button, force=True)
                    return
            except Exception:
                continue

        intent = LocatorIntent(
            action="open_schedule_modal",
            selectors=[
                "button[data-testid='scheduleOption']",
                "div[data-testid='scheduleOption']",
                "button[aria-label='Schedule post']",
                "div[role='button'][aria-label='Schedule post']",
                "button[aria-label*='Schedule']",
                "div[role='button'][aria-label*='Schedule']",
                "button[aria-label*='Lên lịch']",
                "div[role='button'][aria-label*='Lên lịch']",
                "button[aria-label*='Calendar']",
                "div[role='button'][aria-label*='Calendar']",
            ],
            texts=["Schedule", "Lên lịch", "Calendar"],
            roles=["button"],
            aria_labels=["Schedule", "Lên lịch", "Calendar"],
            context_terms=["Schedule", "Lên lịch", "Calendar", "schedule"],
            negative_terms=["Post", "Đăng", "Confirm"],
            threshold=50,
        )
        print("🎯 [X] Đang mở modal hẹn lịch bằng icon lịch...")
        if not self.click_with_healer(intent, clicker=lambda locator: HumanBehavior.click(self.page, locator, force=True)):
            raise Exception("Không tìm thấy icon lịch để mở modal hẹn lịch trên X.")

    def confirm_schedule_modal(self):
        direct_selectors = [
            "button[data-testid='scheduledConfirmationPrimaryAction']",
            "button:has-text('Confirm')",
            "div[role='button']:has-text('Confirm')",
            "button:has-text('Xác nhận')",
            "div[role='button']:has-text('Xác nhận')",
        ]
        for selector in direct_selectors:
            try:
                button = self.page.locator(selector).first
                if button.is_visible(timeout=2500) and button.is_enabled():
                    print(f"👉 [X] Xác nhận lịch bằng selector trực tiếp: {selector}")
                    HumanBehavior.click(self.page, button)
                    return
            except Exception:
                continue

        intent = LocatorIntent(
            action="confirm_schedule_modal",
            selectors=[
                "button[data-testid='scheduledConfirmationPrimaryAction']",
                "button:has-text('Confirm')",
                "div[role='button']:has-text('Confirm')",
                "button:has-text('Xác nhận')",
                "div[role='button']:has-text('Xác nhận')",
            ],
            texts=["Confirm", "Xác nhận"],
            roles=["button"],
            aria_labels=["Confirm", "Xác nhận"],
            context_terms=["Confirm", "Xác nhận", "Schedule"],
            negative_terms=["Cancel", "Hủy", "Post", "Đăng"],
            dangerous=True,
            threshold=55,
        )
        print("🎯 [X] Đang xác nhận lịch trong modal...")
        if not self.click_with_healer(intent, clicker=lambda locator: HumanBehavior.click(self.page, locator)):
            raise Exception("Không xác định được nút Confirm trong modal hẹn lịch của X.")

    def wait_for_schedule_modal_open(self, timeout: float = 12.0):
        print("⏳ [X] Đang chờ modal Schedule hiển thị...")
        selectors = [
            "button[data-testid='scheduledConfirmationPrimaryAction']",
            "text=Time zone",
            "#SELECTOR_1",
            "#SELECTOR_2",
            "#SELECTOR_3",
            "#SELECTOR_4",
            "#SELECTOR_5",
            "#SELECTOR_6",
        ]
        start = time.time()
        while time.time() - start < timeout:
            for selector in selectors:
                try:
                    locator = self.page.locator(selector).first
                    if locator.is_visible(timeout=800):
                        print("✅ [X] Modal Schedule đã mở.")
                        return True
                except Exception:
                    continue
            time.sleep(0.5)
        raise Exception("Modal Schedule của X không hiển thị sau khi bấm icon lịch.")

    def wait_for_schedule_modal_close(self, timeout: float = 12.0):
        print("⏳ [X] Đang chờ modal Schedule đóng lại...")
        selectors = [
            "button[data-testid='scheduledConfirmationPrimaryAction']",
            "#SELECTOR_1",
            "#SELECTOR_2",
            "#SELECTOR_3",
            "#SELECTOR_4",
            "#SELECTOR_5",
            "#SELECTOR_6",
        ]
        start = time.time()
        while time.time() - start < timeout:
            visible = False
            for selector in selectors:
                try:
                    locator = self.page.locator(selector).first
                    if locator.is_visible(timeout=500):
                        visible = True
                        break
                except Exception:
                    continue
            if not visible:
                print("✅ [X] Modal Schedule đã đóng.")
                return True
            time.sleep(0.5)
        raise Exception("Modal Schedule của X vẫn chưa đóng sau khi bấm Confirm.")

    def wait_for_schedule_button_ready(self, timeout: float = 12.0):
        print("⏳ [X] Đang chờ nút Schedule cuối cùng sẵn sàng...")
        selectors = [
            "div[data-testid='tweetButtonSchedule']",
            "button[data-testid='tweetButtonSchedule']",
            "button:has-text('Schedule')",
            "div[role='button']:has-text('Schedule')",
            "button:has-text('Lên lịch')",
            "div[role='button']:has-text('Lên lịch')",
        ]
        start = time.time()
        while time.time() - start < timeout:
            for selector in selectors:
                try:
                    button = self.page.locator(selector).first
                    if button.is_visible(timeout=800) and button.is_enabled():
                        print(f"✅ [X] Nút Schedule cuối cùng đã sẵn sàng: {selector}")
                        return True
                except Exception:
                    continue
            time.sleep(0.5)
        raise Exception("Nút Schedule cuối cùng của popup soạn bài chưa sẵn sàng.")

    def get_compose_popup_state(self, compose_text_box=None):
        dialog_selector = "div[data-testid='sheetDialog'], div[role='dialog'][aria-modal='true']"
        dialog_visible = False
        action_visible = False
        textbox_visible = False

        try:
            dialog = self.page.locator(dialog_selector).last
            dialog_visible = dialog.is_visible(timeout=300)
        except Exception:
            dialog_visible = False

        if dialog_visible:
            try:
                textbox_visible = dialog.locator(
                    "[data-testid='tweetTextarea_0'], div[role='textbox'][contenteditable='true']"
                ).first.is_visible(timeout=300)
            except Exception:
                textbox_visible = False

            action_selectors = [
                "div[data-testid='tweetButtonSchedule']",
                "button[data-testid='tweetButtonSchedule']",
                "div[data-testid='tweetButton']",
                "div[data-testid='tweetButtonInline']",
            ]
            for selector in action_selectors:
                try:
                    locator = dialog.locator(selector).first
                    if locator.is_visible(timeout=300):
                        action_visible = True
                        break
                except Exception:
                    continue

        if not dialog_visible and compose_text_box is not None:
            try:
                textbox_visible = compose_text_box.is_visible(timeout=300) and "/compose/post" in self.page.url.lower()
            except Exception:
                textbox_visible = False

        current_url = self.page.url.lower()
        on_compose_url = "/compose/post" in current_url
        popup_visible = dialog_visible or (on_compose_url and textbox_visible) or action_visible
        popup_closed = not popup_visible and not on_compose_url

        return {
            "dialog_visible": dialog_visible,
            "textbox_visible": textbox_visible,
            "action_visible": action_visible,
            "on_compose_url": on_compose_url,
            "popup_visible": popup_visible,
            "popup_closed": popup_closed,
            "url": self.page.url,
        }

    def wait_for_compose_popup_to_close(self, compose_text_box, timeout: float = 20.0):
        print("⏳ [X] Chờ popup soạn bài đóng lại sau khi bấm nút cuối...")
        start = time.time()
        while time.time() - start < timeout:
            try:
                state = self.get_compose_popup_state(compose_text_box)
                if state["popup_closed"]:
                    print("✅ [X] Popup soạn bài đã đóng hoàn toàn.")
                    return True
                print(
                    f"… [X] Popup còn mở | dialog={state['dialog_visible']} | "
                    f"textbox={state['textbox_visible']} | action={state['action_visible']} | "
                    f"compose_url={state['on_compose_url']}"
                )
            except Exception:
                return True
            time.sleep(1.0)
        raise Exception("Popup soạn bài vẫn còn mở sau khi bấm nút cuối trên X.")

    def wait_for_completion_signal(self, is_schedule: bool, timeout: float = 20.0, compose_text_box=None):
        posted_keywords = [
            "your post was sent",
            "post sent",
            "posted",
            "đã đăng",
            "bài đã được đăng",
        ]
        draft_keywords = [
            "compose/post",
            "what's happening",
            "soạn bài",
            "compose",
        ]

        start = time.time()
        last_text = ""

        print("⏳ [X] Đang xác minh trạng thái hoàn tất sau khi bấm nút cuối...")
        while time.time() - start < timeout:
            try:
                body_text = (self.page.locator("body").inner_text(timeout=2000) or "").lower()
                last_text = body_text[:1200]
                state = self.get_compose_popup_state(compose_text_box)
                compose_closed = state["popup_closed"]

                if is_schedule:
                    if compose_closed:
                        print("✅ [X] Popup soạn bài đã đóng sau khi hẹn lịch.")
                        return True
                    time.sleep(0.5)
                    continue

                if any(keyword in body_text for keyword in posted_keywords):
                    print("✅ [X] Đã phát hiện tín hiệu đăng bài của X.")
                    return True
                if not any(keyword in body_text for keyword in draft_keywords) and "compose/post" not in self.page.url.lower():
                    print("✅ [X] Đã rời khỏi màn hình soạn bài sau click cuối.")
                    return True
            except Exception:
                pass
            time.sleep(1.0)

        raise Exception(f"Không xác nhận được trạng thái hoàn tất của X sau khi bấm nút cuối. Nội dung hiện tại: {last_text[:300]}")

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

                    self.click_schedule_icon()
                    time.sleep(2)
                    self.wait_for_schedule_modal_open()

                    self.page.locator("#SELECTOR_1").select_option(value=month_val)
                    self.page.locator("#SELECTOR_2").select_option(value=day_val)
                    self.page.locator("#SELECTOR_3").select_option(value=year_val)
                    self.page.locator("#SELECTOR_4").select_option(value=hour_val)
                    self.page.locator("#SELECTOR_5").select_option(value=minute_val)
                    self.page.locator("#SELECTOR_6").select_option(value=ampm_val)
                    time.sleep(1)

                    self.confirm_schedule_modal()
                    time.sleep(2)
                    self.wait_for_schedule_modal_close()
                    self.wait_for_schedule_button_ready()
                    print(f"✅ [X] Đã xác nhận lịch trong modal cho: {target_time.strftime('%Y-%m-%d %H:%M')}")
                except Exception as ex:
                    print(f"⚠️ [X] Lỗi khi cấu hình lên lịch: {ex}")
                    raise

            if click_post:
                if schedule_time:
                    print("🚀 [X] Đang bấm nút SCHEDULE trong popup soạn bài...")
                    self.click_x_post_button(is_schedule=True)
                else:
                    print("🚀 [X] Đang bấm nút ĐĂNG (POST)...")
                    self.click_x_post_button(is_schedule=False)

                print("⏳ [X] Theo dõi tiến trình hoàn tất và popup đề xuất (tối đa 20 giây)...")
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
                    self.wait_for_compose_popup_to_close(text_box, timeout=20.0)

                self.wait_for_completion_signal(is_schedule=bool(schedule_time), timeout=20.0, compose_text_box=text_box)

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
            raise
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
