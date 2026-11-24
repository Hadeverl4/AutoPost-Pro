"""Interactive preview only: mock data, no app APIs or real publishing."""
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'scratch/map-prototype'
OUT.mkdir(parents=True, exist_ok=True)


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(channel='chrome', headless=True)
        page = browser.new_page(viewport={'width':1440,'height':1000})
        errors, requests = [], []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.on('request', lambda r: requests.append(r.url))
        page.goto('http://127.0.0.1:8765')
        page.wait_for_function('window.MapPrototype !== undefined')
        assert page.locator('.source').count() == 3
        assert page.locator('.platform').count() == 6
        assert page.locator('.wire').count() == 4
        page.screenshot(path=str(OUT/'map-desktop.png'))
        page.get_by_role('button', name='Video · Tài khoản · Lịch').first.click()
        page.locator('#editor').wait_for(state='visible')
        page.screenshot(path=str(OUT/'videos-desktop.png'))
        page.get_by_role('button', name='Hủy', exact=True).click()
        # Right click creates a new source at the requested map location.
        page.locator('#canvas').click(button='right', position={'x':30,'y':30})
        page.get_by_role('menuitem').click()
        page.get_by_label('Tên ô đăng', exact=True).fill('Video hậu trường riêng')
        page.get_by_label('Một buổi sáng ở The Daily Kitchen', exact=True).check()
        page.locator('#save').click()
        page.get_by_label('Bếp Nhà An @bepnhaan',exact=True).check()
        page.locator('#save').click()
        page.locator('#save').click()
        snapshot=page.evaluate('MapPrototype.snapshot()')
        new_id=snapshot['groups'][-1]['id']
        assert snapshot['groups'][-1]['files']==['v3']
        page.locator('#fit').click()
        source=page.locator(f'[data-source-port="{new_id}"][data-side=right]')
        target=page.locator('[data-target-port="facebook"][data-side=left]')
        a,b=source.bounding_box(),target.bounding_box()
        page.mouse.move(a['x']+a['width']/2,a['y']+a['height']/2)
        page.mouse.down()
        page.mouse.move(b['x']+b['width']/2,b['y']+b['height']/2,steps=12)
        page.mouse.up()
        page.locator('#editor').wait_for(state='visible')
        assert 'Facebook' in page.locator('#dialog-title').inner_text()
        page.locator('#save').click()
        assert 'ít nhất một video' in page.locator('#dialog-status').inner_text()
        page.locator('#advanced-toggle').click()
        page.locator('[data-account="fb1"]').get_by_role('button',name='Nhận video').click()
        page.locator('[data-account="fb2"]').get_by_role('button',name='Nhận video').click()
        page.wait_for_function('document.querySelectorAll(".routing-lines path").length===2')
        page.get_by_label('Ngày giờ bắt đầu',exact=True).fill('2026-12-20T09:00')
        page.get_by_label('Ngày giờ bắt đầu',exact=True).dispatch_event('change')
        date=page.get_by_label('Lịch Một buổi sáng ở The Daily Kitchen tới The Daily Kitchen Vietnam',exact=True)
        date.fill('2026-12-22T17:30');date.dispatch_event('change')
        assert page.get_by_label('Chế độ lịch').input_value()=='custom'
        page.screenshot(path=str(OUT/'schedule-desktop.png'))
        dimensions=page.locator('#editor').bounding_box()
        page.locator('#save').click()
        snapshot=page.evaluate('MapPrototype.snapshot()')
        link=next(x for x in snapshot['links'] if x['group']==new_id and x['platform']=='facebook')
        assert len(link['rows'])==2 and link['mode']=='custom'
        assert link['rows'][0]['at']=='2026-12-22T17:30'
        assert len(next(x for x in snapshot['links'] if x['group']=='g1' and x['platform']=='youtube')['rows'])==3
        # Cancel leaves persisted configuration unchanged; reload restores nodes and wires.
        page.evaluate('(id)=>MapPrototype.editLink(id,"facebook")',new_id)
        page.locator('#advanced-toggle').click()
        assert page.locator('#editor').bounding_box()['height']==dimensions['height']
        page.locator('[data-account="fb1"] .schedule-row button').click()
        page.locator('#cancel').click()
        assert page.evaluate('MapPrototype.snapshot()')==snapshot
        page.reload();page.wait_for_function('window.MapPrototype !== undefined')
        assert page.locator('.source').count()==4 and page.locator('.wire').count()==6
        page.evaluate('MapPrototype.editLink("g1","youtube")')
        page.locator('#advanced-toggle').click()
        page.get_by_label('Ngày giờ bắt đầu',exact=True).fill('2026-12-20T09:00')
        page.get_by_label('Ngày giờ bắt đầu',exact=True).dispatch_event('change')
        page.get_by_label('Cách nhau (ngày)',exact=True).fill('3')
        page.get_by_label('Cách nhau (ngày)',exact=True).dispatch_event('change')
        assert page.locator('.schedule-row input').nth(1).input_value()=='2026-12-23T09:00'
        page.get_by_label('Chế độ lịch').select_option('sequence')
        assert all(value=='2026-12-20T09:00' for value in page.locator('.schedule-row input').evaluate_all('(nodes)=>nodes.map(n=>n.value)'))
        page.locator('#cancel').click()
        for width in (320,390,768,1280):
            page.set_viewport_size({'width':width,'height':900})
            page.evaluate('(id)=>MapPrototype.editLink(id,"facebook")',new_id)
            box=page.locator('#editor').bounding_box()
            assert box['x']>=0 and box['x']+box['width']<=width+1
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),width
            page.screenshot(path=str(OUT/f'schedule-{width}.png'))
            page.keyboard.press('Escape')
        page.set_viewport_size({'width':1440,'height':1000})
        page.locator('#run').click();page.locator('#save').click()
        page.wait_for_function('document.querySelectorAll(".source.done").length===4',timeout=25000)
        page.locator('#log-tab').click()
        assert page.locator('.log-entry').count()>=11
        page.locator('#map-tab').click()
        page.evaluate('MapPrototype.editGroup("g1")')
        page.locator('input[type=file]').set_input_files({'name':'Local preview clip.mp4','mimeType':'video/mp4','buffer':b'preview metadata only'})
        assert page.locator('.video-card').count()==9
        page.locator('#save').click()
        page.locator('#save').click()
        page.locator('#save').click()
        page.reload();page.wait_for_function('window.MapPrototype !== undefined')
        page.evaluate('MapPrototype.editGroup("g1")')
        assert page.locator('.video-card').count()==9
        assert page.get_by_label('Local preview clip',exact=True).is_checked()
        for _ in range(15):
            page.keyboard.press('Tab')
            assert page.evaluate('document.querySelector("#editor").contains(document.activeElement)')
        assert not errors,errors
        assert not any('/api/' in r for r in requests),requests
        assert all(r.startswith(('http://127.0.0.1:8765/','data:')) for r in requests),requests
        browser.close()
    print('PASS prototype: right-click create, video library, drag connection, empty validation, two-account mapping, manual time sync, cancel/reload isolation, fixed modal/4 widths, simulation/logs; zero app API calls')


if __name__=='__main__':main()
