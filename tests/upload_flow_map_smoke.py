"""Map interaction QA against real JS/CSS; synthetic data, no backend or posting."""
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'scratch/upload-flow-map'
OUT.mkdir(parents=True, exist_ok=True)

with sync_playwright() as pw:
    browser = pw.chromium.launch(channel='chrome', headless=True)
    page = browser.new_page(viewport={'width':1280,'height':900},has_touch=True)
    errors=[]
    page.on('pageerror',lambda error:errors.append(str(error)))
    page.route('**/*',lambda route:route.abort())
    page.set_content('<main class="upload-flow"><h2>Bản đồ đăng video</h2><div id="map"></div></main>')
    page.add_style_tag(path=str(ROOT/'web/style.css'))
    page.add_style_tag(path=str(ROOT/'web/minimal.css'))
    page.add_script_tag(path=str(ROOT/'web/upload_flow_map.js'))
    page.evaluate("""() => {
        window.map=new AutoPostUploadFlowMap(document.querySelector('#map'));
        window.targets=[...['video-a.mp4','video-b.mp4'].flatMap(filename=>['a','b','c'].map((id,i)=>({filename,account_id:id,platform:'youtube',account_name:'Kênh '+id,status:i===1?'running':'queued'}))),
            ...['a','c'].map(id=>({filename:'<img src=x onerror=alert(1)>.mp4',account_id:id,platform:'youtube',account_name:'Kênh '+id,status:'queued'}))];
        window.refresh=()=>map.update(['a','b','c'].map((id,i)=>{
            const node=document.createElement('li');node.className='upload-flow-node';node.dataset.accountId=id;node.dataset.state=i===1?'running':'queued';
            const title=document.createElement('strong');title.textContent='Kênh '+id;
            const state=document.createElement('span');state.className='upload-flow-state';state.textContent=i===1?'Đang xử lý':'Đang chờ';
            node.append(title,state);return node;
        }),targets);
        refresh();
    }""")
    assert page.locator('.upload-map-source').count()==2
    assert page.locator('.upload-map-lines path').count()==5
    assert page.locator('.upload-map-lines .is-running').count()==1
    assert page.locator('img').count()==0
    page.get_by_role('button',name='Vừa khung',exact=True).click()
    node=page.locator('.upload-flow-node').first
    def position():return page.evaluate("({...map.positions.get('account:a')})")
    before=position();box=node.bounding_box();scale=page.evaluate('map.view.scale')
    page.mouse.move(box['x']+40*scale,box['y']+30*scale);page.mouse.down();page.mouse.move(box['x']+40*scale+60,box['y']+30*scale+35,steps=8);page.mouse.up()
    after=position()
    assert abs(after['x']-before['x']-60/scale)<2 and abs(after['y']-before['y']-35/scale)<2
    path_before=page.locator('.upload-map-lines path').first.get_attribute('d')
    node.focus();page.keyboard.press('ArrowRight')
    assert position()['x']==after['x']+16
    assert path_before!=page.locator('.upload-map-lines path').first.get_attribute('d')
    # Panning moves the grid and stage together, without changing world positions.
    viewport=page.locator('.upload-map-viewport');box=viewport.bounding_box();old=page.evaluate('({...map.view})');world=position()
    page.mouse.move(box['x']+10,box['y']+10);page.mouse.down();page.mouse.move(box['x']+100,box['y']+65,steps=8);page.mouse.up()
    new=page.evaluate('({...map.view})');assert new['x']==old['x']+90 and new['y']==old['y']+55
    assert position()==world
    assert page.locator('.upload-map-grid').evaluate('(node)=>node.style.backgroundPosition')==f"{new['x']}px {new['y']}px" or page.evaluate("document.querySelector('.upload-map-grid').style.backgroundPosition===`${map.view.x}px ${map.view.y}px`")
    # Zoom keeps the point under the cursor anchored; plain wheel leaves scale alone.
    page.mouse.move(box['x']+130,box['y']+110);old=page.evaluate('({...map.view})')
    page.mouse.wheel(0,100);assert page.evaluate('map.view.scale')==old['scale']
    page.keyboard.down('Control');page.mouse.wheel(0,-100);page.keyboard.up('Control')
    page.wait_for_timeout(100)
    new=page.evaluate('({...map.view})');assert new['scale']>old['scale']
    assert abs((130-old['x'])/old['scale']-(130-new['x'])/new['scale'])<3
    # Polling replaces cards but preserves dragged positions, focus and viewport.
    node.focus();old=page.evaluate('({...map.view})');world=position();page.evaluate('refresh()')
    assert page.evaluate('({...map.view})')==old and position()==world
    assert page.locator('.upload-flow-node').first.evaluate('(node)=>node===document.activeElement')
    # Escape cancels a drag; polling during a drag does not lose pointer capture.
    page.get_by_role('button',name='Vừa khung',exact=True).click();box=node.bounding_box();before=position()
    page.mouse.move(box['x']+30,box['y']+30);page.mouse.down();page.mouse.move(box['x']+60,box['y']+60)
    page.evaluate('refresh()');page.keyboard.press('Escape');page.mouse.up()
    assert position()==before
    # Zoom controls are bounded and keyboard operable.
    page.get_by_role('button',name='Phóng to',exact=True).focus();page.keyboard.press('Enter')
    page.evaluate('map.zoom(1000)');assert page.evaluate('map.view.scale')==1.8
    page.evaluate('map.zoom(.0001)');assert page.evaluate('map.view.scale')==.15
    page.get_by_role('button',name='Bố cục ban đầu',exact=True).click()
    assert position()=={'x':360,'y':70}
    source=page.locator('.upload-map-source').first;source.focus()
    source_key=source.get_attribute('data-map-key');old_source=page.evaluate('key=>({...map.positions.get(key)})',source_key)
    page.keyboard.press('Shift+ArrowDown')
    assert page.evaluate('key=>map.positions.get(key).y',source_key)==old_source['y']+48
    # A genuine touch gesture pans inside the map without moving its nodes.
    box=viewport.bounding_box();old=page.evaluate('({...map.view})');world=position()
    cdp=page.context.new_cdp_session(page)
    cdp.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[{'x':box['x']+10,'y':box['y']+10}]})
    cdp.send('Input.dispatchTouchEvent',{'type':'touchMove','touchPoints':[{'x':box['x']+60,'y':box['y']+30}]})
    cdp.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]})
    new=page.evaluate('({...map.view})')
    assert abs(new['x']-old['x']-50)<2 and abs(new['y']-old['y']-20)<2
    assert position()==world
    for theme in ['dark','light']:
        page.evaluate('theme=>document.documentElement.dataset.theme=theme',theme)
        for width,height in [(1280,900),(768,1000),(390,844),(320,720)]:
            page.set_viewport_size({'width':width,'height':height})
            page.get_by_role('button',name='Vừa khung',exact=True).click()
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            viewport.screenshot(path=str(OUT/f'map-{theme}-{width}.png'))
    page.emulate_media(reduced_motion='reduce')
    assert page.locator('.upload-map-lines .is-running').first.evaluate('(node)=>getComputedStyle(node).animationName')=='none'
    page.evaluate('map.reset();map.update([],[])')
    assert page.locator('[data-map-key]').count()==0 and page.evaluate('map.positions.size')==0
    for width in [1440,390]:
        page.set_viewport_size({'width':width,'height':900})
        for sources,platforms in [(0,6),(1,1),(1,6),(2,3),(6,1),(10,6),(30,4)]:
            geometry=page.evaluate('''([sources,platforms])=>{
                const nodes=Array.from({length:platforms},(_,i)=>{
                    const node=document.createElement('li');node.dataset.accountId='platform-'+i;
                    node.style.width='250px';node.style.height=(120+(i%3)*90)+'px';return node;
                });
                const groups=Array.from({length:sources},(_,i)=>({id:'g'+i,files:['video-'+i],name:'Group '+i}));
                const targets=platforms?groups.map((g,i)=>({filename:g.files[0],platform:'platform-'+i%platforms})):[];
                map.reset();map.update(nodes,targets,{sourceGroups:groups,platformMode:true,onConnect:()=>{},contextActions:{}});
                for(const key of map.nodes.keys())map.positions.set(key,{x:4,y:4});
                map.arrange();
                return [...map.nodes].map(([key,node])=>({...map.positions.get(key),w:node.offsetWidth,h:node.offsetHeight}));
            }''',[sources,platforms])
            assert len(geometry)==sources+platforms
            for i,a in enumerate(geometry):
                for b in geometry[i+1:]:
                    assert a['x']+a['w']<=b['x'] or b['x']+b['w']<=a['x'] or a['y']+a['h']<=b['y'] or b['y']+b['h']<=a['y'],(width,sources,platforms,a,b)
    assert errors==[],errors
    browser.close()
print('PASS: Map pan/drag/zoom/fit/reset, live updates, keyboard, reduced motion, 4 widths and 14 adaptive arrange layouts; no network')
