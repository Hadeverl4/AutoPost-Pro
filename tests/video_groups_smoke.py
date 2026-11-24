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
OUT = ROOT / 'scratch/video-groups-qa'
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
    browser=pw.chromium.launch(channel='chrome',headless=True,args=['--disable-gpu'])
    context,page=opened(browser)
    original_dates={name:drafts[name]['schedule_time'] for name in files}
    # Pointer marquee starts on the grid gap, never on text or form controls.
    page.locator('#video-list').scroll_into_view_if_needed()
    page.wait_for_timeout(250)
    boxes=[page.locator(f'#video-card-{i}').bounding_box() for i in range(3)]
    start_x=boxes[0]['x']+boxes[0]['width']+5
    start_y=boxes[0]['y']+5
    page.mouse.move(start_x,start_y);page.mouse.down()
    page.mouse.move(boxes[2]['x']+boxes[2]['width']-4,boxes[2]['y']+boxes[2]['height']-4,steps=8)
    page.mouse.up()
    assert page.locator('.is-group-selected').count()==2
    assert page.locator('.video-select-checkbox:checked').count()==6
    page.locator('[data-group-clear]').click()

    def select(index, modifier='Control'):
        page.locator(f'#video-card-{index} .file-name').click(modifiers=[modifier])
    def show_preview(start='2026-10-27T09:30'):
        page.locator('[data-group-start]').fill(start)
        page.locator('[data-group-preview]').click()
        assert page.locator('[data-group-apply]').is_enabled(),page.locator('[data-group-message]').inner_text()
    select(0);select(2,'Shift')
    select(4);assert page.locator('.is-group-selected').count()==4
    select(4)
    assert page.locator('.is-group-selected').count()==3
    assert page.locator('.video-select-checkbox:checked').count()==6
    assert page.locator('.video-detail-overlay:not([hidden])').count()==0
    page.locator('#video-card-1 .file-name').click(button='right')
    page.locator('.video-group-menu button').click()
    page.keyboard.press('Escape')
    page.locator('.video-group-overlay').wait_for(state='hidden')
    assert page.locator('#video-card-1 .video-card-summary').evaluate('node=>node===document.activeElement')
    page.locator('[data-group-schedule]').click()
    page.locator('[data-group-start]').fill('')
    page.locator('[data-group-preview]').click()
    assert page.locator('[data-group-apply]').is_disabled()
    assert all(drafts[name]['schedule_time']==original_dates[name] for name in files)
    page.evaluate("() => {window.savedGroupValidate=window.AutoPostGroupSchedule.validate;window.AutoPostGroupSchedule.validate=()=>{throw new Error('Mock schedule policy rejected');};}")
    page.locator('[data-group-start]').fill('2026-10-27T09:30')
    page.locator('[data-group-preview]').click()
    assert page.locator('[data-group-apply]').is_disabled()
    assert 'Mock schedule policy rejected' in page.locator('[data-group-message]').inner_text()
    page.evaluate('() => {window.AutoPostGroupSchedule.validate=window.savedGroupValidate;}')
    before=frame(page,'.video-group-dialog')
    for width,height in [(1440,1000),(900,700),(390,844),(320,720)]:
        page.set_viewport_size({'width':width,'height':height})
        show_preview()
        bounds=frame(page,'.video-group-dialog')
        audit_buttons(page,'group-schedule')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.screenshot(path=str(OUT/f'group-dialog-{width}.png'))
    page.set_viewport_size({'width':1440,'height':1000})
    page.locator('[data-group-apply]').click()
    page.locator('.video-group-overlay').wait_for(state='hidden')
    page.wait_for_function("document.querySelectorAll('.schedule-folder').length === 1")
    assert page.locator('.schedule-folder strong').inner_text()=='2026-10-27 09:30'
    assert page.locator('[data-folder-collapsed]').count()==3
    first_group=drafts[files[0]]['schedule_group']
    assert all(drafts[name]['schedule_group']==first_group for name in files[:3])
    assert all(drafts[name]['schedule_time']=='2026-10-27T09:30' for name in files[:3])
    assert all(drafts[name]['schedule_time']==original_dates[name] for name in files[3:])
    assert page.locator('.video-select-checkbox:checked').count()==6
    assert page.locator('#video-list > .video-card').count()==6
    page.locator('.schedule-folder-toggle').click()
    assert page.locator('[data-folder-collapsed]').count()==0
    page.locator('#video-card-0 .video-open-detail').click()
    page.locator('.video-detail-overlay:not([hidden]) .time-input').fill('2026-10-28T11:45')
    page.locator('.video-detail-overlay:not([hidden]) .time-input').dispatch_event('change')
    page.locator('.video-detail-close:visible').click()
    page.wait_for_function("document.querySelector('.schedule-folder strong').textContent.includes('2026-10-28 11:45')")
    page.wait_for_timeout(600)
    # Filter/page visibility cooperates with folder headers, original card IDs/order retained.
    page.get_by_role('searchbox',name='Tìm video').fill(files[4])
    page.locator('.schedule-folder').wait_for(state='hidden')
    page.get_by_role('searchbox',name='Tìm video').fill('')
    page.locator('.schedule-folder').wait_for(state='visible')
    page.reload();page.locator('#video-tab').click();page.locator('#btn-scan').click()
    page.wait_for_function("document.querySelectorAll('.schedule-folder').length===1")
    assert page.locator('#video-card-0').get_attribute('data-schedule-group')==first_group
    assert page.locator('.schedule-folder strong').inner_text().endswith('2026-10-28 11:45')
    # Folded folder right click targets the complete group, independently of checkboxes.
    page.locator('.schedule-folder-toggle').click()
    page.locator('.schedule-folder').click(button='right')
    page.locator('[data-group-mode]').select_option('interval')
    page.locator('[data-group-start]').fill('2026-10-26T10:00')
    page.locator('[data-group-unit]').select_option('hours')
    page.locator('[data-group-gap]').fill('2')
    page.locator('[data-group-preview]').click()
    assert page.locator('.video-group-preview time').all_text_contents()==['2026-10-26 10:00','2026-10-26 12:00','2026-10-26 14:00']
    page.locator('[data-group-apply]').click();page.locator('.video-group-overlay').wait_for(state='hidden')
    assert page.locator('.schedule-folder').count()==1
    assert page.locator('.schedule-folder strong').inner_text()=='2026-10-26 10:00 → 2026-10-26 14:00'
    # Failed save leaves this video's old schedule/group; retry keeps successful prefix in same group.
    select(3);select(4)
    page.locator('[data-group-schedule]').click();show_preview('2026-10-29T15:00')
    def fail_one(route):
        if route.request.post_data_json['filename']==files[4]:
            return route.fulfill(status=500,json={'success':False})
        return fulfill(route)
    page.route('**/api/videos/draft',fail_one)
    page.locator('[data-group-apply]').click()
    page.wait_for_function("document.querySelector('[data-group-message]').textContent.includes('Đã lưu 1/2')")
    assert drafts[files[4]]['schedule_time']==original_dates[files[4]]
    assert page.locator('#video-card-4').get_attribute('data-schedule-group') in ['',None]
    page.unroute('**/api/videos/draft',fail_one)
    page.locator('[data-group-preview]').click();page.locator('[data-group-apply]').click()
    page.locator('.video-group-overlay').wait_for(state='hidden')
    assert drafts[files[3]]['schedule_group']==drafts[files[4]]['schedule_group']
    assert page.locator('.schedule-folder').count()==2
    page.wait_for_timeout(750)
    assert page.locator('.video-group-ghost').count()==0
    # Pagination still indexes all cards, regardless of folder visibility/collapse.
    page.locator('select[aria-label="Video mỗi trang"]').evaluate("node => node.add(new Option('2 / trang','2'))")
    page.locator('select[aria-label="Video mỗi trang"]').select_option('2',force=True)
    page.wait_for_function("[...document.querySelectorAll('#video-list > .video-card')].filter(n=>!n.hidden).length===2")
    assert page.locator('.video-library-pagination').is_visible()
    page.get_by_role('button',name='Trang sau',exact=True).click()
    page.wait_for_function("!document.querySelector('#video-card-2').hidden && !document.querySelector('#video-card-3').hidden")
    page.locator('select[aria-label="Video mỗi trang"]').select_option('20',force=True)
    page.wait_for_function("[...document.querySelectorAll('#video-list > .video-card')].every(n=>!n.hidden)")
    page.emulate_media(reduced_motion='reduce')
    page.locator('.schedule-folder').first.click(button='right')
    show_preview('2026-10-30T13:00')
    page.locator('[data-group-apply]').click();page.locator('.video-group-overlay').wait_for(state='hidden')
    assert page.locator('.video-group-ghost').count()==0
    page.screenshot(path=str(OUT/'folders-desktop.png'),full_page=True)
    page.set_viewport_size({'width':320,'height':720})
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.screenshot(path=str(OUT/'folders-mobile.png'),full_page=True)
    context.close();browser.close()
assert not errors,errors
print('PASS: marquee/Ctrl/Shift/context selection, focus/Escape and policy preview, fixed modal 4 widths, same/interval schedules, checkbox/card DOM retained, folder filter/pagination/reload/detail edits, partial failure/retry, reduced motion, no real publishing')
