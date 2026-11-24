"""Generate scoped production styles from the user-approved preview stylesheet."""
import re
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
source=re.sub(r'/\*.*?\*/','',(ROOT/'tools/preview_assets/map.css').read_text(encoding='utf-8'),flags=re.S)
colors={}

# The approved preview supplies layout. Both themes use the app's semantic colors.
palette = {
    'app-bg': '171717',
    'surface': '212121 232323 242424 252525',
    'surface-soft': '282828 2c2c2c',
    'map-bg': '1b1b1b',
    'map-card': '292929',
    'surface-raised': '333 343434 363636 383838 3a3a3a 3e3e3e',
    'control-bg': '303030',
    'control-hover': '373737',
    'glass-border': '393939 3c3c3c 3f3f3f 404040 414141 424242 444 454545 484848 494949 4c4c4c 4e4e4e 505050 555',
    'control-border': '5a5a5a 666 747474 757575 46584c',
    'text-main': 'ddd e7e7e7 ededed eee effaf3',
    'text-muted': 'a5a5a5 a7a7a7 aaa acacac b1b1b1 bbb bcbcbc bdbdbd c7c7c7 ccc aab9af b9cdbf ccd7ce',
    'primary': 'e6e6e6 dedede c3d6cd e1ede5 c4d2ca bfcec4 bacfc1 bacfc2 bbcec1 b3cbbd b4cabc b8ccbf a7c1af',
    'primary-hover': 'fff',
    'on-primary': '111 202020 222',
    'accent-soft': '2d342f 303632 303b34 323b35 3e4541',
    'accent-text': 'c9d5cf d6e0d9',
    'map-wire': '87998e 829b8b 8b9b91 7e9688 acc0b2',
    'success': '9ab5a4 9db7a5 a6bbaf 7f9e8a b4d0bf d8eddf',
    'status-warning': 'd4b47b',
    'danger': 'eab4b4',
}
palette_by_hex = {key: token for token, keys in palette.items() for key in keys.split()}


def color(match):
    value=match.group(0);key=value[1:].lower();colors[key]=value
    return 'var(--pc-'+key+')'


def split_selectors(value):
    parts=[];depth=0;start=0
    for i,c in enumerate(value):
        if c in '([':depth+=1
        elif c in ')]':depth-=1
        elif c==',' and depth==0:parts.append(value[start:i]);start=i+1
    parts.append(value[start:]);return parts


mapping={
    '#canvas':'.upload-map-viewport','#stage':'.upload-map-stage','#wires':'.upload-map-lines','#context':'.upload-map-context',
    '#editor':'.map-upload-dialog','#dialog-content':'.map-upload-modal-body','#dialog-status':'.uw-wizard-status',
    '.dialog-header':'.map-upload-dialog > .app-modal-header','.dialog-footer':'.map-upload-modal-footer',
    '.node':'.upload-map-node','.wire':'.workspace-wire',
    '.video-card':'.uw-video-card','.video-info':'.uw-video-info','.thumb':'.uw-thumb','.duration':'.uw-duration',
    '.list-group':'.publishing-list-group','.list-group-header':'.publishing-list-group > header','.list-group-columns':'.publishing-group-columns',
    '.list-toolbar':'.publishing-list-toolbar','.list-video':'.publishing-list-video','.list-videos':'.publishing-list-videos','.list-destinations':'.publishing-list-destinations',
    '.list-status':'.publishing-group-status','.list-destination':'.publishing-list-destination','.list-destination-heading':'.publishing-list-destination-heading','.destination-names':'.publishing-account-tags','.list-empty':'.publishing-list-empty',
    '#group-list':'.publishing-list-groups','#list-account-tools':'.publishing-account-directory > div','.account-directory':'.publishing-account-directory',
    '.main-nav':'.workspace-tabs','.view-switch':'.publishing-view-switch','.page-heading':'.publishing-view-header',
    '.canvas-toolbar':'.upload-map-toolbar','.canvas-shell':'.upload-flow','.canvas-footer':'.upload-map-footer',
    '#map-page':'#targets-page','#logs-page':'#activity-page','#dialog-title':'#map-dialog-title',
}


def selector(value):
    value=value.strip()
    if value in {'#editor-form','main'}:return None
    if value in {':root','body'}:return 'body.preview-parity'
    if value=='dialog::backdrop':return 'body.preview-parity .map-upload-overlay'
    if value=='dialog':return 'body.preview-parity .map-upload-dialog'
    for old,new in sorted(mapping.items(),key=lambda item:-len(item[0])):
        value=re.sub(re.escape(old)+r'(?![\w-])',lambda m:new,value)
    if value.startswith('button'):value=':where(.target-editor,.map-upload-dialog) '+value
    return 'body.preview-parity '+value


def parse(text,keyframes=False):
    out=[];at=0
    while at<len(text):
        brace=text.find('{',at)
        if brace<0:break
        header=text[at:brace].strip();depth=1;end=brace+1
        while end<len(text) and depth:
            if text[end]=='{':depth+=1
            elif text[end]=='}':depth-=1
            end+=1
        body=text[brace+1:end-1];at=end
        if header.startswith('@media'):out.append(header+'{'+parse(body)+'}')
        elif header.startswith('@keyframes'):out.append(header.replace('flow','uw-flow')+'{'+parse(body,True)+'}')
        else:
            selected=[selector(v) for v in split_selectors(header)] if not keyframes else [header]
            selected=[v for v in selected if v]
            if selected:out.append(','.join(selected)+'{'+re.sub(r'animation:flow\b','animation:uw-flow',re.sub(r'#[0-9a-fA-F]{3,8}\b',color,body))+'}')
    return '\n'.join(out)


body=parse(source)
unmapped = set(colors) - palette_by_hex.keys()
assert all(len(key) in (4, 8) for key in unmapped), f'Map new preview colors to theme tokens: {sorted(unmapped)}'
bindings = ['--pc-'+key+':'+('var(--'+palette_by_hex[key]+')' if key in palette_by_hex else value)
            for key, value in colors.items()]
result='/* Generated by tools/sync_upload_preview_css.py from the approved preview. */\n'+body+'\nbody.preview-parity{'+ ';'.join(bindings) +'}\n'
(ROOT/'web/upload_workspace.css').write_text(result,encoding='utf-8')
print('Generated preview-derived production CSS')
