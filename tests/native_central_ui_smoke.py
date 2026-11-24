"""Headless Chromium UI smoke for Native central account button.

Uses fake pywebview bridge and dummy credentials. No network requests to real API.
"""
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = (ROOT / "web" / "auth_dialog.js").read_text(encoding="utf-8")
HTML = """
<!doctype html><html><head><meta charset="utf-8"></head><body>
<button id="account-login-link">Tài khoản</button>
<div id="account-auth-overlay" hidden>
  <section class="app-modal-dialog">
    <button id="account-auth-close">Đóng</button>
    <h2 id="account-auth-title">Tài khoản</h2><p id="account-auth-intro">Đăng nhập</p>
    <div id="account-auth-tabs"><button id="account-auth-login-tab">Đăng nhập</button>
    <button id="account-auth-register-tab">Đăng ký</button></div>
    <form id="account-auth-login">
      <input id="account-auth-email" type="email">
      <input id="account-auth-password" type="password">
      <button type="submit">Đăng nhập Local</button>
    </form>
    <section id="account-auth-profile" hidden>
      <span id="account-auth-profile-initial"></span>
      <span id="account-auth-profile-email"></span>
      <span id="account-auth-profile-role"></span>
      <button id="account-auth-password-toggle" type="button" aria-expanded="false">Đổi mật khẩu</button>
      <button id="account-auth-central-logout" type="button">Đăng xuất</button>
    </section>
    <form id="account-auth-change" hidden>
      <input id="account-auth-current-password" type="password">
      <input id="account-auth-changed-password" type="password">
      <input id="account-auth-confirm-password" type="password">
      <input id="account-auth-password-user" hidden>
      <button id="account-auth-password-cancel" type="button">Hủy</button>
      <button type="submit">Lưu mật khẩu mới</button>
    </form>
    <form id="account-auth-register" hidden>
      <input id="account-auth-name"><input id="account-auth-new-email">
      <input id="account-auth-new-password">
      <button type="submit">Đăng ký Local</button>
    </form>
    <p id="account-auth-message"></p>
  </section>
</div></body></html>
"""


def main():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page()
            page.set_content(HTML)
            page.evaluate("""() => {
                window.mockCalls = {login:0, logout:0, register:0, change:0};
                window.pywebview = {api: {
                    central_accounts_available: async () => ({enabled:true}),
                    central_accounts_status: async () => ({authenticated:false}),
                    central_accounts_switch: async () => ({success:false}),
                    central_accounts_saved: async () => ({success:true,items:[
                        {id:'qa',email:'qa@example.invalid',active:true},
                        {id:'extra',email:'extra@example.invalid',active:false},
                        {id:'expired',email:'expired@example.invalid',active:false},
                    ]}),
                    central_accounts_use_saved: async id => id === 'expired'
                        ? {success:false,reauthentication_required:true}
                        : {success:true,id,email:'extra@example.invalid',role:'USER',remembered:true},
                    central_accounts_login: async (email, password) => {
                        if (email === 'bad@example.invalid')
                            return {success:false,error:'Sai tài khoản hoặc mật khẩu.'};
                        if(email !== 'qa@example.invalid' || password !== 'dummy-only')
                            throw Error('Wrong test fields');
                        window.mockCalls.login++;
                        return {success:true,email,role:'ADMIN',local_authorized:false};
                    },
                    central_accounts_logout: async () => {
                        window.mockCalls.logout++;
                        return {success:true};
                    },
                    central_accounts_change_password: async (current, next) => {
                        if (current === 'wrong-password')
                            return {success:false,error:'Mật khẩu hiện tại không đúng hoặc mật khẩu mới trùng mật khẩu cũ.'};
                        if (current !== 'dummy-only' || next !== 'dummy-new-password')
                            throw Error('Wrong change-password fields');
                        window.mockCalls.change++;
                        return {success:true,reauthentication_required:true};
                    },
                    central_accounts_register: async (email,password,name) => {
                        if (email !== 'new@example.invalid' || password !== 'new-test-password')
                            throw Error('Incorrect simulated registration fields');
                        window.mockCalls.register++;
                        return {success:true,email,role:'USER',local_authorized:false};
                    }
                }};
                window.AutoPostVi = {message: x => x};
            }""")
            page.add_script_tag(content=SCRIPT)
            page.evaluate("""() => {
                window.AutoPostAccountDialog.install({
                    trigger: document.getElementById('account-login-link'),
                    onAuthenticated: () => {throw Error('Remote login cannot authorize Local')},
                });
                window.dispatchEvent(new Event('pywebviewready'));
            }""")
            page.locator("#account-login-link").click()
            page.wait_for_function("document.querySelector('#account-auth-overlay').dataset.authMode==='central'")
            assert page.locator("#account-login-link").get_attribute("href") is None
            assert page.locator("#account-login-link").get_attribute("role") == "button"
            assert not page.locator("#account-auth-profile").is_visible()
            assert page.locator("#account-auth-login button[type=submit]").is_visible()
            assert page.locator("#account-auth-login button[type=submit]").inner_text() == "Đăng nhập"
            page.locator("#account-auth-email").fill("bad@example.invalid")
            page.locator("#account-auth-password").fill("bad-password")
            page.locator("#account-auth-login button[type=submit]").click()
            assert "Sai tài khoản" in page.locator("#account-auth-message").inner_text()
            assert page.locator("#account-auth-overlay").is_visible()
            assert not page.locator("#account-auth-profile").is_visible()
            page.locator("#account-auth-email").fill("qa@example.invalid")
            page.locator("#account-auth-password").fill("dummy-only")
            page.locator("#account-auth-login button[type=submit]").click()
            page.locator("#account-auth-overlay").wait_for(state="hidden")
            assert page.locator("#account-auth-password").input_value() == ""
            assert page.locator("#account-login-link").inner_text() == "ADMIN"
            assert page.evaluate("window.mockCalls.login") == 1
            page.locator("#account-login-link").click()
            page.locator("#account-auth-profile").wait_for(state="visible")
            assert not page.locator("#account-auth-tabs").is_visible()
            assert not page.locator("#account-auth-login").is_visible()
            assert not page.locator("#account-auth-register").is_visible()
            assert "ADMIN" in page.locator("#account-auth-profile-role").inner_text()
            assert page.locator("#account-auth-profile button:visible").count() == 3
            page.get_by_role("button", name="Chuyển tài khoản").click()
            assert page.get_by_role("button", name="qa@example.invalid · Đang dùng").is_disabled()
            page.get_by_role("button", name="expired@example.invalid").click()
            assert "hết hạn" in page.locator("#account-auth-message").inner_text()
            assert page.locator("#account-auth-email").input_value() == "expired@example.invalid"
            assert page.locator("#account-auth-password").evaluate("node => document.activeElement === node")
            page.get_by_role("button", name="Quay lại tài khoản").click()
            # Change password from the profile panel; success signs out to the login form.
            page.locator("#account-auth-password-toggle").click()
            page.locator("#account-auth-change").wait_for(state="visible")
            assert page.locator("#account-auth-password-toggle").get_attribute("aria-expanded") == "true"
            assert page.locator("#account-auth-password-user").input_value() == "qa@example.invalid"
            page.locator("#account-auth-current-password").fill("wrong-password")
            page.locator("#account-auth-changed-password").fill("dummy-new-password")
            page.locator("#account-auth-confirm-password").fill("dummy-new-password")
            page.locator("#account-auth-change button[type=submit]").click()
            page.wait_for_function("document.querySelector('#account-auth-message').textContent.includes('không đúng')")
            assert page.locator("#account-auth-profile").is_visible()
            page.locator("#account-auth-current-password").fill("dummy-only")
            page.locator("#account-auth-changed-password").fill("dummy-new-password")
            page.locator("#account-auth-confirm-password").fill("dummy-new-password")
            page.locator("#account-auth-change button[type=submit]").click()
            page.wait_for_function("window.mockCalls.change===1")
            page.wait_for_function("document.querySelector('#account-auth-message').dataset.kind==='success'")
            assert not page.locator("#account-auth-profile").is_visible()
            assert not page.locator("#account-auth-change").is_visible()
            assert page.locator("#account-auth-login button[type=submit]").is_visible()
            assert page.locator("#account-auth-email").input_value() == "qa@example.invalid"
            assert page.locator("#account-login-link").inner_text() == "Đăng nhập"
            page.locator("#account-auth-password").fill("dummy-only")
            page.locator("#account-auth-login button[type=submit]").click()
            page.locator("#account-auth-overlay").wait_for(state="hidden")
            page.locator("#account-login-link").click()
            page.locator("#account-auth-profile").wait_for(state="visible")
            assert not page.locator("#account-auth-change").is_visible()
            page.locator("#account-auth-central-logout").click()
            page.locator("#account-auth-overlay").wait_for(state="hidden")
            page.locator("#account-login-link").click()
            assert page.locator("#account-auth-login button[type=submit]").is_visible()
            assert page.evaluate("window.mockCalls.logout") == 1
            assert not page.locator("#account-auth-profile").is_visible()
            page.locator("#account-auth-register-tab").click()
            page.locator("#account-auth-new-email").fill("new@example.invalid")
            page.locator("#account-auth-new-password").fill("new-test-password")
            page.locator("#account-auth-register button[type=submit]").click()
            page.wait_for_function("window.mockCalls.register===1")
            page.locator("#account-auth-overlay").wait_for(state="hidden")
            page.locator("#account-login-link").click()
            assert "USER" in page.locator("#account-auth-profile-role").inner_text()
            page.locator("#account-auth-close").click()
            page.locator("#account-login-link").focus()
            page.keyboard.press("Space")
            page.locator("#account-auth-profile").wait_for(state="visible")
            page.get_by_role("button", name="Chuyển tài khoản").click()
            page.get_by_role("button", name="extra@example.invalid").click()
            page.locator("#account-auth-overlay").wait_for(state="hidden")
            assert page.evaluate("window.AutoPostWorkspaceIdentity.id") == "extra"
            assert page.evaluate("window.mockCalls.login") == 2
            page.close()

            # Browser / non-Native mode never shows a remote button.
            browser_page = browser.new_page()
            browser_page.set_content(HTML)
            browser_page.add_script_tag(content=SCRIPT)
            browser_page.evaluate("""() => {
                window.AutoPostAccountDialog.install({
                    trigger: document.getElementById('account-login-link'),
                    onAuthenticated: () => {},
                });
            }""")
            browser_page.locator("#account-login-link").click()
            assert not browser_page.locator("#account-auth-profile").is_visible()
            assert browser_page.locator("#account-auth-login button[type=submit]").is_visible()
            assert browser_page.locator("#account-auth-login button[type=submit]").inner_text() == "Đăng nhập Local"
            browser_page.close()
            # Native URL requests centralized login before Python bridge is
            # ready. Never send those credentials to the Local auth endpoint.
            no_bridge = browser.new_page()
            no_bridge.route("http://native.test/?native_central=1", lambda route:
                route.fulfill(status=200, content_type="text/html", body=HTML))
            no_bridge.goto("http://native.test/?native_central=1")
            no_bridge.add_script_tag(content=SCRIPT)
            no_bridge.evaluate("""() => window.AutoPostAccountDialog.install({
                trigger:document.getElementById('account-login-link'),
                onAuthenticated:()=>{throw Error('Unexpected local authorization')}
            })""")
            no_bridge.locator("#account-login-link").click()
            no_bridge.locator("#account-auth-email").fill("qa@example.invalid")
            no_bridge.locator("#account-auth-password").fill("mock-password")
            no_bridge.locator("#account-auth-login button[type=submit]").click()
            assert "Native Bridge" in no_bridge.locator("#account-auth-message").inner_text()
            assert no_bridge.locator("#account-auth-login button[type=submit]").inner_text() == "Đăng nhập"
            no_bridge.close()
            # Reopened app receives a server-verified saved identity from bridge.
            restored = browser.new_page()
            restored.set_content(HTML)
            restored.evaluate("""() => {
                window.online=false;
                window.pywebview={api:{
                    central_accounts_available:async()=>({enabled:true}),
                    central_accounts_status:async()=>window.online
                        ? {authenticated:true,id:'restored-user',role:'USER',email:'qa@example.invalid',remembered:true}
                        : {authenticated:false,retry:true,error:'Mock connection unavailable'},
                    central_accounts_logout:async()=>({success:true})
                }};
            }""")
            restored.add_script_tag(content=SCRIPT)
            restored.evaluate("""() => {
                window.AutoPostAccountDialog.install({trigger:document.querySelector('#account-login-link'),onAuthenticated:()=>{throw Error('Local authorization leaked')}});
                window.dispatchEvent(new Event('pywebviewready'));
            }""")
            restored.locator('#account-login-link').click()
            restored.wait_for_function("document.querySelector('#account-auth-message').textContent==='Mock connection unavailable'")
            restored.locator('#account-auth-close').click()
            restored.evaluate('window.online=true')
            restored.locator('#account-login-link').click()
            restored.locator('#account-auth-profile').wait_for(state='visible')
            assert restored.locator('#account-login-link').inner_text()=='USER'
            assert 'Đã lưu đăng nhập' in restored.locator('.account-auth-session-note').inner_text()
            assert restored.locator('#account-auth-password').input_value()==''
            restored.close()
            print("NATIVE_CENTRAL_UI_SMOKE_PASS (headless, fake bridge, no real credentials)")
        finally:
            browser.close()


if __name__ == "__main__":
    main()
