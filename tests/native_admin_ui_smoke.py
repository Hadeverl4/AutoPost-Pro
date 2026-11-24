"""Mock in-window Native ADMIN navigation: same WebView, no real users/tickets."""
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
ADMIN_SCRIPT = (ROOT / "web/native_admin_portal.js").read_text(encoding="utf-8")
AUTH_SCRIPT = (ROOT / "web/auth_dialog.js").read_text(encoding="utf-8")
ADMIN_HTML = (ROOT / "web/native_admin_standalone.html").read_text(encoding="utf-8")

MAIN_HTML = """<!doctype html><html><head><meta charset="utf-8">
<style>[hidden]{display:none!important}body.native-admin-screen-active #workspace-state{visibility:hidden}
#native-admin-screen{position:fixed;inset:0;background:#111;color:#fff;overflow:auto}</style>
</head><body>
<div id="workspace-state">
 <input id="video-draft" value="Saved local draft">
 <button id="account-login-link">Đăng nhập / Hỗ trợ</button>
 <button id="central-admin-nav" hidden>Quản trị</button>
</div>
<div id="account-auth-overlay" class="app-modal-overlay" hidden>
 <div class="app-modal-dialog">
  <button id="account-auth-close">Đóng</button>
  <h2 id="account-auth-title">Tài khoản</h2><p id="account-auth-intro">Đăng nhập</p>
  <div id="account-auth-tabs"><button id="account-auth-login-tab">Đăng nhập</button>
  <button id="account-auth-register-tab">Đăng ký</button></div>
  <form id="account-auth-login">
   <input id="account-auth-email" type="email">
   <input id="account-auth-password" type="password">
   <button type="submit">Đăng nhập</button>
  </form>
  <form id="account-auth-register" hidden>
   <input id="account-auth-name"><input id="account-auth-new-email">
   <input id="account-auth-new-password"><button type="submit">Đăng ký</button>
  </form>
  <section id="account-auth-profile" hidden>
   <span id="account-auth-profile-initial"></span>
   <span id="account-auth-profile-email"></span>
   <span id="account-auth-profile-role"></span>
   <button id="account-auth-central-logout" type="button">Đăng xuất</button>
  </section>
  <p id="account-auth-message"></p>
 </div>
</div>
<section id="native-admin-screen" class="native-admin-page" hidden></section>
</body></html>"""


def run_role(browser, role):
    page = browser.new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.route("http://native.test/?native_central=1", lambda route:
               route.fulfill(status=200, content_type="text/html", body=MAIN_HTML))
    page.route("http://native.test/native-admin", lambda route:
               route.fulfill(status=200, content_type="text/html", body=ADMIN_HTML))
    page.goto("http://native.test/?native_central=1")
    page.evaluate("""role => {
        window.testState={signedIn:false,role,adminReads:0,adminWrites:0,
            alerts:[],adminTemplateLoads:0,sessionRevoked:false};
        window.alert = text => window.testState.alerts.push(text);
        window.confirm = () => true;
        window.pywebview={api:{
            central_accounts_available:async()=>({enabled:true}),
            central_accounts_status:async()=>({
                authenticated:window.testState.signedIn && !window.testState.sessionRevoked,
                role:window.testState.role,email:'qa@example.invalid'
            }),
            central_accounts_login:async(email,password)=>{
                window.testState.signedIn=true;
                return {success:true,role,email,local_authorized:false};
            },
            central_accounts_logout:async()=>{
                window.testState.signedIn=false;
                return {success:true};
            },
            central_accounts_admin_snapshot:async()=>{
                window.testState.adminReads++;
                return {success:true,
                    roles:[{name:'ADMIN'},{name:'SUPPORT'},{name:'USER'}],
                    users:[{id:'00000000-0000-0000-0000-000000000001',role:'ADMIN',
                        email:'qa@example.invalid',full_name:'QA Admin',is_active:true}],
                    tickets:[{id:'00000000-0000-0000-0000-000000000002',
                        subject:'Mock ticket',status:'OPEN',
                        created_by:{email:'customer@example.invalid'}}]};
            },
            central_support_request:async(action,payload)=>{
                if(action==='detail') return {success:true,ticket:{
                    id:payload.ticket_id,subject:'Mock ticket',status:'OPEN',
                    diagnostic_context:{schema:'autopost.native-diagnostics.v1'},
                    messages:[{body:'Issue details',sender:{email:'customer@example.invalid'}}]}};
                window.testState.adminWrites++;
                return {success:true};
            }
        }};
    }""", role)
    page.add_script_tag(content=ADMIN_SCRIPT)
    page.add_script_tag(content=AUTH_SCRIPT)
    page.evaluate("""() => {
        window.AutoPostAccountDialog.install({
            trigger:document.getElementById('account-login-link'),
            onAuthenticated:()=>{throw Error('Remote auth cannot authorize Local')}
        });
        window.dispatchEvent(new Event('pywebviewready'));
    }""")
    page.locator("#video-draft").fill("Edited local draft remains in memory")
    page.locator("#account-login-link").click()
    page.locator("#account-auth-email").fill("qa@example.invalid")
    page.locator("#account-auth-password").fill("dummy-only")
    page.locator("#account-auth-login button[type=submit]").click()
    page.locator("#account-auth-overlay").wait_for(state="hidden")
    assert page.locator("#account-login-link").inner_text() == role
    if role == "ADMIN":
        page.locator("#central-admin-nav").wait_for(state="visible")
        page.locator("#central-admin-nav").click()
        page.locator("#native-admin-screen").wait_for(state="visible")
        page.wait_for_function(
            "document.querySelector('#central-admin-users-count')?.textContent==='1'")
        assert page.locator("#workspace-state").is_hidden()
        assert page.url.endswith("/?native_central=1")
        assert page.locator("#native-admin-screen .admin-workspace").count() == 1
        assert page.locator("#central-admin-ticket-detail").count() == 1
        page.get_by_label('Hàng đợi quản trị',exact=True).select_option('pending')
        page.locator("#central-admin-tickets button").first.click()
        page.wait_for_function(
            "document.querySelector('#central-admin-ticket-detail-title')?.textContent==='Mock ticket'")
        assert "Issue details" in page.locator("#central-admin-ticket-detail-messages").inner_text()
        assert page.locator('#central-admin-ticket-detail-reply').is_hidden()
        assert page.locator('#central-admin-ticket-detail-save-status').is_disabled()
        assert page.locator('#central-admin-ticket-takeover').is_visible()
        assert page.evaluate("window.testState.adminWrites") == 0
        page.locator("#central-admin-close").click()
        page.locator("#native-admin-screen").wait_for(state="hidden")
        assert page.locator("#video-draft").input_value() == "Edited local draft remains in memory"
        assert page.locator("#workspace-state").is_visible()
        page.locator("#central-admin-nav").click()
        page.locator("#native-admin-screen").wait_for(state="visible")
        assert page.locator("#native-admin-screen .admin-workspace").count() == 1
        page.locator("#central-admin-close").click()
        page.locator("#native-admin-screen").wait_for(state="hidden")
        # Recheck server session each time; revoked admins must be denied.
        page.evaluate("window.testState.sessionRevoked=true")
        page.locator("#central-admin-nav").click()
        page.wait_for_function("window.testState.alerts.length>0")
        assert not page.locator("#native-admin-screen").is_visible()
        page.evaluate("window.testState.sessionRevoked=false")
    else:
        assert not page.locator("#central-admin-nav").is_visible()
        assert not page.locator("#account-auth-central-admin").is_visible()
        assert page.locator("#native-admin-screen").is_hidden()
        assert page.evaluate("window.testState.adminReads") == 0
    page.locator("#account-login-link").click()
    page.locator("#account-auth-profile").wait_for(state="visible")
    assert not page.locator("#account-auth-tabs").is_visible()
    assert page.locator("#account-auth-profile button:visible").count() == 1
    page.locator("#account-auth-central-logout").click()
    page.wait_for_function(
        "document.querySelector('#account-login-link').textContent==='Đăng nhập'")
    assert not page.locator("#native-admin-screen").is_visible()
    assert page.evaluate("window.testState.adminWrites") == 0
    assert not errors, errors
    page.close()


def main():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        try:
            for role in ("ADMIN", "SUPPORT", "USER"):
                run_role(browser, role)
        finally:
            browser.close()
    print("NATIVE_ADMIN_IN_WINDOW_UI_SMOKE_PASS (same WebView, state preserved, roles checked, no writes)")


if __name__ == "__main__":
    main()
