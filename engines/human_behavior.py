import random
import time
import math
from playwright.sync_api import Page, Locator

class HumanBehavior:
    # Lưu trữ tọa độ chuột ảo cuối cùng
    last_x = 250.0
    last_y = 250.0

    @classmethod
    def _get_bezier_point(cls, p0, p1, p2, p3, t):
        """Tính điểm trên đường cong Bezier tại tham số t (0 <= t <= 1)"""
        x = (1-t)**3 * p0[0] + 3*(1-t)**2 * t * p1[0] + 3*(1-t) * t**2 * p2[0] + t**3 * p3[0]
        y = (1-t)**3 * p0[1] + 3*(1-t)**2 * t * p1[1] + 3*(1-t) * t**2 * p2[1] + t**3 * p3[1]
        return x, y

    @classmethod
    def move_mouse(cls, page: Page, to_x: float, to_y: float, steps: int = None):
        """Di chuyển chuột từ vị trí hiện tại đến (to_x, to_y) theo đường cong Bezier"""
        if steps is None:
            steps = random.randint(12, 22)
            
        p0 = (cls.last_x, cls.last_y)
        p3 = (to_x, to_y)
        
        # Chọn ngẫu nhiên 2 điểm điều khiển (control points)
        dist = math.hypot(to_x - cls.last_x, to_y - cls.last_y)
        if dist < 5:
            # Gần quá thì di chuyển trực tiếp luôn
            page.mouse.move(to_x, to_y)
            cls.last_x, cls.last_y = to_x, to_y
            return

        deviation = dist * random.uniform(0.1, 0.3)
        # Tạo hướng vuông góc để làm lệch đường cong
        angle = math.atan2(to_y - cls.last_y, to_x - cls.last_x)
        perp_angle = angle + math.pi/2 * (1 if random.random() < 0.5 else -1)
        
        # Điểm điều khiển 1
        p1_x = cls.last_x + (to_x - cls.last_x) * random.uniform(0.25, 0.45) + math.cos(perp_angle) * deviation
        p1_y = cls.last_y + (to_y - cls.last_y) * random.uniform(0.25, 0.45) + math.sin(perp_angle) * deviation
        p1 = (p1_x, p1_y)
        
        # Điểm điều khiển 2
        p2_x = cls.last_x + (to_x - cls.last_x) * random.uniform(0.55, 0.75) - math.cos(perp_angle) * deviation
        p2_y = cls.last_y + (to_y - cls.last_y) * random.uniform(0.55, 0.75) - math.sin(perp_angle) * deviation
        p2 = (p2_x, p2_y)
        
        for i in range(1, steps + 1):
            t = i / steps
            # Có thể thêm gia tốc sinh học: chậm lúc đầu, nhanh ở giữa, chậm lại khi gần đến đích
            # Áp dụng hàm easing: t = t^2 * (3 - 2t)
            t_eased = t * t * (3 - 2 * t)
            curr_x, curr_y = cls._get_bezier_point(p0, p1, p2, p3, t_eased)
            page.mouse.move(curr_x, curr_y)
            # Chờ 8-15ms mỗi bước
            time.sleep(random.uniform(0.008, 0.015))
            
        cls.last_x, cls.last_y = to_x, to_y

    @classmethod
    def hover(cls, page: Page, locator: Locator) -> bool:
        """Hover chuột qua một element theo cách tự nhiên nhất"""
        try:
            locator.scroll_into_view_if_needed()
            box = locator.bounding_box()
            if not box:
                # Nếu không có bounding box trực tiếp, thử hover bằng phương pháp mặc định của playwright
                locator.hover()
                return False
                
            # Chọn điểm ngẫu nhiên bên trong element (chừa lề 15%)
            pad_w = box['width'] * 0.15
            pad_h = box['height'] * 0.15
            target_x = box['x'] + random.uniform(pad_w, box['width'] - pad_w)
            target_y = box['y'] + random.uniform(pad_h, box['height'] - pad_h)
            
            cls.move_mouse(page, target_x, target_y)
            time.sleep(random.uniform(0.1, 0.3)) # Nghỉ một lúc sau khi hover xong
            return True
        except Exception as e:
            # Fallback
            try:
                locator.hover()
            except Exception:
                pass
            return False

    @classmethod
    def click(cls, page: Page, locator: Locator, force: bool = False):
        """Hover chuột đến element và click với các khoảng nghỉ ngẫu nhiên"""
        try:
            hovered = cls.hover(page, locator)
            
            # Thời gian ngâm tay trên chuột trước khi bấm xuống
            time.sleep(random.uniform(0.05, 0.15))
            
            # Nhấp chuột mô phỏng (mouse down -> mouse up)
            page.mouse.down()
            # Giữ chuột xuống trong khoảng 40-100ms
            time.sleep(random.uniform(0.04, 0.1))
            page.mouse.up()
            
            # Khoảng nghỉ sau khi nhấc chuột ra
            time.sleep(random.uniform(0.1, 0.3))
        except Exception:
            # Fallback nếu mouse click thủ công bị lỗi
            try:
                locator.click(force=force)
            except Exception:
                pass

    @classmethod
    def type(cls, page: Page, locator: Locator, text: str, clear_first: bool = False, enter_after_hashtag: bool = False):
        """Gõ chữ mô phỏng: dán thẳng (paste) chữ thường để tiết kiệm thời gian và gõ tay các hashtag (nếu có) để tránh anti-spam"""
        try:
            cls.click(page, locator)
            if clear_first:
                try:
                    locator.fill("")
                except Exception:
                    try:
                        locator.evaluate("el => { if (el.isContentEditable) el.textContent = ''; else el.value = ''; }")
                    except Exception:
                        page.keyboard.press("Control+A")
                        time.sleep(random.uniform(0.1, 0.2))
                        page.keyboard.press("Backspace")
                        time.sleep(random.uniform(0.1, 0.2))
                
            import re
            # Tách chuỗi ra làm các thành phần: chữ thường và hashtag
            parts = re.split(r'(#\S+)', text)
            
            for part in parts:
                if not part:
                    continue
                    
                if part.startswith('#'):
                    # Mô phỏng gõ từng ký tự đối với hashtag để kích hoạt dropdown gợi ý
                    for char in part:
                        page.keyboard.type(char)
                        time.sleep(random.uniform(0.04, 0.12))
                        
                    # Chờ hiển thị popup gợi ý của nền tảng (chỉ áp dụng cho TikTok/nền tảng cần Enter)
                    if enter_after_hashtag:
                        sug_selectors = [
                            "div[class*='recommend']",
                            "div[class*='suggest']",
                            "div[class*='sug']",
                            "div[class*='hashtag']",
                            "div[class*='popover']",
                            "div[class*='dropdown']",
                            "div[class*='listbox']",
                            "[data-e2e='mention-hashtag-list']",
                            "[data-e2e='hashtag-recommendation']"
                        ]
                        found_sug = False
                        start_wait = time.time()
                        while time.time() - start_wait < 6.0:
                            for frame in [page] + page.frames:
                                try:
                                    for sel in sug_selectors:
                                        if frame.locator(sel).first.is_visible():
                                            found_sug = True
                                            break
                                except Exception:
                                    pass
                                if found_sug:
                                    break
                            if found_sug:
                                break
                            time.sleep(0.1)
                        
                        # Chờ thêm 0.8s nếu đã tìm thấy để danh sách render xong, hoặc nghỉ 1.8s làm fallback
                        time.sleep(0.8 if found_sug else 1.8)
                        
                        page.keyboard.press("Enter")
                        time.sleep(random.uniform(0.4, 0.6))
                        # Cách một khoảng trắng
                        page.keyboard.press("Space")
                        time.sleep(random.uniform(0.2, 0.4))
                    else:
                        # Các nền tảng khác gõ hashtag nhanh hơn và không cần Enter để chọn gợi ý
                        time.sleep(random.uniform(0.1, 0.25))
                else:
                    # Dán thẳng chữ thường để tiết kiệm thời gian
                    page.keyboard.insert_text(part)
                    time.sleep(random.uniform(0.15, 0.3))
                    
        except Exception:
            try:
                locator.fill(text)
            except Exception:
                pass

    @classmethod
    def scroll_smoothly(cls, page: Page, selector: str = None, scroll_amount: int = 300, direction: str = "down"):
        """Cuộn trang một cách mượt mà"""
        # Xác định đối tượng cuộn: window hoặc selector cụ thể
        step = 30 if direction == "down" else -30
        total_scrolled = 0
        target = f"document.querySelector('{selector}')" if selector else "window"
        
        while abs(total_scrolled) < scroll_amount:
            curr_step = step + random.randint(-5, 5)
            if selector:
                page.evaluate(f"{target}.scrollTop += {curr_step}")
            else:
                page.evaluate(f"window.scrollBy(0, {curr_step})")
            total_scrolled += curr_step
            time.sleep(random.uniform(0.01, 0.025))
            
        time.sleep(random.uniform(0.2, 0.5))

    @classmethod
    def random_hesitation(cls, min_s=0.5, max_s=1.5):
        """Tạm dừng ngẫu nhiên mô phỏng suy nghĩ"""
        time.sleep(random.uniform(min_s, max_s))
