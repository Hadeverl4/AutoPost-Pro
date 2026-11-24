"""Source UI playground. Loopback only; memory-only mock services, never imports app workers."""
import json
import mimetypes
import uuid
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

WEB = Path(__file__).resolve().parents[1] / 'web'
PREVIEW = Path(__file__).resolve().parent / 'preview_assets'
FILES = ['Video giới thiệu sản phẩm.mp4', 'Mẹo sử dụng hằng ngày.mp4', 'Video riêng cho Facebook.mp4']
ACCOUNTS = [dict(id=key, name=name, detected_name=name, platform=platform,
                 session_status='user_confirmed', enabled=True)
            for key, name, platform in [('yt-a', 'Góc sáng tạo', 'youtube'),
                                        ('yt-b', 'Chuyện mỗi ngày', 'youtube'),
                                        ('fb-a', 'Góc sáng tạo · Facebook', 'facebook'),
                                        ('tt-a', 'Góc sáng tạo · TikTok', 'tiktok')]]
START = (datetime.now() + timedelta(days=1)).strftime('%Y-%m-%dT09:00')
SETTINGS = dict(targets=[dict(account_id='yt-a', post_type='youtube_shorts', scheduled_for=START, timezone='Asia/Ho_Chi_Minh')],
                spacing=1, overrides=[], route_groups=[], start_at=START, timezone='Asia/Ho_Chi_Minh')
TARGETS, GROUPS, JOBS = {}, [], {}
DRAFTS = {name: dict(selected=True, script='Nội dung mẫu để xem và chỉnh sửa giao diện.',
                    yt_title=name[:-4], yt_desc='Mô tả mẫu cho YouTube.', tt_desc='Mô tả mẫu cho TikTok.',
                    fb_desc='Mô tả mẫu cho Facebook.', platforms=['youtube','tiktok','meta','x','threads']) for name in FILES}


def workspace(action, payload):
    global SETTINGS
    if action == 'accounts': return dict(items=ACCOUNTS)
    if action == 'groups': return dict(groups=GROUPS)
    if action == 'batch_settings': return dict(settings=SETTINGS)
    if action == 'save_batch_settings': SETTINGS=payload; return dict(settings=SETTINGS)
    if action == 'draft_targets': return dict(drafts=TARGETS)
    if action == 'save_targets': TARGETS[payload['filename']]=payload['targets']; return dict(drafts=TARGETS)
    if action == 'jobs': return dict(jobs=list(JOBS.values()))
    if action == 'add_account':
        key=str(uuid.uuid4()); ACCOUNTS.append(dict(id=key, name='Chưa đăng nhập', platform=payload['platform'], enabled=True, session_status='unverified'))
        return dict(items=ACCOUNTS, created_id=key)
    if action == 'login_account':
        item=next(x for x in ACCOUNTS if x['id']==payload['id'])
        item.update(name='Kênh mẫu '+item['platform'], detected_name='Kênh mẫu '+item['platform'], session_status='user_confirmed')
        return dict(items=ACCOUNTS, message='Preview: đã mô phỏng nhận diện và lưu tài khoản.')
    if action == 'delete_account':
        ACCOUNTS[:]=[x for x in ACCOUNTS if x['id']!=payload['id']]
        for rows in TARGETS.values(): rows[:]=[x for x in rows if x['account_id']!=payload['id']]
        SETTINGS['targets']=[x for x in SETTINGS.get('targets',[]) if x['account_id']!=payload['id']]
        for group in GROUPS: group['account_ids']=[key for key in group['account_ids'] if key!=payload['id']]
        return dict(items=ACCOUNTS, drafts=TARGETS, settings=SETTINGS, groups=GROUPS)
    if action == 'save_group':
        group=next((x for x in GROUPS if x['id']==payload.get('id')),None)
        if group is None: group=dict(id=str(uuid.uuid4())); GROUPS.append(group)
        group.update(name=payload['name'], account_ids=payload['account_ids']); return dict(groups=GROUPS)
    if action == 'delete_group': GROUPS[:]=[x for x in GROUPS if x['id']!=payload['id']]; return dict(groups=GROUPS)
    if action == 'inspect': return dict(metadata=dict(status='ready', width=1080, height=1920, duration_seconds=45, orientation='vertical', codec='h264'), compatibility={})
    if action == 'preview':
        return dict(targets=[dict(row, filename=video['filename'], platform=account['platform'], account_name=account['name'], compatibility=dict(status='passed', issues=[]))
                             for video in payload['videos'] for row in video['targets']
                             for account in ACCOUNTS if account['id']==row['account_id']])
    if action == 'start':
        job=dict(id=payload['request_id'], status='completed', targets=[]); JOBS[job['id']]=job
        return dict(job=job, message='Preview: không đăng bài thật.')
    if action == 'status': return dict(job=JOBS[payload['id']])
    raise ValueError('Preview không hỗ trợ thao tác này.')


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args): pass

    def do_GET(self): self.respond()
    def do_POST(self): self.respond()

    def respond(self):
        path=unquote(urlsplit(self.path).path)
        try:
            if path=='/' or path.startswith('/preview/'):
                file=(PREVIEW / ('index.html' if path=='/' else path[len('/preview/'):])).resolve()
                if not file.is_relative_to(PREVIEW.resolve()) or not file.is_file(): return self.send_error(404)
                return self.send(file.read_bytes(), mimetypes.guess_type(file)[0] or 'application/octet-stream')
            if path=='/classic' or path.startswith('/static/'):
                file=(WEB / ('index.html' if path=='/classic' else path[len('/static/'):])).resolve()
                if not file.is_relative_to(WEB.resolve()) or not file.is_file(): return self.send_error(404)
                body=file.read_bytes()
                if path=='/classic':
                    bootstrap=b'''<script>addEventListener('load',()=>{let timer=setInterval(()=>{const scan=document.querySelector('#btn-scan');if(scan&&window.AutoPostPublishingWorkflow){clearInterval(timer);scan.click();}},150);});</script>'''
                    body=body.replace(b'</body>',bootstrap+b'</body>')
                return self.send(body, mimetypes.guess_type(file)[0] or 'application/octet-stream')
            length=int(self.headers.get('Content-Length',0))
            if length>2_000_000: return self.send_error(413)
            payload=json.loads(self.rfile.read(length)) if length else {}
            data=dict(success=True)
            if path=='/api/workspace/command': data.update(workspace(payload['action'],payload.get('payload',{})))
            elif path=='/api/videos': data.update(videos=[dict(filename=x,script=DRAFTS[x]['script']) for x in FILES], drafts=DRAFTS)
            elif path=='/api/videos/draft': DRAFTS[payload['filename']].update(payload.get('fields',{}))
            elif path=='/api/runtime-info': data.update(app_version='SOURCE PREVIEW', launch_mode='native_full', pid=1, runtime_started_at='preview', runtime_token='preview')
            elif path in ('/api/auth/me','/api/auth/session'): data.update(authenticated=False,user=None)
            elif path=='/api/profile-names': data={}
            elif path.startswith('/api/profile-platform-settings'): data.update(platforms=['youtube','tiktok','meta','x','threads'],meta_targets=['facebook','instagram'])
            elif path=='/api/activity-log': data['events']=[dict(id=1,time=datetime.now().isoformat(),level='info',category='system',message='Preview giao diện: dữ liệu mẫu, không đăng bài thật.')]
            elif path=='/api/batch-status': data.update(status='idle',videos=[])
            elif path=='/api/schedule-policy': data['policy']={}
            elif path=='/api/prompt-library': data.update(library=[],profiles={})
            elif path=='/api/ai-settings': data.update(model='Preview',configured=False)
            elif path=='/api/local-stt/gpu-settings': data['gpu']={}
            elif path=='/api/local-stt/adapters': data['adapters']=[]
            else: return self.send(json.dumps(dict(success=False,error='Chỉ xem trước giao diện; thao tác này chưa được mô phỏng.')).encode(), 'application/json', 400)
            self.send(json.dumps(data,ensure_ascii=False).encode(), 'application/json')
        except ConnectionError:
            pass  # Browser navigation may cancel a response; keep preview available.
        except (ValueError, KeyError, TypeError) as error:
            self.send(json.dumps(dict(success=False,error=str(error))).encode(), 'application/json',400)

    def send(self, body, mime, status=200):
        self.send_response(status); self.send_header('Content-Type',mime+'; charset=utf-8')
        self.send_header('Cache-Control','no-store'); self.send_header('Content-Length',str(len(body)))
        self.end_headers(); self.wfile.write(body)


class PreviewServer(ThreadingHTTPServer):
    allow_reuse_address = False  # Avoid duplicate loopback listeners on Windows.


if __name__=='__main__':
    print('Source UI preview: http://127.0.0.1:8765 — mock services only; Ctrl+C to stop.',flush=True)
    PreviewServer(('127.0.0.1',8765), Handler).serve_forever()
