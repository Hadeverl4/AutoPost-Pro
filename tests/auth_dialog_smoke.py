"""Integrated account modal QA. No real accounts or authentication requests."""
import mimetypes
from pathlib import Path
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright
from ui_layout_assertions import audit_buttons

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'scratch/auth-dialog-qa'
OUT.mkdir(parents=True,exist_ok=True)
errors=[]

with sync_playwright() as pw:
    browser=pw.chromium.launch(channel='chrome',headless=True,args=['--disable-gpu'])
    for width,height,role,target in [(1440,1000,'ADMIN','/admin'),(900,700,'SUPPORT','/staff/support'),
                                     (390,844,'USER','/support'),(320,720,'TECHNICIAN','/staff/technical')]:
        context=browser.new_context(viewport={'width':width,'height':height},color_scheme='dark')
        docs=[]; drafts={}; prompt={'library':[],'profiles':{}}
        state={'user':None,'fail_login':True,'fail_logout':False,'held_session':None,'held_login':None,'held_logout':None}
        def fulfill(route):
            request=route.request; parsed=urlparse(request.url); path=parsed.path
            assert parsed.hostname=='account.test', 'Unexpected external traffic'
            if request.is_navigation_request(): docs.append(path)
            if path=='/' or path.startswith('/static/'):
                file=ROOT/'web'/('index.html' if path=='/' else path.removeprefix('/static/'))
                # This fixture verifies the local auth dialog and draft state in
                # its original workspace. The map coordinator has separate QA.
                if file.name=='publishing_workflow.js':
                    return route.fulfill(body='',content_type='application/javascript')
                assert file.resolve().is_relative_to((ROOT/'web').resolve())
                return route.fulfill(body=file.read_bytes(),content_type=mimetypes.guess_type(file)[0] or 'application/octet-stream') if file.is_file() else route.fulfill(status=404,body='')
            data={'success':True}
            if path=='/api/auth/session':
                if width==1440 and state['held_session'] is None:
                    state['held_session']=route
                    return
                data.update(authenticated=bool(state['user']),user=state['user'])
            elif path=='/api/auth/login':
                if state['fail_login']:
                    state['fail_login']=False
                    return route.fulfill(status=401,json={'detail':'Invalid email or password.'})
                state['user']={'id':'qa-user','role':role,'email':'qa@example.test','full_name':'QA account','permissions':[]}
                if width==1440:
                    state['held_login']=route
                    return
                data['user']=state['user']
            elif path=='/api/auth/change-password':
                body=request.post_data_json
                assert set(body)=={'current_password','new_password'}, body
                if body['current_password']!='mock-password-only':
                    return route.fulfill(status=400,json={'detail':'Current password is incorrect.'})
                state['changed']=state.get('changed',0)+1
                state['user']=None
                data['reauthentication_required']=True
            elif path=='/api/auth/register':
                state['user']={'id':'qa-register','role':'USER','email':'new@example.test','full_name':'QA new account','permissions':[]}
                data['user']=state['user']
            elif path=='/api/auth/logout':
                if state['fail_logout']:
                    state['fail_logout']=False
                    return route.fulfill(status=503,json={'detail':'Mock logout unavailable'})
                state['user']=None
                if width==1440:
                    state['held_logout']=route
                    return
            elif path=='/api/videos': data.update(videos=[{'filename':'qa.mp4','script':'Original script'}],drafts=drafts)
            elif path=='/api/videos/draft': drafts.update({request.post_data_json['filename']:request.post_data_json['fields']})
            elif path=='/api/prompt-library':
                if request.method=='POST':
                    patch=request.post_data_json
                    if 'profiles' in patch: prompt['profiles'].update(patch['profiles'])
                    if 'library' in patch: prompt['library']=patch['library']
                data.update(prompt)
            elif path.startswith('/api/profile-platform-settings'): data.update(platforms=['youtube'],meta_targets=[])
            elif path=='/api/batch-status': data.update(status='idle',videos=[])
            elif path=='/api/profile-names': data={}
            elif path=='/api/local-stt/adapters': data['adapters']=[]
            elif path=='/api/local-stt/gpu-settings': data['gpu']={}
            elif path=='/api/activity-log': data['events']=[]
            elif path=='/api/ai-settings': data.update(configured=False,model='mock')
            elif path.startswith('/api/start') or path.startswith('/api/ai-jobs') and request.method=='POST':
                raise AssertionError('Auth QA must never start a task')
            else: assert request.method=='GET', 'Unexpected mutation in auth QA: '+path
            return route.fulfill(json=data)
        context.route('**/*',fulfill)
        page=context.new_page();page.on('pageerror',lambda error:errors.append(str(error)))
        page.goto('http://account.test/')
        page.locator('#video-tab').click();page.locator('#btn-scan').click()
        page.locator('#video-card-0').wait_for()
        page.locator('#brand-splash').wait_for(state='detached')
        page.locator('.video-open-detail').click()
        page.locator('.script-input').fill('Keep this edited script while opening account dialog')
        page.locator('.video-detail-close:visible').click()
        page.locator('.video-detail-overlay:not([hidden])').wait_for(state='hidden')
        page.locator('.video-select-checkbox').uncheck()
        page.locator('.workflow-ai .workspace-overview-strip button').click()
        page.locator('#ai-prompt').fill('Keep current prompt')
        page.locator('.workspace-detail-dialog .app-modal-header button').click()
        page.evaluate("window.qaCard=document.querySelector('#video-card-0');window.qaState={kept:true}")

        def unchanged():
            assert docs==['/'],docs
            assert page.evaluate("window.qaState.kept && window.qaCard===document.querySelector('#video-card-0')")
            assert page.locator('.script-input').input_value()=='Keep this edited script while opening account dialog'
            assert page.locator('#ai-prompt').input_value()=='Keep current prompt'
            assert not page.locator('.video-select-checkbox').is_checked()
            assert page.locator('#video-tab').get_attribute('aria-selected')=='true'

        page.locator('#account-login-link').click()
        dialog=page.locator('.account-auth-dialog')
        # Measure after the entry motion ends (the closing panel before it plays its exit first).
        page.wait_for_timeout(50);dialog.evaluate("node=>Promise.all(node.closest('.app-modal-overlay').getAnimations({subtree:true}).map(a=>a.finished))")
        initial=dialog.bounding_box()
        assert initial['x']>=0 and initial['x']+initial['width']<=width
        assert initial['x']+initial['width']<=page.evaluate('document.documentElement.clientWidth')
        assert initial['y']>=0 and initial['y']+initial['height']<=height
        assert dialog.evaluate('node=>node.scrollWidth<=node.clientWidth')
        assert page.locator('#account-auth-email').evaluate('node=>node===document.activeElement')
        audit_buttons(page,'auth-login')
        page.locator('#account-auth-register-tab').click()
        assert dialog.bounding_box()==initial
        audit_buttons(page,'auth-register')
        page.locator('#account-auth-close').focus();page.keyboard.press('Shift+Tab')
        assert page.locator('#account-auth-register button[type=submit]').evaluate('node=>node===document.activeElement')
        page.keyboard.press('Escape')
        page.locator('#account-auth-overlay').wait_for(state='hidden')
        unchanged()
        page.locator('#account-login-link').click()
        page.locator('#account-auth-email').fill('qa@example.test')
        page.locator('#account-auth-password').fill('mock-password-only')
        page.locator('#account-auth-login button[type=submit]').click()
        page.wait_for_function("document.querySelector('#account-auth-message').textContent && !document.querySelector('#account-auth-login button[type=submit]').disabled")
        assert page.locator('#account-auth-password').input_value()==''
        assert dialog.bounding_box()==initial
        unchanged()
        page.screenshot(path=str(OUT/f'login-error-{width}.png'))
        page.locator('#account-auth-password').fill('mock-password-only')
        page.locator('#account-auth-login button[type=submit]').click()
        if width==1440:
            page.wait_for_function("document.querySelector('#account-auth-login button[type=submit]').disabled")
            page.locator('#account-auth-close').click()
            page.locator('#btn-ai-gen').click()
            page.locator('#account-auth-overlay').wait_for(state='visible')
            assert page.locator('#account-auth-login button[type=submit]').is_disabled()
            assert page.locator('#account-auth-close').evaluate('node=>node===document.activeElement')
            state['held_login'].fulfill(json={'success':True,'user':state['user']})
        page.locator('#account-auth-overlay').wait_for(state='hidden')
        assert page.locator('#account-portal-link').get_attribute('href')==target
        assert page.locator('#account-portal-link').is_visible()
        if state['held_session']:
            state['held_session'].fulfill(json={'success':True,'authenticated':False,'user':None})
            page.wait_for_timeout(100)
            assert page.locator('#account-portal-link').is_visible(), 'Stale initial session overwrote login'
        unchanged()
        page.evaluate("document.querySelector('#publishing-schedule-calendar').innerHTML='<span>Previous private calendar</span>';document.querySelector('#persistent-account-count').textContent='99'")
        state['fail_logout']=True
        page.locator('#account-logout').click();page.locator('#custom-modal').wait_for(state='visible')
        assert page.locator('#account-portal-link').is_visible()
        assert page.locator('#persistent-account-count').inner_text()=='99'
        page.locator('#modal-btn-ok').click()
        page.locator('#account-logout').click()
        if width==1440:
            page.wait_for_function("document.querySelector('#account-logout').disabled")
            page.locator('#btn-ai-gen').click()
            page.locator('#custom-modal').wait_for(state='visible')
            assert page.locator('#modal-title').inner_text()=='Đang đăng xuất'
            state['held_logout'].fulfill(json={'success':True})
        page.locator('#account-login-link').wait_for(state='visible')
        if width==1440: page.locator('#modal-btn-ok').click()
        assert page.locator('#publishing-schedule-calendar').inner_text()==''
        assert page.locator('#persistent-account-count').inner_text()=='0'
        unchanged()
        page.locator('#account-login-link').click();page.locator('#account-auth-register-tab').click()
        page.locator('#account-auth-name').fill('QA new account')
        page.locator('#account-auth-new-email').fill('new@example.test')
        page.locator('#account-auth-new-password').fill('mock-password-only')
        page.screenshot(path=str(OUT/f'register-{width}.png'))
        page.locator('#account-auth-register button[type=submit]').click()
        page.locator('#account-auth-overlay').wait_for(state='hidden')
        assert page.locator('#account-portal-link').get_attribute('href')=='/support'
        assert page.locator('#account-auth-new-password').input_value()==''
        unchanged()
        # Change password (Local web account): header button opens a form-only dialog.
        page.locator('#account-change-password').click()
        page.locator('#account-auth-change').wait_for(state='visible')
        assert page.locator('#account-auth-title').inner_text()=='Đổi mật khẩu'
        assert not page.locator('#account-auth-tabs').is_visible() and not page.locator('#account-auth-login').is_visible()
        assert page.locator('#account-auth-current-password').evaluate('node=>node===document.activeElement')
        assert dialog.evaluate('node=>node.scrollWidth<=node.clientWidth')
        audit_buttons(page,'auth-change-password')
        page.screenshot(path=str(OUT/f'change-form-{width}.png'))
        page.locator('#account-auth-current-password').fill('mock-password-only')
        page.locator('#account-auth-changed-password').fill('mock-new-password-1')
        page.locator('#account-auth-confirm-password').fill('mock-new-password-2')
        page.locator('#account-auth-change button[type=submit]').click()
        assert 'không khớp' in page.locator('#account-auth-message').inner_text()
        assert state.get('changed',0)==0
        page.locator('#account-auth-current-password').fill('wrong-password')
        page.locator('#account-auth-changed-password').fill('mock-new-password-1')
        page.locator('#account-auth-confirm-password').fill('mock-new-password-1')
        page.locator('#account-auth-change button[type=submit]').click()
        page.wait_for_function("document.querySelector('#account-auth-message').textContent.includes('không đúng')")
        assert page.locator('#account-auth-changed-password').input_value()==''
        assert page.locator('#account-portal-link').is_visible()
        page.locator('#account-auth-password-cancel').click()
        page.locator('#account-auth-overlay').wait_for(state='hidden')
        page.locator('#account-login-link').wait_for(state='hidden')
        page.locator('#account-change-password').click()
        page.locator('#account-auth-current-password').fill('mock-password-only')
        page.locator('#account-auth-changed-password').fill('mock-new-password-1')
        page.locator('#account-auth-confirm-password').fill('mock-new-password-1')
        page.locator('#account-auth-change button[type=submit]').click()
        page.wait_for_function("document.querySelector('#account-auth-message').dataset.kind==='success'")
        assert state['changed']==1
        assert page.locator('#account-auth-login').is_visible() and page.locator('#account-auth-tabs').is_visible()
        assert not page.locator('#account-auth-change').is_visible()
        assert page.locator('#account-auth-email').input_value()=='new@example.test'
        assert page.locator('#account-auth-password').evaluate('node=>node===document.activeElement')
        assert not page.locator('#account-change-password').is_visible() and not page.locator('#account-portal-link').is_visible()
        page.screenshot(path=str(OUT/f'change-password-{width}.png'))
        page.keyboard.press('Escape')
        page.locator('#account-auth-overlay').wait_for(state='hidden')
        page.locator('#account-login-link').click()
        assert page.locator('#account-auth-title').inner_text()!='Đổi mật khẩu'
        assert not page.locator('#account-auth-change').is_visible()
        page.keyboard.press('Escape')
        unchanged()
        context.close()
    browser.close()
assert not errors,errors
print('Account modal PASS at 1440/900/390/320px: login/register/logout/change password, error handling, stale-session guard, fixed frame/tabs/focus, password clearing; one document load and preserved video/script/prompt/selection/tab; no real accounts')
