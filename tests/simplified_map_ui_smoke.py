"""Three-step preview flow: all videos to checked accounts; exceptions remain optional."""
from pathlib import Path
from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parents[1] / 'scratch/map-simplified'
OUT.mkdir(parents=True, exist_ok=True)


def main():
    with sync_playwright() as p:
        browser=p.chromium.launch(channel='chrome',headless=True)
        page=browser.new_page(viewport={'width':1440,'height':1000})
        errors, api_calls=[],[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.on('request',lambda r:api_calls.append(r.url) if '/api/' in r.url else None)
        page.goto('http://127.0.0.1:8765')
        page.locator('#create').click()
        page.get_by_label('Tên ô đăng',exact=True).fill('Series mới · nhiều kênh')
        page.get_by_label('Muối hồng và cối xay: bộ đôi hoàn hảo',exact=True).check()
        page.get_by_label('Finishing salt là gì?',exact=True).check()
        page.locator('#save').click()
        assert page.locator('.routing').count()==0
        for label in ('The Daily Kitchen @thedailykitchen','Bếp Nhà An @bepnhaan','The Daily Kitchen Vietnam @dailykitchen.vn'):
            page.get_by_label(label,exact=True).check()
        assert '6 lượt đăng' in page.locator('#dialog-status').inner_text()
        page.screenshot(path=str(OUT/'accounts-desktop.png'))
        box=page.locator('#editor').bounding_box()
        page.locator('#save').click()
        assert page.locator('#editor').bounding_box()['height']==box['height']
        page.get_by_label('Bắt đầu · YouTube',exact=True).fill('2026-12-10T09:00')
        page.get_by_label('Bắt đầu · YouTube',exact=True).dispatch_event('change')
        page.get_by_label('Giãn ngày · YouTube',exact=True).fill('2')
        page.get_by_label('Giãn ngày · YouTube',exact=True).dispatch_event('change')
        page.get_by_label('Bắt đầu · Facebook',exact=True).fill('2026-12-11T17:30')
        page.get_by_label('Bắt đầu · Facebook',exact=True).dispatch_event('change')
        page.screenshot(path=str(OUT/'schedules-desktop.png'))
        page.locator('#save').click()
        saved=page.evaluate('MapPrototype.snapshot()')
        new=saved['groups'][-1]
        links=[x for x in saved['links'] if x['group']==new['id']]
        assert len(links)==2
        yt=next(x for x in links if x['platform']=='youtube')
        assert len(yt['rows'])==4 and yt['mapping']=='all'
        assert {r['at'] for r in yt['rows'] if r['video']=='v1'}=={'2026-12-12T09:00'}
        fb=next(x for x in links if x['platform']=='facebook')
        assert fb['rows'][0]['at']=='2026-12-11T17:30'
        page.evaluate('(id)=>MapPrototype.editGroup(id)',new['id'])
        page.locator('#save').click();page.locator('#save').click()
        section=page.locator('.schedule-section').first
        section.locator('summary').click()
        # One account skips one video, without changing the other account or platform.
        section.locator('.exception-account').nth(1).get_by_label('Muối hồng và cối xay: bộ đôi hoàn hảo',exact=True).uncheck()
        page.locator('#save').click()
        changed=page.evaluate('MapPrototype.snapshot()')
        yt=next(x for x in changed['links'] if x['group']==new['id'] and x['platform']=='youtube')
        assert len(yt['rows'])==3 and yt['mapping']=='custom'
        assert next(x for x in changed['links'] if x['group']==new['id'] and x['platform']=='facebook')==fb
        page.reload()
        page.evaluate('(id)=>MapPrototype.editLink(id,"youtube")',new['id'])
        assert page.locator('.routing').count()==0
        assert page.get_by_label('Bếp Nhà An @bepnhaan',exact=True).evaluate('(n)=>n.indeterminate')
        assert 'Có tài khoản chỉ nhận một số video' in page.locator('#dialog-content').inner_text()
        page.screenshot(path=str(OUT/'connection-simple-desktop.png'))
        page.locator('#cancel').click()
        assert page.evaluate('MapPrototype.snapshot()')==changed
        # Adding a video expands normal destinations, but preserves custom subsets.
        page.evaluate('(id)=>MapPrototype.editGroup(id)',new['id'])
        page.get_by_label('Ba cách dùng grinder ở nhà',exact=True).check()
        page.locator('#save').click();page.locator('#save').click();page.locator('#save').click()
        expanded=page.evaluate('MapPrototype.snapshot()')
        assert len(next(x for x in expanded['links'] if x['group']==new['id'] and x['platform']=='facebook')['rows'])==3
        assert len(next(x for x in expanded['links'] if x['group']==new['id'] and x['platform']=='youtube')['rows'])==3
        for width in (320,390,768,1280):
            page.set_viewport_size({'width':width,'height':900})
            page.evaluate('(id)=>MapPrototype.editGroup(id)',new['id'])
            page.locator('#save').click()
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            assert page.locator('#editor').evaluate('(n)=>n.scrollWidth<=n.clientWidth')
            page.screenshot(path=str(OUT/f'accounts-{width}.png'))
            page.locator('#save').click()
            assert page.locator('#editor').evaluate('(n)=>n.scrollWidth<=n.clientWidth')
            page.screenshot(path=str(OUT/f'schedules-{width}.png'))
            page.keyboard.press('Escape')
        assert not errors,errors
        assert not api_calls,api_calls
        browser.close()
    print('PASS simplified wizard: 2 videos x 3 accounts, independent platform schedules, exceptions/reload/cancel, new-video expansion, fixed dialog/4 widths, zero app API calls')


if __name__=='__main__':main()
