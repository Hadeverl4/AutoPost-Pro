document.addEventListener('DOMContentLoaded', () => {
    'use strict';
    const list = document.getElementById('video-list');
    if (!list || !window.AutoPostGroupSchedule) return;
    const field = (card, selector) => window.AutoPostVideoFields.one(card, selector);
    const cards = () => [...list.children].filter(node => node.matches('.video-card'));
    const visible = () => cards().filter(card => card.getClientRects().length && !card.hidden).sort((a,b) => {const x=a.getBoundingClientRect(),y=b.getBoundingClientRect();return x.top-y.top || x.left-y.left;});
    const selected = new Set(), folders = new Map(), collapsed = new Set();
    let anchor = null, pending = false, previousFocus = null, preview = null;
    const bar = document.createElement('div');
    bar.className = 'video-group-toolbar';
    bar.innerHTML = '<span data-group-count role="status">Chưa bôi chọn video</span><button type="button" class="btn secondary" data-group-schedule disabled>Hẹn lịch nhóm</button><button type="button" class="btn secondary" data-group-clear disabled>Bỏ bôi chọn</button><small>Kéo trên vùng trống để khoanh chọn · Ctrl/Cmd + click để thêm · Shift + click để chọn dải · Chuột phải để hẹn lịch</small>';
    list.before(bar);
    const openButton = bar.querySelector('[data-group-schedule]');
    const clearButton = bar.querySelector('[data-group-clear]');
    function updateSelection() {
        for (const card of selected) if (!card.isConnected) selected.delete(card);
        for (const card of cards()) card.classList.toggle('is-group-selected', selected.has(card));
        bar.querySelector('[data-group-count]').textContent = selected.size ? `Đã bôi chọn ${selected.size} video` : 'Chưa bôi chọn video';
        openButton.disabled = clearButton.disabled = !selected.size;
    }
    function choose(card, event) {
        if (event.shiftKey && anchor && visible().includes(anchor)) {
            const all = visible(), a = all.indexOf(anchor), b = all.indexOf(card);
            if (!event.ctrlKey && !event.metaKey) selected.clear();
            all.slice(Math.min(a, b), Math.max(a, b) + 1).forEach(node => selected.add(node));
        } else {
            if (selected.has(card)) selected.delete(card); else selected.add(card);
            anchor = card;
        }
        updateSelection();
    }
    clearButton.addEventListener('click', () => { selected.clear(); updateSelection(); });
    const interactive = 'input,textarea,select,button,a,[contenteditable="true"],.schedule-folder';
    list.addEventListener('click', event => {
        const card = event.target.closest('.video-card');
        if (!card || event.target.closest(interactive) || !(event.ctrlKey || event.metaKey || event.shiftKey)) return;
        event.preventDefault(); event.stopImmediatePropagation(); choose(card, event);
    }, true);
    list.addEventListener('keydown', event => {
        if (event.key === ' ' && event.target.matches('.video-card-summary') && (event.ctrlKey || event.metaKey || event.shiftKey)) {
            event.preventDefault(); event.stopImmediatePropagation(); choose(event.target.closest('.video-card'), event);
        }
    }, true);
    const marquee = document.createElement('div'); marquee.className = 'video-group-marquee'; marquee.hidden = true;
    document.body.append(marquee);
    let drag = null, suppressClick = false;
    list.addEventListener('pointerdown', event => {
        if (pending || event.button !== 0 || event.target !== list) return;
        drag = {x:event.clientX, y:event.clientY, base:event.ctrlKey || event.metaKey ? new Set(selected) : new Set(), moved:false};
        list.setPointerCapture(event.pointerId);
        event.preventDefault();
    });
    list.addEventListener('pointermove', event => {
        if (!drag) return;
        if (Math.hypot(event.clientX - drag.x, event.clientY - drag.y) < 5 && !drag.moved) return;
        drag.moved = true;
        const box = {left:Math.min(drag.x,event.clientX), top:Math.min(drag.y,event.clientY), right:Math.max(drag.x,event.clientX), bottom:Math.max(drag.y,event.clientY)};
        marquee.hidden = false;
        Object.assign(marquee.style, {left:box.left+'px', top:box.top+'px', width:(box.right-box.left)+'px', height:(box.bottom-box.top)+'px'});
        selected.clear(); drag.base.forEach(card => selected.add(card));
        visible().forEach(card => {
            const r = card.getBoundingClientRect();
            if (r.left < box.right && r.right > box.left && r.top < box.bottom && r.bottom > box.top) selected.add(card);
        });
        updateSelection();
    });
    function endDrag(event) {
        if (!drag) return;
        suppressClick = drag.moved; drag = null; marquee.hidden = true;
        if (list.hasPointerCapture(event.pointerId)) list.releasePointerCapture(event.pointerId);
        setTimeout(() => { suppressClick = false; }, 0);
    }
    list.addEventListener('pointerup', endDrag);
    list.addEventListener('pointercancel', endDrag);
    list.addEventListener('click', event => { if (suppressClick) {event.preventDefault(); event.stopImmediatePropagation();} }, true);

    const menu = document.createElement('div'); menu.className = 'video-group-menu'; menu.hidden = true; menu.setAttribute('role','menu');
    const menuButton = document.createElement('button'); menuButton.type = 'button'; menuButton.setAttribute('role','menuitem');
    menu.append(menuButton); document.body.append(menu);
    function closeMenu(restore = false) { menu.hidden = true; if (restore && previousFocus?.isConnected) previousFocus.focus(); }
    list.addEventListener('contextmenu', event => {
        const card = event.target.closest('.video-card');
        if (!card || event.target.closest(interactive) || pending) return;
        event.preventDefault();
        if (!selected.has(card)) { selected.clear(); selected.add(card); anchor = card; updateSelection(); }
        previousFocus = card.querySelector('.video-card-summary');
        menuButton.textContent = `Hẹn lịch cho ${selected.size} video`;
        menu.hidden = false;
        const r = menu.getBoundingClientRect();
        menu.style.left = Math.max(8,Math.min(event.clientX,document.documentElement.clientWidth-r.width-8))+'px';
        menu.style.top = Math.max(8,Math.min(event.clientY,innerHeight-r.height-8))+'px';
        menuButton.focus();
    });
    document.addEventListener('pointerdown', event => {if (!menu.contains(event.target)) closeMenu();});
    document.addEventListener('keydown', event => {if(event.key==='Escape' && !menu.hidden) {event.preventDefault();closeMenu(true);}});
    window.addEventListener('scroll', () => closeMenu(), true);
    window.addEventListener('resize', () => closeMenu());

    const overlay = document.createElement('div'); overlay.className = 'app-modal-overlay video-group-overlay'; overlay.hidden = true;
    overlay.innerHTML = `<section class="app-modal-dialog video-group-dialog" role="dialog" aria-modal="true" aria-labelledby="video-group-title">
        <header class="app-modal-header"><h2 id="video-group-title">Hẹn lịch nhóm video</h2><button type="button" class="btn secondary" data-group-close>Đóng</button></header>
        <div class="video-group-body"><p data-group-description></p>
        <label>Kiểu lịch<select data-group-mode><option value="same">Cùng ngày và giờ</option><option value="interval">Giãn cách từ giờ bắt đầu</option></select></label>
        <label>Ngày giờ bắt đầu<input type="datetime-local" data-group-start required></label>
        <div class="video-group-interval" hidden><label>Khoảng cách<input type="number" data-group-gap min="1" max="10080" value="1"></label><label>Đơn vị<select data-group-unit><option value="days">Ngày</option><option value="hours">Giờ</option><option value="minutes">Phút</option></select></label></div>
        <p data-group-message role="status">Xem trước lịch trước khi áp dụng.</p>
        <div class="video-group-preview"></div></div>
        <footer class="video-group-footer"><button type="button" class="btn secondary" data-group-preview>Xem trước</button><button type="button" class="btn primary" data-group-apply disabled>Áp dụng và tạo folder</button></footer>
        </section>`;
    document.body.append(overlay);
    const get = selector => overlay.querySelector(selector);
    const close = get('[data-group-close]'), apply = get('[data-group-apply]'), previewButton = get('[data-group-preview]');
    let targets = [], groupId = '';
    const invalidate = () => {preview=null; apply.disabled=true; get('.video-group-preview').replaceChildren();get('[data-group-message]').textContent='Xem trước lịch trước khi áp dụng.';};
    function openDialog() {
        const source = menu.contains(document.activeElement) ? previousFocus : document.activeElement;
        updateSelection(); closeMenu(); if (!selected.size || pending) return;
        previousFocus = source;
        targets = cards().filter(card => selected.has(card));
        groupId = 'group-' + [...crypto.getRandomValues(new Uint32Array(4))].map(n=>n.toString(16).padStart(8,'0')).join('');
        get('[data-group-description]').textContent = `${targets.length} video bôi chọn · Chỉ cập nhật lịch của nhóm này. Folder là nhóm trên giao diện, file gốc giữ nguyên.`;
        get('[data-group-start]').value = field(targets[0],'.time-input')?.value || document.getElementById('start-time').value;
        invalidate(); overlay.hidden=false; overlay.classList.add('is-open'); document.body.classList.add('app-modal-open');close.focus();
    }
    function dismiss() {
        if (pending) return;
        overlay.hidden=true;overlay.classList.remove('is-open');
        if (!document.querySelector('.app-modal-overlay.is-open')) document.body.classList.remove('app-modal-open');
        (previousFocus?.isConnected ? previousFocus : openButton).focus();
    }
    openButton.addEventListener('click', openDialog); menuButton.addEventListener('click',openDialog);
    close.addEventListener('click',dismiss);
    overlay.addEventListener('click',event=>{if(event.target===overlay)dismiss();});
    overlay.addEventListener('keydown',event=>{
        if(event.key==='Escape'){event.preventDefault();event.stopPropagation();dismiss();}
        if(event.key==='Tab') {
            if(pending){event.preventDefault();return;}
            const nodes=[...overlay.querySelectorAll('button:not([disabled]),input:not([disabled]),select:not([disabled])')].filter(n=>n.getClientRects().length);
            const first=nodes[0],last=nodes.at(-1);
            if(event.shiftKey&&document.activeElement===first){event.preventDefault();last.focus();}
            else if(!event.shiftKey&&document.activeElement===last){event.preventDefault();first.focus();}
        }
    });
    overlay.querySelectorAll('input,select').forEach(node=>node.addEventListener('input',invalidate));
    get('[data-group-mode]').addEventListener('change',()=>{get('.video-group-interval').hidden=get('[data-group-mode]').value==='same';invalidate();});
    previewButton.addEventListener('click',()=>{
        try {
            const start=get('[data-group-start]').value;
            if(!start || !Number.isFinite(new Date(start).getTime())) throw new Error('Hãy chọn ngày và giờ đăng.');
            const dates=get('[data-group-mode]').value==='same' ? targets.map(()=>start) : window.SchedulePlanner.generate({start,mode:'interval',unit:get('[data-group-unit]').value,interval:get('[data-group-gap]').value},targets.length);
            window.AutoPostGroupSchedule.validate(targets,dates);
            const body=get('.video-group-preview');body.replaceChildren();
            targets.forEach((card,i)=>{const row=document.createElement('div'),name=document.createElement('strong'),time=document.createElement('time');name.textContent=field(card,'.file-name').textContent;time.textContent=dates[i].replace('T',' ');row.append(name,time);body.append(row);});
            preview=dates;apply.disabled=false;get('[data-group-message]').textContent=`Đã xem trước ${targets.length} video. Áp dụng để lưu lịch và gom vào folder.`;
        } catch(error) {invalidate();get('[data-group-message]').textContent=error.message;}
    });
    apply.addEventListener('click',async()=>{
        if(!preview || pending) return;
        targets.forEach(card=>{card._groupAnimationRect=card.getBoundingClientRect();});
        pending=true;const dates=preview;
        overlay.querySelectorAll('input,select,button').forEach(node=>{node.disabled=true;});
        get('[data-group-message]').textContent='Đang lưu lịch nhóm…';
        try {
            await window.AutoPostGroupSchedule.apply(targets,dates,groupId);
            collapsed.add(groupId); refreshFolders();
            const folder=folders.get(groupId);
            folder?.scrollIntoView({block:'nearest',behavior:'instant'});
            if(folder && !matchMedia('(prefers-reduced-motion: reduce)').matches) {
                folder.animate([{transform:'scale(.97)',opacity:.5},{transform:'scale(1)',opacity:1}],{duration:320,easing:'ease-out'});
                // Animate lightweight card ghosts into the folder without detaching live cards.
                const dest=folder.getBoundingClientRect();
                targets.slice(0,8).forEach((card,i)=>{
                    const ghost=document.createElement('div');ghost.className='video-group-ghost';ghost.textContent=field(card,'.file-name').textContent;
                    const r=card._groupAnimationRect;
                    if(!r || r.bottom<0 || r.top>innerHeight || dest.top>innerHeight) return;
                    Object.assign(ghost.style,{left:r.left+'px',top:r.top+'px',width:r.width+'px'});document.body.append(ghost);
                    const animation=ghost.animate([{transform:'translate(0,0) scale(1)',opacity:1},{transform:`translate(${dest.left-r.left+30}px,${dest.top-r.top}px) scale(.15)`,opacity:0}],{duration:400,delay:i*30,fill:'forwards',easing:'ease-in'});
                    animation.finished.finally(()=>ghost.remove());
                });
            }
            selected.clear();updateSelection();pending=false;dismiss();
            folder?.querySelector('button')?.focus({preventScroll:true});
        } catch(error) {get('[data-group-message]').textContent=error.message;}
        finally {
            pending=false;overlay.querySelectorAll('input,select,button').forEach(node=>{node.disabled=false;});apply.disabled=true;preview=null;
        }
    });

    const looseHeading=document.createElement('h3');looseHeading.className='video-collection-heading';looseHeading.textContent='Video chưa gom folder';
    function refreshFolders() {
        const groups=new Map();
        cards().forEach(card=>{
            card.style.order='1';card.removeAttribute('data-folder-collapsed');
            const key=card.dataset.scheduleGroup;
            if(key){if(!groups.has(key))groups.set(key,[]);groups.get(key).push(card);}
        });
        for(const [key,header] of folders) if(!groups.has(key)){header.remove();folders.delete(key);collapsed.delete(key);}
        const loose=cards().filter(card=>!card.dataset.scheduleGroup && !card.hidden);
        looseHeading.hidden=!groups.size || !loose.length;
        looseHeading.style.order='0';
        if(!looseHeading.isConnected && groups.size)list.append(looseHeading);
        // CSS order keeps backend card indices intact while folders appear before loose videos.
        let order=-(cards().length + groups.size + 2);
        const sortedGroups=[...groups].sort((a,b)=>{
            const first=members=>members.map(card=>field(card,'.time-input')?.value || '9999').sort()[0];
            return first(a[1]).localeCompare(first(b[1]));
        });
        for(const [key,members] of sortedGroups) {
            let header=folders.get(key);
            if(!header || !header.isConnected) {
                header=document.createElement('section');header.className='schedule-folder';header.dataset.groupId=key;
                const button=document.createElement('button');button.type='button';button.className='schedule-folder-toggle';
                button.innerHTML='<svg class="schedule-folder-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M3 6a2 2 0 0 1 2-2h5l2 3h7a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z" fill="currentColor"/><path d="M3 10h18" stroke="var(--surface)" stroke-width="1.5"/></svg><span><strong></strong><small></small></span><span class="schedule-folder-chevron" aria-hidden="true">⌄</span>';
                header.append(button);list.append(header);folders.set(key,header);
                button.addEventListener('click',()=>{if(collapsed.has(key))collapsed.delete(key);else collapsed.add(key);refreshFolders();});
                header.addEventListener('contextmenu',event=>{
                    if(pending)return;
                    event.preventDefault();button.focus({preventScroll:true});selected.clear();cards().filter(card=>card.dataset.scheduleGroup===key).forEach(card=>selected.add(card));updateSelection();openDialog();
                });
            }
            const dates=members.map(card=>field(card,'.time-input')?.value || '').filter(Boolean).sort();
            const dateText=dates.length ? dates[0].replace('T',' ') + (dates.at(-1)!==dates[0] ? ' → '+dates.at(-1).replace('T',' ') : '') : 'Chưa đặt lịch';
            header.querySelector('strong').textContent=dateText;
            header.querySelector('small').textContent=`${members.length} video · ${collapsed.has(key)?'Bấm để mở folder':'Bấm để thu gọn'}${dates.length<members.length?' · Có video chưa đặt lịch':''}`;
            header.querySelector('button').setAttribute('aria-expanded',String(!collapsed.has(key)));
            header.hidden=!members.some(card=>!card.hidden);
            header.style.order=String(order++);
            members.forEach(card=>{card.style.order=String(order++);if(collapsed.has(key))card.dataset.folderCollapsed='true';});
        }
    }
    let queued=false;
    function queueFolders(){if(queued)return;queued=true;requestAnimationFrame(()=>{queued=false;updateSelection();refreshFolders();});}
    new MutationObserver(queueFolders).observe(list,{childList:true});
    list.addEventListener('video-library-page',queueFolders);
    document.addEventListener('video-group-schedule-change',queueFolders);
    document.addEventListener('change',event=>{if(event.target.matches('.time-input'))queueFolders();});
    document.querySelectorAll('.workspace-tab').forEach(tab=>tab.addEventListener('click',()=>closeMenu()));
    queueFolders();
});
