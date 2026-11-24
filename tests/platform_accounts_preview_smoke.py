"""Platform management no longer asks the user to choose a source group."""
from pathlib import Path
from playwright.sync_api import sync_playwright


def main():
    with sync_playwright() as p:
        browser=p.chromium.launch(channel='chrome',headless=True)
        page=browser.new_page(viewport={'width':1440,'height':1000})
        errors=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto('http://127.0.0.1:8765')
        page.get_by_role('button',name='Tài khoản Instagram',exact=True).click()
        assert page.locator('#dialog-title').inner_text()=='Tài khoản · Instagram'
        assert page.locator('[data-connected-account]').count()==1
        assert 'Daily Kitchen Studio' in page.locator('#dialog-content').inner_text()
        assert not page.locator('#save').is_visible()
        assert 'Series kiến thức gia vị' not in page.locator('#dialog-content').inner_text()
        before=page.evaluate('MapPrototype.snapshot().links')
        page.get_by_role('button',name='+ Thêm tài khoản mẫu',exact=True).click()
        assert page.locator('[data-connected-account]').count()==2
        page.get_by_role('button',name='Đóng',exact=True).last.click()
        page.reload()
        page.get_by_role('button',name='Tài khoản Instagram',exact=True).click()
        assert page.locator('[data-connected-account]').count()==2
        assert page.evaluate('MapPrototype.snapshot().links')==before
        page.on('dialog',lambda d:d.accept())
        page.locator('[data-connected-account]').last.get_by_role('button',name='Xóa',exact=True).click()
        assert page.locator('[data-connected-account]').count()==1
        assert page.evaluate('MapPrototype.snapshot().links')==before
        for width in (320,390,768,1280):
            page.set_viewport_size({'width':width,'height':900})
            assert page.locator('#editor').evaluate('(n)=>n.scrollWidth<=n.clientWidth')
        page.set_viewport_size({'width':1440,'height':1000})
        page.screenshot(path=str(Path(__file__).resolve().parents[1]/'scratch/platform-account-modal.png'))
        page.keyboard.press('Escape')
        # Source and wire entry points still configure publishing.
        page.get_by_role('button',name='Video · Tài khoản · Lịch',exact=True).first.click()
        assert page.locator('.wizard-steps').count()==1
        page.keyboard.press('Escape')
        page.locator('.wire').first.focus();page.keyboard.press('Enter')
        assert 'TÀI KHOẢN & LỊCH ĐĂNG' in page.locator('#dialog-eyebrow').inner_text()
        assert not errors,errors
        browser.close()
    print('PASS platform account modal: no group selector, scoped accounts/add/delete/reload, no routing changes, 4 widths, source/wire configuration retained')


if __name__=='__main__':main()
