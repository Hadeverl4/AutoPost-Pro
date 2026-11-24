import os
from playwright.sync_api import sync_playwright, Page, BrowserContext
from core.config import PROJECT_ROOT
from core.runtime_paths import CHROME_LAUNCH_ARGS

# Any browser action without its own timeout gives up after 5 minutes instead of waiting
# forever (a dropped network used to leave the batch hanging until Stop).
DEFAULT_ACTION_TIMEOUT_MS = 5 * 60 * 1000
from core.terminal_logger import log_line

class BaseEngine:
    def __init__(self, platform_name: str, browser_context: BrowserContext = None):
        self.platform_name = platform_name
        self.project_root = PROJECT_ROOT
        profile_name = os.environ.get("ACTIVE_BROWSER_PROFILE", "browser_profile")
        self.user_data_dir = os.path.join(self.project_root, profile_name)
        self.playwright_instance = None
        self.browser = browser_context
        self._shared_browser = browser_context is not None
        self.page: Page = None

    def start_browser(self, headless: bool = False):
        if self._shared_browser and self.browser:
            log_line("INFO", self.platform_name, "Sử dụng trình duyệt chia sẻ, mở tab mới.")
            self.page = self.browser.new_page()
            self.page.set_default_navigation_timeout(DEFAULT_ACTION_TIMEOUT_MS)
            self.page.set_default_timeout(DEFAULT_ACTION_TIMEOUT_MS)
            return self.page

        profile_name = os.environ.get("ACTIVE_BROWSER_PROFILE", "browser_profile")
        self.user_data_dir = os.path.join(self.project_root, profile_name)
        log_line("INFO", self.platform_name, f"Khởi tạo trình duyệt: {self.user_data_dir}")
        self.playwright_instance = sync_playwright().start()
        
        launch_args = list(CHROME_LAUNCH_ARGS)

        self.browser: BrowserContext = self.playwright_instance.chromium.launch_persistent_context(
            user_data_dir=self.user_data_dir,
            headless=headless,
            channel="chrome",
            no_viewport=True,
            args=launch_args,
            ignore_default_args=["--enable-automation"]
        )
        self.page = self.browser.pages[0]
        self.page.set_default_navigation_timeout(DEFAULT_ACTION_TIMEOUT_MS)
        self.page.set_default_timeout(DEFAULT_ACTION_TIMEOUT_MS)
        return self.page

    def close_browser(self):
        if self.page:
            try:
                self.page.close()
                log_line("DONE", self.platform_name, "Đã đóng tab.")
            except Exception:
                pass
        
        if not self._shared_browser:
            if self.browser:
                try:
                    self.browser.close()
                except Exception:
                    pass
            if self.playwright_instance:
                try:
                    self.playwright_instance.stop()
                except Exception:
                    pass

    def get_video_path(self, video_filename: str) -> str:
        return os.path.join(self.project_root, video_filename)

    def upload(self, video_filename: str, *args, **kwargs):
        raise NotImplementedError("Subclasses must implement upload()")
