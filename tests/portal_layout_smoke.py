"""Manual visual audit of role/account pages; all APIs intercepted, no mutations."""
import sys
import mimetypes
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlparse
from jinja2 import Environment, FileSystemLoader, select_autoescape
from playwright.sync_api import sync_playwright
from ui_layout_assertions import audit_buttons

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'scratch/ui-layout-qa'
OUT.mkdir(parents=True,exist_ok=True)
templates=Environment(loader=FileSystemLoader(str(ROOT/'web')),autoescape=select_autoescape(['html']))
errors=[]
pages=[('login.html','/login','USER'),('support_user.html','/support','USER'),
       ('support_staff.html','/staff/support','SUPPORT'),('support_staff.html','/admin/support','ADMIN'),
       ('technical.html','/staff/technical','TECHNICIAN'),('admin.html','/admin','ADMIN')]

with sync_playwright() as pw:
    browser=pw.chromium.launch(channel='chrome',headless=True,args=['--disable-gpu'])
    for width,height in [(1440,1000),(900,700),(390,844),(320,720)]:
        for filename,path,role in pages:
            user={'id':'qa-user','full_name':'QA account','email':'qa@example.test','role':role,'is_active':True}
            ticket={'id':'qa-ticket','subject':'Yêu cầu kiểm thử bố cục giao diện', 'status':'OPEN','category':'TECHNICAL',
                    'priority':'NORMAL','created_by':user,'assigned_to':None,'updated_at':'2026-10-23T00:00:00',
                    'escalated_to_role':None,'messages':[]}
            html=templates.get_template(filename).render(principal=SimpleNamespace(full_name='QA account',email='qa@example.test',role_name=role),guest_tool_access=True,auth_enforced=False)
            def fulfill(route):
                request=route.request
                target=urlparse(request.url)
                if target.hostname!='portal.test': return route.abort()
                if target.path==path: return route.fulfill(body=html,content_type='text/html')
                if target.path.startswith('/static/'):
                    file=ROOT/'web'/target.path.removeprefix('/static/')
                    assert file.resolve().is_relative_to((ROOT/'web').resolve())
                    return route.fulfill(body=file.read_bytes(),content_type=mimetypes.guess_type(file)[0] or 'application/octet-stream') if file.is_file() else route.fulfill(status=404,body='')
                assert request.method=='GET', 'No account/support mutation allowed in layout QA'
                data={'success':True}
                if target.path=='/api/auth/session': data.update(authenticated=True,user=user)
                elif target.path=='/api/auth/users': data['users']=[user]
                elif target.path=='/api/auth/roles': data['roles']=[{'name':name} for name in ['ADMIN','SUPPORT','USER']]
                elif target.path=='/api/support/tickets': data['items']=[ticket]
                elif target.path=='/api/support/tickets/qa-ticket': data['ticket']=ticket
                elif target.path=='/api/support/staff': data['items']=[user]
                return route.fulfill(json=data)
            context=browser.new_context(viewport={'width':width,'height':height})
            context.route('**/*',fulfill)
            page=context.new_page();page.on('pageerror',lambda error:errors.append(str(error)))
            if '--light' in sys.argv: page.add_init_script("document.addEventListener('DOMContentLoaded',()=>document.documentElement.dataset.theme='light')")
            page.goto('http://portal.test'+path)
            if filename=='admin.html': page.locator('.admin-save-role').wait_for()
            elif filename!='login.html': page.locator('.ticket-card').wait_for()
            audit_buttons(page,filename+'-'+role)
            if filename=='login.html':
                page.locator('#tab-register').click()
                audit_buttons(page,'register')
            assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth'), (filename,width,'page overflow')
            page.screenshot(path=str(OUT/f'{filename[:-5]}-{role}-{width}.png'))
            context.close()
    browser.close()
assert not errors,errors
print('Portal layout PASS: login/register, user support, staff/developer support, technical and admin at 1440/900/390/320px; no wrapped/clipped actions or page overflow; no API mutations')
