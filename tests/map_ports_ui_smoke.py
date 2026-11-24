"""Four-sided map port interaction and persistence, isolated localhost preview."""
from pathlib import Path
from playwright.sync_api import sync_playwright


def main():
    with sync_playwright() as p:
        browser=p.chromium.launch(channel='chrome',headless=True)
        page=browser.new_page(viewport={'width':1440,'height':1000})
        errors=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto('http://127.0.0.1:8765')
        page.wait_for_function('window.MapPrototype !== undefined')
        assert page.locator('.source .port').count()==12
        assert page.locator('.platform .port').count()==24
        for source_side,target_side in [('right','left'),('bottom','top'),('left','bottom'),('top','right')]:
            source=page.locator(f'[data-source-port=g1][data-side={source_side}]')
            target=page.locator(f'[data-target-port=youtube][data-side={target_side}]')
            a,b=source.bounding_box(),target.bounding_box()
            page.mouse.move(a['x']+a['width']/2,a['y']+a['height']/2)
            page.mouse.down()
            page.mouse.move(b['x']+b['width']/2,b['y']+b['height']/2,steps=12)
            page.mouse.up()
            page.locator('#editor').wait_for(state='visible')
            page.locator('#save').click()
            page.reload();page.wait_for_function('window.MapPrototype !== undefined')
            link=page.evaluate('MapPrototype.snapshot().links.find(l=>l.group==="g1"&&l.platform==="youtube")')
            assert (link['sourceSide'],link['targetSide'])==(source_side,target_side)
            # Rendered SVG endpoint stays within 2 px of the chosen port midpoint.
            assert page.evaluate('''({source_side,target_side})=>{
                const wire=[...document.querySelectorAll('.wire')].find(n=>n.getAttribute('aria-label').includes('Series kiến thức gia vị tới YouTube'));
                const matrix=wire.getScreenCTM();
                return [['source','g1',source_side,0],['target','youtube',target_side,wire.getTotalLength()]].every(([type,id,side,length])=>{
                    const port=document.querySelector(`[data-${type}-port="${id}"][data-side="${side}"]`).getBoundingClientRect();
                    const point=wire.getPointAtLength(length).matrixTransform(matrix);
                    return Math.abs(point.x-port.x-port.width/2)<2&&Math.abs(point.y-port.y-port.height/2)<2;
                });
            }''',dict(source_side=source_side,target_side=target_side))
        # Keyboard activation chooses sides too; cancel does not overwrite saved endpoints.
        saved=page.evaluate('MapPrototype.snapshot()')
        page.locator('[data-source-port=g1][data-side=bottom]').focus();page.keyboard.press('Enter')
        page.locator('[data-target-port=youtube][data-side=left]').focus();page.keyboard.press('Enter')
        page.locator('#cancel').click()
        assert page.evaluate('MapPrototype.snapshot()')==saved
        head=page.locator('[data-group=g1] .node-head').bounding_box()
        page.mouse.move(head['x']+35,head['y']+10);page.mouse.down();page.mouse.move(head['x']+85,head['y']+45,steps=8);page.mouse.up()
        moved=page.evaluate('MapPrototype.snapshot()')
        assert moved['groups'][0]['x']!=saved['groups'][0]['x']
        assert moved['links']==saved['links']
        page.locator('#fit').click()
        out=Path(__file__).resolve().parents[1]/'scratch/map-four-ports.png'
        page.screenshot(path=str(out))
        assert not errors,errors
        browser.close()
    print('PASS four-sided ports: 36 ports, all sides drag/reload, SVG endpoint alignment, keyboard/cancel, node move preserves configuration')


if __name__=='__main__':main()
