import os
import sys
import time
import datetime
from playwright.sync_api import sync_playwright

def test_picker():
    project_root = r"C:\Users\fonq\Documents\Automation Project"
    video_path = os.path.join(project_root, "uploads", "SVK_2912 Glucose 13.mp4")
    user_data_dir = os.path.join(project_root, "browser_profile")
    
    with sync_playwright() as p:
        browser = p.chromium.launch_persistent_context(
            user_data_dir=user_data_dir,
            headless=False,
            channel="chrome",
            args=["--disable-blink-features=AutomationControlled"],
            ignore_default_args=["--enable-automation"]
        )
        page = browser.pages[0]
        page.set_default_navigation_timeout(0)
        page.set_default_timeout(0)
        
        try:
            print("Accessing Reels Composer...")
            page.goto("https://business.facebook.com/latest/reels_composer/")
            time.sleep(8)
            
            # Tải video lên
            with page.expect_file_chooser() as fc_info:
                add_video_btn = page.locator("div[role='button']:has-text('Thêm video'), button:has-text('Thêm video'), div[role='button']:has-text('Add video'), button:has-text('Add video')").first
                add_video_btn.wait_for(state="visible", timeout=15000)
                add_video_btn.click()
            file_chooser = fc_info.value
            file_chooser.set_files(video_path)
            time.sleep(5)
            
            # Click next 1
            next_btn_selector = "button:has-text('Next'), button:has-text('Tiếp'), div[role='button']:has-text('Next'), div[role='button']:has-text('Tiếp')"
            page.locator(next_btn_selector).last.click()
            time.sleep(3)
            
            # Click next 2
            page.locator(next_btn_selector).last.click()
            time.sleep(5)
            
            # Click Lên lịch
            schedule_opts = page.locator("div[role='button']:has-text('Lên lịch'), div[role='button']:has-text('Schedule')").all()
            for opt in schedule_opts:
                if opt.is_visible():
                    box = opt.bounding_box()
                    if box:
                        viewport = page.viewport_size
                        viewport_width = viewport['width'] if viewport else 1280
                        viewport_height = viewport['height'] if viewport else 720
                        if box['x'] > viewport_width * 0.7 and box['y'] > viewport_height * 0.7:
                            continue
                    print("Clicking Len lich option...")
                    opt.click(force=True)
                    time.sleep(4)
                    break
            
            # Find and print all input attributes
            inputs = page.locator("input").all()
            print(f"Total inputs found: {len(inputs)}")
            for idx, inp in enumerate(inputs):
                if inp.is_visible():
                    placeholder = inp.get_attribute("placeholder") or ""
                    aria_valuemax = inp.get_attribute("aria-valuemax") or ""
                    inp_type = inp.get_attribute("type") or ""
                    inp_class = inp.get_attribute("class") or ""
                    print(f"Input {idx+1}: type='{inp_type}' placeholder='{placeholder}' aria-valuemax='{aria_valuemax}' class='{inp_class}'")
            
        except Exception as e:
            print(f"Error: {e}")
        finally:
            browser.close()

if __name__ == "__main__":
    test_picker()
