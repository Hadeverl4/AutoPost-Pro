"""Regression: only the ADMIN scrollbar is present in the same WebView2 document.

Exercises the actual app CSS, ADMIN controller, Native HTML fragment, and
all enter/leave paths with a mocked read-only ADMIN bridge. No external writes.
"""
from pathlib import Path
from urllib.parse import urlparse
import mimetypes
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
MAIN = """<!doctype html><html lang="vi"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<link rel="stylesheet" href="/static/style.css">
<link rel="stylesheet" href="/static/native_admin_standalone.css">
</head><body>
<div class="scene-background"></div>
<div class="container" style="min-height:3200px">
<button id="central-admin-nav" type="button" hidden>Quản trị</button>
<input id="preserved-draft" value="Project draft remains intact">
<div style="height:2400px">AutoPost main workspace</div>
</div>
<section id="native-admin-screen" class="native-admin-page" hidden></section>
<script src="/static/native_admin_portal.js"></script>
</body></html>"""


def exercise(browser, width):
    page = browser.new_page(viewport={"width":width,"height":740}, device_scale_factor=1)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    def serve(route):
        url = urlparse(route.request.url)
        if url.hostname != "qa.native.invalid":
            return route.abort()
        if url.path == "/":
            return route.fulfill(content_type="text/html",body=MAIN)
        if url.path == "/native-admin":
            return route.fulfill(content_type="text/html",
                                 body=(WEB/"native_admin_standalone.html").read_bytes())
        if url.path.startswith("/static/"):
            resource = (WEB/url.path[len("/static/"):]).resolve()
            if resource.is_relative_to(WEB.resolve()) and resource.is_file():
                return route.fulfill(content_type=mimetypes.guess_type(str(resource))[0]
                                     or "application/octet-stream",
                                     body=resource.read_bytes())
        return route.fulfill(status=404,body="")
    page.route("**/*",serve)
    page.add_init_script("""(() => {
        window.pywebview={api:{
            central_accounts_status:async()=>({authenticated:true,role:'ADMIN',email:'qa@example.invalid'}),
            central_accounts_admin_snapshot:async()=>({success:true,
                users:[{id:'00000000-0000-0000-0000-000000000001',email:'qa@example.invalid',
                    full_name:'QA Admin',role:'ADMIN',is_active:true}],
                roles:[{name:'ADMIN'}],
                tickets:[{id:'00000000-0000-0000-0000-000000000002',subject:'QA ticket',status:'OPEN'}]}),
        }};
        window.alert=()=>{throw Error('Unexpected UI alert')};
    })()""")
    page.goto("http://qa.native.invalid/?native_central=1")
    page.evaluate("""() => {
        window.adminTestController=window.AutoPostNativeAdminPortal.install();
        window.adminTestController.setPrincipal({role:'ADMIN',email:'qa@example.invalid'});
        window.scrollTo({top:620,behavior:'instant'});
    }""")
    initial = page.evaluate("""() => ({
        scroll:window.scrollY,
        rootOverflow:getComputedStyle(document.documentElement).overflowY,
        rootGutter:getComputedStyle(document.documentElement).scrollbarGutter,
    })""")
    assert initial["scroll"] >= 500, (width, initial)
    assert initial["rootOverflow"] == "scroll", initial
    page.evaluate("document.querySelector('#central-admin-nav').click()")
    page.locator("#native-admin-screen").wait_for(state="visible")
    page.wait_for_function(
        "document.querySelector('#central-admin-users-count')?.textContent==='1'")
    active = page.evaluate("""() => {
        const root=document.documentElement;
        const screen=document.getElementById('native-admin-screen');
        return {rootOverflow:getComputedStyle(root).overflowY,
            rootGutter:getComputedStyle(root).scrollbarGutter,
            bodyOverflow:getComputedStyle(document.body).overflowY,
            scroll:window.scrollY,
            activeScreenScroll:screen.scrollHeight>screen.clientHeight,
            rootClass:root.classList.contains('native-admin-screen-active'),
            screenClass:document.body.classList.contains('native-admin-screen-active'),
            screenRight:screen.getBoundingClientRect().right};
    }""")
    assert active["rootOverflow"] == "hidden", (width,active)
    assert active["bodyOverflow"] == "hidden", (width,active)
    assert active["rootGutter"] == "auto", (width,active)
    assert active["rootClass"] and active["screenClass"], (width,active)
    assert active["activeScreenScroll"], (width,active)
    assert abs(active["screenRight"]-width)<2, (width,active)
    page.evaluate("""() => {
        const screen=document.querySelector('#native-admin-screen');
        screen.scrollTop=300;
        window.scrollBy(0,240);
    }""")
    scrolled = page.evaluate("""() => ({
        admin:document.querySelector('#native-admin-screen').scrollTop,
        document:window.scrollY,
    })""")
    assert scrolled["admin"]>0, (width,scrolled)
    assert abs(scrolled["document"]-active["scroll"])<2, (width,scrolled)

    page.locator("#central-admin-close").click()
    page.locator("#native-admin-screen").wait_for(state="hidden")
    restored = page.evaluate("""() => ({
        document:window.scrollY,
        rootOverflow:getComputedStyle(document.documentElement).overflowY,
        gutter:getComputedStyle(document.documentElement).scrollbarGutter,
        rootClass:document.documentElement.classList.contains('native-admin-screen-active'),
        draft:document.getElementById('preserved-draft').value,
    })""")
    assert restored["rootOverflow"] == "scroll", (width,restored)
    assert restored["gutter"] == "stable", (width,restored)
    assert not restored["rootClass"], (width,restored)
    assert abs(restored["document"]-initial["scroll"])<3, (width,initial,restored)
    assert restored["draft"] == "Project draft remains intact"

    # Logout while on ADMIN must also unlock the root, not just the body.
    page.evaluate("document.querySelector('#central-admin-nav').click()")
    page.locator("#native-admin-screen").wait_for(state="visible")
    page.evaluate("window.adminTestController.setPrincipal(null)")
    page.locator("#native-admin-screen").wait_for(state="hidden")
    assert page.evaluate(
        "getComputedStyle(document.documentElement).overflowY") == "scroll"
    assert not errors, (width,errors)
    page.close()


def main():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome",headless=True)
        try:
            for width in (320,390,768,1280,1600):
                exercise(browser,width)
        finally:
            browser.close()
    print("NATIVE_ADMIN_SCROLL_SMOKE_PASS: root scrollbar hidden in ADMIN and restored on exit; 5 widths, scroll position retained")


if __name__ == "__main__":
    main()
