"""Manual browser QA helpers for visible action labels."""
import json

def audit_buttons(page, stage):
    issues=page.evaluate("""() => Array.from(document.querySelectorAll('button, a.btn, a.portal-btn, a.guest-link')).flatMap(button => {
        if (!button.checkVisibility() || button.closest('.prompt-library-card,.ticket-card,.schedule-folder-toggle,.schedule-calendar-day')) return [];
        const rect=button.getBoundingClientRect(), style=getComputedStyle(button);
        const walker=document.createTreeWalker(button,NodeFilter.SHOW_TEXT);
        const lines=[]; let node;
        while(node=walker.nextNode()) {
            if(!node.textContent.trim() || node.parentElement.closest('svg,.ui-icon,.scan-button-icon,.themed-select-arrow'))continue;
            const range=document.createRange();range.selectNodeContents(node);
            for(const line of range.getClientRects())if(line.width && !lines.some(top=>Math.abs(top-line.top)<4))lines.push(line.top);
        }
        const clipped=button.scrollWidth>button.clientWidth+2;
        return lines.length>1 || clipped ? [{id:button.id, text:button.textContent.trim().slice(0,90), lines:lines.length, clipped, width:Math.round(rect.width)}] : [];
    })""")
    if issues: print('BUTTON AUDIT',page.viewport_size['width'],stage,json.dumps(issues,ensure_ascii=False),flush=True)
    assert not issues, (page.viewport_size, stage, issues)
    from ui_stability_assertions import audit_stability
    audit_stability(page, stage)  # No-op unless AUTOPOST_STABILITY_AUDIT is set.
    return issues
