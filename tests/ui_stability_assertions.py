"""Hover/focus stability audit for every visible control on the current page state.

Enabled from audit_buttons() when AUTOPOST_STABILITY_AUDIT is set:
  report - record issues in scratch/ui-stability/issues.jsonl and continue
  assert - also fail the calling smoke test
A control must keep its box, its text position and its layout-affecting styles when hovered or
focused; buttons and tabs must not clip their labels. Transitions are disabled while measuring so
the final hover state is compared, not an animation frame.
"""
import json
import os
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / 'scratch' / 'ui-stability'
CANDIDATES = ("button, a[href], [role=button], [role=tab], summary, label.account-choice, label.checkbox-label, "
              ".uw-video-card, .video-card, .upload-map-node, .publishing-list-group, .exception-row, "
              ".themed-select-trigger, .themed-datetime-trigger, input[type=checkbox]")
_seen = set()

MARK = """(selector) => {
    document.querySelectorAll('[data-stability-probe]').forEach(n => n.removeAttribute('data-stability-probe'));
    const items = [];
    for (const node of document.querySelectorAll(selector)) {
        if (items.length >= 160 || !node.checkVisibility({checkOpacity: true, checkVisibilityCSS: true})) continue;
        const r = node.getBoundingClientRect();
        if (r.width < 2 || r.height < 2 || r.bottom < 0 || r.right < 0 || r.top > innerHeight || r.left > innerWidth) continue;
        const cx = Math.min(innerWidth - 2, Math.max(1, r.left + r.width / 2)), cy = Math.min(innerHeight - 2, Math.max(1, r.top + r.height / 2));
        const hit = document.elementFromPoint(cx, cy);
        const label = (node.getAttribute('aria-label') || node.textContent || '').trim().replace(/\\s+/g, ' ').slice(0, 60);
        const key = node.tagName + '.' + [...node.classList].sort().join('.') + '|' + label + '|' + Math.round(r.width / 8);
        node.dataset.stabilityProbe = String(items.length);
        items.push({index: items.length, key, label, cls: node.className && String(node.className).slice(0, 80),
                    tag: node.tagName.toLowerCase(), x: cx, y: cy, hoverable: !!hit && (hit === node || node.contains(hit))});
    }
    return items;
}"""

MEASURE = """(index) => {
    const node = document.querySelector(`[data-stability-probe="${index}"]`);
    if (!node) return null;
    const r = node.getBoundingClientRect(), s = getComputedStyle(node);
    let text = null;
    const walker = document.createTreeWalker(node, NodeFilter.SHOW_TEXT);
    for (let t = walker.nextNode(); t; t = walker.nextNode()) {
        if (!t.textContent.trim() || !t.parentElement.checkVisibility()) continue;
        const range = document.createRange(); range.selectNodeContents(t);
        const box = range.getBoundingClientRect(); if (box.width) { text = [box.left, box.top, box.width]; break; }
    }
    const props = ['transform', 'borderTopWidth', 'borderRightWidth', 'borderBottomWidth', 'borderLeftWidth', 'paddingTop',
                   'paddingRight', 'paddingBottom', 'paddingLeft', 'fontWeight', 'fontSize', 'letterSpacing', 'marginTop', 'marginLeft'];
    const clipped = ['BUTTON', 'A', 'SUMMARY'].includes(node.tagName) || ['tab', 'button'].includes(node.getAttribute('role'))
        ? node.scrollWidth > node.clientWidth + 1 && s.overflowX !== 'visible' || node.scrollWidth > node.clientWidth + 2 : false;
    return {box: [r.left, r.top, r.width, r.height], text, style: Object.fromEntries(props.map(p => [p, s[p]])), clipped};
}"""

# Siblings that differ only by state (selected tab, active step, pressed chip) must share every
# layout-affecting style; otherwise switching state nudges text or neighbours.
STATE_SIBLINGS = """() => {
    const props = ['borderTopWidth','borderRightWidth','borderBottomWidth','borderLeftWidth','paddingTop','paddingRight',
                   'paddingBottom','paddingLeft','fontWeight','fontSize','letterSpacing','transform','height','minWidth'];
    const stateClass = /^(active|selected|is-[\w-]+|current|open|checked|picked)$/;
    const isStateful = n => n.matches('[aria-selected],[aria-pressed],[aria-current],[aria-expanded],.active,.selected,.picked,[class*="is-"]');
    const groups = new Map();
    for (const node of document.querySelectorAll('button,[role=tab],a,label,summary,.uw-video-card,.account-choice')) {
        if (!node.parentElement || !isStateful(node) || !node.checkVisibility()) continue;
        const base = [...node.classList].filter(c => !stateClass.test(c)).sort().join('.');
        const key = node.tagName + '|' + base;
        if (!groups.has(node.parentElement)) groups.set(node.parentElement, new Map());
        const bucket = groups.get(node.parentElement);
        if (!bucket.has(key)) bucket.set(key, []);
        bucket.get(key).push(node);
    }
    const issues = [];
    for (const bucket of groups.values()) for (const members of bucket.values()) {
        if (members.length < 2) continue;
        const styles = members.map(n => getComputedStyle(n));
        const differs = props.filter(p => new Set(styles.map(s => s[p])).size > 1);
        if (differs.length) issues.push({tag: members[0].tagName.toLowerCase(), class: String(members[0].className).slice(0, 80),
            labels: members.slice(0, 4).map(n => (n.textContent || '').trim().slice(0, 24)),
            differs: Object.fromEntries(differs.map(p => [p, [...new Set(styles.map(s => s[p]))]]))});
    }
    return issues;
}"""

NO_MOTION = ("*,*::before,*::after{transition:none!important;animation-duration:0s!important;"
             "animation-delay:0s!important;caret-color:transparent!important}")


def _diff(before, after, tolerance=0.3):
    # Size and text position relative to the control itself: a scroll still settling from the
    # previous test step moves the whole box and is not a defect. Transform/margin moves are
    # still caught through the style comparison below.
    problems = []
    resized = [round(after['box'][i] - before['box'][i], 2) for i in (2, 3)]
    if any(abs(value) > tolerance for value in resized):
        problems.append({'size_delta': resized})
    if before['text'] and after['text']:
        relative = lambda m: [m['text'][0] - m['box'][0], m['text'][1] - m['box'][1], m['text'][2]]
        shift = [round(b - a, 2) for a, b in zip(relative(before), relative(after))]
        if any(abs(value) > tolerance for value in shift):
            problems.append({'text_delta': shift})
    changed = {key: [before['style'][key], after['style'][key]] for key in before['style']
               if before['style'][key] != after['style'][key]}
    if changed:
        problems.append({'style': changed})
    return problems


def audit_stability(page, stage):
    mode = os.environ.get('AUTOPOST_STABILITY_AUDIT')
    if not mode:
        return []
    OUT.mkdir(parents=True, exist_ok=True)
    width = page.viewport_size['width']
    theme = page.evaluate("document.documentElement.dataset.theme || 'auto'")
    style = page.add_style_tag(content=NO_MOTION)
    issues, items, checked = [], [], 0
    try:
        previous = page.evaluate_handle("document.activeElement === document.body ? null : document.activeElement")
        items = page.evaluate(MARK, CANDIDATES)
        for item in items:
            key = (item['key'], theme, width)
            if key in _seen:
                continue
            _seen.add(key)
            checked += 1
            base = page.evaluate(MEASURE, item['index'])
            if not base:
                continue
            found = []
            if base['clipped']:
                found.append({'clipped': True})
            if item['hoverable']:
                page.mouse.move(item['x'], item['y'])
                page.evaluate("new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")
                hovered = page.evaluate(MEASURE, item['index'])
                page.mouse.move(1, 1)
                if hovered:
                    found += [{'state': 'hover', **problem} for problem in _diff(base, hovered)]
            # Only topmost controls: focusing something behind an open dialog can close that dialog.
            focused = item['hoverable'] and page.evaluate("""(index) => {const n=document.querySelector(`[data-stability-probe="${index}"]`);
                if(!n||n.disabled||n.matches('label,.uw-video-card,.video-card,.upload-map-node,.publishing-list-group,.exception-row'))return false;
                n.focus({preventScroll:true,focusVisible:true});return document.activeElement===n;}""", item['index'])
            if focused:
                page.evaluate("new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")
                after_focus = page.evaluate(MEASURE, item['index'])
                page.evaluate("(previous) => previous ? previous.focus({preventScroll:true}) : document.activeElement?.blur()", previous)
                if after_focus:
                    found += [{'state': 'focus', **problem} for problem in _diff(base, after_focus)]
            if found:
                issues.append({'stage': stage, 'width': width, 'theme': theme, 'tag': item['tag'], 'class': item['cls'],
                               'label': item['label'], 'problems': found})
        for group in page.evaluate(STATE_SIBLINGS):
            key = ('state', group['class'], tuple(group['labels']), theme, width)
            if key not in _seen:
                _seen.add(key)
                issues.append({'stage': stage, 'width': width, 'theme': theme, 'tag': group['tag'], 'class': group['class'],
                               'label': ' / '.join(group['labels']), 'problems': [{'state_siblings': group['differs']}]})
    finally:
        page.evaluate("document.querySelectorAll('[data-stability-probe]').forEach(n => n.removeAttribute('data-stability-probe'))")
        style.evaluate("node => node.remove()")
        page.mouse.move(1, 1)
    with (OUT / 'checked.jsonl').open('a', encoding='utf-8') as stream:
        stream.write(json.dumps({'stage': stage, 'width': width, 'theme': theme, 'controls': len(items),
                                 'measured': checked, 'issues': len(issues)}, ensure_ascii=False) + '\n')
    if issues:
        with (OUT / 'issues.jsonl').open('a', encoding='utf-8') as stream:
            for issue in issues:
                stream.write(json.dumps(issue, ensure_ascii=False) + '\n')
        print('STABILITY AUDIT', width, stage, len(issues), flush=True)
    if mode == 'assert':
        assert not issues, (stage, issues[:5])
    return issues
