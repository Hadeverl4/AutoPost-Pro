"""Manual headless QA using real frontend and isolated prompt JSON; no app service/network."""
import json
import mimetypes
import sys
import tempfile
from pathlib import Path
from urllib.parse import unquote, urlparse
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from playwright.sync_api import sync_playwright
from core import prompt_library
from ui_layout_assertions import audit_buttons

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'scratch/layout-calendar-qa'
OUT.mkdir(parents=True, exist_ok=True)
errors, drafts = [], {}
files = ['S4P3 Vì sao muối hồng thường đi cùng cối xay.mp4', 'Finishing salt là gì.mp4', 'Khách sạn có thể dùng grinder ở đâu.mp4', 'The Chamomile Teething Popsicle.mp4', 'The Coconut Oil Cradle Cap Fix.mp4', 'Long video name with a very detailed explanation for checking the visual title truncation and card layout.mp4']
videos = [{'filename': name, 'script': 'Kịch bản nguồn kiểm thử. Original English source script.'} for name in files]
for i, name in enumerate(files):
    drafts[name] = {'script': videos[i]['script'], 'schedule_time': f'2026-10-{23+i:02d}T09:00', 'selected': True, 'platforms': ['youtube','tiktok','meta','x','threads']}
    for field in ['yt_title','yt_desc','tt_desc','fb_desc','ig_desc','x_desc','th_desc']:
        drafts[name][field] = 'Original content for ' + field if i < 3 else ''

def fulfill(route):
    request = route.request
    path = unquote(urlparse(request.url).path)
    if urlparse(request.url).hostname != 'autopost.test':
        return route.abort()
    if path == '/' or path.startswith('/static/'):
        file = ROOT / 'web' / ('index.html' if path == '/' else path.removeprefix('/static/'))
        # The Map workflow hides the legacy video tab; --legacy-components checks the original workspace.
        if '--legacy-components' in sys.argv and file.name=='publishing_workflow.js':
            return route.fulfill(body='',content_type='application/javascript')
        assert file.resolve().is_relative_to((ROOT/'web').resolve())
        if not file.is_file(): return route.fulfill(status=404, body='')
        return route.fulfill(body=file.read_bytes(), content_type=mimetypes.guess_type(file)[0] or 'application/octet-stream')
    data = {'success': True}
    if path == '/api/prompt-library':
        if request.method == 'POST': data.update(prompt_library.save_prompts(request.post_data_json))
        else: data.update(prompt_library.load_prompts())
    elif path == '/api/videos': data.update(videos=videos, drafts=drafts)
    elif path == '/api/videos/draft':
        body=request.post_data_json; drafts[body['filename']].update(body.get('fields', {}))
    elif path == '/api/runtime-info': data.update(app_version='QA', launch_mode='native_full', pid=1, runtime_started_at='QA', runtime_token='QA')
    elif path.startswith('/api/profile-platform-settings'): data.update(platforms=['youtube','tiktok','meta','x','threads'], meta_targets=['facebook','instagram'])
    elif path == '/api/schedule-policy': data['policy']={}
    elif path == '/api/activity-log': data['events']=[]
    elif path == '/api/batch-status': data.update(status='idle',videos=[])
    elif path == '/api/profile-names': data={}
    elif path == '/api/auth/me': data.update(authenticated=False, user=None)
    elif path == '/api/local-stt/gpu-settings': data['gpu']={'adapter':'','shader':'default','matrix':'default','implementation':'gpu'}
    elif path == '/api/local-stt/adapters': data['adapters']=[]
    elif path == '/api/ai-settings': data.update(model='test', configured=False)
    elif path == '/api/local-stt/transcribe': data.update(transcript='Mocked local transcript for portal QA', timing={'language':'en','language_probability':.99})
    elif path.startswith('/api/start') or path == '/api/generate-content': raise AssertionError('QA must never publish/generate')
    return route.fulfill(json=data)

def opened(browser, width=1440, height=1000, authenticated=False):
    context=browser.new_context(viewport={'width':width,'height':height}, color_scheme='dark')
    context.route('**/*', fulfill)
    if authenticated:
        context.route('**/api/auth/session',lambda route:route.fulfill(json={'authenticated':True,'user':{'id':'qa-user','role':'ADMIN','email':'qa@example.test','full_name':'QA account','permissions':['publish.read','publish.execute','platform.manage']}}))
        context.route('**/api/platform-accounts/health',lambda route:route.fulfill(json={'items':[{'id':'qa-account','platform':'youtube','display_name':'QA video channel','status':'DISABLED'}]}))
    page=context.new_page(); page.on('pageerror', lambda error: errors.append(str(error)))
    page.on('console', lambda message: print('BROWSER:', message.text, flush=True) if message.type == 'error' else None)
    page.goto('http://autopost.test/')
    page.locator('#video-tab').click()
    page.locator('#btn-scan').click()
    try:
        page.wait_for_function("document.querySelectorAll('.video-card').length === 6")
    except Exception:
        print('Page errors:', errors, flush=True)
        page.screenshot(path=str(OUT/'failure.png'))
        raise
    page.wait_for_function("window.AutoPostPromptStore.snapshot().profiles !== undefined")
    page.locator('#brand-splash').wait_for(state='detached')
    return context,page

def frame(page, selector):
    page.wait_for_timeout(250)  # Settle the existing modal entrance animation.
    box=page.locator(selector + ':visible').bounding_box()
    assert box and box['x'] >= -1 and box['y'] >= -1, box
    assert box['x']+box['width'] <= page.viewport_size['width']+1, box
    assert box['y']+box['height'] <= page.viewport_size['height']+1, box
    return (round(box['width']), round(box['height']))


with tempfile.TemporaryDirectory() as folder, sync_playwright() as pw:
    prompt_library.STORE=Path(folder)/'core/prompt_library.json'
    for name in files[:3]:drafts[name]['schedule_group']='group-calendar-fixture'
    browser=pw.chromium.launch(channel='chrome',headless=True,args=['--disable-gpu'])
    context,page=opened(browser)
    page.wait_for_function("document.querySelectorAll('.schedule-folder').length===1")
    header=page.locator('.schedule-folder').bounding_box()
    assert header['y'] < page.locator('#video-card-3').bounding_box()['y']
    divider=page.locator('.video-collection-heading')
    assert divider.is_visible()
    assert divider.bounding_box()['y'] > page.locator('#video-card-2').bounding_box()['y']
    assert page.locator('#video-card-3').bounding_box()['y'] > divider.bounding_box()['y']
    page.locator('#btn-scan').click()
    page.wait_for_function("document.querySelectorAll('.schedule-folder').length===1 && document.querySelectorAll('.video-collection-heading').length===1")
    assert page.locator('#video-card-0').get_attribute('data-schedule-group')=='group-calendar-fixture'

    assert page.locator('#video-list > .video-card').evaluate_all('(cards)=>cards.map(n=>n.id)')==[f'video-card-{i}' for i in range(6)]
    assert page.locator('#video-card-0 .file-name').evaluate('(n)=>getComputedStyle(n).whiteSpace')=='normal'
    assert page.locator('#video-card-0 .video-summary-progress-row').is_hidden()
    page.locator('#workspace-tab').click()
    assert 'Kênh mặc định' in page.locator('#summary-profile').inner_text()
    assert page.locator('#workspace-page #btn-start-batch').count()==1
    for width,height in [(1440,1000),(900,700),(390,844),(320,720)]:
        page.set_viewport_size({'width':width,'height':height})
        audit_buttons(page,'overview')
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        page.screenshot(path=str(OUT/f'overview-{width}.png'),full_page=True)
        page.locator('#video-tab').click()
        audit_buttons(page,'library')
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        page.screenshot(path=str(OUT/f'library-{width}.png'),full_page=True)
        page.locator('#workspace-tab').click()
    page.set_viewport_size({'width':1440,'height':1000})
    page.get_by_role('button',name='Xem và thiết lập lịch',exact=True).click()
    modal=page.locator('.schedule-setup-dialog')
    size=frame(page,'.schedule-setup-dialog')
    def config(id,value):
        page.locator('#'+id).evaluate("(node,value)=>{node.value=value;node.dispatchEvent(new Event('change',{bubbles:true}));}",value)
    config('schedule-mode','interval');config('start-time','2026-10-31T09:00');config('interval-days','1');config('schedule-interval-unit','days')
    original={name:drafts[name]['schedule_time'] for name in files}
    page.locator('#btn-preview-schedule').click()
    calendar=page.locator('#schedule-preview-calendar')
    assert calendar.locator('.schedule-calendar-header strong').inner_text()=='Tháng 10/2026'
    assert calendar.locator('[data-date="2026-10-31"] small').inner_text()=='1'
    assert calendar.locator('.schedule-calendar-event span').all_text_contents()==[files[0]]
    calendar.get_by_role('button',name='Tháng sau',exact=True).click()
    assert calendar.locator('.schedule-calendar-header strong').inner_text()=='Tháng 11/2026'
    assert calendar.locator('.schedule-calendar-event span').all_text_contents()==[files[1]]
    calendar.locator('[data-date="2026-11-15"]').click()
    assert 'Không có video' in calendar.locator('.schedule-calendar-details').inner_text()
    assert {name:drafts[name]['schedule_time'] for name in files}==original
    assert frame(page,'.schedule-setup-dialog')==size
    calendar.get_by_role('button',name='Tháng trước',exact=True).click()
    assert calendar.locator('.schedule-calendar-event time').inner_text()=='09:00'
    for width,height in [(1440,1000),(900,700),(390,844),(320,720)]:
        page.set_viewport_size({'width':width,'height':height})
        frame(page,'.schedule-setup-dialog')
        calendar.locator('[data-date="2026-10-31"]').scroll_into_view_if_needed()
        audit_buttons(page,'calendar')
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        assert calendar.evaluate('(n)=>n.scrollWidth<=n.clientWidth+1')
        page.screenshot(path=str(OUT/f'calendar-{width}.png'))
    page.locator('#btn-apply-schedule').click()
    page.wait_for_function("document.querySelector('#schedule-strategy-message').textContent.includes('Đã áp dụng lịch')")
    assert drafts[files[0]]['schedule_time']=='2026-10-31T09:00'
    assert drafts[files[5]]['schedule_time']=='2026-11-05T09:00'
    # Preview invalidation removes stale calendar; same-day group shows exact count and every time.
    config('schedule-mode','groups');config('schedule-group-size','6');config('schedule-group-gap','1');config('start-time','2026-10-31T09:00')
    assert calendar.locator('.schedule-calendar-day').count()==0
    assert page.locator('#btn-apply-schedule').is_disabled()
    page.locator('#btn-preview-schedule').click()
    assert calendar.locator('[data-date="2026-10-31"] small').inner_text()=='6'
    assert calendar.locator('.schedule-calendar-event time').all_text_contents()==['09:00','10:00','11:00','12:00','13:00','14:00']
    context.close();browser.close()
assert not errors,errors
print('PASS: folder first with stable DOM, overview/library/cards 4 widths, calendar month navigation/day drilldown/counts, fixed modal, side-effect-free preview, apply and invalidation; fake APIs only')
