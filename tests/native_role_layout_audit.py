"""Real HTML/CSS three-role UI audit, mock-only account/support APIs.

Loads actual web/index.html + its real styles and three central UI modules.
No real network or customer data is accessed. Uses Chromium headless for viewports.
"""
import json
import mimetypes
import sys
from pathlib import Path
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
OUT = ROOT / "scratch" / "ui-role-audit"
OUT.mkdir(parents=True, exist_ok=True)
WEB = ROOT / "web"
SCRIPT_WHITELIST = {
    "native_admin_portal.js", "auth_dialog.js", "native_support_portal.js", "ui_controls.js"
}
UUID = "00000000-0000-0000-0000-000000000001"
TICKET = "00000000-0000-0000-0000-000000000002"


def main():
    results = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True, args=["--disable-gpu"])
        try:
            for role in ("USER", "SUPPORT", "ADMIN"):
                for width, height in ((320, 700), (390, 844), (768, 900), (1280, 800)):
                    page = browser.new_page(viewport={"width":width,"height":height}, device_scale_factor=1)
                    if '--light' in sys.argv: page.add_init_script("document.addEventListener('DOMContentLoaded',()=>document.documentElement.dataset.theme='light')")
                    errors = []
                    page.on("pageerror", lambda x: errors.append(str(x)))
                    page.add_init_script("""(() => { const {role,id,ticket} = """ + json.dumps(
                        {"role":role,"id":UUID,"ticket":TICKET}) + """;
                        window.mockState={role,loggedIn:false,requestLog:[]};
                        window.confirm=()=>true;
                        window.alert=x=>window.mockState.requestLog.push({alert:x});
                        const t={id:ticket,subject:'Mock customer report',status:'OPEN',
                            created_by:{email:'user@qa.invalid'},assigned_to:null,
                            diagnostic_context:{schema:'autopost.native-diagnostics.v1'},
                            messages:[{sender:{email:'user@qa.invalid'},body:'Mock issue description',visibility:'CUSTOMER'}]};
                        window.pywebview={api:{
                            central_accounts_available:async()=>({enabled:true}),
                            central_accounts_status:async()=>({
                                authenticated:window.mockState.loggedIn,
                                role:window.mockState.role,email:'qa@qa.invalid'
                            }),
                            central_accounts_login:async(email,password)=>{
                                window.mockState.loggedIn=true;
                                return {success:true,role:window.mockState.role,email,local_authorized:false};
                            },
                            central_accounts_logout:async()=>{
                                window.mockState.loggedIn=false;
                                return {success:true};
                            },
                            central_accounts_admin_snapshot:async()=>({
                                success:true,users:[{id,role:'ADMIN',email:'admin@qa.invalid',full_name:'QA admin',is_active:true}],
                                roles:[{name:'ADMIN'},{name:'SUPPORT'},{name:'USER'}],tickets:[t]}),
                            central_support_request:async(action,payload)=>{
                                window.mockState.requestLog.push({action,payload});
                                if(action==='list')return {success:true,role,tickets:[t]};
                                if(action==='staff')return {success:true,items:[{id,role:'SUPPORT',email:'staff@qa.invalid'}]};
                                if(action==='detail')return {success:true,ticket:t};
                                throw Error('UI audit attempted a write: '+action);
                            },
                            central_support_diagnostics_preview:async()=>({
                                success:true,diagnostics_token:'dummy',diagnostic_context:{schema:'autopost.native-diagnostics.v1'}})
                        }};
                    })();""")
                    def respond(route):
                        url = urlparse(route.request.url)
                        if url.hostname != "ui-qa.invalid":
                            return route.abort()
                        path = url.path
                        if path == "/":
                            return route.fulfill(body=(WEB/"index.html").read_bytes(), content_type="text/html; charset=utf-8")
                        if path == "/native-admin":
                            return route.fulfill(body=(WEB/"native_admin_standalone.html").read_bytes(), content_type="text/html; charset=utf-8")
                        if path.startswith("/static/"):
                            rel = path[len("/static/"):]
                            file = (WEB/rel).resolve()
                            if not file.is_relative_to(WEB.resolve()) or not file.is_file():
                                return route.fulfill(status=404, body="")
                            if file.suffix == ".js" and file.name not in SCRIPT_WHITELIST:
                                return route.fulfill(body="// ignored in role UI smoke\n", content_type="application/javascript")
                            return route.fulfill(body=file.read_bytes(), content_type=mimetypes.guess_type(file)[0] or "application/octet-stream")
                        if path.startswith("/api/"):
                            return route.fulfill(json={"success":True})
                        return route.fulfill(status=404, body="")
                    page.route("**/*", respond)
                    page.goto("http://ui-qa.invalid/?native_central=1",wait_until="load")
                    page.evaluate("""() => {
                        window.AutoPostAccountDialog.install({
                            trigger:document.querySelector('#account-login-link'),
                            onAuthenticated:()=>{throw Error('Local authentication leaked into central QA')}
                        });
                        window.dispatchEvent(new Event('pywebviewready'));
                    }""")
                    page.locator("#account-login-link").click()
                    page.locator("#account-auth-login button[type=submit]").wait_for(state="visible")
                    pre = page.evaluate("""() => ({
                        tabsVisible:!document.querySelector('#account-auth-tabs').hidden,
                        profileVisible:!document.querySelector('#account-auth-profile').hidden,
                        submitButtons:[...document.querySelectorAll('#account-auth-login button[type=submit]')].filter(x=>!x.hidden).length
                    })""")
                    page.locator("#account-auth-email").fill("qa@qa.invalid")
                    page.locator("#account-auth-password").fill("not-a-real-password")
                    page.locator("#account-auth-login button[type=submit]").click()
                    page.locator("#account-auth-overlay").wait_for(state="hidden")
                    page.locator("#account-login-link").click()
                    page.locator("#account-auth-profile").wait_for(state="visible")
                    profile = page.evaluate("""() => ({
                        visibleButtons:[...document.querySelectorAll('#account-auth-profile button')].filter(x=>x.getClientRects().length).map(x=>x.textContent.trim()),
                        tabsVisible:!document.querySelector('#account-auth-tabs').hidden,
                        loginVisible:!document.querySelector('#account-auth-login').hidden,
                        registerVisible:!document.querySelector('#account-auth-register').hidden,
                        role:document.querySelector('#account-login-link').textContent.trim()
                    })""")
                    if role=="ADMIN":
                        page.locator("#account-auth-close").click()
                        page.locator("#central-admin-nav").click()
                        page.locator("#native-admin-screen").wait_for(state="visible")
                        page.wait_for_function("document.querySelector('#central-admin-users-count')?.textContent==='1'")
                        screen="ADMIN"
                        screen_selector="#native-admin-screen"
                    else:
                        page.locator("#account-auth-close").click()
                        page.locator("#central-support-nav").click()
                        page.locator("#central-support-overlay").wait_for(state="visible")
                        page.locator(".central-support-ticket").first.click()
                        page.locator("#central-support-ticket-title").get_by_text("Mock customer report").wait_for()
                        screen="CSKH"
                        screen_selector="#central-support-overlay"
                    measure = page.evaluate("""selector => {
                        const root = document.querySelector(selector);
                        const viewport=document.documentElement.clientWidth;
                        const box=root.getBoundingClientRect();
                        const overflow=[...root.querySelectorAll('button,input,select,textarea')].filter(e=>{
                            const rect=e.getBoundingClientRect();
                            return e.getClientRects().length && (rect.right>window.innerWidth+4 || rect.left < -4)
                        }).slice(0,12).map(e=>({id:e.id||e.textContent.slice(0,25),right:Math.round(e.getBoundingClientRect().right)}));
                        return {viewport,screen:{left:Math.round(box.left),right:Math.round(box.right),width:Math.round(box.width)},
                            bodyScrollWidth:document.documentElement.scrollWidth,
                            controlOverflow:overflow,scrollHeight:root.scrollHeight,clientHeight:root.clientHeight};
                    }""",screen_selector)
                    # UI UX Pro Max (accessibility/interaction/responsive) +
                    # Impeccable audit/harden: evidence from actually rendered
                    # controls, not from a static CSS selector count.
                    accessibility = page.evaluate("""selector => {
                        const root=document.querySelector(selector);
                        const visible=e=>e.getAttribute('aria-hidden')!=='true'&&e.getClientRects().length && getComputedStyle(e).visibility!=='hidden';
                        const controls=[...root.querySelectorAll('button,input,select,textarea,a[href]')]
                            .filter(visible);
                        const noLabel=controls.filter(e=>{
                            if(e.tagName==='BUTTON') return !((e.textContent||'').trim()||e.getAttribute('aria-label')||e.title);
                            if(e.tagName==='INPUT' && ['hidden','checkbox','radio'].includes(e.type)) return false;
                            if(e.tagName==='A') return !((e.textContent||'').trim()||e.getAttribute('aria-label'));
                            return !(e.labels?.length||e.getAttribute('aria-label')||e.getAttribute('aria-labelledby')||e.title);
                        }).map(e=>e.id||e.tagName).slice(0,20);
                        const smallTargets=controls.filter(e=>{
                            if(e.tagName==='INPUT' && e.type==='hidden') return false;
                            const b=e.getBoundingClientRect();
                            return b.width<24 || b.height<24;
                        }).map(e=>({id:e.id||e.textContent.trim().slice(0,18),
                            w:Math.round(e.getBoundingClientRect().width),h:Math.round(e.getBoundingClientRect().height)})).slice(0,22);
                        const misfit=[...root.querySelectorAll('h1,h2,h3,p,label,button')]
                            .filter(visible).filter(e=>{
                                const b=e.getBoundingClientRect();
                                return b.width>0 && e.scrollWidth>e.clientWidth+4 &&
                                    getComputedStyle(e).overflowX==='visible';
                            }).map(e=>e.id||e.textContent.trim().slice(0,25)).slice(0,20);
                        return {noLabel,smallTargets,misfit,controls:controls.length};
                    }""",screen_selector)
                    if width in (320,390,1280):
                        page.screenshot(path=str(OUT/f"{role.lower()}-{width}.png"),full_page=False)
                    results.append({"role":role,"width":width,"screen":screen,"pre":pre,"profile":profile,
                                    "layout":measure,"accessibility":accessibility,"errors":errors})
                    page.close()
        finally:
            browser.close()
    (OUT/"results.json").write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding="utf-8")
    for r in results:
        print(r["role"],r["width"],r["screen"],"ui_errors",len(r["errors"]),
              "overflow",r["layout"]["controlOverflow"],
              "screen",r["layout"]["screen"],"body_scroll",r["layout"]["bodyScrollWidth"],
              "profile",r["profile"]["visibleButtons"],
              "unlabeled",r["accessibility"]["noLabel"],
              "small",r["accessibility"]["smallTargets"][:4])
    issues=[r for r in results if r["errors"] or r["layout"]["controlOverflow"] or
        r["profile"]["visibleButtons"]!=["Đăng xuất"] or r["profile"]["tabsVisible"] or
        r["profile"]["loginVisible"] or r["profile"]["registerVisible"]]
    print("ROLE_LAYOUT_AUDIT", "PASS" if not issues else "ISSUES", len(issues),"/",len(results))
    if issues: raise SystemExit(1)


if __name__=="__main__":
    main()
