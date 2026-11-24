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
OUT = ROOT / 'scratch/ui-refinement-qa'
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
        # Isolate retained legacy dialogs from the new coordinator that hides
        # their former page tabs. Current navigation has its own journey test.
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
    browser=pw.chromium.launch(channel='chrome', headless=True, args=['--disable-gpu'])
    context,page=opened(browser)
    page.locator('#workspace-tab').click()
    page.wait_for_function("document.querySelector('#summary-selected').textContent === '6'")
    assert page.locator('#summary-scripts').inner_text() == '6/6'
    assert page.locator('#summary-content').inner_text() == '3/6'
    assert page.locator('#summary-scheduled').inner_text() == '6/6'
    assert page.locator('#workspace-page #profile-select').count() == 1
    assert page.locator('#workspace-page #btn-start-batch').count() == 1
    assert page.locator('#workspace-page #publishing-health-panel').count() == 1
    for width,height in [(1440,1000),(900,700),(390,844),(320,720)]:
        page.set_viewport_size({'width':width,'height':height})
        audit_buttons(page,'summary-'+str(width))
        assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
        page.screenshot(path=str(OUT/f'workspace-summary-{width}.png'),full_page=True)
    page.set_viewport_size({'width':1440,'height':1000})
    page.locator('#summary-open-videos').click()
    page.locator('#video-card-0 .video-select-checkbox').uncheck()
    page.locator('#workspace-tab').click()
    page.wait_for_function("document.querySelector('#summary-selected').textContent === '5'")
    assert page.locator('#summary-content').inner_text() == '2/5'
    assert page.locator('#summary-scheduled').inner_text() == '5/5'
    page.locator('#summary-open-videos').click()
    page.locator('#video-card-0 .video-select-checkbox').check()
    audit_buttons(page,'video')
    assert page.locator('#video-layout-toggle,#prompt-library-layout').count()==0
    page.locator('#video-tab').click()
    assert page.locator('#video-list').get_attribute('data-layout')=='grid'
    assert page.locator('#video-page .workflow-ai').count()==1
    assert page.locator('#workspace-page .workflow-ai').count()==0
    assert page.locator('#video-page .workflow-schedule').count()==1
    assert page.locator('#workspace-page .workflow-schedule').count()==0
    assert page.evaluate("document.querySelector('.dashboard-panel').nextElementSibling.matches('.workflow-schedule') && document.querySelector('.workflow-schedule').nextElementSibling.matches('.workflow-ai')")
    page.locator('.workflow-ai .workspace-overview-strip button').click()
    audit_buttons(page,'prompt')
    before=frame(page,'.workspace-detail-dialog')
    page.locator('#prompt-library-new').click()
    page.locator('#prompt-library-name').fill('Prompt lưu AppData')
    text='Write in the original language. Giữ ngôn ngữ gốc.\n' * 40
    page.locator('#ai-prompt').fill(text)
    page.locator('#prompt-library-save').click()
    page.wait_for_function("!document.getElementById('prompt-library-save').disabled && document.getElementById('prompt-save-status').textContent === 'Đã lưu vào dữ liệu ứng dụng'")
    page.locator('#btn-lock-prompt').click()
    page.wait_for_function("document.getElementById('prompt-save-status').textContent === 'Đã lưu vào dữ liệu ứng dụng'")
    assert frame(page,'.workspace-detail-dialog')==before
    page.screenshot(path=str(OUT/'prompt-desktop.png'))
    page.locator('.workspace-detail-dialog .app-modal-header button').click()
    page.locator('.video-open-detail').first.click()
    audit_buttons(page,'detail')
    detail=frame(page,'.video-detail-modal')
    # This run blanks publishing_workflow.js on purpose, so the legacy per-video parts must still work.
    detail_view=page.locator('.video-detail-overlay:not([hidden])')
    assert detail_view.locator('.video-detail-tab').first.inner_text()=='Kịch bản & lịch'
    assert detail_view.locator('.schedule-detail-section').is_visible() and detail_view.locator('.platforms-group').is_visible()
    assert page.locator('.video-detail-overlay:not([hidden]) .video-detail-page:not([hidden]) .script-input').count()==1
    page.locator('.video-detail-overlay:not([hidden]) .video-detail-page:not([hidden]) .script-input').fill('Edited inside portaled fixed detail modal')
    page.wait_for_timeout(900)
    assert drafts[files[0]]['script']=='Edited inside portaled fixed detail modal'
    page.locator('.local-stt-btn:visible').click()
    page.wait_for_function("document.querySelector('.video-detail-overlay:not([hidden]) .script-input').value === 'Mocked local transcript for portal QA'")
    page.locator('.video-detail-tab:visible').nth(1).click()
    assert frame(page,'.video-detail-modal')==detail
    page.locator('.video-detail-overlay:not([hidden]) .yt-title').first.fill('Edited title inside modal')
    page.screenshot(path=str(OUT/'detail-content-desktop.png'))
    page.locator('.video-detail-tab:visible').nth(2).click(); assert frame(page,'.video-detail-modal')==detail
    page.locator('.seo-evaluate-btn:visible').click()
    assert page.locator('.seo-optimization-results:visible .seo-platform-card').count()>0
    page.locator('.video-detail-close:visible').click(); page.wait_for_timeout(250)
    page.locator('.dashboard-panel .workflow-next').click()
    assert page.locator('#video-tab').get_attribute('aria-selected')=='true'
    page.locator('.workflow-schedule > button').click()
    audit_buttons(page,'schedule')
    size=frame(page,'.app-modal-dialog[aria-label="Thiết lập lịch đăng"]')
    page.locator('#schedule-mode').select_option('groups',force=True)
    assert frame(page,'.app-modal-dialog[aria-label="Thiết lập lịch đăng"]')==size
    page.locator('.app-modal-dialog[aria-label="Thiết lập lịch đăng"] .app-modal-header button').click()
    page.locator('#workspace-tab').click()
    page.locator('#btn-start-batch').click()
    audit_buttons(page,'review')
    frame(page,'.batch-review-dialog')
    assert page.locator('.batch-review-overlay').evaluate('(n)=>getComputedStyle(n).backdropFilter')=='blur(5px)'
    assert page.locator('.batch-review-dialog').evaluate('(n)=>getComputedStyle(n).animationName')=='app-dialog-zoom-in'
    assert page.locator('.batch-review-item').count()==6
    assert page.locator('.review-platform-tile').count()==30
    page.locator('.review-card-top input').first.uncheck()
    assert '5/6' in page.locator('.batch-review-summary').inner_text()
    page.screenshot(path=str(OUT/'review-desktop.png'))
    page.get_by_role('button',name='Quay lại chỉnh sửa',exact=True).click()
    assert page.locator('.video-select-checkbox:checked').count()==6
    context.close()
    context,page=opened(browser)
    page.locator('#video-tab').click()
    page.locator('.workflow-ai .workspace-overview-strip button').click()
    page.wait_for_function("document.getElementById('ai-prompt').readOnly")
    assert page.locator('#ai-prompt').input_value()==text
    assert page.locator('#prompt-library-name').input_value()=='Prompt lưu AppData'
    assert page.locator('.prompt-library-card').count()==1
    page.locator('.workspace-detail-dialog .app-modal-header button').click()
    page.locator('#profile-select').select_option('browser_profile_kenh_2',force=True)
    page.wait_for_function("!document.getElementById('ai-prompt').readOnly")
    page.locator('.workflow-ai .workspace-overview-strip button').click()
    page.locator('#ai-prompt').fill('Second channel saved draft')
    page.locator('.workspace-detail-dialog .app-modal-header button').click()
    page.locator('#profile-select').select_option('browser_profile',force=True)
    page.wait_for_function("document.getElementById('ai-prompt').readOnly")
    assert page.locator('#ai-prompt').input_value()==text
    assert 'Prompt lưu AppData' in page.locator('.workspace-prompt-strip span').inner_text()
    context.close()
    for width,height in [(1440,1000),(900,700),(390,844),(320,720)]:
        context,page=opened(browser,width,height)
        audit_buttons(page,'video')
        page.locator('#video-tab').click(); page.locator('.video-open-detail').first.click()
        audit_buttons(page,'detail')
        frame(page,'.video-detail-modal'); page.screenshot(path=str(OUT/f'detail-{width}.png'))
        page.locator('.video-detail-overlay:not([hidden]) .themed-datetime-trigger').click()
        frame(page,'.datetime-popover')
        audit_buttons(page,'datetime-picker')
        assert page.locator('.datetime-popover:not([hidden])').evaluate("node => {const r=node.getBoundingClientRect();return node.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2));}")
        # Small viewports can place the calendar over its trigger; dismiss using
        # its supported keyboard action rather than clicking through the popup.
        page.keyboard.press('Escape')
        page.locator('.datetime-popover:not([hidden])').wait_for(state='hidden')
        page.locator('.video-detail-close:visible').click(); page.wait_for_timeout(250)
        page.locator('.workflow-schedule > button').click()
        frame(page,'.app-modal-dialog[aria-label="Thiết lập lịch đăng"]')
        audit_buttons(page,'schedule-mobile')
        page.locator('.schedule-select-shell .themed-select-trigger').first.click()
        audit_buttons(page,'schedule-options')
        page.locator('.schedule-select-shell .themed-select-trigger').first.click()
        page.locator('.app-modal-dialog[aria-label="Thiết lập lịch đăng"] .app-modal-header button').click()
        page.locator('.workflow-ai .workspace-overview-strip button').click()
        audit_buttons(page,'prompt')
        frame(page,'.workspace-detail-dialog'); page.screenshot(path=str(OUT/f'prompt-{width}.png'))
        page.locator('.workspace-detail-dialog .app-modal-header button').click()
        page.locator('#workspace-tab').click(); page.locator('#btn-start-batch').click()
        audit_buttons(page,'review')
        frame(page,'.batch-review-dialog'); page.screenshot(path=str(OUT/f'review-{width}.png'))
        page.get_by_role('button',name='Quay lại chỉnh sửa',exact=True).click()
        page.locator('#settings-toggle').click(); settings_size=frame(page,'.settings-drawer')
        audit_buttons(page,'settings')
        assert page.evaluate("""() => {
            const shell=document.querySelector('.settings-drawer').getBoundingClientRect();
            const header=document.querySelector('.settings-drawer-header').getBoundingClientRect();
            return Math.abs(shell.top-header.top)<=2 && Math.abs(shell.left-header.left)<=2;
        }""")
        page.screenshot(path=str(OUT/f'settings-{width}.png'))
        header_top=page.locator('.settings-drawer-header').bounding_box()['y']
        page.locator('.settings-modal-body').evaluate('node => node.scrollTop=node.scrollHeight')
        assert abs(page.locator('.settings-drawer-header').bounding_box()['y']-header_top)<1
        assert page.locator('#settings-close').is_visible()
        assert page.evaluate("document.querySelector('.settings-modal-body').scrollWidth <= document.querySelector('.settings-modal-body').clientWidth")
        page.locator('#stt-gpu-adapter').select_option('',force=True)
        page.locator('.settings-stt details').evaluate('node => node.open=true')
        assert frame(page,'.settings-drawer')==settings_size
        audit_buttons(page,'settings-advanced')
        page.locator('#settings-close').focus()
        page.keyboard.press('Shift+Tab')
        assert page.locator('#btn-test-telegram').evaluate('node => node===document.activeElement')
        page.keyboard.press('Tab')
        assert page.locator('#settings-close').evaluate('node => node===document.activeElement')
        if width in [1440,390]:
            page.evaluate("document.documentElement.dataset.theme='light'")
            page.wait_for_timeout(300)  # Settle the existing theme color transitions before visual QA.
            page.screenshot(path=str(OUT/f'settings-light-{width}.png'))
            audit_buttons(page,'settings-light')
        page.locator('#settings-close').click()
        page.locator('#btn-rename-profile').click(); frame(page,'.modal-content')
        page.locator('#modal-btn-cancel').click(); page.wait_for_timeout(300)
        assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
        context.close()
    for width,height in [(1440,1000),(900,700),(390,844),(320,720)]:
        context,page=opened(browser,width,height,authenticated=True)
        page.locator('#workspace-tab').click()
        page.locator('#platform-health-list .btn').first.wait_for()
        audit_buttons(page,'authenticated-monitoring')
        page.locator('.profile-row .themed-select-trigger').click()
        audit_buttons(page,'profile-options')
        page.locator('.profile-row .themed-select-trigger').click()
        assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
        page.locator('#workspace-tab').click()
        for text in ['Đang lên lịch…','Đang dừng…','Chờ máy chủ…','Đang gửi…']:
            page.locator('#btn-start-batch').evaluate('(node,text) => node.textContent=text',text)
            audit_buttons(page,'batch-running-label')
        page.locator('#activity-tab').click()
        audit_buttons(page,'activity')
        context.close()
    # Content colors and AI recovery use mocked providers only.
    for name in files:
        drafts[name] = {'script': '', 'schedule_time': '', 'selected': False, 'platforms': ['youtube'],
                        **{key: '' for key in ['yt_title','yt_desc','tt_desc','fb_desc','ig_desc','x_desc','th_desc']}}
    drafts[files[1]]['script'] = 'STT already completed'
    drafts[files[2]].update(script='Source', yt_title='Title', yt_desc='Description')
    for name in files[3:5]:
        drafts[name].update(script='Source', yt_title='Keep this title', selected=True)
    context,page=opened(browser)
    page.wait_for_function("document.querySelector('#video-card-0').dataset.contentState === 'empty'")
    assert page.locator('#video-card-1').get_attribute('data-content-state')=='transcribed'
    assert page.locator('#video-card-2').get_attribute('data-content-state')=='complete'
    assert page.locator('#video-card-0 [data-content-indicator="script"]').get_attribute('data-ready')=='false'
    assert page.locator('#video-card-2 [data-content-indicator="description"]').get_attribute('data-ready')=='true'
    page.evaluate("""() => {
        const original = window.AutoPostAiContentQueue.run;
        window.AutoPostAiContentQueue.run = (items, options) => original(items, {...options, wait: async () => {}});
    }""")
    calls=[]
    def mock_ai(route):
        name=route.request.post_data_json['video']['filename']
        calls.append(name)
        index=files.index(name)
        assert page.locator(f'#video-card-{index}').get_attribute('data-content-state')=='working'
        if name==files[4] or calls.count(name)==1:
            return route.fulfill(json={'success':True,'job':{'job_id':'failed-test','status':'failed','error':'Mock temporary provider failure','error_code':'PROVIDER_TEMPORARY'}})
        return route.fulfill(json={'success':True,'job':{'job_id':'waiting-test','status':'running','phase':'waiting_quota','model':'gemini-3.1-flash-lite','fallback_reason':'gemini-3.8-flash: QUOTA_EXHAUSTED'}})
    def mock_ai_status(route):
        assert 'Đang chờ hạn mức AI' in page.locator('#video-card-3 .video-content-label').inner_text()
        assert 'gemini-3.1-flash-lite' in page.locator('#video-card-3 .video-content-label').inner_text()
        assert 'gemini-3.8-flash: QUOTA_EXHAUSTED' in page.locator('#video-card-3 .video-content-label').inner_text()
        return route.fulfill(json={'success':True,'job':{'job_id':'waiting-test','status':'completed','result':{'results':[{'youtube':{'title':'Replacement title','description':'Recovered description'}}]}}})
    page.route('**/api/ai-jobs',mock_ai)
    page.route('**/api/ai-jobs/waiting-test',mock_ai_status)
    page.locator('#btn-retry-missing-ai').click()
    page.locator('#custom-modal').wait_for(state='visible')
    assert calls==[files[3],files[4],files[3],files[4]], calls
    assert page.locator('#video-card-3').get_attribute('data-content-state')=='complete'
    assert page.locator('#video-card-4').get_attribute('data-content-state')=='error'
    assert drafts[files[3]]['yt_title']=='Keep this title'
    assert drafts[files[3]]['yt_desc']=='Recovered description'
    page.locator('#modal-btn-ok').click()
    page.locator('#video-card-0').evaluate("node => node.scrollIntoView({block:'start', behavior:'instant'})")
    page.wait_for_timeout(250)
    page.screenshot(path=str(OUT/'content-colors-desktop.png'))
    page.locator('#video-card-0 .video-open-detail').click()
    def mock_stt_failure(route):
        assert page.locator('#video-card-0').get_attribute('data-content-state')=='working'
        return route.fulfill(status=500,json={'success':False,'error':'Mock STT failure'})
    page.route('**/api/local-stt/transcribe', mock_stt_failure)
    page.locator('.local-stt-btn:visible').click()
    page.wait_for_function("document.querySelector('#video-card-0').dataset.contentState === 'error'")
    page.unroute('**/api/local-stt/transcribe', mock_stt_failure)
    page.locator('.local-stt-btn:visible').click()
    page.wait_for_function("document.querySelector('#video-card-0').dataset.contentState === 'transcribed'")
    assert page.locator('#video-card-0 [data-content-indicator="script"]').get_attribute('data-ready')=='true'
    page.locator('.video-detail-close:visible').click()
    page.locator('.video-detail-overlay:not([hidden])').wait_for(state='hidden')
    page.set_viewport_size({'width':390,'height':844})
    page.locator('#video-card-0').evaluate("node => node.scrollIntoView({block:'start', behavior:'instant'})")
    page.wait_for_timeout(250)
    page.screenshot(path=str(OUT/'content-colors-mobile.png'))
    assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
    context.close()
    browser.close()
assert not errors, errors
print('UI smoke PASS: grid-only, schedule/AI location, prompt restore, fixed modals, portal edits, review selection, content colors/indicators, STT failure/recovery and bounded AI recovery preserving content; desktop/narrow/mobile QA')
