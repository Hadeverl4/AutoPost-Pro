"""List/map views share canonical prototype state and editor entry points."""
from pathlib import Path
from playwright.sync_api import sync_playwright

OUT=Path(__file__).resolve().parents[1]/'scratch/dual-view'
OUT.mkdir(parents=True,exist_ok=True)


def main():
    with sync_playwright() as p:
        browser=p.chromium.launch(channel='chrome',headless=True)
        page=browser.new_page(viewport={'width':1440,'height':1000})
        errors,api=[],[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.on('request',lambda r:api.append(r.url) if '/api/' in r.url else None)
        page.goto('http://127.0.0.1:8765')
        page.wait_for_function('window.MapPrototype!==undefined')
        baseline=page.evaluate('MapPrototype.snapshot()')
        page.locator('#view-list').click()
        assert page.locator('#list-view').is_visible() and not page.locator('.canvas-shell').is_visible()
        assert page.locator('[data-list-group]').count()==3
        assert page.evaluate('MapPrototype.snapshot()')==baseline
        page.screenshot(path=str(OUT/'list-desktop.png'))
        # Edit schedule in ordinary view; the map and stored rows must agree.
        first=page.locator('[data-list-group=g1]')
        first.locator('[data-list-platform=youtube]').get_by_role('button',name='Sửa lịch',exact=True).click()
        page.get_by_label('Ngày giờ bắt đầu',exact=True).fill('2026-12-24T18:30')
        page.get_by_label('Ngày giờ bắt đầu',exact=True).dispatch_event('change')
        page.locator('#save').click()
        assert '24/12/2026' in first.inner_text()
        page.locator('#view-map').click()
        changed=page.evaluate('MapPrototype.snapshot()')
        assert next(l for l in changed['links'] if l['group']=='g1' and l['platform']=='youtube')['start']=='2026-12-24T18:30'
        page.evaluate('MapPrototype.editGroup("g1")')
        page.get_by_label('Tên ô đăng',exact=True).fill('Nhóm đã sửa từ map')
        page.locator('#save').click();page.locator('#save').click();page.locator('#save').click()
        page.locator('#view-list').click()
        assert 'Nhóm đã sửa từ map' in page.locator('[data-list-group=g1]').inner_text()
        # Direct account step in list is the same source wizard.
        page.locator('[data-list-group=g1]').get_by_role('button',name='+ Chọn tài khoản / nền tảng',exact=True).click()
        assert page.locator('.wizard-steps button[aria-current=step]').inner_text()=='2. Tài khoản'
        saved=page.evaluate('MapPrototype.snapshot()')
        page.get_by_label('Bếp Nhà An @bepnhaan',exact=True).check()
        page.locator('#cancel').click()
        assert page.evaluate('MapPrototype.snapshot()')==saved
        page.locator('#group-search').fill('không có kết quả này')
        assert page.locator('.list-empty').is_visible()
        page.locator('#group-search').fill('Finishing salt')
        assert page.locator('[data-list-group]').count()==1
        page.locator('#group-search').fill('')
        page.reload();page.wait_for_function('window.MapPrototype!==undefined')
        assert page.locator('#list-view').is_visible()
        assert page.locator('#view-list').get_attribute('aria-pressed')=='true'
        for width in (320,390,768,1280):
            page.set_viewport_size({'width':width,'height':900})
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),width
            page.screenshot(path=str(OUT/f'list-{width}.png'))
            page.locator('#view-map').click()
            page.wait_for_function("document.querySelector('#zoom').textContent !== '100%'")
            frame=page.locator('#canvas').bounding_box()
            source=page.locator('[data-group=g1]').bounding_box()
            assert source['x']>=frame['x']-2 and source['x']+source['width']<=frame['x']+frame['width']+2
            page.locator('#view-list').click()

        page.set_viewport_size({'width':1440,'height':1000})
        page.locator('#view-map').click()
        assert page.locator('#canvas').is_visible()
        assert page.locator('#zoom').inner_text()!='15%'
        page.reload();page.wait_for_function('window.MapPrototype!==undefined')
        assert page.locator('#canvas').is_visible()
        assert page.locator('.wire').count()==4
        assert not errors,errors
        assert not api,api
        browser.close()
    print('PASS dual view: shared schedules/groups, direct account step/cancel, search/empty, view reload preference, hidden-map resize recovery, 4 widths, zero app API calls')


if __name__=='__main__':main()
