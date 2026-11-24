"""Manual headless QA using real frontend and isolated prompt JSON; no app service/network."""
import json
import mimetypes
import sys
import tempfile
from pathlib import Path
from urllib.parse import unquote, urlparse, parse_qs
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from playwright.sync_api import sync_playwright
from core import prompt_library
from ui_layout_assertions import audit_buttons

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'scratch/expanded-workflow-ui'
OUT.mkdir(parents=True, exist_ok=True)
errors, drafts = [], {}
library_reads,upload_receipts,inspect_reads,held_stt=[],[],[],[]
activity_events=[{'id':i+1,'time':f'2026-11-08T19:30:0{i}+07:00','level':level,'category':category,'message':message} for i,(level,category,message) in enumerate([('info','system','Bắt đầu chuẩn bị lô video.'),('success','stt','Đã chép lời video English demo.mp4.'),('warning','ai','Cần kiểm tra hạn mức mô tả AI.'),('error','upload','Không hoàn tất video <img src=x onerror=alert(1)>.mp4')])]
activity_events.append({'id':5,'time':'2026-11-08T19:30:05+07:00','level':'info','category':'terminal','message':'[START] [Browser] Mở Chrome'})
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
        assert file.resolve().is_relative_to((ROOT/'web').resolve())
        if not file.is_file(): return route.fulfill(status=404, body='')
        return route.fulfill(body=file.read_bytes(), content_type=mimetypes.guess_type(file)[0] or 'application/octet-stream')
    data = {'success': True}
    if path == '/api/prompt-library':
        if request.method == 'POST': data.update(prompt_library.save_prompts(request.post_data_json))
        else: data.update(prompt_library.load_prompts())
    elif path == '/api/videos':
        library_reads.append(len(videos));data.update(videos=videos, drafts=drafts, signature='|'.join(v['filename'] for v in videos))
    elif path == '/api/videos/signature':
        data.update(signature='|'.join(v['filename'] for v in videos), count=len(videos))
    elif path == '/api/videos/upload' and '--large-library' in sys.argv:
        name=unquote(request.headers['x-video-filename'])
        upload_receipts.append(name)
        if name=='invalid.mp4':return route.fulfill(status=400,json={'detail':'Mock damaged file'})
        videos.append({'filename':name,'script':''});drafts[name]={'selected':True}
        data.update(filename=name)
    elif path == '/api/videos/draft':
        body=request.post_data_json; drafts[body['filename']].update(body.get('fields', {}))
    elif path == '/api/runtime-info': data.update(app_version='QA', launch_mode='native_full', pid=1, runtime_started_at='QA', runtime_token='QA')
    elif path.startswith('/api/profile-platform-settings'): data.update(platforms=['youtube','tiktok','meta','x','threads'], meta_targets=['facebook','instagram'])
    elif path == '/api/schedule-policy': data['policy']={}
    elif path == '/api/activity-log': data['events']=[item for item in activity_events if item['id']>int(parse_qs(urlparse(request.url).query).get('after',['0'])[0])]
    elif path == '/api/batch-status': data.update(status='idle',videos=[])
    elif path == '/api/profile-names': data={}
    elif path == '/api/auth/me': data.update(authenticated=False, user=None)
    elif path == '/api/local-stt/gpu-settings': data['gpu']={'adapter':'','shader':'default','matrix':'default','implementation':'gpu'}
    elif path == '/api/local-stt/adapters': data['adapters']=[]
    elif path == '/api/ai-settings': data.update(model='test', configured=False)
    elif path == '/api/local-stt/transcribe':
        if '--large-library' in sys.argv:
            held_stt.append(route);return
        data.update(transcript='Mocked local transcript for portal QA', timing={'language':'en','language_probability':.99})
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
    dialog=page.locator(selector + ':visible')
    box=dialog.bounding_box()
    assert box and box['x'] >= -1 and box['y'] >= -1, box
    assert box['x']+box['width'] <= page.viewport_size['width']+1, box
    assert box['y']+box['height'] <= page.viewport_size['height']+1, box
    # Scale is animated visually. Frame geometry must stay constant under it.
    return tuple(dialog.evaluate('(node)=>[node.offsetWidth,node.offsetHeight]'))


with tempfile.TemporaryDirectory() as folder, sync_playwright() as pw:
    prompt_library.STORE=Path(folder)/'core/prompt_library.json'
    browser=pw.chromium.launch(channel='chrome',headless=True,args=['--disable-gpu'])
    saved_targets={};calls=[]
    preview_payloads=[]
    accounts=[{'id':'youtube-a','name':'YouTube A','platform':'youtube','session_status':'user_confirmed','enabled':True},
              {'id':'youtube-b','name':'YouTube B','platform':'youtube','session_status':'user_confirmed','enabled':True},
              {'id':'tiktok-a','name':'TikTok A','platform':'tiktok','session_status':'user_confirmed','enabled':True},
              {'id':'facebook-a','name':'Facebook A','platform':'facebook','session_status':'user_confirmed','enabled':True}]
    batch_state=[None];batch_fault={'save':False};starts=[];groups=[];status_reads=[];account_fault={'add':False,'detect':True}
    approved=set();approvals=[];stats_reads=[];guides=[];acks=[]
    recovery_state=[{'job_id':'crash-1','time':'2026-11-10T08:00:00+00:00',
        'in_flight':[{'filename':'half.mp4','account_id':'youtube-a','account_name':'Kênh A','platform':'youtube'}],
        'not_started':[{'filename':'rest.mp4','account_id':'tiktok-a','account_name':'TT','platform':'tiktok'}]}];live=[False];live_sets=[]
    def live_state():return {'available':True,'enabled':live[0],'user_switch':live[0],'managed_by_server':False,'changed_at':None}
    def mock_reviews(videos):
        names=list(dict.fromkeys(video['filename'] for video in videos))
        return [{'filename':name,'state':'approved' if name in approved else 'pending','approved_at':None,'low_score_confirmed':False,
                 'quality':{'overall':42.0 if index==0 else 78.5,'relevance':40.0,'keywords':None,'platform':100.0,'band':'poor' if index==0 else 'good','warnings':[],'copied':index==0}}
                for index,name in enumerate(names)]
    long_name='Kênh nấu ăn và chia sẻ câu chuyện gia đình — tên dài để kiểm tra bố cục'
    api_state={'youtube_client':False,'youtube_client_id':'','facebook_app':False,'facebook_app_id':'','accounts':{}};api_secrets=[]
    def workflow(route):
        command=route.request.post_data_json;action=command['action'];payload=command.get('payload',{});calls.append(action)
        data={}
        if action=='accounts':data={'items':accounts}
        elif action=='groups':data={'groups':groups}
        elif action=='batch_settings':data={'settings':batch_state[0]}
        elif action=='save_batch_settings':
            if batch_fault['save']:return route.fulfill(status=503,json={'detail':'Mock batch save unavailable'})
            batch_state[0]=json.loads(json.dumps(payload));data={'settings':batch_state[0]}
        elif action=='save_group':
            group=next((row for row in groups if row['id']==payload.get('id')),None)
            if group is None:
                group={'id':'group-'+str(len(groups))};groups.append(group)
            group.update(name=payload['name'],account_ids=payload['account_ids'])
            data={'groups':groups}
        elif action=='delete_group':
            groups[:]=[row for row in groups if row['id']!=payload['id']];data={'groups':groups}
        elif action=='add_account':
            if account_fault['add']:return route.fulfill(status=503,json={'detail':'Mock save unavailable'})
            created='new-channel' if not any(item['id']=='new-channel' for item in accounts) else 'new-'+payload['platform']
            accounts.append({'id':created,'platform':payload['platform'],'name':'YouTube','identity_hint':'','session_status':'unverified','name_source':'automatic','enabled':True})
            data={'items':accounts,'created_id':created}
        elif action=='login_account':
            account=next(item for item in accounts if item['id']==payload['id'])
            if account_fault['detect']:
                account.update(name=long_name,detected_name=long_name,identity_hint='@kenh-gia-dinh',session_status='user_confirmed',identity_status='detected')
            else:
                account.update(identity_hint='',detected_name='',session_status='unverified',identity_status='detection_failed')
            data={'items':accounts,'message':'Đã đăng nhập và lưu tài khoản.' if account_fault['detect'] else 'Chưa đọc được tên tài khoản. Hãy đăng nhập lại.'}
        elif action=='update_account':
            account=next(item for item in accounts if item['id']==payload['id'])
            if payload.get('confirm'):account['session_status']='user_confirmed'
            if 'enabled' in payload:account['enabled']=payload['enabled']
            if 'name' in payload:account.update(name=payload['name'],identity_hint=payload.get('identity_hint',''),identity_status='manual')
            data={'items':accounts}
        elif action=='api_status':data={'api':api_state}
        elif action=='api_save_youtube_client':
            api_secrets.append(payload['client_secret']);api_state.update(youtube_client=True,youtube_client_id=payload['client_id']);data={'api':api_state}
        elif action=='api_save_facebook_app':
            api_secrets.append(payload['app_secret']);api_state.update(facebook_app=True,facebook_app_id=payload['app_id']);data={'api':api_state}
        elif action in {'api_connect_youtube','api_connect_facebook'}:
            platform='youtube' if action=='api_connect_youtube' else 'facebook';key=platform+'-api'
            name='Kênh qua API' if platform=='youtube' else 'Trang Bếp qua API'
            accounts.append({'id':key,'platform':platform,'name':name,'detected_name':name,'connection':'api','session_status':'user_confirmed','enabled':True})
            api_state['accounts'][key]={'platform':platform,'target_name':name}
            data={'items':accounts,'connected_id':key,'api':api_state,'message':f'Đã kết nối {name} qua API chính thức.'}
        elif action=='api_facebook_pages':
            data={'pages':[{'id':'111','name':'Trang Bếp','can_post':True},{'id':'222','name':'Trang chỉ xem','can_post':False}]}
        elif action=='delete_account':
            accounts[:]=[item for item in accounts if item['id']!=payload['id']]
            for filename in saved_targets:saved_targets[filename]=[row for row in saved_targets[filename] if row['account_id']!=payload['id']]
            if batch_state[0]:batch_state[0]['targets']=[row for row in batch_state[0]['targets'] if row['account_id']!=payload['id']]
            for group in groups:group['account_ids']=[key for key in group['account_ids'] if key!=payload['id']]
            data={'items':accounts,'drafts':saved_targets,'settings':batch_state[0],'groups':groups}
        elif action=='draft_targets':data={'drafts':saved_targets}
        elif action=='jobs':data={'jobs':[]}
        elif action=='inspect':
            inspect_reads.append(payload)
            horizontal='horizontal' in payload['filename']
            data={'metadata':{'status':'ready','width':1920 if horizontal else 1080,'height':1080 if horizontal else 1920,'duration_seconds':61,'orientation':'horizontal' if horizontal else 'vertical','codec':'h264'},
                'compatibility':{'youtube_shorts':{'status':'passed','issues':[]},'tiktok_video':{'status':'unknown','issues':['Mock account-specific limit requires confirmation']}}}
            if '--large-library' in sys.argv and payload.get('include_thumbnail'):
                data['thumbnail']='data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAACklEQVR4nGNgAAIAAAUAAXpeqz8AAAAASUVORK5CYII='
        elif action=='save_targets':saved_targets[payload['filename']]=payload['targets'];data={'drafts':saved_targets}
        elif action=='preview':
            preview_payloads.append(payload)
            data={'targets':[{'filename':video['filename'],'account_id':target['account_id'],'platform':next(x['platform'] for x in accounts if x['id']==target['account_id']),
                'account_name':next(x['name'] for x in accounts if x['id']==target['account_id']), 'scheduled_for':target['scheduled_for'],'timezone':target['timezone'],
                'compatibility':{'status':'unknown' if target['account_id']=='tiktok-a' else 'passed','issues':['Mock account limit needs confirmation'] if target['account_id']=='tiktok-a' else []}} for video in payload['videos'] for target in video['targets']],
                'reviews':mock_reviews(payload['videos']),'live':live_state(),
                'pace':{'gap_minutes':[2,4],'same_account_gap_minutes':[5,10],'estimate_minutes':18,'limits':[],
                        'duplicates':[{'kind':'same_batch','filename':payload['videos'][0]['filename'],'platform':'youtube','accounts':['Kênh A','Kênh B']}],
                        'late':[{'filename':payload['videos'][0]['filename'],'account_name':'Kênh A','scheduled_for':'2026-11-10T13:05:00+00:00','eta':'2026-11-10T13:00:00+00:00'}]}}
        elif action=='recovery':
            data={'recovery':recovery_state[0]}
        elif action=='recovery_ack':
            acks.append(payload['job_id']);recovery_state[0]=None;data={'recovery':None}
        elif action=='guide':
            guides.append(1)
            data={'schedule_policy':{'youtube':{'kind':'months_end','value':'24','label':'x','deadline':'2028-11-30T23:59'},
                                     'tiktok':{'kind':'days','value':'30','label':'x','deadline':'2026-12-10T20:00'},
                                     'meta':{'kind':'days','value':'28','label':'x','deadline':'2026-12-08T20:00'}},
                  'pace':{'gap_minutes':[2,4],'same_account_gap_minutes':[5,10],'daily_limits':{'youtube':6,'tiktok':4}}}
        elif action=='live_set':
            assert payload['enabled'] is False or payload['confirm'] is True, payload
            live_sets.append(payload);live[0]=payload['enabled'];data={'live':live_state()}
        elif action=='stats':
            stats_reads.append(1)
            today=__import__('datetime').date.today()
            daily=[{'date':(today-__import__('datetime').timedelta(days=6-i)).isoformat(),'total':[0,2,0,5,1,0,3][i],'success':[0,1,0,3,1,0,2][i],'submitted':[0,1,0,1,0,0,1][i],'failed':[0,0,0,1,0,0,0][i],'skipped':0,'interrupted':0} for i in range(7)]
            data={'stats':{'totals':{'total':12,'success':7,'submitted':3,'failed':1,'skipped':0,'interrupted':1,'success_rate':83.3,'jobs':4},
                'platforms':{'youtube':{'total':6,'success':5,'submitted':0,'failed':1,'skipped':0,'interrupted':0,'success_rate':83.3},'tiktok':{'total':4,'success':0,'submitted':3,'failed':0,'skipped':0,'interrupted':1,'success_rate':75.0},'facebook':{'total':2,'success':2,'submitted':0,'failed':0,'skipped':0,'interrupted':0,'success_rate':100.0}},
                'modes':{'api':{'total':8,'success':7,'submitted':0,'failed':1,'skipped':0,'interrupted':0,'success_rate':87.5,'average_seconds':42.5},'browser':{'total':4,'success':0,'submitted':3,'failed':0,'skipped':0,'interrupted':1,'success_rate':75.0,'average_seconds':95.0}},
                'daily':daily,'recent_failures':[{'time':'2026-11-10T08:00:00+00:00','filename':'clip.mp4','platform':'youtube','account_name':'Kênh A','connection':'api','error':'Đã hết hạn mức YouTube API hôm nay.'}],
                'interrupted_jobs':[{'job_id':'j','time':'2026-11-09T08:00:00+00:00','missing':1}],'last_event_at':'2026-11-10T08:00:00+00:00'}}
        elif action=='approve_content':
            assert all('script' in video and 'content' in video for video in payload['videos']), payload
            approvals.append(payload);approved.update(video['filename'] for video in payload['videos'])
            data={'reviews':mock_reviews(payload['videos'])}
        elif action=='start':
            starts.append(payload)
            if len(starts)==1:return route.fulfill(status=503,json={'detail':'Mock response lost; retry same request'})
            data={'job':{'id':payload['request_id'],'status':'running','targets':[]}}
        elif action=='status':
            status_reads.append(payload['id'])
            queue=[{'filename':video['filename'],'account_id':row['account_id'],'platform':next(a['platform'] for a in accounts if a['id']==row['account_id']),'account_name':next(a['name'] for a in accounts if a['id']==row['account_id'])} for video in starts[-1]['videos'] for row in video['targets']]
            for index,row in enumerate(queue):row['status']=('submitted_unverified' if index==0 else 'running' if index==1 else 'queued') if len(status_reads)==1 else ('failed' if index==0 else 'submitted_unverified')
            data={'job':{'id':payload['id'],'status':'running' if len(status_reads)==1 else 'completed_with_errors','targets':queue}}
        else:raise AssertionError(action)
        return route.fulfill(json={'success':True,**data})
    context=browser.new_context(viewport={'width':1440,'height':1000})
    native_mode='--native' in sys.argv
    if native_mode:
        context.add_init_script("""window.AutoPostWorkspaceIdentity={id:'native-qa-owner',role:'USER'};window.pywebview={api:{central_accounts_available:async()=>({enabled:true}),central_accounts_status:async()=>({authenticated:true,id:'native-qa-owner',role:'USER',email:'native-qa@example.invalid',remembered:true}),workspace_request:async(action,payload)=>{const response=await fetch('/api/workspace/command',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action,payload})});const data=await response.json();return response.ok?data:{success:false,error:data.detail};}}};""")
    context.route('**/*',fulfill);context.route('**/api/workspace/command',workflow)
    page=context.new_page();page.on('pageerror',lambda error:errors.append(str(error)))
    page.goto('http://autopost.test/'+('?native_central=1' if native_mode else ''));page.locator('#brand-splash').wait_for(state='detached')
    page.wait_for_function("document.querySelectorAll('.workflow-account-card').length===4")
    assert page.locator('#workspace-page .settings-panel').is_hidden()
    # After a crash: the notice names the half-done post and the unrun one; dismissing records it.
    recovery=page.locator('[data-recovery]');recovery.wait_for(state='visible')
    text=recovery.inner_text()
    assert 'bị gián đoạn' in text and 'half.mp4 → Kênh A' in text and '1 lượt chưa chạy' in text and 'rest.mp4 → TT' in text,text
    recovery.screenshot(path=str(OUT/'recovery-notice.png'))
    recovery.locator('[data-recovery-dismiss]').click();recovery.wait_for(state='hidden')
    assert acks==['crash-1']
    dialogs=[]
    def on_dialog(dialog):
        dialogs.append(dialog.message);dialog.accept('Bộ nơi đăng thử' if dialog.type=='prompt' else None)
    page.on('dialog',on_dialog)
    def settled():page.wait_for_function("window.AutoPostPublishingWorkflow.snapshot().batch.saving===false")
    def check_main_actions():
        assert page.locator('.target-editor > .batch-schedule').is_hidden()
        assert page.locator('.target-editor > .batch-video-overrides').is_hidden()
        assert page.locator('[data-batch-total]').is_visible()
        assert page.locator('[data-workflow-preview]').is_visible()
    def close_panel():
        if page.locator('.map-upload-overlay').is_visible():page.locator('[data-map-modal-close]').click()
    def videos_panel():
        close_panel();page.locator('[data-map-panel="videos"]').click()
    def schedule_panel():
        close_panel();page.locator('[data-open-batch-schedule]').click()
    def choose(identity,value=True):
        control=page.locator(f'.platform-account-choice input[data-account-id="{identity}"]')
        if value:control.check()
        else:control.uncheck()
        settled()
    viewport=page.locator('.upload-map-viewport')
    menu=page.locator('.upload-map-context')
    def canvas_corner(button='right'):
        box=viewport.bounding_box()
        viewport.click(position={'x':box['width']-10,'y':box['height']-10},button=button)
    def add_map_platform(platform,title):
        canvas_corner();menu.get_by_role('menuitem',name='Tạo ô nền tảng ›').click()
        menu.get_by_role('menuitem',name=title,exact=True).click()
        page.locator(f'[data-map-key="account:{platform}"]').wait_for()
        settled()
    assert page.locator('.upload-map-node.platform').count()==0
    assert page.locator('.upload-map-empty').is_visible()
    if '--defense-ui' in sys.argv:
        page.wait_for_function("!document.getElementById('prompt-library-save').disabled")
        page.evaluate("""() => {
            document.getElementById('prompt-library-name').value = 'Prompt cũ';
            document.getElementById('ai-prompt').value = 'Nội dung chưa lưu';
            document.getElementById('prompt-library-new').click();
        }""")
        page.wait_for_function("""window.AutoPostPromptStore.snapshot().library.some(item =>
            item.name==='Prompt cũ' && item.text==='Nội dung chưa lưu')""")
        assert page.locator('#ai-prompt').input_value()==''
        page.locator('#settings-toggle').click()
        page.locator('.settings-overlay.is-open').wait_for()
        page.wait_for_timeout(220)
        before=page.locator('.settings-drawer').bounding_box()
        page.locator('#settings-close').click()
        leaving=page.locator('.settings-drawer').bounding_box()
        if leaving:
            assert abs(before['x']+before['width']/2-leaving['x']-leaving['width']/2)<2
            assert abs(before['y']+before['height']/2-leaving['y']-leaving['height']/2)<2
        page.locator('#settings-overlay').wait_for(state='hidden')
        for view in ('map','list'):
            page.locator(f'[data-upload-view="{view}"]').click()
            assert page.locator('[data-upload-search]').is_visible()
            page.locator('[data-connected-accounts]').click()
            assert page.locator('.publishing-account-directory').is_visible()
            assert page.locator('.account-directory-card').count()==6
            assert page.locator('.account-directory-card .platform-brand-icon').count()==6
            if view=='map':
                page.locator('.map-upload-dialog').screenshot(path=str(OUT/'connected-account-directory.png'))
            close_panel()
        page.locator('[data-upload-view="map"]').click()
        add_map_platform('youtube','YouTube')
        page.locator('[data-upload-search]').fill('zz-no-result')
        assert 'map-search-dimmed' in page.locator('[data-map-key="account:youtube"]').get_attribute('class')
        page.locator('[data-upload-search]').fill('youtube')
        assert 'map-search-dimmed' not in page.locator('[data-map-key="account:youtube"]').get_attribute('class')
        page.locator('[data-upload-search]').fill('')
        page.locator('[data-account-id="youtube"] .node-body button').evaluate('(n)=>n.click()')
        page.locator('[data-connection-mode="api"]').click()
        page.locator('.account-api').get_by_label('Client ID').wait_for()
        assert page.locator('.workflow-account-card').count()==0
        page.locator('[data-connection-mode="browser"]').click()
        assert page.locator('.account-api').is_hidden()
        assert page.locator('.workflow-account-card').count()==2
        card=page.locator('#workflow-account-youtube-a')
        card.get_by_role('button',name='Tắt đăng').click()
        card.get_by_role('button',name='Bật đăng').wait_for()
        assert card.get_attribute('data-account-state')=='paused'
        card.get_by_role('button',name='Bật đăng').click()
        card.get_by_role('button',name='Tắt đăng').wait_for()
        assert card.get_attribute('data-account-state')=='ready'
        close_panel()
        page.locator('[data-new-route]').click()
        page.locator('[data-route-video]').first.check()
        page.locator('[data-route-save]').click()
        manage_youtube=page.locator('.destination-platform[data-platform="youtube"] .uw-manage-platform')
        manage_youtube.click()
        page.locator('.workflow-accounts [data-resume-wizard]').click()
        assert page.locator('.wizard-steps .active').inner_text()=='2. Tài khoản'
        manage_youtube.click()
        page.locator('.workflow-accounts [data-resume-wizard]').wait_for()
        close_panel()
        page.locator('[data-connected-accounts]').click()
        directory_youtube=page.locator('.account-directory-card').filter(has=page.get_by_role('heading',name='YouTube',exact=True))
        directory_youtube.get_by_role('button',name='Quản lý tài khoản').click()
        assert page.locator('#workflow-account-youtube-a').is_visible()
        assert page.locator('.workflow-accounts [data-resume-wizard]').count()==0
        close_panel()
        add_map_platform('tiktok','TikTok')
        page.locator('[data-account-id="tiktok"] .node-body button').evaluate('(n)=>n.click()')
        assert page.locator('.workflow-accounts [data-resume-wizard]').count()==0
        page.locator('[data-connection-mode="api"]').click()
        page.get_by_text('TikTok hiện đăng qua RPA.',exact=False).wait_for()
        page.locator('[data-connection-mode="browser"]').click()
        assert page.locator('#workflow-account-tiktok-a').is_visible()
        close_panel()
        pull_results=[{'detail':{'code':'OLLAMA_UNAVAILABLE','message':'Kiểm tra mạng rồi thử lại.'}},
            {'success':True,'provider':'ollama','local_model':'qwen2.5:1.5b'}]
        page.route('**/api/ai-settings/pull',lambda route:route.fulfill(
            status=503 if len(pull_results)>1 else 200,json=pull_results.pop(0)))
        removed_models=[]
        def local_models(route, request):
            if request.method=='DELETE':
                removed_models.append(request.post_data_json['local_model'])
                return route.fulfill(json={'success':True,'provider':'ollama','local_model':'','configured':False})
            return route.fulfill(json={'models':['qwen2.5:7b']})
        page.route('**/api/ai-settings/models', local_models)
        page.locator('#settings-toggle').click()
        page.wait_for_function("document.getElementById('ai-settings-status').textContent.startsWith('Gemini')")
        remove_model=page.locator('#btn-remove-ai-model')
        assert remove_model.is_hidden()
        page.locator('#btn-pull-ai-model').click()
        page.locator('#custom-modal').get_by_text('Kiểm tra mạng rồi thử lại.').wait_for()
        page.locator('#custom-modal').get_by_role('button',name='Đồng ý').click()
        assert page.locator('#ai-provider').input_value()=='gemini'
        page.locator('#btn-pull-ai-model').click()
        page.locator('#custom-modal').get_by_text('Qwen đã sẵn sàng').wait_for()
        assert page.locator('#ai-provider').input_value()=='ollama'
        page.locator('#custom-modal').get_by_role('button',name='Đồng ý').click()
        remove_model.click()
        page.locator('#custom-modal').get_by_text('Bạn cần chọn một model local khác',exact=False).wait_for()
        page.locator('#custom-modal').get_by_role('button',name='Hủy').click()
        assert not removed_models
        remove_model.click()
        page.locator('#custom-modal').get_by_role('button',name='Xác nhận').click()
        page.locator('#custom-modal').get_by_text('Đã gỡ model local').wait_for()
        assert removed_models == ['qwen2.5:1.5b']
        assert page.locator('#ai-provider').input_value()=='ollama'
        assert page.locator('#ai-local-model').input_value()==''
        page.locator('#custom-modal').get_by_role('button',name='Đồng ý').click()
        assert remove_model.is_hidden()
        page.locator('#settings-close').click()
        page.locator('[data-new-route]').click()
        page.locator('.uw-video-card').first.click(button='right')
        page.locator('.uw-video-menu:popover-open').get_by_role('button',name='Xóa khỏi thư viện').click()
        confirm=page.locator('#custom-modal')
        confirm.get_by_role('button',name='Hủy').click()
        confirm.wait_for(state='hidden')
        page.get_by_role('button',name='Chuẩn bị nội dung / AI').click()
        assert page.locator('#video-page .dashboard-panel .workflow-ai').is_visible()
        assert page.locator('#video-page .video-delete').count()==6
        page.locator('#video-page .video-open-detail:visible').first.click()
        page.get_by_role('tab',name='Nội dung',exact=True).click()
        assert page.locator('.video-detail-overlay:not([hidden]) .video-ai-generate').is_visible()
        page.locator('.video-detail-overlay:not([hidden]) .video-detail-close').click()
        page.locator('[data-resume-wizard]').click()
        page.locator('[name=route_name]').fill('Bản nháp demo')
        if native_mode:
            page.evaluate("""async () => {
                const api = window.pywebview.api;
                const request = api.workspace_request;
                api.workspace_request = async () => ({success:false, code:'session_required', error:'Phiên đã hết'});
                try { await window.AutoPostPublishingWorkflow.command('batch_settings'); } catch (_) {}
                finally { api.workspace_request = request; }
                api.central_accounts_login = async () => ({
                    success:true, id:'native-qa-owner', role:'USER', email:'native-qa@example.invalid'
                });
            }""")
            page.locator('.map-upload-overlay').get_by_role('button',name='Đăng nhập lại AutoPost').click()
            page.locator('#account-auth-email').fill('native-qa@example.invalid')
            page.locator('#account-auth-password').fill('fixture-password')
            page.locator('#account-auth-login button[type=submit]').click()
            page.locator('#account-auth-overlay').wait_for(state='hidden')
            assert page.locator('[name=route_name]').input_value()=='Bản nháp demo'
            assert page.locator('.map-upload-overlay').get_by_role('button',name='Đăng nhập lại AutoPost').is_hidden()
        page.evaluate('void window.AutoPostRequestShutdown()')
        confirm.get_by_text('Ô đăng có thay đổi chưa lưu.',exact=False).wait_for()
        confirm.get_by_role('button',name='Hủy').click()
        confirm.wait_for(state='hidden')
        close_panel()
        confirm.get_by_text('Bỏ các thay đổi chưa lưu của ô đăng?').wait_for()
        confirm.get_by_role('button',name='Xác nhận').click()
        page.locator('.map-upload-overlay').wait_for(state='hidden')
        page.locator('#activity-tab').click()
        page.locator('[data-activity-view="terminal"]').click()
        page.get_by_text('[START] [Browser] Mở Chrome').wait_for()
        page.evaluate("""() => {
            window.dialogResults = [];
            window.AutoPostConfirm('Kiểm tra xác nhận', 'Một thao tác').then(value => dialogResults.push(value));
            window.AutoPostPrompt('Kiểm tra nhập liệu', 'Tên lựa chọn').then(value => dialogResults.push(value));
        }""")
        page.locator('#custom-modal').get_by_role('button',name='Xác nhận').click()
        page.locator('#modal-input:visible').wait_for()
        page.keyboard.press('Escape')
        page.wait_for_function('window.dialogResults.length===2')
        assert page.evaluate('window.dialogResults')==[True,None]
        if native_mode:
            page.evaluate("""() => {
                document.querySelector('#shutdown-toggle')?.remove();
                window.pywebview.api.request_close = async () => {
                    window.qaCloseRequested = true;
                    return {success:true};
                };
                void window.AutoPostRequestShutdown();
            }""")
            page.locator('#custom-modal').get_by_role('button',name='Xác nhận').click()
            page.wait_for_function('window.qaCloseRequested===true')
        assert not errors and not dialogs, (errors, dialogs)
        context.close();browser.close()
        print('PASS defense UI: API/RPA switch, delete confirmation, merged content tools, discarded route and shutdown dialogs, terminal')
        sys.exit(0)
    if '--large-library' in sys.argv:
        page.wait_for_function("document.querySelectorAll('#video-list .video-card').length===6")
        assert not inspect_reads,'A closed library should not decode videos'
        page.locator('[data-new-route]').click()
        names=[f'{"vertical" if index%2 else "horizontal"}-{index:02d}.mp4' for index in range(48)]+['invalid.mp4']
        clips=[{'name':name,'mimeType':'video/mp4','buffer':b'mock-media-bytes'} for name in names]
        before=len(library_reads)
        with page.expect_file_chooser() as picker:page.locator('[data-uw-upload]').click()
        picker.value.set_files(clips)
        page.wait_for_function("document.querySelectorAll('#video-list .video-card').length===54")
        page.wait_for_function("document.querySelector('.uw-import-status')?.textContent.includes('Đang chép lời nền')")
        assert len(held_stt)==1 and len(upload_receipts)==49
        assert len(library_reads)==before+1,library_reads
        assert page.locator('.uw-import-status').inner_text().find('Mock damaged file')>=0
        assert page.locator('.uw-video-card').count()==24
        page.locator('.uw-video-card').first.evaluate('(node)=>window.firstGridCard=node')
        page.get_by_role('button',name='Chọn tất cả',exact=True).click()
        assert page.locator('[data-wizard-status]').inner_text().startswith('54 video')
        assert page.locator('.uw-video-card').first.evaluate('(node)=>node===window.firstGridCard')
        assert len({item['filename'] for item in inspect_reads if item.get('include_thumbnail')})<=24
        assert all(item['thumbnail_variant']=='grid' for item in inspect_reads)
        page.get_by_role('button',name='Trang sau',exact=True).click()
        assert page.locator('.uw-video-card').count()==24 and page.locator('[data-route-video]:checked').count()==24
        page.get_by_role('button',name='Trang sau',exact=True).click()
        assert page.locator('.uw-video-card').count()==6
        page.locator('.map-upload-dialog').screenshot(path=str(OUT/'large-library-step-0.png'))
        # 54 videos x 2 accounts must stay inside the modal; only the per-video list scrolls.
        page.locator('[data-route-save]').click()
        page.locator('[data-route-account="youtube-a"]').check();page.locator('[data-route-account="youtube-b"]').check()
        page.locator('[data-route-save]').click()
        body=page.locator('.map-upload-modal-body')
        assert body.evaluate('(n)=>n.scrollHeight<=n.clientHeight')
        page.locator('.map-upload-dialog').screenshot(path=str(OUT/'large-schedule-closed.png'))
        page.locator('[data-uw-schedule-toggle="youtube"]').click()
        scheduled=page.locator('.uw-exception-list')
        assert page.locator('.exception-row').count()==54
        assert scheduled.evaluate('(n)=>n.scrollHeight>n.clientHeight') and body.evaluate('(n)=>n.scrollHeight<=n.clientHeight')
        row_check=page.locator('.exception-row input[type=checkbox]').nth(20)
        row_check.scroll_into_view_if_needed()
        scrolled_to=scheduled.evaluate('(n)=>n.scrollTop');assert scrolled_to>0
        row_check.uncheck()
        assert page.locator('.uw-exception-list').evaluate('(n)=>n.scrollTop')==scrolled_to
        page.locator('.map-upload-dialog').screenshot(path=str(OUT/'large-schedule-open.png'))
        page.locator('.wizard-steps button').nth(0).click()
        page.get_by_role('button',name='Bỏ chọn tất cả',exact=True).click()
        assert page.locator('[data-wizard-status]').inner_text().startswith('0 video')
        assert len(held_stt)==1 and page.locator('.map-upload-overlay').is_visible()
        close_panel()
        assert page.locator('[data-new-route]').is_enabled() and not errors,errors
        held_stt[0].fulfill(json={'success':True,'transcript':'Mock background transcript'})
        page.wait_for_function("document.querySelector('#video-card-6 .script-input').value==='Mock background transcript'")
        context.close();browser.close()
        print('PASS large mixed library: 49 import requests, one scan, responsive selection during held STT, limited thumbnails and 24-card pages, partial failure; mock APIs only')
        sys.exit(0)
    add_map_platform('youtube','YouTube');add_map_platform('tiktok','TikTok')
    if '--modal-audit' in sys.argv:
        from modal_surface_assertions import audit
        # Automatic name reading fails: the card offers a manual name that makes the account ready.
        page.locator('[data-account-id="tiktok"] .node-body button').evaluate('(n)=>n.click()')
        account_fault['detect']=False
        card=page.locator('.workflow-account-card').first
        card.get_by_role('button',name='Đăng nhập lại').click()
        card.get_by_text('Đã đăng nhập · chưa đọc được tên').wait_for()
        assert card.locator('.account-manual-name').is_hidden()
        card.get_by_role('button',name='Nhập tên thủ công').click()
        card.get_by_label('Tên trang hoặc kênh').fill('Bếp Nhà An Fanpage')
        card.get_by_role('button',name='Lưu tên').click()
        page.locator('.workflow-account-card[data-account-state="ready"]').get_by_text('Bếp Nhà An Fanpage').wait_for()
        assert next(a for a in accounts if a['id']=='tiktok-a')['session_status']=='user_confirmed'
        account_fault['detect']=True;close_panel()
        # Official API: save the app once (secrets never shown again), then connect a channel / Page.
        page.locator('[data-account-id="youtube"] .node-body button').evaluate('(n)=>n.click()')
        page.locator('[data-connection-mode="api"]').click()
        box=page.locator('.account-api');box.get_by_text('Chưa cấu hình').wait_for()
        box.get_by_label('Client ID').fill('123456789012-abc.apps.googleusercontent.com');box.get_by_label('Client secret').fill('GOCSPX-test')
        box.get_by_role('button',name='Lưu thông tin ứng dụng').click();box.get_by_text('Đã cấu hình ứng dụng').wait_for()
        assert box.locator('input[type=password]').count()==0 and 'GOCSPX-test' not in box.inner_text()
        audit_buttons(page,'api-youtube');page.locator('.map-upload-dialog').screenshot(path=str(OUT/'api-youtube.png'))
        box.get_by_role('button',name='Kết nối kênh YouTube qua API').click()
        page.locator('.workflow-account-card',has_text='Kênh qua API').get_by_text('API chính thức').wait_for()
        assert page.locator('.workflow-account-card',has_text='Kênh qua API').get_by_role('button',name='Kết nối lại').count()==1
        page.locator('[data-connection-mode="browser"]').click()
        assert page.locator('#workflow-account-youtube-a').is_visible()
        assert not page.locator('#workflow-account-youtube-api').count()
        page.locator('[data-connection-mode="api"]').click()
        assert page.locator('#workflow-account-youtube-api').is_visible()
        close_panel()
        page.locator('[data-new-route]').click()
        page.locator('[data-route-video]').first.check()
        page.locator('[data-route-save]').click()
        youtube=page.locator('.destination-platform[data-platform="youtube"]')
        assert youtube.locator('[data-route-method="browser"] [data-route-account="youtube-a"]').is_visible()
        youtube.locator('[data-route-method="api"] [data-route-account="youtube-api"]').check()
        assert youtube.locator('[data-route-method="browser"] [data-route-account]:checked').count()==0
        close_panel()
        page.locator('#custom-modal').get_by_role('button',name='Xác nhận').click()
        page.locator('.map-upload-overlay').wait_for(state='hidden')
        add_map_platform('facebook','Facebook')
        page.locator('[data-account-id="facebook"] .node-body button').evaluate('(n)=>n.click()')
        page.locator('[data-connection-mode="api"]').click()
        box.get_by_label('App ID').fill('1234567890');box.get_by_label('App secret').fill('a'*32)
        box.get_by_role('button',name='Lưu thông tin ứng dụng').click()
        box.get_by_label('User access token (từ Graph API Explorer)').fill('EAAB-short-lived-token')
        box.get_by_role('button',name='Lấy danh sách trang').click()
        assert box.locator('[data-api-page="222"]').is_disabled()
        audit_buttons(page,'api-facebook');page.locator('.map-upload-dialog').screenshot(path=str(OUT/'api-facebook.png'))
        box.locator('[data-api-page="111"]').click()
        page.locator('.workflow-account-card',has_text='Trang Bếp qua API').get_by_text('API chính thức').wait_for()
        assert box.locator('[data-api-page="111"]').count()==0 and box.locator('[data-api-page="222"]').count()==1  # More Pages stay connectable.
        assert api_secrets==['GOCSPX-test','a'*32]
        close_panel()
        add_map_platform('instagram','Instagram')
        audit(page,ROOT/'scratch/modal-surface-audit')
        assert not errors,errors
        context.close();browser.close();sys.exit(0)
    # Respond to app dialogs that used to be browser confirms/prompts in this journey.
    # The unsaved-edit guard is exercised explicitly below.
    dialog_autoresponse = """() => {
        new MutationObserver(() => {
            const modal = document.querySelector('#custom-modal.show');
            if (!modal || modal.querySelector('#modal-message').textContent.includes('Bỏ các thay đổi chưa lưu')) return;
            const input = modal.querySelector('#modal-input');
            if (input.style.display !== 'none') input.value = 'Bộ nơi đăng thử';
            setTimeout(() => {
                if (modal.classList.contains('show')) modal.querySelector('#modal-btn-ok').click();
            }, 0);
        }).observe(document.querySelector('#custom-modal'), {attributes:true, attributeFilter:['class']});
    }"""
    page.evaluate(dialog_autoresponse)
    context.add_init_script("document.addEventListener('DOMContentLoaded', " + dialog_autoresponse + ")")
    check_main_actions()
    # Preview-approved production journey. All data remains owned API/Native fixture data.
    canvas_corner();menu.get_by_role('menuitem',name='Tạo ô đăng',exact=True).click()
    page.wait_for_function("document.querySelectorAll('.uw-video-card').length===6")
    assert page.locator('.wizard-steps').count()==1
    assert '1. Video' in page.locator('.wizard-steps .active').inner_text()
    page.get_by_role('button',name='Chọn tất cả',exact=True).click()
    assert page.locator('[data-route-video]:checked').count()==6
    page.get_by_role('button',name='Bỏ chọn tất cả',exact=True).click()
    assert page.locator('[data-route-video]:checked').count()==0
    # The folder shortcut is native-only and rescans once when the user returns to the app.
    assert page.locator('[data-uw-open-folder]').count()==0
    page.evaluate("""() => {
        window.qaPreviousPywebview = window.pywebview;
        window.pywebview = {api: {...window.pywebview?.api, open_video_folder: async () => {
            window.folderOpens = (window.folderOpens || 0) + 1;
            return {success:true};
        }}};
    }""")
    page.locator('.wizard-steps button').nth(0).click()
    scans=len(library_reads);page.locator('[data-uw-open-folder]').click()
    page.wait_for_function('window.folderOpens===1')
    # Auto-sync instead of a refresh button: returning to the app rescans only when the folder changed.
    page.evaluate("window.dispatchEvent(new Event('focus'))");page.wait_for_timeout(300)
    assert len(library_reads)==scans,library_reads
    videos.append({'filename':'Copied in Explorer.mp4','script':''});drafts['Copied in Explorer.mp4']={'selected':False}
    page.evaluate("window.dispatchEvent(new Event('focus'))")
    page.wait_for_function("document.querySelectorAll('.uw-video-card').length===7")
    assert len(library_reads)==scans+1,library_reads
    videos.pop();drafts.pop('Copied in Explorer.mp4')
    page.evaluate("window.dispatchEvent(new Event('focus'))")
    page.wait_for_function("document.querySelectorAll('.uw-video-card').length===6")
    assert len(library_reads)==scans+2,library_reads
    # Time zones: the user's own zone by default and a full standard list for editing.
    zones=page.evaluate("(()=>{const s=AutoPostTimeZones.fill(document.createElement('select'));return {value:s.value,detected:AutoPostTimeZones.detect(),count:s.options.length,hcm:[...s.options].find(o=>o.value==='Asia/Ho_Chi_Minh')?.textContent,legacy:[...s.options].some(o=>o.value==='Asia/Saigon'),kept:AutoPostTimeZones.fill(document.createElement('select'),'Asia/Saigon').value}})()")
    assert zones['value']==zones['detected'] and zones['count']>300 and zones['hcm']=='(UTC+07:00) Asia/Ho Chi Minh' and not zones['legacy'] and zones['kept']=='Asia/Saigon',zones
    page.evaluate('window.pywebview = window.qaPreviousPywebview; delete window.qaPreviousPywebview')
    # Windows-style picking: plain, Shift, Ctrl, Ctrl+A, empty-space clear and marquee.
    video_cards=page.locator('.uw-video-card')
    def picked():return page.locator('[data-route-video]').evaluate_all('(n)=>n.flatMap((c,i)=>c.checked?[i]:[])')
    video_cards.nth(0).locator('.uw-thumb').click();assert picked()==[0]
    video_cards.nth(2).locator('.uw-thumb').click(modifiers=['Shift']);assert picked()==[0,1,2]
    video_cards.nth(1).locator('.uw-thumb').click(modifiers=['Control']);assert picked()==[0,2]
    video_cards.nth(3).locator('strong').click();assert picked()==[3]
    video_cards.nth(4).locator('[data-route-video]').check();assert picked()==[3,4]
    page.keyboard.press('Control+a');assert picked()==[0,1,2,3,4,5]
    first=video_cards.nth(0).bounding_box();second=video_cards.nth(1).bounding_box()
    gap=(first['x']+first['width']+second['x'])/2,first['y']+40
    page.mouse.click(*gap);assert picked()==[]
    page.mouse.move(first['x']+40,first['y']+50);page.mouse.down()
    page.mouse.move(second['x']+40,second['y']+60,steps=8)
    assert page.locator('.uw-marquee').count()==1 and picked()==[0,1]
    assert page.locator('[data-wizard-status]').inner_text().startswith('0 video')
    page.mouse.up();assert page.locator('.uw-marquee').count()==0 and picked()==[0,1]
    assert page.locator('[data-wizard-status]').inner_text().startswith('2 video')
    page.mouse.click(*gap);assert picked()==[]
    page.locator('[name=route_name]').fill('Series gia vị')
    page.locator('[data-route-video]').nth(0).check();page.locator('[data-route-video]').nth(1).check()
    page.locator('[data-route-save]').click()
    account_choices = page.locator('[data-route-account]')
    def account_geometry():
        return account_choices.evaluate_all('(inputs) => inputs.map(input => [input.offsetTop, input.offsetHeight, input.parentElement.offsetHeight])')
    initial_geometry = account_geometry()
    for key in ['youtube-a','youtube-b','tiktok-a']:page.locator(f'[data-route-account="{key}"]').check()
    assert account_geometry() == initial_geometry
    page.locator('[data-route-save]').click()
    def set_date(platform,value):
        inp=page.locator(f'input[name="start_{platform}"]');inp.fill(value);inp.dispatch_event('change')
    # Compact schedule: per-video rows stay closed until asked for, and one row fits each platform.
    assert page.locator('.exception-row').count()==0
    assert max(page.locator('.schedule-section').evaluate_all('(n)=>n.map(e=>e.getBoundingClientRect().height)'))<=110
    # A manually entered past time cannot replace the future schedule.
    original_start=page.locator('input[name="start_youtube"]').input_value()
    start_control=page.locator('input[name="start_youtube"]')
    assert start_control.evaluate("""input => input.min === window.AutoPostMinimumScheduleTime(
        input._autoPostTimeZone(), input._autoPostScheduleReference())""")
    start_control.locator('..').locator('.themed-datetime-trigger').click()
    picker=page.locator('.datetime-popover:not([hidden])')
    picker.locator('.datetime-today').click()
    assert picker.locator('.datetime-day:disabled').count()>0
    assert picker.locator('.datetime-apply').is_enabled()
    page.keyboard.press('Escape')
    set_date('youtube','2020-01-01T09:00')
    assert page.locator('input[name="start_youtube"]').input_value()==original_start
    # Crossing minute boundaries while editing must not move the minimum or invalidate the draft.
    editing_minimum = start_control.get_attribute('min')
    set_date('youtube', editing_minimum)
    page.evaluate("""() => {
        window.qaRealDateNow = Date.now;
        Date.now = () => window.qaRealDateNow() + 3 * 60_000;
    }""")
    page.locator('[data-uw-schedule-toggle="youtube"]').click()
    assert start_control.input_value() == start_control.get_attribute('min') == editing_minimum
    assert page.locator('.uw-schedule-past').count() == 0
    assert start_control.evaluate("input => input.value < window.AutoPostMinimumScheduleTime(input._autoPostTimeZone())")
    page.locator('[data-uw-schedule-toggle="youtube"]').click()
    page.evaluate('Date.now = window.qaRealDateNow')
    set_date('youtube','2026-12-10T09:00');set_date('tiktok','2026-12-11T17:30')
    assert page.locator('.uw-schedule-past').count()==0
    assert '10/12 09:00 → 11/12 09:00' in page.locator('.schedule-section[data-platform=youtube]').inner_text()
    page.locator('[data-route-save]').click();settled()
    try:
        page.locator('.map-upload-overlay').wait_for(state='hidden',timeout=5000)
    except Exception as error:
        raise AssertionError(
            page.locator('[data-wizard-status]').text_content(),
            page.locator('.target-editor > .workflow-message').text_content(),
            errors,
        ) from error
    route_id=batch_state[0]['route_groups'][0]['id']
    assert batch_state[0]['route_groups'][0]['name']=='Series gia vị'
    assert [r['account_id'] for r in saved_targets[files[0]]]==['youtube-a','youtube-b','tiktok-a']
    assert saved_targets[files[1]][0]['scheduled_for']=='2026-12-11T09:00'
    assert saved_targets[files[0]][2]['scheduled_for']=='2026-12-11T17:30'
    assert page.locator('.upload-map-source').count()==1
    assert page.locator('.upload-map-port').count()==12
    assert page.locator('.upload-map-port:visible').count()==3
    assert page.locator('.wire-label').first.evaluate('(n)=>getComputedStyle(n).opacity')=='0'
    assert page.locator('.upload-map-port').first.evaluate('(n)=>getComputedStyle(n).borderRadius')=='50%'
    assert page.locator('.platform-account-choice').count()==0
    assert page.locator('.publishing-shared-tools').is_hidden()
    # Rename leaves all per-video/platform schedules intact; cancel never writes.
    def edit_group(id=route_id):
        button=page.locator(f'[data-map-key="videos:{id}"] .node-body button')
        # Focus can pan a fitted map to keep the source node within its inset.
        # Finish that movement before dispatching the mouse click.
        button.focus()
        button.click()
    before=json.loads(json.dumps(saved_targets));writes=len(calls)
    asked=len(dialogs);edit_group();close_panel()
    assert len(dialogs)==asked  # Nothing changed: closes without asking.
    # Exit motion: the closed modal reads hidden at once, plays its exit, then is really hidden.
    assert page.evaluate("(n=>n.hidden&&n.hasAttribute('data-motion-leaving')&&n.inert)(document.querySelector('.map-upload-overlay'))")
    page.locator('.map-upload-overlay').wait_for(state='hidden',timeout=2000)
    assert page.evaluate("!document.querySelector('[data-motion-leaving]')")
    edit_group();page.locator('[name=route_name]').fill('Không lưu')
    browser_dialogs_before=len(dialogs)
    close_panel()
    discard=page.locator('#custom-modal')
    discard.get_by_text('Bỏ các thay đổi chưa lưu của ô đăng?').wait_for()
    discard.get_by_role('button',name='Xác nhận').click()
    page.locator('.map-upload-overlay').wait_for(state='hidden')
    assert saved_targets==before and len(dialogs)==browser_dialogs_before
    edit_group();page.locator('[name=route_name]').fill('Series gia vị đã sửa')
    assert page.locator('[data-route-save]').inner_text()=='Lưu ô đăng' and page.locator('[data-route-next]').inner_text()=='Tiếp: Chọn tài khoản'
    page.locator('[data-route-save]').click();settled();page.locator('.map-upload-overlay').wait_for(state='hidden')
    assert saved_targets==before and batch_state[0]['route_groups'][0]['name']=='Series gia vị đã sửa'
    # Adding a video creates posts with unseen times: the main button leads to the schedule step first.
    edit_group();page.locator('[data-route-video]:not(:checked)').first.check()
    assert page.locator('[data-route-save]').inner_text()=='Tiếp: Kiểm tra lịch' and page.locator('[data-route-next]').count()==0
    assert 'lượt đăng mới' in page.locator('[data-wizard-status]').inner_text()
    page.locator('[data-route-save]').click()
    assert '3. Lịch đăng' in page.locator('.wizard-steps .active').inner_text() and page.locator('[data-route-save]').inner_text()=='Lưu ô đăng'
    page.get_by_role('button',name='Hủy',exact=True).click()
    discard.get_by_role('button',name='Xác nhận').click()
    page.locator('.map-upload-overlay').wait_for(state='hidden');assert saved_targets==before
    # Help: map controls, per-platform schedule limits from the server, posting pace. Escape closes it.
    help_button=page.locator('[aria-controls=map-help-panel]')
    help_button.click();page.wait_for_function("document.querySelectorAll('#map-help-panel tbody tr').length===3")
    panel=page.locator('#map-help-panel')
    assert guides and 'Facebook / Instagram' in panel.inner_text() and '30/11/2028' in panel.inner_text() and 'TikTok 4' in panel.inner_text()
    assert help_button.get_attribute('aria-expanded')=='true'
    panel.screenshot(path=str(OUT/'map-help.png'))
    panel.locator('table').click();page.keyboard.press('Escape')
    assert panel.is_hidden() and help_button.get_attribute('aria-expanded')=='false'
    # Context activation reveals unused ports. Both mouse buttons can cancel.
    source_card=page.locator(f'[data-map-key="videos:{route_id}"]')
    def pick_wire():
        source_card.locator('.node-title').click(button='right')
        menu.get_by_role('menuitem',name='Nối dây',exact=True).click()
        assert page.locator('.upload-map-port:visible').count()==12
    before_calls=len(calls)
    pick_wire();canvas_corner();menu.wait_for(state='hidden',timeout=2000);assert page.locator('.is-draft').count()==0  # Menus play a short exit motion.
    pick_wire();canvas_corner('left');assert page.locator('.is-draft').count()==0
    assert len(calls)==before_calls and page.locator('.upload-map-port:visible').count()==3
    pick_wire()
    source=source_card.locator('[data-port-side=bottom]')
    target=page.locator('[data-map-key="account:youtube"] [data-port-side=top]')
    source.click();target.click()
    page.locator('.map-upload-overlay').wait_for(state='visible')
    assert '2. Tài khoản' in page.locator('.wizard-steps .active').inner_text()
    assert page.locator('.destination-platform').evaluate_all('(nodes) => nodes.map(node => node.dataset.platform)') == ['youtube']
    page.locator('[data-route-save]').click();page.locator('[data-route-save]').click();settled()
    assert batch_state[0]['map_edges'][0]['source_side']=='bottom' and batch_state[0]['map_edges'][0]['target_side']=='top'
    pick_wire()
    source_card.locator('[data-port-side=left]').click()
    page.locator('[data-map-key="account:tiktok"] [data-port-side=bottom]').click()
    assert '3. Lịch đăng' in page.locator('.wizard-steps .active').inner_text()
    assert page.locator('input[name="start_tiktok"]').count()==1
    page.get_by_role('button',name='Hủy',exact=True).click()
    page.locator('.map-upload-overlay').wait_for(state='hidden')
    page.locator('[data-upload-view=list]').click()
    assert page.locator('[data-upload-group]').count()==1
    page.locator('.publishing-list-view').screenshot(path=str(OUT/'parity-list-desktop.png'))
    before=json.loads(json.dumps(saved_targets));page.locator('[data-upload-view=map]').click();assert saved_targets==before
    page.locator('.upload-flow').screenshot(path=str(OUT/'parity-map-desktop.png'))
    page.screenshot(path=str(OUT/'parity-shell-desktop.png'))
    page.reload();page.wait_for_function("document.querySelectorAll('.upload-map-source').length===1")
    assert page.evaluate("AutoPostPublishingWorkflow.snapshot().batch.route_groups[0].id")==route_id
    assert batch_state[0]['map_edges'][0]['target_side']=='top'
    assert set(batch_state[0]['map_platforms'])=={'youtube','tiktok'}
    # Native/custom controls in all three steps, fixed dimensions and both themes.
    for theme in ['dark','light']:
        page.evaluate('theme=>document.documentElement.dataset.theme=theme',theme)
        for width,height in [(1440,1000),(768,1000),(390,844),(320,720)]:
            page.set_viewport_size({'width':width,'height':height})
            page.locator('[aria-label="Vừa khung"]').click();edit_group()
            dims=[]
            for step in range(3):
                dims.append(frame(page,'.map-upload-dialog'));audit_buttons(page,'parity-'+theme)
                page.locator('.map-upload-dialog').screenshot(path=str(OUT/f'parity-wizard-{step}-{theme}-{width}.png'))
                if step<2:page.locator('[data-route-next]').click()
            assert len(set(dims))==1
            date=page.locator('input[name=start_youtube]').locator('..').locator('.themed-datetime-trigger')
            date.click();frame(page,'.datetime-popover:not([hidden])');page.keyboard.press('Escape');assert page.locator('.map-upload-overlay').is_visible()
            close_panel();assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            page.locator('[data-upload-view=list]').click();assert page.locator('[data-upload-group]').count()==1
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            page.locator('[data-upload-view=map]').click()
    page.set_viewport_size({'width':1440,'height':1000});page.evaluate("document.documentElement.dataset.theme='dark'")
    # Staged schedules cannot escape on failed persistence; posting remains blocked until retry succeeds.
    edit_group();page.locator('[data-route-next]').click();page.locator('[data-route-next]').click();set_date('youtube','2026-12-20T08:00');batch_fault['save']=True
    page.locator('[data-route-save]').click();settled()
    assert page.locator('.map-upload-overlay').is_visible()
    assert page.evaluate('AutoPostPublishingWorkflow.snapshot().batch.save_failed')
    assert starts==[]
    batch_fault['save']=False;page.locator('[data-route-save]').click();settled();page.wait_for_function("document.querySelector('.map-upload-overlay').hidden")
    # Independent custom exception is preserved when group is reopened and renamed.
    edit_group();page.locator('[data-route-next]').click();page.locator('[data-route-next]').click()
    section=page.locator('.schedule-section[data-platform=youtube]');section.locator('[data-uw-schedule-toggle]').click()
    assert page.locator('.uw-exception-list').count()==1 and page.locator('.uw-schedule-accounts button').count()==2
    section.locator('.uw-schedule-accounts button').last.click()
    assert section.locator('.uw-schedule-accounts button').last.get_attribute('aria-pressed')=='true'
    date=section.locator('.exception-account').last.locator('input[type=datetime-local]').last
    date.fill('2026-12-28T19:30');date.dispatch_event('change');page.locator('[data-route-save]').click();settled()
    before=json.loads(json.dumps(saved_targets));edit_group();page.locator('[name=route_name]').fill('Tên mới giữ ngoại lệ');page.locator('[data-route-save]').click();settled();page.locator('.map-upload-overlay').wait_for(state='hidden');assert saved_targets==before
    page.locator('[data-account-id="youtube"] .node-body button').evaluate('(n)=>n.click()')
    card=page.locator('#workflow-account-youtube-b')
    card.get_by_role('button',name='Tắt đăng').click()
    card.get_by_role('button',name='Bật đăng').wait_for()
    close_panel()
    page.locator('[data-workflow-preview]').click();settled()
    paused_preview=preview_payloads[-1]
    assert all(target['account_id']!='youtube-b' for video in paused_preview['videos'] for target in video['targets'])
    assert saved_targets==before
    page.locator('[data-account-id="youtube"] .node-body button').evaluate('(n)=>n.click()')
    card.get_by_role('button',name='Bật đăng').click()
    card.get_by_role('button',name='Tắt đăng').wait_for()
    close_panel()
    # Actual posting contracts remain unchanged; only mock start/status commands run.
    page.locator('[data-workflow-preview]').click();settled()
    page.locator('[data-review-acknowledge]').click();settled()
    # Content approval gates the start button; the low-score video needs its own confirmation.
    review=page.locator('[data-content-review]');review.wait_for()
    assert page.locator('#btn-start-batch').is_disabled()
    assert review.locator('[data-review-state=pending]').count()>=1
    review.screenshot(path=str(OUT/'content-review.png'))
    low=review.locator('[data-review-low]')
    # Copied-from-script output is labelled and needs the same explicit confirmation.
    assert 'Chép kịch bản' in review.locator('li').first.inner_text() and 'chép nguyên kịch bản' in review.locator('.batch-content-review-low').first.inner_text()
    if review.locator('li').count()>1:
        review.locator('[data-review-approve]').click();settled()
        page.wait_for_function("document.querySelectorAll('[data-content-review] li[data-review-state=approved]').length>=1")
        assert approvals[-1]['confirm_low']==[] and page.locator('#btn-start-batch').is_disabled()
        low=page.locator('[data-content-review] [data-review-low]')
    low.check();page.locator('[data-review-approve]').click();settled()
    page.wait_for_function("!document.querySelector('[data-review-approve]') && document.querySelectorAll('[data-content-review] li[data-review-state=pending]').length===0")
    assert approvals[-1]['confirm_low'] and approvals[-1]['videos'][0]['script'] is not None
    # Posting pace: warnings only (no account over its daily cap), so Start is not blocked by it.
    pace=page.locator('[data-pace]')
    assert pace.get_attribute('data-state')=='warning' and pace.locator('[data-pace-kind=duplicate] li').count()==1
    assert 'Lô này mất khoảng 18 phút' in pace.inner_text() and pace.locator('[data-pace-kind=late] li').count()==1
    pace.screenshot(path=str(OUT/'posting-pace.png'))
    # Real posting stays off until the user turns it on (confirm dialog is accepted by the page handler).
    switch=page.locator('[data-live-switch]')
    assert switch.get_attribute('data-state')=='off' and page.locator('#btn-start-batch').is_disabled()
    switch.screenshot(path=str(OUT/'live-switch-off.png'))
    page.locator('[data-live-toggle]').click();settled()
    try:
        page.wait_for_function("document.querySelector('[data-live-switch]')?.dataset.state==='on'",timeout=10000)
    except Exception as error:
        raise AssertionError(errors,live_sets,page.locator('#custom-modal').inner_text(),
                             page.locator('.target-editor > .workflow-message').inner_text()) from error
    assert live_sets==[{'enabled':True,'confirm':True}]
    page.wait_for_function("!document.getElementById('btn-start-batch').disabled")
    page.locator('#btn-start-batch').click();settled()
    page.wait_for_function("document.querySelector('.target-editor .workflow-message').textContent.includes('Mock response lost')")
    page.locator('#btn-start-batch').click();settled()
    assert len(starts)==2 and starts[0]['request_id']==starts[1]['request_id']
    page.wait_for_function("document.querySelector('[data-flow-retry]').hidden===false")
    assert page.locator('.run-progress').count()==1
    page.locator('[data-flow-retry]').click();page.locator('[data-workflow-preview]').click();settled()
    assert '1 video' in page.locator('[data-batch-total]').inner_text()
    close_panel()
    # Owner/role clearing still closes modals and removes owned labels.
    edit_group();page.evaluate("document.dispatchEvent(new CustomEvent('autopost-identity',{detail:{id:'staff',role:'SUPPORT'}}))")
    page.locator('.map-upload-overlay').wait_for(state='hidden',timeout=2000);assert page.locator('[data-upload-group]').count()==0
    page.evaluate("document.dispatchEvent(new CustomEvent('autopost-identity',{detail:{id:'user',role:'USER'}}))")
    page.wait_for_function("AutoPostPublishingWorkflow.snapshot().accounts.length===4")
    # Load a batch saved by the old form, with one inherited row and one custom row.
    common={'account_id':'youtube-a','post_type':'youtube_shorts','scheduled_for':'2026-12-10T09:00','timezone':'Asia/Ho_Chi_Minh','compatibility_acknowledged':False}
    custom={**common,'post_type':'youtube_video','scheduled_for':'2026-12-13T18:00','timezone':'Asia/Tokyo'}
    batch_state[0]={'targets':[common],'spacing':0,'start_at':common['scheduled_for'],'timezone':common['timezone'],'overrides':[files[1]],'route_groups':[]}
    saved_targets.clear();saved_targets[files[1]]=[custom]
    for i,file in enumerate(files):drafts[file]['selected']=i<2
    page.reload()
    page.locator('[data-map-key="videos:batch"] .node-body button').wait_for()
    check_main_actions()
    page.locator('[data-upload-view=list]').click();check_main_actions()
    page.locator('[data-upload-group="batch"] .publishing-group-columns .btn').first.click()
    page.locator('[data-route-next]').click();page.locator('[data-route-next]').click()
    legacy_section=page.locator('.schedule-section[data-platform=youtube]')
    assert legacy_section.locator('input[name=start_youtube]').input_value()==common['scheduled_for']
    dates=legacy_section.locator('.exception-row input[type=datetime-local]')
    assert [dates.nth(i).input_value() for i in range(2)]==[common['scheduled_for'],custom['scheduled_for']]
    options=legacy_section.locator('.uw-target-options').last
    options.locator('summary').click()
    assert options.locator('select').first.input_value()=='youtube_video'
    options.locator('select').last.locator('option').nth(300).wait_for(state='attached')  # Built when the row opens.
    assert options.locator('select').last.input_value()=='Asia/Tokyo'
    assert files[0] not in saved_targets
    page.locator('[data-route-save]').click();settled()
    page.locator('.map-upload-overlay').wait_for(state='hidden')
    assert saved_targets[files[0]]==[common] and saved_targets[files[1]]==[custom]
    check_main_actions()
    page.locator('[data-upload-view=map]').click()
    page.get_by_role('button',name='Sắp xếp',exact=True).click()
    def edge_menu():
        hit=page.locator('.wire-hit').first
        point=hit.evaluate('''path=>{
            const p=path.getPointAtLength(path.getTotalLength()/2).matrixTransform(path.getScreenCTM());
            return [p.x,p.y];
        }''')
        page.mouse.click(*point,button='right')
    edge_menu();menu.get_by_role('menuitem',name='Chỉnh sửa kết nối').click()
    assert page.locator('.map-upload-overlay').is_visible()
    assert page.locator('.map-upload-dialog').evaluate('(n)=>getComputedStyle(n).animationName')=='app-dialog-zoom-in'
    close_panel()
    edge_menu();menu.get_by_role('menuitem',name='Xóa dây').click();close_panel()
    assert saved_targets[files[0]]==[common] and saved_targets[files[1]]==[custom]
    edge_menu();menu.get_by_role('menuitem',name='Xóa dây').click()
    assert page.locator('[data-route-save]').inner_text()=='Lưu và xóa dây'
    page.locator('[data-route-save]').click();settled();page.locator('.map-upload-overlay').wait_for(state='hidden')
    assert saved_targets[files[0]]==[] and saved_targets[files[1]]==[]
    assert page.locator('.upload-map-source').count()==1 and page.locator('.map-wire').count()==0
    assert batch_state[0]['route_groups'][0]['files']==files[:2]
    # Cutting the last wire keeps the platform card on the map (removing a card is a separate action).
    assert page.locator('[data-map-key="account:youtube"]').count()==1 and batch_state[0]['map_platforms']==['youtube'],batch_state[0].get('map_platforms')
    add_map_platform('instagram','Instagram')
    page.locator('[data-map-key="account:instagram"] .node-head strong').click(button='right')
    menu.get_by_role('menuitem',name='Xóa ô nền tảng').click();settled()
    assert page.locator('[data-map-key="account:instagram"]').count()==0
    canvas_corner();menu.get_by_role('menuitem',name='Tạo ô đăng',exact=True).click()
    # A new route lists only videos no other route owns; the two in the first route are hidden.
    assert page.locator('.uw-video-card').count()==4 and '2 video đã thuộc ô khác' in page.locator('.uw-library-heading').inner_text()
    assert not set(page.locator('[data-route-video]').evaluate_all('(n)=>n.map(c=>c.dataset.routeVideo)'))&set(files[:2])
    page.get_by_role('button',name='Chọn tất cả',exact=True).click()
    assert page.locator('[data-route-video]:checked').count()==4
    page.locator('[data-route-save]').click()
    assert page.locator('[data-route-save]').inner_text()=='Lưu ô chưa nối'
    page.locator('[data-route-save]').click();settled();page.locator('.map-upload-overlay').wait_for(state='hidden')
    assert page.locator('.upload-map-source').count()==2 and page.locator('.map-wire').count()==0
    before_previews=calls.count('preview')
    page.locator('[data-workflow-preview]').click();settled()
    assert calls.count('preview')==before_previews
    assert page.locator('.target-editor > .workflow-message').get_attribute('data-error')=='true'
    # Publishing statistics load when the activity page opens (no refresh button).
    assert not stats_reads
    page.locator('#activity-tab').click()
    stats=page.locator('#publish-stats');stats.locator('.publish-stats-tile').first.wait_for()
    assert stats_reads and stats.locator('.publish-stats-tile').count()==6
    assert '83,3%' in stats.inner_text() and 'API chính thức' in stats.inner_text() and 'Tự động hóa trình duyệt' in stats.inner_text()
    assert stats.locator('.publish-stats-bar').count()==7 and stats.locator('.publish-stats-table tbody tr').count()==5
    stats.locator('.publish-stats-bar').nth(3).hover()
    assert stats.locator('.publish-stats-tip').is_visible() and '5 lượt' in stats.locator('.publish-stats-tip').inner_text()
    assert stats.evaluate('node=>node.scrollWidth<=node.clientWidth')
    stats.screenshot(path=str(OUT/'publish-stats.png'))
    page.set_viewport_size({'width':390,'height':844});page.wait_for_timeout(100)
    assert page.evaluate('document.documentElement.scrollWidth<=document.documentElement.clientWidth')
    stats.screenshot(path=str(OUT/'publish-stats-390.png'))
    page.set_viewport_size({'width':1440,'height':1000})
    assert not errors,errors
    context.close();browser.close()
    assert not dialogs, dialogs
print('PASS production Map: right-click menus, explicit platform cards, on-demand ports, mouse cancellation, saved/removed wires, drafts and select-all, legacy schedules, modal zoom, List/Map, retry and roles; mock APIs only')
