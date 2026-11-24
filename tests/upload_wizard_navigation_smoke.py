"""Exercise local HTML fixtures for upload navigation without visiting the platforms."""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engines.meta_reels_engine import MetaReelsEngine
from engines.youtube_engine import YouTubeEngine


def check_youtube(page):
    engine = YouTubeEngine()
    engine.page = page
    page.set_content("""
    <button onclick="wrong++">Tiếp</button>
    <ytcp-uploads-dialog>
      <div id="stage">Chi tiết</div>
      <button onclick="wrong++">Quay lại</button>
      <ytcp-button id="next-button"><button onclick="go()">Tiếp</button></ytcp-button>
      <button id="done-button" hidden onclick="wrong++">Xuất bản</button>
    </ytcp-uploads-dialog>
    <script>
      let wrong = 0, steps = 0;
      function go() {
        const button = document.querySelector('#next-button button');
        steps++;
        if (steps === 3) {
          document.querySelector('#next-button').hidden = true;
          document.getElementById('done-button').hidden = false;
          document.getElementById('stage').textContent = 'Chế độ hiển thị';
        } else {
          button.disabled = true;
          document.getElementById('stage').textContent = steps === 1 ? 'Các thành phần' : 'Kiểm tra';
          setTimeout(() => { button.disabled = false; }, 200);
        }
      }
    </script>
    """)
    engine.reach_visibility()
    assert page.evaluate("[steps, wrong]") == [3, 0]
    assert engine.visibility_ready() and not engine.click_next_button()
    print("PASS YouTube: localized custom Next, disabled steps, visibility gate, no wrong clicks")


def check_facebook(page):
    engine = MetaReelsEngine()
    engine.page = page
    page.set_content("""
    <button onclick="wrong++">Tiếp theo</button>
    <section role="dialog">
      <div id="stage">Chi tiết</div>
      <button onclick="wrong++">Quay lại</button>
      <button onclick="wrong++">Tiếp tục xem hướng dẫn</button>
      <div role="button" aria-label="Tiếp theo" id="next" onclick="go()"></div>
    </section>
    <style>#next{min-width:40px;min-height:30px}</style>
    <script>
      let wrong = 0, steps = 0, blocked = false;
      function go() {
        steps++;
        if (blocked) return;
        const next = document.getElementById('next');
        next.setAttribute('aria-disabled', 'true');
        setTimeout(() => {
          const stage = document.getElementById('stage');
          stage.textContent = steps === 1 ? 'Cắt' : 'Tùy chọn đăng bài';
          if (steps === 1) next.removeAttribute('aria-disabled');
          else next.hidden = true;
        }, 250);
      }
    </script>
    """)
    engine.reach_share(transition_timeout=2)
    assert engine.step_visible("Share") and page.evaluate("[steps, wrong]") == [2, 0]

    page.evaluate("""() => {
        blocked = true; steps = 0;
        document.getElementById('stage').textContent = 'Chi tiết';
        document.getElementById('next').hidden = false;
        document.getElementById('next').removeAttribute('aria-disabled');
    }""")
    try:
        engine.reach_share(transition_timeout=0.2)
    except ValueError as error:
        assert "Đã dừng trước khi đặt lịch" in str(error)
    else:
        raise AssertionError("A blocked transition must stop before scheduling")
    assert page.evaluate("[steps, wrong]") == [1, 0]
    print("PASS Facebook: exact Next in composer, wait for Share, no repeated or Back clicks")


if __name__ == "__main__":
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        check_youtube(browser.new_page())
        check_facebook(browser.new_page())
        browser.close()
