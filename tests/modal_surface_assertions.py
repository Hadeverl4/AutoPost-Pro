"""Rendered modal inventory; API mocks supplied by expanded_workflow_ui_smoke.

Visual fixtures expose existing dialogs without submitting forms or real APIs.
Actual route/queue behavior remains covered by the normal workflow journey.
"""
import json
import re
from ui_layout_assertions import audit_buttons


def audit(page, out):
    out.mkdir(parents=True, exist_ok=True)
    # Exercise the real platform-scoped account mount first (one-account case).
    page.locator('[data-account-id="tiktok"] .node-body button').evaluate('(n)=>n.click()')
    page.locator('.map-upload-overlay').wait_for(state='visible')
    assert page.locator('.map-upload-modal-body .workflow-account-card').count()==1
    cases=[]
    def check(name, selector, theme, width):
        dialog=page.locator(selector).first
        page.wait_for_timeout(220)
        box=dialog.bounding_box()
        assert box and box['x']>=-1 and box['y']>=-1,(name,box)
        assert box['x']+box['width']<=width+1 and box['y']+box['height']<=page.viewport_size['height']+1,(name,box)
        style=dialog.evaluate('(n)=>({bg:getComputedStyle(n).backgroundColor,expected:(()=>{let p=document.createElement("i");p.style.background="var(--surface)";n.append(p);let c=getComputedStyle(p).backgroundColor;p.remove();return c;})(),overflow:n.scrollWidth>n.clientWidth+1})')
        assert style['bg']==style['expected'],(name,theme,style)
        assert not style['overflow'],(name,width,'horizontal overflow')
        backdrop=dialog.evaluate('''node => {
            const overlay = node.closest('.app-modal-overlay,.settings-overlay,.video-detail-overlay,.modal-overlay');
            return getComputedStyle(overlay).backdropFilter;
        }''')
        assert backdrop=='blur(5px)',(name,theme,width,backdrop)
        assert dialog.evaluate('(node)=>getComputedStyle(node).animationName')=='app-dialog-zoom-in',(name,theme,width)
        audit_buttons(page,name)
        if width in [1440,390]:dialog.screenshot(path=str(out/f'{name}-{theme}-{width}.png'))
        cases.append({'dialog':name,'theme':theme,'width':width,'size':[round(box['width']),round(box['height'])]})
    for theme in ['dark','light']:
        page.evaluate('(t)=>document.documentElement.dataset.theme=t',theme)
        tones=page.evaluate('''() => {
            const result = {};
            for (const [tone, id] of [['start','btn-start-batch'], ['stop','btn-stop-batch']]) {
                const button = document.getElementById(id);
                const wasDisabled = button.disabled;
                button.style.transition = 'none';
                button.disabled = false;
                const style = getComputedStyle(button);
                result[tone] = {bg:style.backgroundColor, fg:style.color};
                button.disabled = true;
                result[tone].disabled = getComputedStyle(button).backgroundColor;
                button.disabled = wasDisabled;
                button.style.removeProperty('transition');
            }
            return result;
        }''')
        def luminance(color):
            parts=[int(x)/255 for x in re.findall(r'\d+',color)[:3]]
            values=[v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in parts]
            return sum(a*b for a,b in zip(values,[.2126,.7152,.0722]))
        assert tones['start']['bg']!=tones['stop']['bg']
        assert tones['start']['disabled']==tones['stop']['disabled']
        for tone in tones.values():
            l1,l2=sorted([luminance(tone['bg']),luminance(tone['fg'])])
            assert (l2+.05)/(l1+.05)>=4.5,tones
        for width,height in [(1440,1000),(768,1000),(390,844),(320,720)]:
            page.set_viewport_size({'width':width,'height':height})
            check('accounts','.map-upload-dialog',theme,width)
            card=page.locator('.workflow-account-card:visible').first
            assert card.bounding_box()['height']<160
            assert page.locator('.workflow-accounts:visible').evaluate('(n)=>getComputedStyle(n).backgroundColor')=='rgba(0, 0, 0, 0)'
            assert page.locator('.account-add:visible').evaluate('(n)=>getComputedStyle(n).borderTopWidth')=='0px'
            page.locator('[data-map-modal-close]').click()
            if width==1440:
                page.screenshot(path=str(out/f'workspace-{theme}-{width}.png'))
            # Include empty, long and error messages without owner-data mutation.
            page.locator('[data-account-id="instagram"] .node-body button').evaluate('(n)=>n.click()')
            check('accounts-empty','.map-upload-dialog',theme,width)
            page.locator('[data-map-modal-close]').click()
            page.locator('[data-account-id="youtube"] .node-body button').evaluate('(n)=>n.click()')
            page.locator('.workflow-account-card:visible strong').first.evaluate('(n)=>n.textContent="Tên kênh rất dài — kiểm tra xuống dòng và bố cục tài khoản " .repeat(4)')
            page.locator('.workflow-message:visible').count() or page.locator('.workflow-accounts .workflow-message').evaluate('(n)=>{n.textContent="Không kết nối được. Vui lòng thử lại.";n.dataset.error="true";}')
            check('accounts-long-error','.map-upload-dialog',theme,width)
            page.locator('[data-map-modal-close]').click()
            # Show real DOM frames in isolation; no form submission.
            selectors={
                'settings':'.settings-drawer', 'auth':'.account-auth-dialog',
                'support':'.central-support-dialog', 'prompt':'.workspace-detail-dialog',
                'schedule':'.schedule-setup-dialog', 'group':'.video-group-dialog',
                'confirm':'#custom-modal .modal-content',
            }
            for name,selector in selectors.items():
                if not page.locator(selector).count():raise AssertionError('Missing modal inventory: '+name)
                page.locator(selector).first.evaluate('''n=>{const overlay=n.closest('.app-modal-overlay,.settings-overlay,.modal-overlay');overlay.hidden=false;overlay.style.display='grid';overlay.classList.add(overlay.matches('.modal-overlay')?'show':'is-open');overlay.dataset.audit='true';}''')
                check(name,selector,theme,width)
                page.locator('[data-audit=true]').evaluate_all("nodes=>nodes.forEach(n=>{n.hidden=true;n.style.removeProperty('display');n.classList.remove('is-open','show');delete n.dataset.audit;})")
            page.locator('[data-account-id="tiktok"] .node-body button').evaluate('(n)=>n.click()')
    page.locator('[data-map-modal-close]').click()
    # Portaled per-video details, all three tabs, through actual app actions.
    page.locator('[data-map-panel="videos"]').evaluate('(n)=>n.click()')
    page.locator('.video-open-detail').first.click()
    # The ô đăng and Map own schedule, destinations and progress; the detail shows content only.
    detail_view=page.locator('.video-detail-overlay:not([hidden])')
    assert detail_view.locator('.video-detail-tab').first.inner_text()=='Kịch bản'
    for legacy in ['.schedule-detail-section','.platforms-group','.video-detail-progress-card','.video-detail-status']:assert detail_view.locator(legacy).is_hidden(),legacy
    assert page.locator('.video-card .video-summary-schedule').first.is_hidden() and page.locator('.video-card .video-summary-status').first.is_hidden()
    for theme in ['dark','light']:
        page.evaluate('(t)=>document.documentElement.dataset.theme=t',theme)
        for width,height in [(1440,1000),(768,1000),(390,844),(320,720)]:
            page.set_viewport_size({'width':width,'height':height})
            for index in range(3):
                page.locator('.video-detail-tab:visible').nth(index).click()
                check('video-detail-'+str(index),'.video-detail-modal:visible',theme,width)
    (out/'REPORT.json').write_text(json.dumps(cases,ensure_ascii=False,indent=2),encoding='utf-8')
    print('PASS modal inventory:',len(cases),'rendered cases; real DOM/mock APIs only')
