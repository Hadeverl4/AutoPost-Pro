document.addEventListener('DOMContentLoaded', () => {
  const $ = id => document.getElementById(id);
  // Prompt library and active channel draft are persisted by the AppData API.
  const prompt = $('ai-prompt'), picker = $('prompt-library-select'), name = $('prompt-library-name');
  const cards = $('prompt-library-items');
  let library = [], selected = '', switching = false;
  const store = window.AutoPostPromptStore;
  const newPromptId = () => 'p'+Date.now().toString(36)+Math.random().toString(36).slice(2,7);
  const captureState = () => ({profile: $('profile-select').value, draft: {selected, name: name.value, text: prompt.value, locked: prompt.readOnly}});
  const saveState = () => {const saved=captureState();return store.saveProfile(saved.profile,saved.draft);};
  document.addEventListener('prompt-store-status', event => {
    const status = $('prompt-save-status');
    if (status) {status.textContent = event.detail.message; status.dataset.error = String(event.detail.error);}
  });
  document.addEventListener('prompt-profile-loaded', event => {
    selected = event.detail.selected || ''; name.value = event.detail.name || ''; renderPrompts();
  });
  function renderPrompts() {
    picker.replaceChildren(new Option('Chọn prompt đã lưu', ''));
    cards.replaceChildren();
    cards.dataset.layout = 'grid';
    library.forEach(item => {
      picker.add(new Option(item.name, item.id));
      const button = document.createElement('button');
      button.type='button'; button.className='prompt-library-card';
      const header=document.createElement('strong'); header.textContent=item.name;
      const excerpt=document.createElement('small'); excerpt.textContent=item.text.slice(0, 140);
      button.append(header,excerpt);
      button.addEventListener('click',()=>choose(item.id));
      cards.append(button);
    });
    picker.value = selected;
    document.dispatchEvent(new Event('prompt-display-changed'));
  }
  function preservePrompt() {
    if (!prompt.value.trim()) return;
    const item = library.find(entry => entry.id === selected);
    const previousName = name.value.trim();
    if (!item && !previousName && prompt.value === prompt.defaultValue) return;
    const data = {name: previousName || item?.name || 'Prompt chưa đặt tên', text:prompt.value, locked:prompt.readOnly};
    if (item) Object.assign(item,data);
    else library.push({id:newPromptId(), ...data});
  }
  function switchPrompt(item) {
    if (switching || $('prompt-library-save').disabled) return;
    switching = true;
    preservePrompt();
    selected = item?.id || '';
    name.value = item?.name || '';
    prompt.value = item?.text || '';
    if (prompt.readOnly !== Boolean(item?.locked)) $('btn-lock-prompt')?.click();
    const saved = captureState();
    store.saveLibraryAndProfile(library,saved.profile,saved.draft).catch(() => {});
    switching = false;
    renderPrompts();
  }
  function choose(id) {
    const item=library.find(x=>x.id===id);
    if (item && id!==selected) switchPrompt(item);
  }
  $('prompt-library-new')?.addEventListener('click', () => {
    switchPrompt(null);
    name.focus();
  });
  $('prompt-library-edit')?.addEventListener('click', () => {
    if (prompt.readOnly) $('btn-lock-prompt')?.click();
    name.focus();
  });
  $('btn-lock-prompt')?.addEventListener('click', () => {
    if (switching) return;
    const item=library.find(x=>x.id===selected);
    if (!item) return;
    item.locked=prompt.readOnly;
    const saved=captureState();
    store.saveLibraryAndProfile(library,saved.profile,saved.draft).catch(() => {});
  });
  $('prompt-library-save')?.addEventListener('click', async () => {
    const title=name.value.trim();
    if (!title || !prompt.value.trim()) { name.focus(); return; }
    const button=$('prompt-library-save');button.disabled=true;
    const saved=captureState();
    try {
      await store.ready();
      let item=library.find(x=>x.id===saved.draft.selected);
      if (item) { item.name=title; item.text=saved.draft.text; item.locked=saved.draft.locked; }
      else { item={id:newPromptId(),name:title,text:saved.draft.text,locked:saved.draft.locked}; library.push(item); }
      saved.draft.selected=item.id;
      if($('profile-select').value===saved.profile) selected=item.id;
      await store.saveLibraryAndProfile(library,saved.profile,saved.draft);
      renderPrompts();
    } catch (_) { /* Persistence errors are shown in the toolbar. */ } finally { button.disabled=false; }
  });
  picker?.addEventListener('change',()=>choose(picker.value));
  name?.addEventListener('input', () => saveState().catch(() => {}));
  $('prompt-library-save').disabled=true;
  store.ready().then(state => {library=state.library; renderPrompts();}).catch(() => {}).finally(() => {$('prompt-library-save').disabled=false;});
  renderPrompts();
  // Schedule dropdowns use the shared dynamic control system.
  // The video card collection is a view over the same DOM, never duplicate or re-create cards.
  const videoList=$('video-list');
  if(videoList) videoList.dataset.layout='grid';
  // Channel selection and sign-in remain visible; hide only advanced platform presets.
  const profileSettings=document.querySelector('.settings-panel .profile-platform-settings');
  if(profileSettings){
    const details=document.createElement('details');details.className='balanced-profile-details';
    details.open=localStorage.getItem('autopost.platformSettingsExpanded')==='true';
    const summary=document.createElement('summary');summary.textContent='Cấu hình nền tảng mặc định';
    profileSettings.before(details);details.append(summary,profileSettings);
    details.addEventListener('toggle',()=>localStorage.setItem('autopost.platformSettingsExpanded',String(details.open)));
  }
  // Balanced workspace: paginate by visibility, never remove video cards from DOM.
  // Existing STT, drafts, Gemini and Smart Batch rely on cards across all pages.
  if (videoList) {
    const toolbar=document.createElement('div');toolbar.className='video-library-toolbar';
    const search=document.createElement('input');search.type='search';search.placeholder='Tìm tên video...';search.setAttribute('aria-label','Tìm video');
    const filter=document.createElement('select');filter.setAttribute('aria-label','Lọc video');
    [['all','Tất cả'],['selected','Đã chọn'],['unselected','Chưa chọn'],['missing','Thiếu kịch bản']].forEach(([key,label])=>filter.add(new Option(label,key)));
    const size=document.createElement('select');size.setAttribute('aria-label','Video mỗi trang');
    [10,20,50].forEach(n=>size.add(new Option(`${n} video / trang`,String(n))));
    const savedSize=Number(localStorage.getItem('autopost.videoPageSize'));
    size.value=[10,20,50].includes(savedSize)?String(savedSize):'20';
    const info=document.createElement('span');info.className='video-library-info';info.setAttribute('role','status');
    toolbar.append(search,filter,size,info);
    const pagination=document.createElement('div');pagination.className='video-library-pagination';
    const prev=document.createElement('button'),next=document.createElement('button');
    prev.type=next.type='button';prev.className=next.className='btn secondary';prev.textContent='Trang trước';next.textContent='Trang sau';
    const pageInfo=document.createElement('span');pageInfo.setAttribute('aria-live','polite');
    pagination.append(prev,pageInfo,next);
    videoList.before(toolbar);videoList.after(pagination);
    let page=1, scheduled=false;
    const allCards=()=>Array.from(videoList.children).filter(node=>node.classList.contains('video-card'));
    function refreshLibrary() {
      scheduled=false;
      const cards=allCards(),query=search.value.trim().toLocaleLowerCase();
      const matching=cards.filter(card=>{
        const filename=(card.querySelector('.file-name')?.textContent||'').toLocaleLowerCase();
        const checked=Boolean(card.querySelector('.video-select-checkbox')?.checked);
        return filename.includes(query) && (filter.value==='all'||(filter.value==='selected'&&checked)||(filter.value==='unselected'&&!checked)||(filter.value==='missing'&&!window.AutoPostVideoFields.one(card,'.script-input')?.value.trim()));
      });
      const pageSize=Number(size.value),pages=Math.max(1,Math.ceil(matching.length/pageSize));page=Math.min(page,pages);
      const visible=new Set(matching.slice((page-1)*pageSize,page*pageSize));
      cards.forEach(card=>{card.hidden=!visible.has(card);});
      info.textContent=`${matching.length}/${cards.length} video · ${cards.filter(card=>card.querySelector('.video-select-checkbox')?.checked).length} đã chọn`;
      pageInfo.textContent=`Trang ${page}/${pages}`;prev.disabled=page===1;next.disabled=page===pages;
      pagination.hidden=matching.length<=pageSize;
      videoList.dispatchEvent(new Event('video-library-page'));
    }
    function queueRefresh(){if(scheduled)return;scheduled=true;requestAnimationFrame(refreshLibrary);}
    search.addEventListener('input',()=>{page=1;queueRefresh();});
    filter.addEventListener('change',()=>{page=1;queueRefresh();});
    size.addEventListener('change',()=>{page=1;localStorage.setItem('autopost.videoPageSize',size.value);queueRefresh();});
    prev.addEventListener('click',()=>{page=Math.max(1,page-1);queueRefresh();});
    next.addEventListener('click',()=>{page++;queueRefresh();});
    videoList.addEventListener('video-library-change',queueRefresh);
    videoList.addEventListener('change',event=>{if(event.target.matches('.video-select-checkbox,.script-input'))queueRefresh();});
    videoList.addEventListener('input',event=>{if(filter.value==='missing' && event.target.matches('.script-input'))queueRefresh();});
    $('select-all-checkbox')?.addEventListener('change',queueRefresh);
    const observer=new MutationObserver(queueRefresh);
    observer.observe(videoList,{childList:true});
    queueRefresh();
  }
  // Keep daily AI/STT buttons visible, collapse only the long prompt editor.
  const aiPanel=document.querySelector('.workflow-ai');
  const promptGroup=aiPanel?.querySelector('.ai-prompt-group');
  if (promptGroup) {
    const details=document.createElement('details');details.className='balanced-prompt-details';
    details.open=localStorage.getItem('autopost.promptExpanded')==='true';
    const summary=document.createElement('summary');summary.textContent='Thư viện và chỉnh sửa prompt';
    details.append(summary);promptGroup.before(details);details.append(promptGroup);
    details.addEventListener('toggle',()=>localStorage.setItem('autopost.promptExpanded',String(details.open)));
    const promptStatus=document.createElement('span');promptStatus.className='balanced-prompt-summary';
    const update=()=>{promptStatus.textContent=`Prompt: ${name?.value.trim()||picker?.selectedOptions[0]?.text||'Mặc định'}`;};
    summary.append(promptStatus);name?.addEventListener('input',update);picker?.addEventListener('change',update);document.addEventListener('prompt-display-changed',update);update();
  }
  // The scheduling modal stays one click away; show its current strategy at a glance.
  const summaryPanel=document.querySelector('.workflow-schedule');
  if (summaryPanel) {
    const caption=document.createElement('p');caption.className='balanced-schedule-summary';
    const update=()=>{const mode=$('schedule-mode'),start=$('start-time');caption.textContent=`${mode?.selectedOptions[0]?.text||'Chiến lược'} · Bắt đầu ${start?.value?.replace('T',' ')||'chưa đặt'}`;};
    summaryPanel.querySelector('.section-heading')?.after(caption);
    ['schedule-mode','start-time','interval-days'].forEach(id=>$(id)?.addEventListener('change',update));update();
  }
  // Group existing schedule inputs in one modal, with strategy first.
  const schedulePanel=document.querySelector('.workflow-schedule');
  if (schedulePanel) {
    const open=document.createElement('button'); open.type='button'; open.className='btn primary';open.textContent='Thiết lập lịch đăng';
    const cover=document.createElement('div');cover.className='app-modal-overlay';cover.hidden=true;
    const dialog=document.createElement('div');dialog.className='app-modal-dialog';dialog.setAttribute('role','dialog');
    dialog.setAttribute('aria-modal','true');dialog.setAttribute('aria-label','Thiết lập lịch đăng');dialog.classList.add('schedule-setup-dialog');
    const heading=document.createElement('div');heading.className='app-modal-header';
    const h=document.createElement('h2');h.textContent='Thiết lập lịch đăng';
    const close=document.createElement('button');close.type='button';close.className='btn secondary';close.textContent='Đóng';
    heading.append(h,close);dialog.append(heading);
    const strategy=schedulePanel.querySelector('.schedule-strategy');
    const dateFields=schedulePanel.querySelector(':scope > .form-row');
    // Keep one unified schedule form: strategy first, date fields second, preview/apply last.
    const feedback=strategy?.querySelector('#schedule-strategy-message');
    const actions=strategy?.querySelector('.schedule-preview-actions');
    const preview=strategy?.querySelector('.schedule-preview-wrap');
    const strategyTitle=strategy?.querySelector('#schedule-strategy-heading');
    if (strategyTitle) strategyTitle.textContent='1. Chọn chiến lược lên lịch';
    if(strategy)dialog.append(strategy);
    if(dateFields) {
      const dateHeading=document.createElement('h3');
      dateHeading.className='schedule-modal-subheading';
      dateHeading.textContent='2. Ngày giờ bắt đầu và khoảng cách';
      strategy.append(dateHeading,dateFields);
    }
    if(feedback || actions || preview) {
      const results=document.createElement('div');results.className='schedule-modal-results';
      const resultHeading=document.createElement('h3');resultHeading.className='schedule-modal-subheading';
      resultHeading.textContent='3. Xem trước và áp dụng lịch';results.append(resultHeading);
      if(feedback)results.append(feedback);
      if(actions)results.append(actions);
      if(preview)results.append(preview);
      strategy.append(results);
    }
    cover.append(dialog);document.body.append(cover);
    schedulePanel.append(open);
    const dismiss=()=>{cover.classList.remove('is-open');cover.hidden=true;document.body.classList.remove('app-modal-open');open.focus();};
    open.addEventListener('click',()=>{cover.hidden=false;document.body.classList.add('app-modal-open');requestAnimationFrame(()=>cover.classList.add('is-open'));close.focus();});
    close.addEventListener('click',dismiss);
    cover.addEventListener('click',e=>{if(e.target===cover)dismiss();});
    cover.addEventListener('keydown',e=>{
      if(e.key==='Escape') { e.stopPropagation(); dismiss(); }
      if(e.key==='Tab') {
        const nodes=Array.from(dialog.querySelectorAll('button:not([disabled]):not([hidden]),input:not([disabled]),select:not([disabled])')).filter(node=>node.offsetParent!==null);
        const first=nodes[0],last=nodes[nodes.length-1];
        if(first && e.shiftKey && document.activeElement===first){e.preventDefault();last.focus();}
        else if(last && !e.shiftKey && document.activeElement===last){e.preventDefault();first.focus();}
      }
    });
  }
  // Overview-first workspace: move existing controls, not copies, into reusable large dialogs.
  // This preserves all video-card IDs and event handlers used by batch processing.
  function createWorkspaceDialog(title, trigger, content) {
    const overlay=document.createElement('div');overlay.className='app-modal-overlay workspace-detail-overlay';overlay.hidden=true;
    const dialog=document.createElement('section');dialog.className='app-modal-dialog workspace-detail-dialog';
    dialog.setAttribute('role','dialog');dialog.setAttribute('aria-modal','true');dialog.setAttribute('aria-label',title);
    const header=document.createElement('header');header.className='app-modal-header workspace-detail-header';
    const heading=document.createElement('h2');heading.textContent=title;
    const close=document.createElement('button');close.className='btn secondary';close.type='button';close.textContent='Đóng';
    header.append(heading,close);dialog.append(header,content);overlay.append(dialog);document.body.append(overlay);
    let previousFocus=null;
    const closeDialog=()=>{
      overlay.classList.remove('is-open');overlay.hidden=true;
      if(!document.querySelector('.app-modal-overlay.is-open'))document.body.classList.remove('app-modal-open');
      (previousFocus?.isConnected?previousFocus:trigger).focus();
    };
    trigger.addEventListener('click',()=>{
      previousFocus=document.activeElement;overlay.hidden=false;document.body.classList.add('app-modal-open');
      requestAnimationFrame(()=>overlay.classList.add('is-open'));close.focus();
    });
    close.addEventListener('click',closeDialog);
    overlay.addEventListener('click',event=>{if(event.target===overlay)closeDialog();});
    overlay.addEventListener('keydown',event=>{
      if(event.key==='Escape'){event.preventDefault();event.stopPropagation();closeDialog();}
      if(event.key==='Tab'){
        const focusable=Array.from(dialog.querySelectorAll('button:not([disabled]),input:not([disabled]),select:not([disabled]),textarea:not([disabled]),[tabindex="0"]')).filter(node=>node.getClientRects().length);
        if(!focusable.length)return;
        const first=focusable[0],last=focusable[focusable.length-1];
        if(event.shiftKey&&document.activeElement===first){event.preventDefault();last.focus();}
        else if(!event.shiftKey&&document.activeElement===last){event.preventDefault();first.focus();}
      }
    });
    return {overlay,dialog,closeDialog};
  }
  // Video toolbar, cards and pagination stay directly in their dedicated tab.
  if(aiPanel&&promptGroup){
    const details=promptGroup.closest('.balanced-prompt-details');
    const open=document.createElement('button');open.type='button';open.className='btn secondary';open.textContent='Quản lý prompt';
    const summary=document.createElement('div');summary.className='workspace-overview-strip workspace-prompt-strip';
    const caption=document.createElement('span');
    const update=()=>{caption.textContent=`Prompt đang dùng: ${name?.value.trim()||'Mặc định'}`;};
    summary.append(caption,open);
    const content=document.createElement('div');content.className='workspace-prompt-content';content.append(promptGroup);
    createWorkspaceDialog('Thư viện và chỉnh sửa prompt',open,content);
    if(details){details.replaceWith(summary);}else aiPanel.prepend(summary);
    name?.addEventListener('input',update);picker?.addEventListener('change',update);document.addEventListener('prompt-display-changed',update);update();
  }
});
