"""Local provider DOM fixtures. No live account, browser storage or provider request."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from playwright.sync_api import sync_playwright
from core.account_identity import capture_connection, normalize_identity, read_account_identity


fixtures = [
    ('youtube', 'https://studio.youtube.com/channel/UCfixture',
     '<ytcp-navigation-drawer><span id="entity-name">Bếp Nhà An</span></ytcp-navigation-drawer>', '', 'Bếp Nhà An'),
    ('tiktok', 'https://www.tiktok.com/@bepnhaan',
     '<a data-e2e="profile-icon" href="/@bepnhaan">Hồ sơ</a><h1 data-e2e="user-title">bepnhaan</h1><h2 data-e2e="user-subtitle">Bếp Nhà An</h2>', '@bepnhaan', 'Bếp Nhà An'),
    ('x', 'https://x.com/home',
     '<a data-testid="AppTabBar_Profile_Link" href="/bepnhaan">Hồ sơ</a><button data-testid="SideNav_AccountSwitcher_Button">Bếp Nhà An<br>@bepnhaan</button>', '@bepnhaan', 'Bếp Nhà An'),
    ('threads', 'https://www.threads.com/@bepnhaan',
     '<a aria-label="Profile" href="/@bepnhaan">Hồ sơ</a><main><h1>Bếp Nhà An</h1></main>', '@bepnhaan', 'Bếp Nhà An'),
    ('instagram', 'https://business.facebook.com/latest/reels_composer/',
     '<div aria-selected="true"><a href="https://www.instagram.com/bepnhaan/">Bếp Nhà An</a></div>', '@bepnhaan', 'Bếp Nhà An'),
    ('facebook', 'https://business.facebook.com/latest/reels_composer/',
     '<div aria-selected="true"><a href="https://www.facebook.com/profile.php?id=12345&amp;tracking=drop">Bếp Nhà An</a></div>', '', 'Bếp Nhà An'),
    ('facebook', 'https://www.facebook.com/bepnhaan/videos',
     '<link rel="canonical" href="https://www.facebook.com/bepnhaan/"><div role="main"><h1>Bếp Nhà An</h1></div>', '', 'Bếp Nhà An'),
    ('facebook', 'https://www.facebook.com/people/Bep-Nha-An/100012345/',
     '<meta property="og:title" content="Bếp Nhà An"><title>(3) Bếp Nhà An | Facebook</title>', '', 'Bếp Nhà An'),
]

with sync_playwright() as playwright:
    browser = playwright.chromium.launch(channel='chrome', headless=True)
    for platform, url, html, handle, name in fixtures:
        context = browser.new_context()
        context.route('**/*', lambda route: route.fulfill(body='<meta charset="utf-8">'+html, content_type='text/html'))
        page = context.new_page()
        page.goto(url)
        candidate = read_account_identity(page, platform)
        assert candidate['display_name'] == name, (platform, candidate)
        assert candidate['handle'] == handle, (platform, candidate)
        assert 'tracking=' not in candidate.get('profile_url', '')
        # Provider pages do not finalize a candidate until the user finishes.
        page.evaluate("setTimeout(()=>document.querySelector('#autopost-connection-panel button').click(),600)")
        result = capture_connection(context, platform)
        assert result == candidate, (platform, result)
        context.close()
    context = browser.new_context()
    context.route('**/*', lambda route: route.fulfill(body='<h1>Suggested account</h1><a href="/@someone">Someone</a>', content_type='text/html'))
    page = context.new_page()
    page.goto('https://www.tiktok.com/login')
    assert read_account_identity(page, 'tiktok') == {}
    page.evaluate("setTimeout(()=>document.querySelectorAll('#autopost-connection-panel button')[1].click(),600)")
    assert capture_connection(context, 'tiktok') == {}
    assert normalize_identity('tiktok', 'https://www.tiktok.com/login', {'display_name':'Someone', 'profile_url':'https://www.tiktok.com.evil/@someone'}) == {}
    assert normalize_identity('x', 'https://x.com/home', {'display_name':'Home', 'profile_url':'https://x.com/home'}) == {}
    assert normalize_identity('facebook', 'https://www.facebook.com/watch', {'display_name':'Watch', 'profile_url':'https://www.facebook.com/watch/'}) == {}
    assert normalize_identity('facebook', 'https://www.facebook.com/bepnhaan/videos', {'display_name':'A', 'profile_url':'https://www.facebook.com/bepnhaan/videos?ref=x'})['profile_url'] == 'https://www.facebook.com/bepnhaan'
    context.close()
    # Manual fallback appears only after automatic reading failed, prefilled with a suggestion.
    MANUAL = ("setTimeout(()=>document.querySelector('#autopost-connection-panel button').click(),600);"
              "const timer=setInterval(()=>{const box=document.querySelector('#autopost-manual-name');if(box&&!box.hidden){clearInterval(timer);"
              "window.__suggested=box.querySelector('input').value;box.querySelector('input').value='Bếp Nhà An tự nhập';box.querySelector('button').click();}},100);")
    for platform, url, html, suggested, expected in [
        ('tiktok', 'https://www.tiktok.com/login', '<title>Bếp gợi ý | TikTok</title>', 'Bếp gợi ý', {'display_name':'Bếp Nhà An tự nhập','manual':True}),
        ('facebook', 'https://www.facebook.com/bepnhaan', '<div>no header yet</div>', '', {'display_name':'Bếp Nhà An tự nhập','manual':True,'profile_url':'https://www.facebook.com/bepnhaan'})]:
        context = browser.new_context()
        body = '<meta charset="utf-8">' + html
        context.route('**/*', (lambda body: lambda route: route.fulfill(body=body, content_type='text/html'))(body))
        page = context.new_page();page.goto(url)
        assert page.evaluate("document.querySelector('#autopost-manual-name')") is None
        page.evaluate(MANUAL)
        assert capture_connection(context, platform) == expected, platform
        assert page.evaluate('window.__suggested') == suggested, platform
        context.close()
    browser.close()

print('PASS: eight provider DOM fixtures incl. Facebook fanpage header, og:title and people path; manual name fallback after failed reading; explicit capture handshake, manual fallback, no suggested-account inference, URL and query validation; all network mocked')
