"""Legacy Local USER/SUPPORT/ADMIN/TECHNICIAN portal layout smoke using real HTML/CSS.

Staging-only QA: mocked JSON, no account modifications or tickets created.
"""
import json
import mimetypes
import sys
from pathlib import Path
from urllib.parse import urlparse
from jinja2 import Environment
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
OUT = ROOT / "scratch" / "ui-legacy-role-audit"
OUT.mkdir(parents=True,exist_ok=True)
if hasattr(sys.stdout, "reconfigure"): sys.stdout.reconfigure(encoding="utf-8",errors="backslashreplace")

CASES = (
    ("support_user.html","USER"),
    ("support_staff.html","SUPPORT"),
    ("admin.html","ADMIN"),
    ("technical.html","TECHNICIAN"),
)
UUID = "00000000-0000-0000-0000-000000000001"


def main():
    results = []
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='chrome',headless=True,args=['--disable-gpu'])
        try:
            for filename,role in CASES:
                principal={'id':UUID,'email':'qa@qa.invalid','full_name':'QA User','role_name':role}
                html=Environment(autoescape=True).from_string(
                    (WEB/filename).read_text(encoding='utf-8')).render(principal=principal)
                for width,height in ((320,700),(390,844),(768,900),(1280,800)):
                    page=browser.new_page(viewport={'width':width,'height':height})
                    errors=[]
                    page.on('pageerror',lambda x:errors.append(str(x)))
                    def respond(route):
                        url=urlparse(route.request.url)
                        if url.hostname!='ui-qa.invalid': return route.abort()
                        path=url.path
                        if path=='/':return route.fulfill(body=html,content_type='text/html; charset=utf-8')
                        if path.startswith('/static/'):
                            f=(WEB/path.removeprefix('/static/')).resolve()
                            if not f.is_relative_to(WEB.resolve()) or not f.is_file():
                                return route.fulfill(status=404,body='')
                            return route.fulfill(body=f.read_bytes(),content_type=mimetypes.guess_type(f)[0] or 'application/octet-stream')
                        if path=='/api/auth/session':
                            return route.fulfill(json={'success':True,'authenticated':True,'user':{
                                'id':UUID,'role':role,'email':'qa@qa.invalid','full_name':'QA User'}})
                        if path=='/api/auth/users':
                            return route.fulfill(json={'success':True,'users':[{
                                'id':UUID,'email':'qa@qa.invalid','full_name':'QA User',
                                'role':'ADMIN','is_active':True}]})
                        if path=='/api/auth/roles':
                            return route.fulfill(json={'success':True,'roles':[{'name':r} for r in ('ADMIN','SUPPORT','USER')]})
                        if path=='/api/support/tickets':
                            return route.fulfill(json={'success':True,'items':[{
                                'id':UUID,'subject':'Mock customer ticket','status':'OPEN',
                                'category':'GENERAL_HELP','priority':'NORMAL','updated_at':'2026-10-30T09:00:00Z',
                                'created_by':{'id':UUID,'email':'qa@qa.invalid'},'assigned_to':None}]})
                        if path=='/api/support/staff':
                            return route.fulfill(json={'success':True,'items':[]})
                        if path.startswith('/api/support/tickets/'):
                            return route.fulfill(json={'success':True,'ticket':{
                                'id':UUID,'subject':'Mock customer ticket','status':'OPEN',
                                'category':'GENERAL_HELP','priority':'NORMAL',
                                'created_by':{'id':UUID,'email':'qa@qa.invalid'},'assigned_to':None,
                                'messages':[{'id':UUID,'sender':{'id':UUID,'email':'qa@qa.invalid','role':'USER'},
                                    'body':'Example support message','visibility':'CUSTOMER'}],
                                'diagnostic_context':{'schema':'qa.v1'}}})
                        if path.startswith('/api/'):
                            if route.request.method!='GET':return route.fulfill(status=403,json={'error':'No writes in QA'})
                            return route.fulfill(json={'success':True})
                        return route.fulfill(status=404,body='')
                    page.route('**/*',respond)
                    page.goto('http://ui-qa.invalid/',wait_until='load')
                    page.wait_for_timeout(250)
                    try:
                        page.locator('#ticket-list .ticket-card').first.wait_for(timeout=2000)
                        if role!='ADMIN':page.locator('#ticket-list .ticket-card').first.click(timeout=2000)
                    except Exception: pass
                    measure=page.evaluate("""() => ({
                        viewport:document.documentElement.clientWidth,
                        scrollWidth:document.documentElement.scrollWidth,
                        clickableOverflow:[...document.querySelectorAll('button,a,input,select,textarea')]
                            .filter(x=>{
                                if (!x.getClientRects().length) return false;
                                const r=x.getBoundingClientRect();
                                return r.left<-4 || r.right>window.innerWidth+4;
                            }).slice(0,12).map(x=>({id:x.id||x.textContent.trim().slice(0,28),
                                x:Math.round(x.getBoundingClientRect().x),right:Math.round(x.getBoundingClientRect().right)}))
                    })""")
                    if width in (320,1280):
                        page.screenshot(path=str(OUT/f"{role.lower()}-{width}.png"),full_page=False)
                    results.append({'role':role,'width':width,'layout':measure,'errors':errors})
                    page.close()
        finally:
            browser.close()
    (OUT/'results.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
    for item in results:
        print(item['role'],item['width'],'errors',len(item['errors']),'scrollWidth',item['layout']['scrollWidth'],
              'controls',item['layout']['clickableOverflow'])
    issues=[i for i in results if i['errors'] or i['layout']['scrollWidth']>i['width']+3]
    print('LEGACY_ROLE_LAYOUT', 'PASS' if not issues else 'ISSUES',len(issues),'/',len(results))
    if issues:raise SystemExit(1)


if __name__=='__main__':
    main()
