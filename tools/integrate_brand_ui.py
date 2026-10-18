from pathlib import Path
root=Path(__file__).resolve().parents[1]
web=root/'web'
css=web/'style.css'
s=css.read_text(encoding='utf-8-sig')
addition='''

/* AutoPost Pro branded startup art */
.brand-splash {
    position: fixed;
    inset: 0;
    z-index: 99999;
    display: grid;
    place-items: center;
    background: #0d1117;
    opacity: 1;
    transition: opacity 220ms ease;
}
.brand-splash img {
    width: min(180px, 42vw);
    height: auto;
    max-height: 42vh;
    object-fit: contain;
}
.brand-splash-done {
    opacity: 0;
    pointer-events: none;
}
.brand-mark {
    background: transparent;
    border-radius: 0;
}
.brand-mark img {
    width: 100%;
    height: 100%;
    object-fit: contain;
}
@media (prefers-reduced-motion: reduce) {
    .brand-splash { transition: none; }
}
'''
if '/* AutoPost Pro branded startup art */' not in s:
    css.write_text(s+addition,encoding='utf-8')
for html in web.glob('*.html'):
    if html.name=='index.html':
        continue
    t=html.read_text(encoding='utf-8-sig')
    if '</head>' in t and '/static/assets/autopost-icon-256.png' not in t:
        t=t.replace('</head>','    <link rel="icon" type="image/png" href="/static/assets/autopost-icon-256.png">\n</head>',1)
        html.write_text(t,encoding='utf-8')
print('Branded CSS and shared favicon integrated into HTML pages.')
