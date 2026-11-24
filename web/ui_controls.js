/* Shared custom controls for static and dynamically rendered app forms. */
/* Available at script load (before DOMContentLoaded) for the publishing scripts that follow. */
(()=>{
    'use strict';
    // IANA zones: the user's own zone is the default; editing picks from the standard list.
    const FALLBACK=['UTC','Asia/Ho_Chi_Minh','Asia/Bangkok','Asia/Jakarta','Asia/Singapore','Asia/Shanghai','Asia/Hong_Kong','Asia/Taipei','Asia/Tokyo','Asia/Seoul','Asia/Manila','Asia/Kolkata','Asia/Dubai','Australia/Sydney','Pacific/Auckland','Europe/London','Europe/Paris','Europe/Berlin','Europe/Moscow','America/New_York','America/Chicago','America/Denver','America/Los_Angeles','America/Sao_Paulo'];
    // Chromium still lists some pre-2014 names; show and save the current IANA names instead.
    const MODERN={'Asia/Saigon':'Asia/Ho_Chi_Minh','Asia/Calcutta':'Asia/Kolkata','Asia/Katmandu':'Asia/Kathmandu','Asia/Rangoon':'Asia/Yangon','Europe/Kiev':'Europe/Kyiv','Atlantic/Faeroe':'Atlantic/Faroe','Pacific/Truk':'Pacific/Chuuk','Pacific/Ponape':'Pacific/Pohnpei','Pacific/Enderbury':'Pacific/Kanton','America/Godthab':'America/Nuuk','Asia/Ulan_Bator':'Asia/Ulaanbaatar'};
    const modern=zone=>MODERN[zone]||zone;
    let cache=null;
    const offset=(zone,at)=>{try{const name=new Intl.DateTimeFormat('en-US',{timeZone:zone,timeZoneName:'longOffset'}).formatToParts(at).find(part=>part.type==='timeZoneName')?.value||'GMT';const m=/GMT([+-])(\d{1,2}):?(\d{2})?/.exec(name);return m?(m[1]==='-'?-1:1)*(Number(m[2])*60+Number(m[3]||0)):0;}catch(_){return null;}};
    const label=(zone,minutes)=>{const abs=Math.abs(minutes);return `(UTC${minutes<0?'-':'+'}${String(Math.floor(abs/60)).padStart(2,'0')}:${String(abs%60).padStart(2,'0')}) ${zone.replaceAll('_',' ')}`;};
    function list(){
        if(cache)return cache;
        const now=new Date();let names=[];
        try{names=Intl.supportedValuesOf('timeZone');}catch(_){}
        if(!names.length)names=FALLBACK;
        names=[...new Set(['UTC',...names.map(modern)])];
        cache=names.map(zone=>({zone,minutes:offset(zone,now)})).filter(item=>item.minutes!==null)
            .sort((a,b)=>a.minutes-b.minutes||a.zone.localeCompare(b.zone)).map(item=>({value:item.zone,label:label(item.zone,item.minutes)}));
        return cache;
    }
    function detect(){
        let zone='';try{zone=modern(Intl.DateTimeFormat().resolvedOptions().timeZone||'');}catch(_){}
        // Windows maps Vietnam to its shared UTC+07 zone (Bangkok); a Vietnamese system means Ho Chi Minh City.
        const vietnamese=[...(navigator.languages||[]),navigator.language,Intl.DateTimeFormat().resolvedOptions().locale].some(code=>String(code||'').toLowerCase().startsWith('vi'));
        if(zone==='Asia/Bangkok'&&vietnamese)zone='Asia/Ho_Chi_Minh';
        return zone||'Asia/Ho_Chi_Minh';
    }
    function fill(select,value){
        const target=value||detect();
        if(!select.options.length)for(const item of list())select.add(new Option(item.label,item.value));
        // A saved zone outside this browser's list (for example an old alias) is kept, never replaced.
        if(![...select.options].some(option=>option.value===target)){const minutes=offset(target,new Date());select.add(new Option(minutes===null?target:label(target,minutes),target),0);}
        select.value=target;return select;
    }
    window.AutoPostTimeZones={detect,list,fill};
    // Reserve the widest of a button's labels so changing state never resizes it or moves its neighbours.
    function set(target,text,variants=[]){
        let current=target.querySelector(':scope > .stable-label > .stable-label-current');
        if(!current){
            const stack=document.createElement('span');stack.className='stable-label';
            current=document.createElement('span');current.className='stable-label-current';stack.append(current);
            const icons=[...target.children].filter(node=>node.matches('svg,.ui-icon,.scan-button-icon'));
            target.replaceChildren(...icons,stack);
        }
        current.textContent=text;
        const stack=current.parentElement;stack.querySelectorAll('.stable-label-reserve').forEach(node=>node.remove());
        for(const variant of new Set(variants))if(variant&&variant!==text){const reserve=document.createElement('span');reserve.className='stable-label-reserve';reserve.textContent=variant;reserve.setAttribute('aria-hidden','true');stack.append(reserve);}
        return target;
    }
    window.AutoPostStableLabel={set};
})();
document.addEventListener('DOMContentLoaded',()=>{
    'use strict';
    const selects=new Map(),dates=new Map();let active=null,queued=false,sequence=0;
    const make=(tag,cls)=>{const n=document.createElement(tag);if(cls)n.className=cls;return n;};
    const nameFor=input=>input.getAttribute('aria-label')||[...((input.labels?.[0]||input.closest('label'))?.childNodes||[])].filter(n=>n.nodeType===Node.TEXT_NODE).map(n=>n.textContent).join(' ').trim()||input.getAttribute('title')||'Chọn giá trị';
    function close(restore=false){if(!active)return;const current=active;active=null;current.menu.hidden=true;current.menu.classList.remove('is-open');current.trigger.classList.remove('is-open');current.trigger.setAttribute('aria-expanded','false');if(restore&&current.trigger.isConnected&&current.trigger.checkVisibility())current.trigger.focus({preventScroll:true});}
    function position(control){const rect=control.trigger.getBoundingClientRect(),width=Math.min(Math.max(rect.width,180),innerWidth-24);control.menu.style.width=width+'px';control.menu.style.maxHeight=Math.min(280,innerHeight-32)+'px';const height=control.menu.offsetHeight;control.menu.style.left=Math.max(12,Math.min(rect.left,innerWidth-width-12))+'px';control.menu.style.top=(rect.bottom+height+8<innerHeight?rect.bottom+5:Math.max(12,rect.top-height-5))+'px';}
    function enhanceSelect(input){
        if(input.multiple||input.size>1||input.hidden||input.closest('.select-shell'))return;
        const shell=make('span','select-shell ui-select-shell'+(['schedule-mode','schedule-interval-unit'].includes(input.id)?' schedule-select-shell':''));input.before(shell);shell.append(input);input.tabIndex=-1;input.setAttribute('aria-hidden','true');
        const trigger=make('button','themed-select-trigger');trigger.type='button';trigger.setAttribute('aria-label',nameFor(input));trigger.setAttribute('aria-haspopup','listbox');trigger.setAttribute('aria-expanded','false');
        const text=make('span','themed-select-value'),arrow=make('span','themed-select-arrow');arrow.textContent='⌄';arrow.setAttribute('aria-hidden','true');trigger.append(text,arrow);shell.append(trigger);
        const menu=make('div','themed-select-menu ui-select-popover');menu.id='autopost-select-'+(++sequence);menu.setAttribute('role','listbox');menu.setAttribute('aria-label',nameFor(input));menu.hidden=true;trigger.setAttribute('aria-controls',menu.id);document.body.append(menu);
        let signature='',typed='',typedAt=0;const control={input,shell,trigger,menu,refresh,open,destroy(){if(active===control)close();menu.remove();}};selects.set(input,control);
        function refresh(){const title=input.selectedOptions[0]?.textContent||'Chọn';if(text.textContent!==title)text.textContent=title;if(trigger.title!==title)trigger.title=title;if(trigger.disabled!==input.disabled)trigger.disabled=input.disabled;
            const next=JSON.stringify([...input.options].map(o=>[o.textContent,o.value,o.disabled,o.selected]));if(next===signature)return;signature=next;menu.replaceChildren();[...input.options].filter(option=>!option.hidden).forEach(option=>{const item=make('button','themed-select-option');item.type='button';item.setAttribute('role','option');item.setAttribute('aria-selected',String(option.selected));item.disabled=option.disabled||Boolean(option.closest('optgroup')?.disabled);item.textContent=option.textContent;item.addEventListener('click',()=>{if(input.disabled||input.closest('[inert]'))return;input.value=option.value;input.dispatchEvent(new Event('change',{bubbles:true}));refresh();close(true);});menu.append(item);});
        }
        function open(){if(input.disabled||input.closest('[inert]'))return;close();window.AutoPostControlFactory?.closeDateTimePicker();refresh();menu.hidden=false;position(control);menu.classList.add('is-open');trigger.classList.add('is-open');trigger.setAttribute('aria-expanded','true');active=control;(menu.querySelector('[aria-selected=true]:not(:disabled)')||menu.querySelector('button:not(:disabled)'))?.focus({preventScroll:true});}
        trigger.addEventListener('click',()=>active===control?close():open());
        trigger.addEventListener('keydown',e=>{if(e.key==='ArrowDown'||e.key==='ArrowUp'){e.preventDefault();open();}});
        menu.addEventListener('keydown',e=>{const items=[...menu.querySelectorAll('button:not(:disabled)')],i=items.indexOf(document.activeElement);if(e.key==='Escape'){e.preventDefault();e.stopPropagation();close(true);}else if(e.key==='Tab'){close(true);}else if(['ArrowDown','ArrowUp','Home','End'].includes(e.key)){e.preventDefault();const next=e.key==='Home'?0:e.key==='End'?items.length-1:(i+(e.key==='ArrowDown'?1:-1)+items.length)%items.length;items[next]?.focus();}else if(e.key.length===1&&!e.ctrlKey&&!e.metaKey&&!e.altKey){const now=Date.now();typed=(now-typedAt<900?typed:'')+e.key.toLocaleLowerCase('vi');typedAt=now;const key=item=>item.textContent.toLocaleLowerCase('vi').replace(/^\([^)]*\)\s*/,'').replaceAll('_',' ');if(typed.length===1)(items.find((item,index)=>index>i&&key(item).startsWith(typed))||items.find(item=>key(item).startsWith(typed)))?.focus();else(items.find(item=>key(item).startsWith(typed))||items.find(item=>key(item).includes(typed)))?.focus();}});
        input.addEventListener('change',()=>{refresh();trigger.removeAttribute('aria-invalid');});input.addEventListener('invalid',e=>{e.preventDefault();trigger.setAttribute('aria-invalid','true');trigger.focus();});refresh();
    }
    function refresh(){queued=false;
        for(const [input,control] of selects){if(!input.isConnected){control.destroy();selects.delete(input);}else{control.refresh();if(active===control&&(!control.trigger.checkVisibility()||input.closest('[inert]')))close();}}
        for(const [input,control] of dates){if(!input.isConnected){control.destroy();dates.delete(input);}else{control.refresh();if(!control.popover.hidden&&(!control.trigger.checkVisibility()||input.closest('[inert]')))control.close();}}
        document.querySelectorAll('select').forEach(input=>{if(!selects.has(input))enhanceSelect(input);});
        document.querySelectorAll('input[type=datetime-local]').forEach(input=>{
            if(input.hidden||dates.has(input)||input.closest('.video-detail-overlay[hidden]'))return;
            const control=window.AutoPostControlFactory?.enhanceDateTimeInput(input);
            if(control)dates.set(input,control);
        });
    }
    function queue(){if(queued)return;queued=true;requestAnimationFrame(refresh);}
    new MutationObserver(queue).observe(document.body,{subtree:true,childList:true,attributes:true,attributeFilter:['hidden','inert','disabled']});
    document.addEventListener('pointerdown',e=>{if(active&&!active.shell.contains(e.target)&&!active.menu.contains(e.target))close();},true);
    document.addEventListener('keydown',e=>{if(e.key==='Escape'&&active){e.preventDefault();e.stopPropagation();close(true);}},true);
    document.addEventListener('change',queue);window.addEventListener('resize',()=>{if(active)position(active);});window.addEventListener('scroll',()=>{if(active)position(active);},true);
    document.addEventListener('autopost-identity',()=>{close();window.AutoPostControlFactory?.closeDateTimePicker();});
    // Buttons whose label changes with state reserve their widest label from the start.
    for(const [selector,variants] of [['#btn-scan .scan-button-text',['Quét lại','Đang quét']],['#btn-ai-gen',['Đang tạo mô tả…','Đang thử lại AI…']],['#btn-retry-missing-ai',['Đang tạo mô tả…','Đang thử lại AI…']]]){
        const target=document.querySelector(selector);if(!target)continue;
        const idle=target.querySelector('.stable-label-current')?.textContent||target.textContent.trim();
        if(target.matches('button'))target.dataset.idleLabel??=idle;
        window.AutoPostStableLabel.set(target,idle,[idle,...variants]);
    }
    window.AutoPostUIControls={refresh:queue,close:()=>{close();window.AutoPostControlFactory?.closeDateTimePicker();}};
    refresh();
});
window.AutoPostPlatformIcon = platform => {
    const icon = document.createElement('span');
    icon.className = 'platform-brand-icon';
    icon.dataset.platform = platform;
    icon.setAttribute('aria-hidden', 'true');
    return icon;
};
