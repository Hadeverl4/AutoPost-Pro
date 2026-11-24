"""Mocked Native support ticket UI smoke. Never touches real API/accounts."""
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
INDEX = (ROOT / "web/index.html").read_text(encoding="utf-8")
SUPPORT = (ROOT / "web/native_support_portal.js").read_text(encoding="utf-8")
START = INDEX.index('    <div id="central-support-overlay"')
END = INDEX.index('    <!-- Hộp thoại tùy chỉnh -->', START)
HTML = ('<!doctype html><html><head><meta charset="utf-8"><style>'
        '[hidden]{display:none!important}.app-modal-overlay{display:block}'
        '</style></head><body>'
        '<button id="central-support-nav" hidden>CSKH</button>' +
        INDEX[START:END] + '</body></html>')

TICKET_ID = "00000000-0000-0000-0000-000000000001"


def smoke(browser, role):
    page = browser.new_page()
    errors = []
    page.on('pageerror', lambda err: errors.append(str(err)))
    page.set_content(HTML)
    page.evaluate("""({role,id}) => {
        window.calls=[];
        window.confirm=()=>true;
        const ticket={id,subject:'QA demo support issue',status:'OPEN',
            created_by:{id:'creator',email:'customer@example.invalid'},
            assigned_to:null, diagnostic_context:{schema:'autopost.native-diagnostics.v1',app:{ui_version:'3.2'}},
            messages:[{sender:{email:'customer@example.invalid'},
                visibility:'CUSTOMER',body:'Need help'}]};
        window.mockTicket=ticket;
        window.pywebview={api:{
            central_support_diagnostics_preview:async errors => {
                window.previewErrors=errors;
                return {success:true,diagnostics_token:'mock-one-use-token',diagnostic_context:{
                    schema:'autopost.native-diagnostics.v1',recent_frontend_error_categories:errors}};
            },
            central_support_request:async (action,payload)=>{
            window.calls.push({action,payload});
            if(action==='list') return {success:true,role,tickets:[ticket]};
            if(action==='staff') return window.directoryUnavailable?{success:false,error:'Mock directory unavailable'}:{success:true,items:[{id:'00000000-0000-0000-0000-000000000002',role:'SUPPORT',email:'support@example.invalid'}]};
            if(action==='detail') return {success:true,ticket};
            if(action==='reply' || action==='escalate' || action==='status' || action==='assign')
                return {success:true,ticket};
            if(action==='create'||action==='incident') return {success:true,ticket};
            return {success:false,error:'Unknown test action'};
        }}};
    }""", {'role':role, 'id':TICKET_ID})
    page.add_script_tag(content=SUPPORT)
    page.evaluate("""role => {
        window.ticketPortal=window.AutoPostNativeSupportPortal.install();
        window.ticketPortal.setPrincipal({role,email:'qa@example.invalid'});
    }""", role)
    if role=='ADMIN':
        assert page.locator('#central-support-nav').is_hidden()
        page.evaluate('window.ticketPortal.setPrincipal(null)')
        assert not errors,errors
        page.close();return
    page.locator('#central-support-nav').wait_for(state='visible')
    page.locator('#central-support-nav').click()
    page.locator('#central-support-overlay').wait_for(state='visible')
    page.locator('#central-support-close').focus()
    page.keyboard.press('Shift+Tab')
    assert page.evaluate("document.querySelector('#central-support-overlay').contains(document.activeElement)")
    page.keyboard.press('Tab')
    assert page.evaluate("document.activeElement.id === 'central-support-close'")
    page.locator('.central-support-ticket').first.wait_for()
    page.locator('.central-support-ticket').first.click()
    page.wait_for_function("document.querySelector('#central-support-ticket-title').textContent==='QA demo support issue'")
    assert 'Need help' in page.locator('#central-support-thread').inner_text()
    page.locator('#central-support-ticket-diagnostics summary').click()
    assert 'ui_version' in page.locator('#central-support-ticket-diagnostics-text').inner_text()
    assert page.evaluate("window.calls.filter(x=>!['list','detail','staff'].includes(x.action)).length") == 0
    if role == 'USER':
        assert not page.locator('#central-support-internal-wrap').is_visible()
        assert not page.locator('#central-support-escalate').is_visible()
        assert not page.locator('#central-support-assignee-wrap').is_visible()
    else:
        page.locator('#central-support-internal-wrap').wait_for(state='visible')
        page.locator('#central-support-assignee-wrap').wait_for(state='visible')
    if role == 'SUPPORT':
        page.locator('#central-support-escalate').click()
        page.wait_for_function("window.calls.some(x=>x.action==='escalate')")
    page.locator('#central-support-reply-body').fill('Mock QA reply')
    page.locator('#central-support-reply button[type=submit]').click()
    page.wait_for_function("window.calls.some(x=>x.action==='reply')")
    assert page.evaluate("window.calls.some(x=>x.action==='reply' && x.payload.visibility === 'INTERNAL')") is False
    if role=='SUPPORT':
        page.evaluate("window.directoryUnavailable=true;window.mockTicket.assigned_to={id:'unavailable-assignee',email:'retained@example.invalid'}")
        page.locator('#central-support-refresh').click()
        page.wait_for_function("document.querySelector('#central-support-assignee').value==='unavailable-assignee'")
        assert page.locator('#central-support-save-assignee').is_disabled()
        assert page.locator('#central-support-assignee').is_disabled()
        assert not page.evaluate("window.calls.some(x=>x.action==='assign')")

    if role == 'USER':
        page.evaluate("""() => window.dispatchEvent(new ErrorEvent('error', {
            error: new TypeError('DO-NOT-LEAK-TEST-TOKEN'),
            filename: 'http://localhost/static/script.js?token=DO-NOT-LEAK-TEST-TOKEN'
        }))""")
        page.locator('#central-support-create-section summary').click()
        page.locator('#central-support-diagnostics-preview').wait_for(state='visible')
        assert 'script.js' in page.locator('#central-support-diagnostics-preview').inner_text()
        assert 'DO-NOT-LEAK-TEST-TOKEN' not in page.locator('#central-support-diagnostics-preview').inner_text()
        page.locator('#central-support-subject').fill('Mock QA diagnostic issue')
        page.locator('#central-support-description').fill('Mock description')
        page.locator('#central-support-create button[type=submit]').click()
        page.wait_for_function("window.calls.some(x=>x.action==='create')")
        payload = page.evaluate("window.calls.filter(x=>x.action==='create').at(-1).payload")
        assert payload['diagnostics_token'] == 'mock-one-use-token'
        assert 'diagnostic_context' not in payload

        page.locator('#central-support-create-section summary').click()
        page.locator('#central-support-diagnostics-opt-in').uncheck()
        page.locator('#central-support-subject').fill('Mock QA without diagnostics')
        page.locator('#central-support-description').fill('Mock description opt out')
        page.locator('#central-support-create button[type=submit]').click()
        page.wait_for_function("window.calls.filter(x=>x.action==='create').length===2")
        assert page.evaluate("window.calls.filter(x=>x.action==='create').at(-1).payload.diagnostics_token") is None
    else:
        page.locator('#central-support-create-section summary').click()
        assert page.locator('#central-support-create-section summary').inner_text()=='Báo sự cố nội bộ'
        page.locator('#central-support-subject').fill('Mock internal incident')
        page.locator('#central-support-description').fill('Internal report')
        page.locator('#central-support-create button[type=submit]').click()
        page.wait_for_function("window.calls.some(x=>x.action==='incident')")
        assert not page.evaluate("window.calls.some(x=>x.action==='create')")
    # Completed requests are read-only even if an old server advertises work permission.
    page.evaluate("window.mockTicket.status='CLOSED';window.mockTicket.can_work=true;window.mockTicket.can_close=false")
    page.locator('#central-support-refresh').click()
    page.wait_for_function("document.querySelector('#central-support-reply').hidden")
    assert not page.locator('#central-support-reply').is_visible()
    assert not page.locator('#central-support-escalate').is_visible()
    assert not page.get_by_role('button', name='Mở lại', exact=True).count()
    page.locator('#central-support-close').click()
    page.locator('#central-support-overlay').wait_for(state='hidden')
    # Never retain old ticket / diagnostics in DOM after sign-out or role switch.
    page.evaluate("window.ticketPortal.setPrincipal(null)")
    assert page.locator('#central-support-ticket-diagnostics-text').inner_text() == ''
    assert page.locator('#central-support-ticket-title').inner_text() == ''
    assert page.locator('#central-support-thread').inner_text() == ''
    assert page.locator('#central-support-list').inner_text() == ''
    assert not page.locator('#central-support-nav').is_visible()
    page.evaluate("window.ticketPortal.setPrincipal({role:'USER',email:'other-user@example.invalid'})")
    assert page.locator('#central-support-ticket-title').inner_text() == ''
    assert not errors, errors
    page.close()


def main():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel='chrome', headless=True)
        try:
            for role in ('USER','SUPPORT','ADMIN'):
                smoke(browser,role)
        finally:
            browser.close()
    print('NATIVE_SUPPORT_UI_SMOKE_PASS USER/SUPPORT/ADMIN, mock bridge, no real writes')


if __name__ == '__main__':
    main()
