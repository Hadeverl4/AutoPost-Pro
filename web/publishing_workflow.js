/* Three forms over the existing video DOM. No credentials or target drafts in localStorage. */
document.addEventListener('DOMContentLoaded', () => {
    'use strict';
    const $=id=>document.getElementById(id), list=$('video-list'), page=$('targets-page');
    if(!list || !page) return;
    const native=new URLSearchParams(location.search).get('native_central')==='1';
    const field=(card,selector)=>window.AutoPostVideoFields.one(card,selector);
    const cards=()=>[...list.querySelectorAll('.video-card')];
    const element=(tag,text,cls)=>{const node=document.createElement(tag);if(text!==undefined)node.textContent=text;if(cls)node.className=cls;return node;};
    let accounts=[],drafts={},identity=0,busy=false,preview=null,requestId=null,activeJob=null,saveFailed=false;
    const metadata=new Map(),thumbnails=new Map(),libraryCards=new Map(),saveTails=new Map(),failedSaves=new Set();
    let inspectionQueue=[],inspectionScheduled=false,inspectionRunning=false,selectionRefreshPending=false;
    const platformNames={youtube:'YouTube',facebook:'Facebook',tiktok:'TikTok',instagram:'Instagram',x:'X',threads:'Threads'};
    const loginReady=new Set();let accountFormInitialized=false;
    const batchTargets = [];
    let groups=[], editingGroup=null, groupSelection=[], groupLoaded=false, lastJob=null, retryPayload=null;
    let batchLoaded=false,batchSaveFailed=false,commonPending=false;
    let accountPlatform=null;
    let authRevision = 0;
    document.addEventListener('autopost-session-ready', () => {
        authRevision++;
        setReauthControls(false);
    });
    const overrides=new Set();
    let libraryScanRequested=false;
    let routeGroups=[],editingRoute=null,workspaceEditor=null,mapEdges=[],mapPlatforms=[],commonSchedules=[],batchName='Lô đăng chính';
    const viewKey='autopost-upload-view';let uploadView='map',mapShownSize='';try{if(localStorage.getItem(viewKey)==='list')uploadView='list';}catch{}
    let listSnapshot={groups:[],targets:[],executing:false};
    const expandedVideos = new Set();
    const labels={passed:"Đạt kiểm tra kỹ thuật",warning:"Có khuyến nghị",blocked:"Không đáp ứng điều kiện",unknown:"Chưa xác định"};
    async function command(action,payload={}) {
        let result;
        if(native) {
            const api=window.pywebview?.api;
            if(!api?.workspace_request)throw new Error('Chưa có kết nối Native. Đăng nhập USER và thử lại.');
            const revision = authRevision;
            result=await api.workspace_request(action,payload);
            if (revision === authRevision && result?.code === 'session_required') {
                setReauthControls(true);
                document.dispatchEvent(new Event('autopost-session-required'));
            }
            if (revision === authRevision && result?.code === 'workspace_role') {
                document.dispatchEvent(new CustomEvent('autopost-session-role', {detail: result.account}));
            }
        } else {
            const response=await fetch('/api/workspace/command',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action,payload})});
            result=await response.json();
            if(!response.ok)throw new Error(result.detail||'Không hoàn tất thao tác.');
        }
        if(!result?.success)throw new Error(result?.error||'Phiên làm việc không hợp lệ.');
        return result;
    }
    const accountPanel=element('section',undefined,'panel glass workflow-accounts');
    accountPanel.innerHTML=`<div class="account-add"><form class="workflow-account-form"><select name="platform" hidden aria-hidden="true" tabindex="-1"><option value="youtube">YouTube</option><option value="facebook">Facebook</option><option value="tiktok">TikTok</option><option value="x">X</option><option value="threads">Threads</option><option value="instagram">Instagram</option></select><button type="submit" class="btn primary">Thêm tài khoản</button></form></div>
        <p class="workflow-message" role="status" aria-live="polite"></p><div class="account-list-heading"><h3 data-account-count></h3><button type="button" class="btn secondary" data-account-refresh>Làm mới</button></div><div class="workflow-account-list"></div><div class="account-next"><button type="button" class="btn secondary" data-account-next>Xong</button></div>`;
    $('workspace-page').prepend(accountPanel);
    const groupPanel=element('section',undefined,'upload-groups');
    groupPanel.innerHTML=`<div class="account-list-heading"><div><h3>Nhóm đăng dùng lại</h3><p>Một tài khoản có thể thuộc nhiều nhóm, dùng chung phiên đăng nhập.</p></div><button type="button" class="btn secondary" data-group-new>Tạo nhóm</button></div>
        <p data-group-message role="status"></p><div data-group-list></div>
        <form data-group-form hidden><label>Tên nhóm<input name="group_name" maxlength="80" required placeholder="Ví dụ: Kênh nấu ăn"></label>
        <p>Chọn tài khoản và sắp xếp thứ tự. Nhóm lưu tài khoản; ngày giờ được thiết lập ở bước đăng.</p><div data-group-choices></div>
        <div class="account-card-actions"><button type="submit" class="btn primary">Lưu nhóm</button><button type="button" class="btn secondary" data-group-cancel>Hủy</button></div></form>`;
    accountPanel.querySelector('.account-next').before(groupPanel);
    const accountAdd=accountPanel.querySelector('.account-add');
    const backToDirectory=element('button','Tất cả nền tảng','btn secondary');
    backToDirectory.type='button';
    backToDirectory.onclick=()=>openMapDialog('directory');
    accountPanel.prepend(backToDirectory);

    // Official API connection (YouTube Data API, Facebook Page Reels). Secrets are sent once, kept
    // encrypted on this computer and never shown again.
    let apiState=null,apiPages=null,apiEditing=false,apiRead=null;
    const apiBox=element('section',undefined,'account-api');apiBox.hidden=true;accountPanel.querySelector('.workflow-account-list').before(apiBox);
    const connectionModes = new Map();
    const supportsPlatformApi = platform => ['youtube', 'facebook'].includes(platform);
    const modePicker = element('div', undefined, 'account-connection-mode');
    modePicker.setAttribute('role', 'group');
    modePicker.setAttribute('aria-label', 'Phương thức kết nối');
    accountAdd.before(modePicker);
    for (const [mode, label] of [['browser', 'RPA · Trình duyệt'], ['api', 'API chính thức']]) {
        const button = element('button', label, 'btn secondary');
        button.type = 'button';
        button.dataset.connectionMode = mode;
        button.onclick = () => {
            connectionModes.set(accountPlatform, mode);
            accountReport('');
            if (mode === 'api' && supportsPlatformApi(accountPlatform)) void refreshApiState();
            else renderAccounts();
            modePicker.querySelector('[aria-pressed="true"]')?.focus();
        };
        modePicker.append(button);
    }
    async function refreshApiState(){
        const version = identity;
        const request = {};
        apiRead = request;
        renderAccounts();
        try {
            const data = await command('api_status');
            if (version !== identity || apiRead !== request) return;
            apiState = data.api;
        } catch (error) {
            if (version !== identity || apiRead !== request) return;
            apiState = null;
            if (connectionModes.get(accountPlatform) === 'api') accountReport(error.message, true);
        } finally {
            if (apiRead === request) {
                apiRead = null;
                if (version === identity) renderAccounts();
            }
        }
    }
    function apiField(label,name,type='text'){const wrap=element('label',label),input=element('input');input.name=name;input.type=type;input.autocomplete='off';input.spellcheck=false;input.required=true;wrap.append(input);return wrap;}
    async function apiRun(work,pending){
        if(busy||activeJob)return null;busy=true;const version=identity;if(pending)accountReport(pending);renderAccounts();
        try{const data=await work();if(version!==identity)return null;if(data.api)apiState=data.api;if(data.items){accounts=data.items;invalidate();}if(data.message)accountReport(data.message);return data;}
        catch(error){if(version===identity)accountReport(error.message,true);return null;}
        finally{busy=false;if(version===identity){renderAccounts();renderTargets();}}
    }
    function renderApi(){
        const platform=accountPlatform;apiBox.replaceChildren();apiBox.hidden=connectionModes.get(platform)!=='api';if(apiBox.hidden)return;
        if (!supportsPlatformApi(platform)) {
            apiBox.append(element('p', `${platformNames[platform]} hiện đăng qua RPA. Chọn tab RPA để quản lý tài khoản.`));
            return;
        }
        if (apiRead) {
            apiBox.append(element('p', 'Đang đọc cấu hình API…'));
            return;
        }
        const youtube=platform==='youtube',configured=Boolean(youtube?apiState?.youtube_client:apiState?.facebook_app);
        const head=element('div',undefined,'account-api-head');
        head.append(element('strong',youtube?'Đăng qua YouTube Data API':'Đăng qua Facebook Graph API'),element('span',configured?'Đã cấu hình ứng dụng':'Chưa cấu hình','account-api-state'));
        apiBox.append(head,element('p',youtube?'Không cần trình duyệt nên không bị hỏi xác minh đăng nhập. Ứng dụng Google ở chế độ Testing cần kết nối lại sau 7 ngày.':'Đăng Reels lên trang bạn quản lý, không cần trình duyệt. Tối đa 30 Reels mỗi trang trong 24 giờ.','account-api-hint'));
        if(!configured||apiEditing){
            const form=element('form',undefined,'account-api-form');
            form.append(...(youtube?[apiField('Client ID','client_id'),apiField('Client secret','client_secret','password')]:[apiField('App ID','app_id'),apiField('App secret','app_secret','password')]));
            const save=element('button','Lưu thông tin ứng dụng','btn primary');save.type='submit';save.disabled=Boolean(busy||activeJob);form.append(save);
            if(configured){const cancel=element('button','Hủy','btn secondary');cancel.type='button';cancel.addEventListener('click',()=>{apiEditing=false;renderAccounts();});form.append(cancel);}
            form.addEventListener('submit',async event=>{
                event.preventDefault();const values=Object.fromEntries(new FormData(form));
                const data=await apiRun(()=>command(youtube?'api_save_youtube_client':'api_save_facebook_app',values),'Đang lưu thông tin ứng dụng…');
                if(data){apiEditing=false;accountReport('Đã lưu thông tin ứng dụng. Phần bí mật được mã hóa trên máy này.');renderAccounts();}
            });
            apiBox.append(form);return;
        }
        const meta=element('p',`${youtube?'Client ID':'App ID'}: ${youtube?apiState.youtube_client_id:apiState.facebook_app_id}`,'account-api-meta');
        const edit=element('button','Sửa','btn secondary');edit.type='button';edit.addEventListener('click',()=>{apiEditing=true;renderAccounts();});meta.append(edit);apiBox.append(meta);
        if(youtube){
            const connect=element('button','Kết nối kênh YouTube qua API','btn primary');connect.type='button';connect.dataset.apiConnect='youtube';connect.disabled=Boolean(busy||activeJob);
            connect.addEventListener('click',()=>apiRun(()=>command('api_connect_youtube',{}),'Đang mở trình duyệt để bạn chọn tài khoản Google và cấp quyền YouTube…'));
            apiBox.append(connect);return;
        }
        const form=element('form',undefined,'account-api-form');form.append(apiField('User access token (từ Graph API Explorer)','user_token','password'));
        const list=element('button','Lấy danh sách trang','btn primary');list.type='submit';list.disabled=Boolean(busy||activeJob);form.append(list);
        form.addEventListener('submit',async event=>{
            event.preventDefault();
            const data=await apiRun(()=>command('api_facebook_pages',{user_token:new FormData(form).get('user_token')}),'Đang đọc danh sách trang…');
            if(data){apiPages=data.pages;accountReport(data.pages.length?`Tìm thấy ${data.pages.length} trang. Chọn trang cần kết nối.`:'Không tìm thấy trang nào bạn quản lý.',!data.pages.length);renderAccounts();}
        });
        apiBox.append(form);
        if(apiPages?.length){
            const pages=element('div',undefined,'account-api-pages');
            for(const page of apiPages){
                const row=element('div',undefined,'account-api-page');row.append(element('span',page.name));
                const pick=element('button',page.can_post?'Kết nối':'Không có quyền đăng','btn secondary');pick.type='button';pick.dataset.apiPage=page.id;pick.disabled=!page.can_post||Boolean(busy||activeJob);
                pick.addEventListener('click',async()=>{const data=await apiRun(()=>command('api_connect_facebook',{page_id:page.id}),'Đang kết nối trang…');if(data){apiPages=apiPages.filter(item=>item.id!==page.id);renderAccounts();}});
                row.append(pick);pages.append(row);
            }
            apiBox.append(pages);
        }
    }
    accountPanel.querySelector('[data-account-refresh]').addEventListener('click',()=>{if(!busy)reload();});
    accountPanel.querySelector('[data-account-next]').addEventListener('click',()=>closeMapDialog());
    const legacy=$('workspace-page').querySelector('.settings-panel');
    if(legacy){legacy.hidden=true;legacy.setAttribute('aria-hidden','true');}
    const publish=$('workspace-page').querySelector('.workflow-publish');if(publish)page.append(publish);
    const schedule=$('video-page').querySelector('.workflow-schedule');if(schedule){page.append(schedule);schedule.querySelector('h2').textContent='Lịch chung để điền nhanh';schedule.querySelector('.section-heading p').textContent='Tạo lịch mặc định cho video; lịch riêng từng tài khoản được chỉnh và xác nhận ở bảng trên.';}
    if(publish){publish.querySelector('h2').textContent='Kiểm tra và gửi lịch';publish.querySelector('.section-index').textContent='06';const shutdown=$('auto-shutdown-checkbox');if(shutdown)shutdown.closest('label').hidden=true;}
    if(schedule)schedule.querySelector('.section-index').textContent='05';
    const contentPanel = $('video-page');
    const aiTools = contentPanel.querySelector('.workflow-ai');
    aiTools?.querySelector('.section-heading')?.remove();
    contentPanel.querySelector('.workflow-hint')?.remove();
    const libraryTitle = contentPanel.querySelector('.dashboard-header-summary h2');
    libraryTitle.firstChild.textContent = 'Thư viện video ';
    if (aiTools) {
        aiTools.classList.remove('panel', 'glass', 'workflow-step');
        contentPanel.querySelector('.dashboard-header').after(aiTools);
    }
    const editor=element('section',undefined,'panel glass target-editor');
    editor.innerHTML=`<div class="section-heading"><span class="section-index">03</span><div><h2>Thiết lập lô đăng</h2><p>Chọn tài khoản ngay trong từng nền tảng. Mỗi video lần lượt được gửi tới các tài khoản đã chọn.</p></div><button type="button" class="btn secondary" data-workflow-refresh>Làm mới</button></div><p class="workflow-message" role="status"></p><details class="batch-video-overrides"><summary>Chỉnh riêng từng video</summary><p>Chỉ mở khi video cần nơi đăng hoặc lịch khác với lô.</p><div data-target-videos></div></details><section class="target-plan" aria-live="polite" hidden></section><div class="workflow-target-actions batch-command-bar"><strong data-batch-total></strong><button type="button" class="btn secondary" data-open-batch-schedule>Thiết lập lịch</button><button type="button" class="btn secondary" data-save-retry hidden>Thử lưu lại</button><button type="button" class="btn primary" data-workflow-preview>Kiểm tra và bắt đầu</button></div>`;
    editor.querySelector('.section-index').textContent='03';page.prepend(editor);
    const batch = element('section', undefined, 'batch-destinations');
    batch.innerHTML = `<div class="upload-group-picker"><label>Lựa chọn đã lưu (tùy chọn)<select data-group-picker><option value="">Chọn nhanh tài khoản…</option></select></label><button type="button" class="btn secondary" data-group-save-selection>Lưu lựa chọn</button><button type="button" class="btn secondary" data-connect-selected hidden>Kết nối tài khoản đã chọn</button></div>
        <details class="batch-schedule" data-batch-schedule><summary>Ngày bắt đầu đăng hàng loạt</summary><div class="batch-schedule-fields"><label>Ngày bắt đầu đăng hàng loạt<input type="datetime-local" data-batch-start></label><label>Cách nhau (ngày)<input data-batch-spacing type="number" min="0" max="365" step="1" value="1"></label><label>Múi giờ<select data-batch-zone></select></label></div><p>Lịch và nơi đăng tự lưu cho video dùng cấu hình chung. Video chỉnh riêng được giữ nguyên.</p><details><summary>Lịch khác nhau theo tài khoản</summary><div data-batch-rows></div></details></details>`;
    editor.querySelector('.batch-video-overrides').before(batch);
    const flow=element('section',undefined,'upload-flow');
    flow.innerHTML='<h3>Bản đồ đăng video</h3><p data-flow-summary role="status" aria-live="polite">Chọn tài khoản hoặc nhóm để xem thứ tự xử lý.</p><div data-upload-map></div><button type="button" class="btn secondary" data-flow-retry hidden>Chuẩn bị lại các lượt thất bại</button>';
    batch.after(flow);
    // Shown after a crash or power cut: the post that may be half done and the ones never run.
    const recoveryPanel=element('section',undefined,'batch-recovery');recoveryPanel.hidden=true;recoveryPanel.dataset.recovery='';recoveryPanel.setAttribute('role','status');flow.before(recoveryPanel);
    editor.querySelector('.batch-video-overrides').before(batch.querySelector('[data-batch-schedule]'));
    const routePanel=element('form',undefined,'route-editor');
    const schedulePanel=editor.querySelector('[data-batch-schedule]'),overridePanel=editor.querySelector('.batch-video-overrides'),reviewPanel=editor.querySelector('.target-plan');
    window.AutoPostTimeZones.fill(schedulePanel.querySelector('[data-batch-zone]'));  // The user's own zone until saved settings load.
    // Keep the legacy form state for older batches and retry. Edit schedules from each group card.
    schedulePanel.hidden=true;
    overridePanel.hidden=true;
    routePanel.hidden=true;editor.append(routePanel);
    const startButton=$('btn-start-batch'),stopButton=$('btn-stop-batch');
    let stopPending = false;
    stopButton.addEventListener('click', async event => {
        if (!activeJob) return;
        event.stopImmediatePropagation();
        if (stopPending) return;
        const jobId = activeJob, version = identity;
        stopPending = true;
        stopButton.disabled = true;
        try {
            const {job} = await command('status', {id:jobId});
            if (activeJob !== jobId || version !== identity || job.status !== 'running') return;
            const current = job.targets.find(row => row.status === 'running');
            const message = current
                ? `App sẽ hoàn tất lượt đang xử lý của “${current.filename}” → ${current.account_name}, rồi dừng trước lượt kế tiếp.`
                : 'Hiện không có video đang xử lý. App sẽ dừng trước khi bắt đầu lượt tiếp theo.';
            if (!await window.AutoPostConfirm('Dừng tiến trình đăng', message)) return;
            if (activeJob !== jobId || version !== identity) return;
            const result = await command('stop', {id:jobId});
            if (activeJob !== jobId || version !== identity) return;
            lastJob = result.job;
            if (lastJob.stop_requested && lastJob.status === 'running') {
                const running = lastJob.targets.find(row => row.status === 'running');
                report(running ? `Đang dừng sau “${running.filename}” → ${running.account_name}.` : 'Đang dừng trước lượt tiếp theo.');
            }
        } catch (error) {
            if (version === identity) report(error.message, true);
        } finally {
            stopPending = false;
            updateWorkspaceStop();
        }
    }, true);
    function updateWorkspaceStop() {
        const handledWorkspaceJob = Boolean(stopButton.dataset.workspaceJob);
        stopButton.dataset.workspaceJob = activeJob || '';
        if (activeJob || handledWorkspaceJob) {
            stopButton.disabled = !activeJob || stopPending || Boolean(lastJob?.id === activeJob && lastJob.stop_requested);
        }
    }
    editor.querySelector('.batch-command-bar').append(stopButton,startButton);startButton.hidden=true;startButton.textContent='Bắt đầu đăng lô';
    const returnCommon=element('button','Quay lại cấu hình lô','btn secondary');returnCommon.type='button';returnCommon.hidden=true;returnCommon.dataset.returnCommon='';
    editor.querySelector('.batch-command-bar').prepend(returnCommon);
    returnCommon.addEventListener('click',()=>{if(busy||activeJob)return;invalidate();renderTargets();report('Đã trở lại cấu hình chung. Kiểm tra lại trước khi đăng.');});
    if(publish)publish.hidden=true;
    if(schedule)schedule.hidden=true;
    const summaryPanel=$('targets-page').querySelector('.workspace-summary');if(summaryPanel)summaryPanel.hidden=true;
    const groupDetails=element('details',undefined,'saved-groups-management');groupDetails.append(element('summary','Quản lý lựa chọn đã lưu'));groupPanel.before(groupDetails);groupDetails.append(groupPanel);
    const videoPanel=$('video-page');
    const mapOverlay=element('div',undefined,'app-modal-overlay map-upload-overlay');mapOverlay.hidden=true;
    const mapDialog=element('section',undefined,'app-modal-dialog map-upload-dialog');mapDialog.setAttribute('role','dialog');mapDialog.setAttribute('aria-modal','true');mapDialog.setAttribute('aria-labelledby','map-dialog-title');
    const modalHeader=element('header',undefined,'app-modal-header'),modalTitle=element('h2'),modalEyebrow=element('small');modalTitle.id='map-dialog-title';
    const modalClose=element('button','Đóng','btn secondary');modalClose.type='button';modalClose.dataset.mapModalClose='';const titleCopy=element('div',undefined,'modal-title-copy');titleCopy.append(modalEyebrow,modalTitle);modalClose.textContent='×';modalClose.setAttribute('aria-label','Đóng modal');modalHeader.append(titleCopy,modalClose);
    const modalStatus=element('p',undefined,'map-modal-status');modalStatus.setAttribute('role','status');modalHeader.append(modalStatus);
    function reauthButton() {
        const button = element('button', 'Đăng nhập lại AutoPost', 'btn secondary');
        button.type = 'button';
        button.hidden = true;
        button.onclick = () => document.dispatchEvent(new Event('autopost-open-reauth'));
        return button;
    }
    const workspaceReauth = reauthButton(), modalReauth = reauthButton();
    editor.querySelector(':scope > .workflow-message').after(workspaceReauth);
    modalHeader.append(modalReauth);
    function setReauthControls(required) {
        workspaceReauth.hidden = !required;
        modalReauth.hidden = !required;
    }
    const modalBody=element('div',undefined,'map-upload-modal-body'),modalFooter=element('footer',undefined,'map-upload-modal-footer');mapDialog.append(modalHeader,modalBody,modalFooter);mapOverlay.append(mapDialog);document.body.append(mapOverlay);
    let modalState=null,lastModalFocus=null;const modalScroll=new Map();
    const childSelector='.video-detail-overlay:not([hidden]),.workspace-detail-overlay:not([hidden]),.video-group-overlay:not([hidden]),.modal-overlay.show,.account-auth-overlay:not([hidden])';
    const hasChild=()=>Boolean(document.querySelector(childSelector));
    function homeMap(){if(!['ADMIN','SUPPORT'].includes(document.body.dataset.workspaceRole))$('targets-tab').click();}
    function closeMapDialog(restoreFocus=true,force=false){
        if(!modalState)return true;if(hasChild()&&!force)return false;window.AutoPostUIControls?.close();
        if(force){document.querySelectorAll('.video-detail-overlay:not([hidden]) .video-detail-close,.workspace-detail-overlay:not([hidden]) .workspace-detail-header button').forEach(button=>button.click());document.querySelectorAll('.video-detail-overlay:not([hidden]),.workspace-detail-overlay:not([hidden]),.video-group-overlay:not([hidden])').forEach(overlay=>{overlay.hidden=true;overlay.classList.remove('is-open');});}
        const state=modalState;modalState=null;modalScroll.set(state.kind,modalBody.scrollTop);
        state.items.forEach(({node,marker,hidden})=>{marker.replaceWith(node);node.hidden=hidden;});
        if(state.kind==='review')startButton.hidden=true;if(state.kind==='route')modalFooter.replaceChildren();
        if(state.kind==='schedule')schedulePanel.querySelector('[data-common-choices]')?.remove();
        mapOverlay.hidden=true;mapOverlay.classList.remove('is-open');mapOverlay.removeAttribute('data-suspended');mapDialog.removeAttribute('aria-hidden');mapDialog.inert=false;
        document.body.classList.remove('map-upload-modal-open');document.querySelector('.container').inert=state.backgroundInert;
        inspectCards();
        if(!document.querySelector('.app-modal-overlay.is-open'))document.body.classList.remove('app-modal-open');
        if(restoreFocus){const old=state.focus;let target=old?.isConnected&&old!==document.body&&old.checkVisibility()&&!old.closest('[inert]')?old:null;if(!target&&state.mapControl)target=[...flow.querySelectorAll('[data-map-control]')].find(node=>node.dataset.mapControl===state.mapControl);if(!target&&state.mapKey)target=[...flow.querySelectorAll('[data-map-key]')].find(node=>node.dataset.mapKey===state.mapKey);(target||$('targets-tab')).focus({preventScroll:true});}
        return true;
    }
    function openMapDialog(kind){
        if(['ADMIN','SUPPORT'].includes(document.body.dataset.workspaceRole))return;
        if(modalState?.kind===kind){modalTitle.textContent=kind==='accounts'&&accountPlatform?`Tài khoản · ${platformNames[accountPlatform]}`:modalTitle.textContent;return;}
        const opener=document.activeElement,openerKey=opener?.closest('[data-map-key]')?.dataset.mapKey,openerControl=opener?.dataset.mapControl;
        if(!closeMapDialog(false))return;homeMap();
        if (kind === 'videos') videoPanel.querySelector('[data-resume-wizard]')?.remove();
        const options={videos:['Video và nội dung',videoPanel],directory:['Tài khoản đã kết nối',accountDirectory],accounts:['Tài khoản đã kết nối',accountPanel],schedule:['Thiết lập lịch của lô',schedulePanel],overrides:['Thiết lập riêng từng video',overridePanel],review:['Kiểm tra và bắt đầu đăng',reviewPanel],route:['Nhóm video đăng riêng',routePanel]};
        const [title,node]=options[kind];modalTitle.textContent=kind==='accounts'&&accountPlatform?`Tài khoản · ${platformNames[accountPlatform]}`:title;
        if(kind==='accounts'&&accountPlatform)modalTitle.prepend(window.AutoPostPlatformIcon(accountPlatform));
        modalStatus.textContent='';modalEyebrow.textContent=kind==='route'?'01 / CHỌN VIDEO':kind==='accounts'?'TÀI KHOẢN ĐÃ KẾT NỐI':'THIẾT LẬP ĐĂNG VIDEO';if(!['route','review'].includes(kind)){modalFooter.replaceChildren();const done=element('button','Đóng','btn secondary');done.type='button';done.onclick=()=>closeMapDialog();modalFooter.append(done);}
        const background=document.querySelector('.container');modalState={kind,focus:opener,mapControl:openerControl,mapKey:openerKey,items:[],backgroundInert:background.inert};
        function mount(content,parent){const marker=document.createComment('map-modal-home');content.before(marker);modalState.items.push({node:content,marker,hidden:content.hidden});parent.append(content);content.hidden=false;}
        mount(node,modalBody);if(kind==='review')mount(startButton,modalFooter);
        if(node.tagName==='DETAILS')node.open=true;
        mapOverlay.dataset.kind=kind;mapOverlay.hidden=false;mapOverlay.classList.add('is-open');background.inert=true;
        document.body.classList.add('app-modal-open','map-upload-modal-open');modalBody.scrollTop=modalScroll.get(kind)||0;modalClose.focus({preventScroll:true});lastModalFocus=modalClose;
        if(kind==='schedule'||kind==='overrides')renderTargets();
        inspectCards();
    }
    // Closing by hand asks before dropping unsaved route edits; switching panels keeps the draft.
    async function closeByUser(){
        if (hasChild()) return false;
        const closingRoute = modalState?.kind === 'route';
        if (closingRoute && workspaceEditor?.saving) return false;
        if (closingRoute && workspaceEditor?.hasChanges() &&
            !await window.AutoPostConfirm('Thay đổi chưa lưu', 'Bỏ các thay đổi chưa lưu của ô đăng?')) return false;
        const closed = closeMapDialog();
        if (closed && closingRoute) workspaceEditor.discard();
        return closed;
    }
    window.AutoPostCloseRoute = closeByUser;
    modalClose.addEventListener('click',()=>closeByUser());
    mapOverlay.addEventListener('click',event=>{if(event.target===mapOverlay)closeByUser();});
    mapDialog.addEventListener('focusin',event=>{lastModalFocus=event.target;});
    mapOverlay.addEventListener('keydown',event=>{
        if(hasChild())return;
        if(event.key==='Escape'&&!mapDialog.querySelector(':popover-open')){event.preventDefault();event.stopPropagation();closeByUser();return;}
        if(event.key!=='Tab')return;
        const nodes=[...mapDialog.querySelectorAll('button,input,select,textarea,a[href],[tabindex="0"]')].filter(node=>!node.disabled&&node.tabIndex>=0&&node.checkVisibility()&&!node.closest('[inert]'));
        const first=nodes[0]||modalClose,last=nodes.at(-1)||modalClose;
        if(event.shiftKey&&document.activeElement===first){event.preventDefault();last.focus();}else if(!event.shiftKey&&document.activeElement===last){event.preventDefault();first.focus();}
    });
    new MutationObserver(()=>{
        if(!modalState)return;const suspended=hasChild(),was=mapOverlay.dataset.suspended==='true';mapOverlay.dataset.suspended=String(suspended);mapDialog.inert=suspended;
        if(suspended)mapDialog.setAttribute('aria-hidden','true');else{mapDialog.removeAttribute('aria-hidden');if(was)(lastModalFocus?.isConnected?lastModalFocus:modalClose).focus({preventScroll:true});}
    }).observe(document.body,{subtree:true,childList:true,attributes:true,attributeFilter:['hidden','class']});
    const shortcuts=element('div',undefined,'map-upload-shortcuts');
    [['videos','Video & nội dung']].forEach(([kind,text])=>{const button=element('button',text,'btn secondary');button.type='button';button.dataset.mapPanel=kind;button.setAttribute('aria-haspopup','dialog');button.addEventListener('click',()=>openMapDialog(kind));shortcuts.append(button);});
    editor.querySelector('.section-heading').after(shortcuts);
    const separateButton=element('button','Chỉnh riêng video','btn secondary');separateButton.type='button';separateButton.dataset.mapPanel='overrides';separateButton.addEventListener('click',()=>openMapDialog('overrides'));editor.querySelector('.batch-command-bar').insertBefore(separateButton,editor.querySelector('[data-workflow-preview]'));
    for(const [id,kind] of [['workspace-tab','accounts'],['video-tab','videos']]){const button=$(id);button.hidden=true;button.addEventListener('click',event=>{event.preventDefault();event.stopImmediatePropagation();if(kind==='accounts')openAccounts(null);else openMapDialog(kind);},true);}
    $('activity-tab').hidden=false;$('activity-tab').textContent='Nhật ký';

    $('targets-tab').addEventListener('click',()=>closeMapDialog(false),true);
    document.querySelector('.workspace-tabs').addEventListener('keydown',event=>{
        if(!['ArrowLeft','ArrowRight','Home','End'].includes(event.key))return;
        event.preventDefault();event.stopImmediatePropagation();
        const tabs=[$('targets-tab'),$('activity-tab')],index=tabs.indexOf(event.target);
        const next=event.key==='Home'?0:event.key==='End'?1:(Math.max(0,index)+1)%2;
        tabs[next].click();tabs[next].focus();
    },true);
    $('targets-tab').textContent='Đăng video';
    editor.querySelector('.section-heading h2').textContent='Map upload';

    editor.querySelector('[data-open-batch-schedule]').addEventListener('click',()=>openMapDialog('schedule'));
    const uploadMap=new window.AutoPostUploadFlowMap(flow.querySelector('[data-upload-map]'));
    const viewHeader=element('div',undefined,'publishing-view-header page-heading'),viewTitle=element('div');viewTitle.append(element('h2','Các nhóm đăng video'),element('p','Chọn video, tài khoản và lịch. Danh sách và Map dùng chung cấu hình.'));
    const switcher=element('div',undefined,'publishing-view-switch');switcher.setAttribute('role','group');switcher.setAttribute('aria-label','Cách xem luồng đăng');
    const viewButtons=new Map();for(const [value,title] of [['list','Danh sách'],['map','Map']]){const button=element('button',title,'btn secondary');button.type='button';button.dataset.uploadView=value;button.addEventListener('click',()=>setUploadView(value));switcher.append(button);viewButtons.set(value,button);}const workspaceActions=element('div',undefined,'workspace-actions');workspaceActions.append(switcher);switcher.classList.add('view-switch');viewHeader.append(viewTitle,workspaceActions);
    const sharedTools=element('div',undefined,'publishing-shared-tools');editor.querySelector('.section-heading').after(viewHeader,sharedTools);
    const simple=element('section',undefined,'publishing-list-view');simple.setAttribute('aria-label','Thiết lập nhóm đăng bằng danh sách');
    const search = element('input');
    search.type = 'search';
    search.placeholder = 'Tìm nhóm, video hoặc tài khoản';
    search.setAttribute('aria-label', search.placeholder);
    search.dataset.uploadSearch = '';
    const accountDirectory = element('section', undefined, 'publishing-account-directory');
    accountDirectory.hidden = true;
    const accountTools = element('div');
    accountDirectory.append(accountTools);
    editor.append(accountDirectory);
    const directoryButton = element('button','Tài khoản đã kết nối','btn secondary');
    directoryButton.type = 'button';
    directoryButton.dataset.connectedAccounts = '';
    directoryButton.onclick = () => openMapDialog('directory');
    const listToolbar = element('div',undefined,'publishing-common-toolbar');
    listToolbar.append(search, directoryButton);
    sharedTools.after(listToolbar);
    const simpleGroups=element('div',undefined,'publishing-list-groups');simple.append(simpleGroups);flow.after(simple);search.addEventListener('input',renderUploadList);
    function setUploadView(value,remember=true){uploadView=value==='list'?'list':'map';uploadMap.cancelConnection();uploadMap.finishDrag(null,true);flow.hidden=uploadView!=='map';simple.hidden=uploadView!=='list';for(const [key,button] of viewButtons)button.setAttribute('aria-pressed',String(key===uploadView));if(remember){try{localStorage.setItem(viewKey,uploadView);}catch{}}if(uploadView==='map')requestAnimationFrame(()=>{compactMapHeight();const size=uploadMap.viewport.clientWidth+'x'+uploadMap.viewport.clientHeight;if(mapShownSize!==size){uploadMap.fit(false);mapShownSize=size;}else uploadMap.applyView();});if(remember)inspectCards();}
    function dateLabel(value){if(!value)return 'Chưa chọn giờ';return value.replace('T',' ').slice(0,16);}
    function action(title,callback){const button=element('button',title,'btn secondary');button.type='button';button.disabled=Boolean(busy||activeJob);button.addEventListener('click',()=>{if(!busy&&!activeJob)callback();});return button;}
    function renderUploadList(){
        const {groups:items,targets,executing}=listSnapshot,query=search.value.trim().toLocaleLowerCase('vi');simpleGroups.replaceChildren();accountTools.replaceChildren();if(['ADMIN','SUPPORT'].includes(document.body.dataset.workspaceRole))return;
        for (const [id, title] of Object.entries(platformNames)) {
            const items = accounts.filter(account => account.platform === id);
            const card = element('article', undefined, 'account-directory-card');
            const heading = element('div', undefined, 'account-directory-heading');
            heading.append(window.AutoPostPlatformIcon(id), element('h3', title));
            card.append(heading, element('p', items.length ? `${items.length} tài khoản · ${items.filter(readyAccount).length} sẵn sàng` : 'Chưa kết nối tài khoản'));
            const names = element('ul');
            items.forEach(account => {
                const row = element('li');
                row.append(element('strong', account.detected_name || account.name),
                    element('small', [account.detected_handle || account.identity_hint,
                        account.connection === 'api' ? 'API' : 'RPA',
                        !account.enabled ? 'Đang tắt' : readyAccount(account) ? 'Sẵn sàng' : 'Cần đăng nhập'].filter(Boolean).join(' · ')));
                names.append(row);
            });
            card.append(names, action(items.length ? 'Quản lý tài khoản' : 'Kết nối tài khoản', () => openAccounts(id)));
            accountTools.append(card);
        }
        const visible=items.filter(item=>[item.name,...item.files,...targets.filter(row=>item.files.includes(row.filename)).map(row=>row.account_name||'')].join(' ').toLocaleLowerCase('vi').includes(query));
        const matchingGroups = new Set(visible.map(item => 'videos:' + item.id));
        for (const [key, node] of uploadMap.nodes) {
            const platform = key.startsWith('account:') ? key.slice('account:'.length) : '';
            const accountMatch = platform && [platformNames[platform], ...accounts.filter(a => a.platform === platform)
                .flatMap(a => [a.name, a.detected_name, a.detected_handle, a.identity_hint])]
                .join(' ').toLocaleLowerCase('vi').includes(query);
            const destinationMatch = platform && visible.some(item => targets.some(row => row.platform === platform && item.files.includes(row.filename)));
            node.classList.toggle('map-search-dimmed', Boolean(query) && !matchingGroups.has(key) && !accountMatch && !destinationMatch);
        }
        for(const item of visible){const rows=targets.filter(row=>item.files.includes(row.filename)),box=element('article',undefined,'publishing-list-group');box.dataset.uploadGroup=item.id;
            const header=element('header'),title=element('div');title.append(element('h3',item.name),element('p',`${item.files.length} video · ${new Set(rows.map(r=>r.account_id)).size} tài khoản · ${rows.length} lượt đăng`));header.append(title,element('span',rows.some(r=>r.status==='running')?'Đang xử lý':rows.some(r=>r.status==='failed')?'Có lỗi':rows.length?'Đã thiết lập':'Chưa chọn nơi đăng','publishing-group-status'));box.append(header);
            const columns=element('div',undefined,'publishing-group-columns'),videos=element('section',undefined,'publishing-list-videos');videos.append(element('h4','Video trong nhóm'));
            item.files.slice(0,4).forEach(name=>{const row=element('div',undefined,'publishing-list-video'),text=element('div'),media=metadata.get(name)?.metadata;text.append(element('strong',name),element('small',mediaCaption(media)));const info=mediaFor(name),thumb=info.thumbnail?element('img'):element('span','▶','video-placeholder');thumb.dataset.groupPreview=name;if(info.thumbnail){thumb.decoding='async';thumb.src=info.thumbnail;thumb.alt='';}row.append(thumb,text);videos.append(row);});if(item.files.length>4)videos.append(element('small',`Và ${item.files.length-4} video khác`));if(!item.files.length)videos.append(element('p','Thêm và chọn video để bắt đầu.'));
            videos.append(action(item.id==='batch'?'Thêm / chỉnh sửa video':'Chọn / sửa video',()=>openRoute(item.id,{step:0})));columns.append(videos);
            const places=element('section',undefined,'publishing-list-destinations');places.append(element('h4','Nơi đăng & lịch'));
            Object.entries(platformNames).forEach(([id,name])=>{const entries=rows.filter(row=>row.platform===id);if(!entries.length)return;const place=element('div',undefined,'publishing-list-destination'),heading=element('div',undefined,'publishing-list-destination-heading');heading.append(element('strong',name),action('Sửa lịch',()=>openRoute(item.id,{step:2,platform:id})));place.dataset.platform=id;place.append(heading);
                const names=element('div',undefined,'publishing-account-tags');[...new Set(entries.map(row=>row.account_id))].forEach(key=>names.append(element('span',(accounts.find(a=>a.id===key)?.name||'Tài khoản không còn khả dụng')+' · '+(entries.find(row=>row.account_id===key)?.connection==='api'?'API':'RPA')+(accountEnabled(key)?'':' · Đang tắt'))));place.append(names);
                const times=entries.map(row=>row.scheduled_for||'').sort(),zones=[...new Set(entries.map(row=>row.timezone).filter(Boolean))];place.append(element('p',`${dateLabel(times[0])}${times.at(-1)!==times[0]?' → '+dateLabel(times.at(-1)):''}`),element('small',`${entries.length} lượt · ${zones.join(', ')||'Chưa chọn múi giờ'}`));
                if (executing) place.append(element('small', completionSummary(entries)));
                places.append(place);
            });if(!rows.length)places.append(element('p','Chọn tài khoản và thiết lập lịch cho nhóm này.'));
            places.append(action('Chọn tài khoản / nền tảng',()=>openRoute(item.id,{step:1})));columns.append(places);box.append(columns);simpleGroups.append(box);
        }
        if(!visible.length)simpleGroups.append(element('p',query?'Không tìm thấy nhóm phù hợp.':'Chưa có nhóm đăng. Thêm video hoặc tạo nhóm để bắt đầu.','publishing-list-empty'));
    }
    function openCommonAccounts(){if(busy||activeJob)return;openMapDialog('schedule');schedulePanel.querySelector('[data-batch-rows]').closest('details').open=true;const box=schedulePanel.querySelector('[data-common-choices]');if(box)box.remove();const choices=element('div',undefined,'publishing-common-choices');choices.dataset.commonChoices='';for(const [id,title] of Object.entries(platformNames)){const section=element('fieldset');section.append(element('legend',title));accounts.filter(a=>a.platform===id).forEach(item=>{const label=element('label'),check=element('input');check.type='checkbox';check.checked=batchTargets.some(row=>row.account_id===item.id);check.disabled=Boolean(busy||activeJob||!item.enabled);check.addEventListener('change',()=>toggleCommonAccount(item,check.checked));label.append(check,element('span',item.name));section.append(label);});choices.append(section);}schedulePanel.prepend(choices);}
    setUploadView(uploadView,false);

    function completionSummary(targets) {
        const count = statuses => targets.filter(row => statuses.includes(row.status)).length;
        return `Đã xác nhận ${count(['published','scheduled'])} · Cần xác minh ${count(['submitted_unverified'])} · Thất bại ${count(['failed'])} · Chưa hoàn tất ${count(['queued','running','stopped','not_run'])}`;
    }
    function renderFlow(targets, executing=false) {
        updateWorkspaceStop();
        batch.inert=Boolean(busy||activeJob);schedulePanel.inert=Boolean(busy||activeJob);overridePanel.inert=Boolean(busy||activeJob);
        const terminal=new Set(['failed','submitted_unverified','published','scheduled','stopped','not_run']);
        const selected=selectedCards(), retrying=Boolean(retryPayload),count=executing||retrying?new Set(targets.map(row=>row.filename)).size:selected.length;
        returnCommon.hidden=!retrying;
        const accountIds=new Set(targets.map(row=>row.account_id).filter(Boolean));
        const total=`${count} video · ${accountIds.size} tài khoản · ${targets.length} lượt đăng`;
        editor.querySelector('[data-batch-total]').textContent=total;
        flow.querySelector('[data-flow-retry]').hidden=!executing||!lastJob||lastJob.status==='running'||!targets.some(row=>row.status==='failed');
        flow.querySelector('[data-flow-summary]').textContent=executing?
            `${targets.filter(row=>terminal.has(row.status)).length}/${targets.length} lượt đã xử lý · ${targets.filter(row=>row.status==='failed').length} lỗi. Đã gửi thao tác vẫn cần kiểm tra trên nền tảng.`:
            'Chọn tài khoản cho cả lô. Thứ tự đăng theo số; kéo ô chỉ đổi góc nhìn.';
        const separate=selected.filter(card=>overrides.has(field(card,'.file-name').textContent)).length;
        overridePanel.querySelector(':scope > summary').textContent=`Chỉnh riêng từng video${separate?` · ${separate} video đang dùng thiết lập riêng`:''}`;
        if(!executing&&separate)flow.querySelector('[data-flow-summary]').textContent+=` ${separate} video giữ thiết lập riêng.`;
        const linkedPlatforms=new Set(targets.map(target=>target.platform));
        const platformNodes=Object.entries(platformNames).filter(([platform])=>mapPlatforms.includes(platform)||linkedPlatforms.has(platform)).map(([platform,title],index)=>{
            const node=element('li',undefined,'upload-flow-node platform-map-card');node.dataset.accountId=platform;
            node.onMapOpen=()=>openAccounts(platform);
            const platformTargets=targets.filter(row=>row.platform===platform);
            node.dataset.state = platformTargets.some(row=>row.status==='running') ? 'running' :
                platformTargets.some(row=>row.status==='failed') ? 'failed' :
                platformTargets.some(row=>row.status==='submitted_unverified') ? 'submitted_unverified' :
                platformTargets.length && platformTargets.every(row=>['published','scheduled'].includes(row.status)) ? 'confirmed' : 'planned';
            node.append(element('span',String(index+1),'upload-flow-number'),element('strong',title));
            const status=element('span',executing?`${platformTargets.filter(row=>terminal.has(row.status)).length}/${platformTargets.length} lượt đã xử lý`:`${new Set(platformTargets.map(row=>row.account_id)).size} tài khoản nhận lô`,'upload-flow-state');node.append(status);
            node.classList.add('node','platform');node.replaceChildren();
            const head=element('div',undefined,'node-head');head.append(window.AutoPostPlatformIcon(platform),element('strong',title));node.append(head);
            const body=element('div',undefined,'node-body'),items=accounts.filter(item=>item.platform===platform);body.append(element('small',`${items.length} tài khoản đã kết nối · ${new Set(platformTargets.map(r=>r.filename)).size} video`));
            if (executing && platformTargets.length) body.append(element('small', completionSummary(platformTargets)));
            if(!items.length)body.append(element('p','Chưa có tài khoản kết nối.','platform-account-hint'));
            items.forEach(item=>{const line=element('div',undefined,'account-line'),text=element('div');text.append(element('strong',item.detected_name||item.name),element('small',(item.connection==='api'?'API':'RPA')+' · '+(!item.enabled?'Đang tắt':item.detected_handle||item.identity_hint||'Chưa đọc @ tài khoản')));line.append(element('span',(item.detected_name||item.name||'?').slice(0,2).toUpperCase(),'account-avatar'),text,element('i',undefined,readyAccount(item)?'connected-dot':'unready-dot'));body.append(line);});
            const manage=element('button','Tài khoản '+title,'btn secondary');manage.type='button';manage.dataset.mapControl='manage:'+platform;manage.disabled=Boolean(busy||activeJob);manage.onclick=()=>openAccounts(platform);body.append(manage);node.append(body);
            return node;
        });
        const names=executing||retrying?[...new Set(targets.map(row=>row.filename))]:selected.map(card=>field(card,'.file-name').textContent);
        const assigned=new Set(routeGroups.flatMap(group=>group.files));
        const sourceGroups=[{id:'batch',name:batchName,files:names.filter(name=>!assigned.has(name)&&(batchTargets.length||(drafts[name]||[]).length))},...routeGroups.map(group=>({...group,files:group.files.filter(name=>names.includes(name)),onOpen:()=>openRoute(group.id)})).filter(group=>group.files.length)].filter(group=>group.files.length);
        listSnapshot={groups:sourceGroups,targets,executing};
        uploadMap.update(platformNodes,targets,{
            videoCount:count,platformMode:true,sourceGroups,onSourceOpen:()=>openRoute('batch'),onCreate:()=>openRoute(),
            onConnect:(id,platform,edge)=>{
                const ready=accounts.filter(account=>account.platform===platform&&readyAccount(account));
                const group=sourceGroups.find(item=>item.id===id);
                const hasTargets=targets.some(row=>row.platform===platform&&group?.files.includes(row.filename));
                const account=ready.length===1&&!hasTargets?ready[0]:null;
                openRoute(id,{step:ready.length===1?2:1,platform,edge,account});
            },
            onEdgeOpen:(id,platform)=>openRoute(id,{step:2,platform}),edgeSides:mapEdges,mediaFor,
            contextActions:{
                locked:()=>busy||activeJob||!batchLoaded,
                availablePlatforms:()=>Object.entries(platformNames).filter(([platform])=>!uploadMap.nodes.has('account:'+platform)),
                addPlatform:(platform,point)=>changeMapPlatform(platform,point),
                removePlatform:platform=>changeMapPlatform(platform),
                removeSource:async id=>{
                    if(!await window.AutoPostConfirm('Xác nhận', 'Xóa ô đăng và các kết nối? Video vẫn được giữ trong thư viện.'))return;
                    try{await removeWorkspaceGroup(id);}catch(error){report(error.message,true);}
                },
                removeEdge:(id,platform)=>openRoute(id,{step:2,removePlatform:platform}),
            },
        });
        renderUploadList();
        flow.dataset.executing=String(executing);requestAnimationFrame(compactMapHeight);
        const pending=batchTargets.filter(row=>accounts.some(item=>item.id===row.account_id&&item.enabled&&!readyAccount(item))).length;
        const connect=batch.querySelector('[data-connect-selected]');connect.hidden=!pending;connect.textContent=`Kết nối ${pending} tài khoản đã chọn`;connect.disabled=Boolean(busy||activeJob);
        batch.querySelector('[data-group-picker]').disabled=Boolean(busy||activeJob||!groupLoaded);
        editor.querySelector('[data-save-retry]').hidden=!batchSaveFailed&&!failedSaves.size;
    }
    function mapDrafts(){return allTargets().flatMap(video=>video.targets.map(row=>({...row,filename:video.filename,platform:accounts.find(a=>a.id===row.account_id)?.platform,connection:accounts.find(a=>a.id===row.account_id)?.connection||'browser',account_name:accounts.find(a=>a.id===row.account_id)?.name||'Không khả dụng'})));}
    function plannedFlow(){if(activeJob||lastJob||preview||retryPayload)return;renderFlow(mapDrafts());}
    function openAccounts(platform, {fromRoute = false} = {}){
        const canReturnToRoute = fromRoute && modalState?.kind === 'route';
        accountPanel.querySelector('[data-resume-wizard]')?.remove();
        accountPlatform = platform || null;
        if (platform) accountAdd.querySelector('[name=platform]').value = platform;
        apiPages = null;
        apiEditing = false;
        accountReport('');
        renderAccounts();
        openMapDialog('accounts');
        if (canReturnToRoute && modalState?.kind === 'accounts') resumeWizardButton(accountPanel);
        if (connectionModes.get(platform) === 'api' && supportsPlatformApi(platform)) void refreshApiState();
    }
    const groupMessage=(text,error=false)=>{const node=groupPanel.querySelector('[data-group-message]');node.textContent=text;node.dataset.error=String(error);};
    function renderGroups(){
        const area=groupPanel.querySelector('[data-group-list]');area.replaceChildren();
        if(!groups.length)area.append(element('p',groupLoaded?'Chưa có nhóm. Bạn vẫn có thể chọn một tài khoản để đăng lẻ.':'Chưa tải được nhóm đăng. Hãy làm mới tài khoản.'));
        groups.forEach(group=>{
            const box=element('article',undefined,'upload-group-card');box.append(element('strong',group.name));
            box.append(element('p',group.account_ids.map((id,index)=>`${index+1}. ${accounts.find(a=>a.id===id)?.name||'Không khả dụng'}`).join(' → ')));
            const actions=element('div',undefined,'account-card-actions');box.append(actions);
            const edit=element('button','Chỉnh nhóm','btn secondary');edit.type='button';edit.addEventListener('click',()=>openGroup(group));actions.append(edit);
            const remove=element('button','Xóa nhóm','btn secondary');remove.type='button';remove.addEventListener('click',async()=>{
                if(busy||!await window.AutoPostConfirm('Xác nhận', `Xóa nhóm “${group.name}”? Tài khoản và lịch video đã lưu vẫn được giữ.`))return;
                busy=true;const version=identity;
                try{const data=await command('delete_group',{id:group.id});if(version!==identity)return;groups=data.groups;renderGroups();if(editingGroup===group.id)closeGroup();groupMessage('Đã xóa nhóm.');}
                catch(error){if(version===identity)groupMessage(error.message,true);}finally{busy=false;}
            });actions.append(remove);area.append(box);
        });
        const picker=batch.querySelector('[data-group-picker]'),selected=picker.value;
        picker.replaceChildren(new Option('Chọn nhóm đã lưu…',''));groups.forEach(group=>picker.add(new Option(`${group.name} · ${group.account_ids.length} tài khoản`,group.id)));picker.value=selected;
        picker.disabled=!groupLoaded||Boolean(busy||activeJob);
    }
    function renderGroupChoices(){
        const area=groupPanel.querySelector('[data-group-choices]');area.replaceChildren();
        const ordered=[...groupSelection,...accounts.filter(a=>!groupSelection.includes(a.id)).map(a=>a.id)];
        if(!ordered.length)area.append(element('p','Kết nối tài khoản trước khi tạo nhóm.'));
        ordered.forEach(id=>{
            const account=accounts.find(a=>a.id===id),index=groupSelection.indexOf(id),row=element('div',undefined,'upload-group-choice');
            const label=element('label'),check=element('input');check.type='checkbox';check.checked=index>=0;
            label.append(check,element('span',`${account?platformNames[account.platform]+' · '+account.name:'Tài khoản không khả dụng'}${account&&!readyAccount(account)?' · cần kết nối/xác nhận':''}`));row.append(label);
            check.addEventListener('change',()=>{if(check.checked&&groupSelection.length>=20){check.checked=false;groupMessage('Tối đa 20 tài khoản mỗi nhóm.',true);return;}groupSelection=check.checked?[...groupSelection,id]:groupSelection.filter(value=>value!==id);renderGroupChoices();});
            if(index>=0){row.append(element('small',`Thứ tự ${index+1}`));for(const [text,offset] of [['Lên',-1],['Xuống',1]]){const button=element('button',text,'btn secondary');button.type='button';button.setAttribute('aria-label',`${text}: ${account?.name||id}`);button.disabled=index+offset<0||index+offset>=groupSelection.length;button.addEventListener('click',()=>{[groupSelection[index],groupSelection[index+offset]]=[groupSelection[index+offset],groupSelection[index]];renderGroupChoices();});row.append(button);}}
            area.append(row);
        });
    }
    function openGroup(group){editingGroup=group?.id||null;groupSelection=[...(group?.account_ids||[])];const form=groupPanel.querySelector('form');form.hidden=false;form.elements.group_name.value=group?.name||'';renderGroupChoices();form.elements.group_name.focus();}
    function closeGroup(){groupPanel.querySelector('form').hidden=true;editingGroup=null;groupSelection=[];}
    groupPanel.querySelector('[data-group-new]').addEventListener('click',()=>{if(!busy)openGroup();});
    groupPanel.querySelector('[data-group-cancel]').addEventListener('click',closeGroup);
    groupPanel.querySelector('form').addEventListener('submit',async event=>{
        event.preventDefault();if(busy)return;busy=true;const version=identity,button=event.currentTarget.querySelector('[type=submit]');button.disabled=true;
        try{const data=await command('save_group',{id:editingGroup,name:event.currentTarget.elements.group_name.value,account_ids:groupSelection});if(version!==identity)return;groups=data.groups;groupLoaded=true;closeGroup();renderGroups();groupMessage('Đã lưu nhóm trên máy. Chọn nhóm ở bước 3 để thiết lập lịch.');}
        catch(error){if(version===identity)groupMessage(error.message,true);}finally{busy=false;button.disabled=false;}
    });
    batch.querySelector('[data-group-picker]').addEventListener('change',async()=>{
        if(busy)return;const group=groups.find(row=>row.id===batch.querySelector('[data-group-picker]').value);if(!group){report('Chọn nhóm đăng trước.',true);return;}
        const unavailable=group.account_ids.filter(id=>!accounts.some(a=>a.id===id&&a.enabled));
        if(unavailable.length){report(`Có ${unavailable.length} tài khoản không khả dụng. Sửa lựa chọn đã lưu trong trang tài khoản.`,true);return;}
        if(batchTargets.length&&!await window.AutoPostConfirm('Xác nhận', 'Thay cấu hình nơi đăng chung bằng nhóm đã chọn? Lịch video đã lưu chưa thay đổi.'))return;
        const first=selectedCards()[0];const previous=new Map(batchTargets.map(row=>[row.account_id,row]));
        batchTargets.splice(0,batchTargets.length,...group.account_ids.map(id=>previous.get(id)||makeTarget(accounts.find(a=>a.id===id),schedulePanel.querySelector('[data-batch-start]').value)));
        invalidate();await persistCommon();
    });
    batch.querySelector('[data-group-save-selection]').addEventListener('click',async()=>{
        if(busy||activeJob)return;if(!batchTargets.length){report('Chọn tài khoản trên map trước khi lưu lựa chọn.',true);return;}
        const name=await window.AutoPostPrompt('Lưu lựa chọn', 'Tên gợi nhớ cho lựa chọn nơi đăng này:');if(name===null)return;
        busy=true;const version=identity;
        try{const data=await command('save_group',{name,account_ids:batchTargets.map(row=>row.account_id)});if(version!==identity)return;groups=data.groups;renderGroups();report('Đã lưu lựa chọn. Có thể dùng lại và thêm/bớt tài khoản cho lô khác.');}
        catch(error){if(version===identity)report(error.message,true);}finally{busy=false;if(version===identity){renderGroups();renderTargets();}}
    });
    const newRouteButton=element('button','+ Tạo ô đăng','btn primary');newRouteButton.type='button';newRouteButton.dataset.newRoute='';newRouteButton.addEventListener('click',()=>openRoute());workspaceActions.append(newRouteButton);
    function ensureVideoLibrary(){if(!cards().length&&!libraryScanRequested){libraryScanRequested=true;$('btn-scan').click();}}
    function openRoute(id=null,options={}){if(busy||activeJob)return;workspaceEditor?.open(id,options);ensureVideoLibrary();}
    async function changeMapPlatform(platform,point){
        if(busy||activeJob||!batchLoaded)return;
        if(!point&&mapDrafts().some(row=>row.platform===platform)){
            report('Xóa các dây nối tới '+platformNames[platform]+' trước khi xóa ô nền tảng.',true);return;
        }
        const previous=mapPlatforms,version=identity;
        const key='account:'+platform;
        busy=true;
        mapPlatforms=point?[...new Set([...previous,platform])]:previous.filter(item=>item!==platform);
        try{
            if(!await persistSettings()){if(version===identity)mapPlatforms=previous;return;}
            if(version!==identity)return;
            if(point)uploadMap.positions.set(key,point);
            else uploadMap.positions.delete(key);
            invalidate();
            report(point?'Đã tạo ô '+platformNames[platform]+'.':'Đã xóa ô '+platformNames[platform]+' khỏi Map.');
        }finally{
            busy=false;
            if(version===identity){renderTargets();if(point&&uploadMap.nodes.has(key))uploadMap.fit(false);if(commonPending)persistCommon();}
        }
    }
    function compactMapHeight(){
        const viewport=flow.querySelector('.upload-map-viewport');if(!viewport?.checkVisibility())return;if(document.body.classList.contains('preview-parity')){viewport.style.removeProperty('height');return;}
        const top=viewport.getBoundingClientRect().top+window.scrollY,footer=editor.querySelector('.batch-command-bar').offsetHeight;
        viewport.style.height=Math.max(240,window.innerHeight-top-footer-28)+'px';
    }
    const mapToolbar=flow.querySelector('.upload-map-toolbar');sharedTools.append(shortcuts,batch,editor.querySelector('[data-workflow-refresh]'));
    // Help panel: map controls, how far ahead each platform accepts a schedule (read from the
    // server, the same rules Preview enforces) and the posting pace.
    const mapHelp=element('button','Hướng dẫn','btn secondary');mapHelp.type='button';mapHelp.setAttribute('aria-expanded','false');mapHelp.setAttribute('aria-controls','map-help-panel');mapToolbar.append(mapHelp);
    const helpPanel=element('section',undefined,'map-help-panel');helpPanel.id='map-help-panel';helpPanel.hidden=true;helpPanel.tabIndex=-1;helpPanel.setAttribute('aria-label','Hướng dẫn');mapToolbar.after(helpPanel);
    const policyNames={youtube:'YouTube',tiktok:'TikTok',meta:'Facebook / Instagram',x:'X',threads:'Threads'};
    const policyRange=item=>item.kind==='days'?`${item.value} ngày tới`:item.kind==='months'?`${item.value} tháng tới`:item.kind==='months_end'?`Đến cuối tháng, ${item.value} tháng tới`:item.kind==='until'?'Đến ngày cố định':'';
    const helpDate=value=>{const date=new Date(value);return Number.isNaN(date.getTime())?'—':date.toLocaleDateString('vi-VN',{day:'2-digit',month:'2-digit',year:'numeric'});};
    function renderHelp(data,error){
        const section=(title,...nodes)=>{const box=element('div',undefined,'map-help-section');box.append(element('h4',title),...nodes);return box;};
        const parts=[section('Dùng bản đồ',element('p','Chuột phải trên nền để tạo ô đăng hoặc ô nền tảng, rồi kéo dây nối video tới tài khoản. Kéo nền để di chuyển, kéo ô để sắp xếp, Ctrl + cuộn để thu/phóng. Khi chọn một ô, dùng phím mũi tên để di chuyển ô.'))];
        if(error)parts.push(element('p',error,'map-help-error'));
        if(data?.schedule_policy){
            const table=element('table',undefined,'map-help-table'),head=element('tr');['Nền tảng','Hẹn lịch tối đa','Hẹn được đến ngày'].forEach(text=>head.append(element('th',text)));
            const body=element('tbody');Object.entries(data.schedule_policy).forEach(([key,item])=>{const row=element('tr');row.append(element('td',policyNames[key]||item.label||key),element('td',policyRange(item)),element('td',helpDate(item.deadline)));body.append(row);});
            const thead=element('thead');thead.append(head);table.append(thead,body);
            parts.push(section('Giới hạn hẹn lịch theo nền tảng',table,element('p','Lịch xa hơn mức này bị từ chối ở bước Xem trước. Lịch luôn phải ở tương lai.','map-help-note')));
        }
        if(data?.pace){
            const pace=data.pace,limits=Object.entries(pace.daily_limits||{}).map(([key,value])=>`${platformNames[key]||key} ${value}`).join(' · ');
            parts.push(section('Nhịp đăng',element('p',`Lô đăng nghỉ ngẫu nhiên ${pace.gap_minutes[0]}–${pace.gap_minutes[1]} phút giữa các lượt, ${pace.same_account_gap_minutes[0]}–${pace.same_account_gap_minutes[1]} phút nếu cùng tài khoản đăng tiếp. Mỗi tài khoản đăng tối đa mỗi ngày: ${limits} bài.`),
                element('p','Tránh đăng cùng một video lên nhiều tài khoản của cùng nền tảng. Đăng nhiều quá nhanh hoặc trùng lặp dễ bị nền tảng coi là spam.','map-help-note')));
        }
        helpPanel.replaceChildren(...parts);
    }
    async function openHelp(){
        renderHelp(null);
        try{renderHelp(await command('guide',{}));}catch(error){renderHelp(null,'Chưa tải được giới hạn hẹn lịch. '+(error.message||''));}
    }
    const toggleHelp=show=>{helpPanel.hidden=!show;mapHelp.setAttribute('aria-expanded',String(show));if(show)openHelp();requestAnimationFrame(compactMapHeight);};
    mapHelp.addEventListener('click',()=>toggleHelp(helpPanel.hidden));
    [helpPanel,mapHelp].forEach(node=>node.addEventListener('keydown',event=>{if(event.key==='Escape'&&!helpPanel.hidden){event.stopPropagation();toggleHelp(false);mapHelp.focus();}}));
    window.addEventListener('resize',()=>requestAnimationFrame(compactMapHeight));
    new ResizeObserver(()=>requestAnimationFrame(compactMapHeight)).observe(mapToolbar);new ResizeObserver(()=>requestAnimationFrame(compactMapHeight)).observe(sharedTools);
    new ResizeObserver(()=>requestAnimationFrame(compactMapHeight)).observe(editor.querySelector('.batch-command-bar'));
    const overview=$('workspace-page').querySelector('.workspace-summary');
    if(overview){editor.before(overview);overview.hidden=true;}
    const report=(message,error=false)=>{const node=editor.querySelector('.workflow-message');node.textContent=message;node.dataset.error=String(error);if(modalState){modalStatus.textContent=message;modalStatus.dataset.error=String(error);}};
    const accountReport=(message,error=false)=>{const node=accountPanel.querySelector('.workflow-message');node.textContent=message;node.dataset.error=String(error);};
    const invalidate=()=>{preview=null;retryPayload=null;if(!activeJob)lastJob=null;lastPlan=null;flow.querySelector('[data-flow-retry]').hidden=true;reviewPanel.replaceChildren();reviewPanel.hidden=true;startButton.hidden=true;editor.querySelector('[data-workflow-preview]').className='btn primary';};
    const types={youtube:[['youtube_shorts','YouTube Shorts'],['youtube_video','YouTube video']],tiktok:[['tiktok_video','TikTok video']],facebook:[['facebook_reel','Facebook Reel']],instagram:[['instagram_reel','Instagram Reel']],x:[['x_video','X video']],threads:[['threads_video','Threads video']]};
    const allTargets=()=>cards().filter(card=>field(card,'.video-select-checkbox')?.checked).map(card=>{
        const content={};
        const selectors={youtube:['.yt-title','.yt-desc'],tiktok:['','.tt-desc'],facebook:['','.fb-desc'],instagram:['','.ig-desc'],x:['','.x-desc'],threads:['','.th-desc']};
        for(const [key,[title,description]] of Object.entries(selectors))content[key]={title:title?field(card,title)?.value||'':'',description:field(card,description)?.value||''};
        const order=orderedAccounts().map(item=>item.id);
        const keywords=window.AutoPostSEO?.parseKeywords?window.AutoPostSEO.parseKeywords(field(card,'.quality-keywords')?.value):(field(card,'.quality-keywords')?.value||'').split(/[,;\n]/).map(word=>word.trim()).filter(Boolean).slice(0,30);
        return {filename:field(card,'.file-name').textContent,targets:[...(drafts[field(card,'.file-name').textContent]||[])].sort((a,b)=>order.indexOf(a.account_id)-order.indexOf(b.account_id)),content,
            script:field(card,'.script-input')?.value||'',keywords};
    });
    const isUnconnectedDraft=video=>!video.targets.length&&(overrides.has(video.filename)||routeGroups.some(group=>group.files.includes(video.filename)));
    const accountEnabled=id=>accounts.find(account=>account.id===id)?.enabled!==false;
    const runPayload=()=>retryPayload||allTargets().flatMap(video=>{
        if(isUnconnectedDraft(video))return [];
        const targets=video.targets.filter(row=>accountEnabled(row.account_id));
        return video.targets.length&&!targets.length?[]:[{...video,targets}];
    });
    async function prepareSubset(rows,question,done){
        const keys=new Set(rows.map(row=>JSON.stringify([row.filename,row.account_id])));
        const payload=allTargets().map(video=>({...video,targets:video.targets.filter(row=>accountEnabled(row.account_id)&&keys.has(JSON.stringify([video.filename,row.account_id])))})).filter(video=>video.targets.length);
        if(payload.reduce((sum,video)=>sum+video.targets.length,0)!==keys.size){report('Chọn lại các video cần đăng và kiểm tra tài khoản/lịch còn tồn tại trước khi chuẩn bị lại.',true);return false;}
        if(!await window.AutoPostConfirm('Xác nhận', question))return false;
        invalidate();retryPayload=payload;renderFlow(payload.flatMap(video=>video.targets.map(row=>({...row,filename:video.filename,platform:accounts.find(a=>a.id===row.account_id)?.platform,connection:accounts.find(a=>a.id===row.account_id)?.connection||'browser',account_name:accounts.find(a=>a.id===row.account_id)?.name||'Không khả dụng'}))));
        report(done(keys.size));
        editor.querySelector('[data-workflow-preview]').focus();
        return true;
    }
    flow.querySelector('[data-flow-retry]').addEventListener('click',()=>{
        if(busy||activeJob||!lastJob)return;
        prepareSubset(lastJob.targets.filter(row=>row.status==='failed'),'Chỉ chuẩn bị lại các lượt thất bại? Hãy kiểm tra nền tảng trước để tránh đăng trùng khi kết quả lần trước chưa rõ.',
            count=>`Đã chuẩn bị ${count} lượt lỗi. Nhấn Xem trước từng nơi đăng để kiểm tra lại, sau đó mới gửi.`);
    });
    const recoveryTime=value=>{const date=new Date(value);return Number.isNaN(date.getTime())?'':date.toLocaleString('vi-VN',{hour:'2-digit',minute:'2-digit',day:'2-digit',month:'2-digit'});};
    async function showRecovery(version){
        let info=null;
        try{info=(await command('recovery')).recovery;}catch{return;}
        if(version!==identity)return;
        recoveryPanel.replaceChildren();recoveryPanel.hidden=!info;if(!info)return;
        const label=row=>`${row.filename} → ${row.account_name||row.account_id}`;
        const list=(rows,limit=5)=>{const ul=element('ul');rows.slice(0,limit).forEach(row=>ul.append(element('li',label(row))));if(rows.length>limit)ul.append(element('li',`… và ${rows.length-limit} lượt khác`));return ul;};
        recoveryPanel.append(element('h4',`Lô đăng lúc ${recoveryTime(info.time)} bị gián đoạn`),element('p','App đã tắt, mất điện hoặc bị dừng đột ngột khi đang đăng. Không lượt nào được tự đăng lại.'));
        if(info.in_flight.length)recoveryPanel.append(element('p','Đang đăng dở, có thể đã lên nền tảng. Hãy mở nền tảng kiểm tra trước khi đăng lại:','batch-recovery-warning'),list(info.in_flight));
        if(info.not_started.length)recoveryPanel.append(element('p',`${info.not_started.length} lượt chưa chạy:`),list(info.not_started));
        const actions=element('div',undefined,'batch-recovery-actions');
        const dismiss=async()=>{try{await command('recovery_ack',{job_id:info.job_id});}catch(error){report(error.message,true);return;}if(version===identity){recoveryPanel.hidden=true;recoveryPanel.replaceChildren();}};
        if(info.not_started.length){
            const prepare=element('button',`Chuẩn bị ${info.not_started.length} lượt chưa chạy`,'btn primary');prepare.type='button';prepare.dataset.recoveryPrepare='';
            prepare.addEventListener('click',async()=>{if(busy||activeJob)return;
                if(await prepareSubset(info.not_started,'Chuẩn bị lại các lượt chưa chạy? Lượt đang đăng dở không được đưa vào để tránh đăng trùng.',count=>`Đã chuẩn bị ${count} lượt chưa chạy. Nhấn Xem trước từng nơi đăng để kiểm tra lại lịch, sau đó mới gửi.`))await dismiss();});
            actions.append(prepare);
        }
        const done=element('button','Đã kiểm tra, ẩn thông báo','btn secondary');done.type='button';done.dataset.recoveryDismiss='';done.addEventListener('click',dismiss);actions.append(done);
        recoveryPanel.append(actions);
    }
    function save(filename) {
        invalidate();
        const snapshot=JSON.parse(JSON.stringify(drafts[filename]||[])),version=identity;
        const operation=(saveTails.get(filename)||Promise.resolve()).catch(()=>{}).then(()=>{
            if(version!==identity)throw new Error('Phiên tài khoản đã thay đổi.');
            return command('save_targets',{filename,targets:snapshot});
        });
        saveTails.set(filename,operation);
        return operation.then(()=>{
            if(version===identity){failedSaves.delete(filename);renderMedia();report('Đã lưu lịch theo tài khoản.');document.dispatchEvent(new Event('target-schedule-change'));}
            return true;
        }).catch(error=>{
            if(version===identity){failedSaves.add(filename);report('Chưa lưu được: '+error.message+' Hãy sửa hoặc thử lại trước khi đăng.',true);}
            return false;
        });
    }
    function renderAccounts(){
        const area=accountPanel.querySelector('.workflow-account-list');area.replaceChildren();renderGroups();renderApi();
        groupDetails.hidden=Boolean(accountPlatform);
        const mode = connectionModes.get(accountPlatform) || 'browser';
        modePicker.hidden = !accountPlatform;
        for (const button of modePicker.children) {
            button.disabled = false;
            button.setAttribute('aria-pressed', String(button.dataset.connectionMode===mode));
        }
        const items=accounts.filter(item=>!accountPlatform||(item.platform===accountPlatform&&(item.connection==='api'?'api':'browser')===mode));
        accountAdd.hidden=!accountPlatform||mode==='api';
        if(accountPlatform)accountAdd.querySelector('[name=platform]').value=accountPlatform;
        accountPanel.querySelector('[data-account-count]').textContent=`${items.length} tài khoản`;
        if(!items.length&&!(mode==='api'&&!supportsPlatformApi(accountPlatform)))area.append(element('p',accountPlatform?'Chưa có tài khoản.':'Chọn một nền tảng trên map để thêm tài khoản.'));
        for(const item of items){
            const connected=connectedAccount(item),box=element('article',undefined,'workflow-account-card');box.id='workflow-account-'+item.id;box.tabIndex=-1;box.dataset.accountState=!item.enabled?'paused':connected?'ready':'pending';
            const unnamed=!connected&&['detection_failed','manual_required'].includes(item.identity_status);
            const name=item.detected_name||item.detected_handle||(connected?item.name:unnamed?'Đã đăng nhập · chưa đọc được tên':'Chưa đăng nhập'),copy=element('div',undefined,'account-card-copy');copy.append(element('strong',name));const handle=item.detected_handle||item.identity_hint;if(handle&&handle!==name)copy.append(element('small',handle));box.append(copy);
            if (!item.enabled) copy.append(element('small','Đang tắt đăng'));
            const actions=element('div',undefined,'account-card-actions');box.append(actions);
            const login=element('button',connected?'Đăng nhập lại':'Đăng nhập',`btn ${connected?'secondary':'primary'}`);login.type='button';login.disabled=Boolean(busy||activeJob);
            login.addEventListener('click',async()=>{if(busy||activeJob)return;busy=true;const version=identity;login.disabled=true;try{const data=await loginAccount(item.id);if(version!==identity)return;accounts=data.items;invalidate();accountReport(data.message, !accounts.some(row=>row.id===item.id&&readyAccount(row)));}catch(error){if(version===identity)accountReport(error.message,true);}finally{busy=false;if(version===identity){renderAccounts();renderTargets();$('workflow-account-'+item.id)?.focus({preventScroll:true});}}});
            const remove=element('button','Xóa','btn secondary');remove.type='button';remove.disabled=Boolean(busy||activeJob);
            remove.addEventListener('click',async()=>{
                if(busy||activeJob||!await window.AutoPostConfirm('Xác nhận', `Xóa kết nối ${name}? Tài khoản này sẽ được bỏ khỏi các nơi đăng đã lưu.`))return;
                busy=true;const version=identity;
                try{await Promise.all([...saveTails.values(),settingsTail]);const data=await command('delete_account',{id:item.id});if(version!==identity)return;accounts=data.items;drafts=data.drafts;groups=data.groups;batchTargets.splice(0,batchTargets.length,...(data.settings?.targets||[]));loginReady.delete(item.id);invalidate();accountReport('Đã xóa kết nối tài khoản.');}
                catch(error){if(version===identity)accountReport(error.message,true);}finally{busy=false;if(version===identity){renderAccounts();renderTargets();modalClose.focus({preventScroll:true});}}
            });
            if (connected || !item.enabled) {
                const toggle = action(item.enabled ? 'Tắt đăng' : 'Bật đăng', async () => {
                    const enabled = !item.enabled;
                    const data = await apiRun(() => command('update_account', {id:item.id, enabled}));
                    if (data) {
                        accountReport(enabled ? `Đã bật đăng cho “${name}”.` : `Đã tắt đăng cho “${name}”. Lịch đã lưu vẫn còn.`);
                        $(box.id)?.querySelector('[data-toggle-account]')?.focus({preventScroll:true});
                    }
                });
                toggle.dataset.toggleAccount = item.id;
                actions.append(toggle);
            }
            actions.append(login,remove);
            if(item.connection==='api'){
                copy.append(element('span','API chính thức','account-api-badge'));
                const reconnect=element('button','Kết nối lại','btn secondary');reconnect.type='button';reconnect.disabled=Boolean(busy||activeJob);
                reconnect.addEventListener('click',()=>{
                    if(item.platform==='youtube')apiRun(()=>command('api_connect_youtube',{account_id:item.id}),'Đang mở trình duyệt để cấp lại quyền YouTube…');
                    else{accountReport('Lấy lại danh sách trang bằng token mới rồi chọn lại trang này.');apiBox.querySelector('[name=user_token]')?.focus();}
                });
                login.replaceWith(reconnect);
            }
            // Fallback after automatic reading failed: the user names the signed-in account.
            if(unnamed){
                const manual=element('button','Nhập tên thủ công','btn secondary');manual.type='button';manual.disabled=Boolean(busy||activeJob);manual.dataset.accountManual=item.id;
                const form=element('form',undefined,'account-manual-name');form.hidden=true;
                const input=element('input');input.type='text';input.maxLength=120;input.required=true;input.placeholder='Tên trang hoặc kênh';input.setAttribute('aria-label','Tên trang hoặc kênh');
                const save=element('button','Lưu tên','btn primary');save.type='submit';form.append(input,save);
                manual.addEventListener('click',()=>{form.hidden=!form.hidden;if(!form.hidden)input.focus();});
                form.addEventListener('submit',async event=>{
                    event.preventDefault();const value=input.value.trim();if(busy||activeJob||!value)return;busy=true;const version=identity;
                    try{const data=await command('update_account',{id:item.id,name:value,confirm:true});if(version!==identity)return;accounts=data.items;loginReady.delete(item.id);invalidate();accountReport('Đã lưu tên “'+value+'”. Tài khoản đã sẵn sàng.');}
                    catch(error){if(version===identity)accountReport(error.message,true);}finally{busy=false;if(version===identity){renderAccounts();renderTargets();$('workflow-account-'+item.id)?.focus({preventScroll:true});}}
                });
                actions.append(manual);copy.append(form);
            }
            area.append(box);
        }
    }
    accountPanel.querySelector('form').addEventListener('submit',async event=>{
        event.preventDefault();if(busy||activeJob||!accountPlatform)return;
        busy=true;const version=identity,platform=accountPlatform;event.currentTarget.querySelector('button').disabled=true;
        try{const data=await command('add_account',{platform});if(version!==identity)return;accounts=data.items;renderAccounts();const result=await loginAccount(data.created_id);if(version!==identity)return;accounts=result.items;invalidate();accountReport(result.message,!accounts.some(item=>item.id===data.created_id&&readyAccount(item)));}
        catch(error){if(version===identity)accountReport(error.message,true);}finally{busy=false;accountPanel.querySelector('form button').disabled=false;if(version===identity){renderAccounts();renderTargets();}}
    });
    async function loginAccount(id) {
        if(!id)throw new Error('Chưa nhận được mã kết nối. Hãy làm mới danh sách tài khoản.');
        loginReady.add(id);
        const item=accounts.find(account=>account.id===id);
        if(item){item.session_status='unverified';item.identity_status='pending';item.identity_hint='';delete item.detected_name;delete item.detected_handle;delete item.channel_id;}
        renderAccounts();renderTargets();
        accountReport('Đang mở trình duyệt. Đăng nhập, chọn đúng kênh rồi bấm “Đọc tài khoản và quay lại app”.');
        const result=await command('login_account',{id});if(result.items?.some(account=>account.id===id&&account.session_status==='user_confirmed'))loginReady.delete(id);return result;
    }
    async function reload() {
        const version=identity;accountReport('Đang tải tài khoản…');
        try{const [data,saved,groupData,batchData]=await Promise.all([command('accounts'),command('draft_targets'),command('groups'),command('batch_settings')]);if(version!==identity)return;if(!Array.isArray(data.items)||!saved.drafts||typeof saved.drafts!=='object'||!Array.isArray(groupData.groups))throw new Error('Không đọc được dữ liệu tài khoản/lịch/nhóm.');accounts=data.items;drafts=saved.drafts;groups=groupData.groups;groupLoaded=true;
            if(!batchLoaded){const settings=batchData.settings;routeGroups=settings?.route_groups||[];mapEdges=settings?.map_edges||[];mapPlatforms=settings?.map_platforms||[];commonSchedules=settings?.schedules||[];batchName=settings?.batch_name||'Lô đăng chính';batchTargets.splice(0,batchTargets.length,...(settings?.targets||[]));overrides.clear();(settings?.overrides||Object.keys(drafts).filter(name=>drafts[name].length)).forEach(name=>overrides.add(name));schedulePanel.querySelector('[data-batch-spacing]').value=settings?.spacing??1;schedulePanel.querySelector('[data-batch-start]').value=settings?.start_at||'';window.AutoPostTimeZones.fill(schedulePanel.querySelector('[data-batch-zone]'),settings?.timezone);batchLoaded=true;orderCommon();}
            renderAccounts();renderTargets();inspectCards();ensureVideoLibrary();accountReport('');
            const running=await command('jobs');if(version!==identity)return;
            const active=running.jobs?.find(job=>job.status==='running');if(active){activeJob=active.id;pollJob(version);}else showRecovery(version);}
        catch(error){if(version===identity)accountReport(error.message,true);}
    }
    editor.querySelector('[data-workflow-refresh]').addEventListener('click',()=>{if(!busy)reload();});

    const selectedCards = () => cards().filter(card => field(card,'.video-select-checkbox')?.checked);
    const connectedAccount = account => account.session_status === 'user_confirmed' && !loginReady.has(account.id);
    const readyAccount = account => account.enabled && connectedAccount(account);
    function fillAccountChoices(select, rows) {
        select.replaceChildren(new Option('Chọn tài khoản/kênh…',''));
        accounts.filter(readyAccount).filter(account => !rows.some(row => row.account_id === account.id))
            .forEach(account => select.add(new Option(`${platformNames[account.platform]} · ${account.name}`,account.id)));
    }
    function makeTarget(account, scheduledFor) {
        return {account_id:account.id,post_type:types[account.platform][0][0],scheduled_for:scheduledFor,timezone:schedulePanel.querySelector('[data-batch-zone]').value||window.AutoPostTimeZones.detect(),compatibility_acknowledged:false};
    }
    let settingsTail=Promise.resolve();
    const orderedAccounts=()=>Object.keys(platformNames).flatMap(platform=>accounts.filter(item=>item.platform===platform));
    function orderCommon(){const order=orderedAccounts().map(item=>item.id);batchTargets.sort((a,b)=>order.indexOf(a.account_id)-order.indexOf(b.account_id));}
    function settingsSnapshot(){return {batch_name:batchName,schedules:commonSchedules,map_platforms:[...mapPlatforms],map_edges:mapEdges.filter(e=>e.group==='batch'||routeGroups.some(g=>g.id===e.group)),targets:batchTargets.map(row=>({...row,compatibility_acknowledged:false})),spacing:Number(schedulePanel.querySelector('[data-batch-spacing]').value),overrides:[...overrides],route_groups:routeGroups.map(group=>({...group,files:[...group.files]})),start_at:schedulePanel.querySelector('[data-batch-start]').value,timezone:schedulePanel.querySelector('[data-batch-zone]').value};}
    function persistSettings(){
        const snapshot=settingsSnapshot(),version=identity;
        const operation=settingsTail.catch(()=>{}).then(()=>{if(version!==identity)throw new Error('Phiên đã thay đổi.');return command('save_batch_settings',snapshot);});
        settingsTail=operation;
        return operation.then(()=>{if(version===identity)batchSaveFailed=false;return true;}).catch(error=>{if(version===identity){batchSaveFailed=true;report('Chưa lưu được cấu hình lô: '+error.message,true);editor.querySelector('[data-save-retry]').hidden=false;}return false;});
    }
    function inheritRows(index,name){
        return batchTargets.map(row=>{
            let scheduled=row.scheduled_for;
            if(scheduled){const instant=Date.parse(scheduled+(/(Z|[+-]\d\d:\d\d)$/.test(scheduled)?'':'Z'));const platform=accounts.find(a=>a.id===row.account_id)?.platform,rule=commonSchedules.find(r=>r.platform===platform),step=rule?.mode==='sequence'?0:rule?.spacing??Number(schedulePanel.querySelector('[data-batch-spacing]').value);const value=instant+index*step*86400000;if(!Number.isFinite(value)||value>=Date.UTC(10000,0,1))throw new Error('Lịch vượt phạm vi hỗ trợ.');scheduled=new Date(value).toISOString().slice(0,16);}
            const next={...row,scheduled_for:scheduled,compatibility_acknowledged:false};
            const previous=(drafts[name]||[]).find(item=>item.account_id===row.account_id);
            if(previous&&['account_id','post_type','scheduled_for','timezone'].every(key=>previous[key]===next[key]))next.compatibility_acknowledged=Boolean(previous.compatibility_acknowledged);
            return next;
        });
    }
    async function persistCommon(){
        if(!batchLoaded)return false;
        if(busy||activeJob){commonPending=true;return false;}
        if(!schedulePanel.querySelector('[data-batch-spacing]').checkValidity()){batchSaveFailed=true;report('Khoảng cách phải là số nguyên từ 0 đến 365 ngày.',true);return false;}
        commonPending=false;busy=true;const version=identity,focusedControl=document.activeElement?.dataset.mapControl;orderCommon();invalidate();
        const surfaces=[flow,batch,schedulePanel,overridePanel,simple,sharedTools];surfaces.forEach(node=>node.inert=true);
        let success=false;
        try{
            const changes=selectedCards().map((card,index)=>{const name=field(card,'.file-name').textContent;return {name,rows:overrides.has(name)?null:inheritRows(index,name)};});
            if(!await persistSettings())return false;
            for(const {name,rows} of changes){if(version!==identity)return false;if(rows&&(failedSaves.has(name)||JSON.stringify(drafts[name]||[])!==JSON.stringify(rows))){drafts[name]=rows;if(!await save(name))throw new Error('Có lịch chưa lưu được. Bấm Thử lưu lại.');}}
            success=true;report(`Đã tự lưu cấu hình lô. ${changes.filter(row=>!row.rows).length} video giữ thiết lập riêng.`);
        }catch(error){if(version===identity){batchSaveFailed=true;report(error.message,true);}}
        finally{busy=false;surfaces.forEach(node=>node.inert=false);if(version===identity){renderTargets();if(focusedControl&&document.activeElement===document.body)[...flow.querySelectorAll('[data-map-control]')].find(node=>node.dataset.mapControl===focusedControl)?.focus({preventScroll:true});if(commonPending)queueMicrotask(persistCommon);}}
        return success;
    }
    function toggleCommonAccount(account,checked){
        if(busy||activeJob)return;
        batch.querySelector('[data-group-picker]').value='';
        if(checked){if(batchTargets.length>=20){report('Tối đa 20 tài khoản cho mỗi video.',true);renderTargets();return;}if(!batchTargets.some(row=>row.account_id===account.id))batchTargets.push(makeTarget(account,schedulePanel.querySelector('[data-batch-start]').value));}
        else{const index=batchTargets.findIndex(row=>row.account_id===account.id);if(index>=0)batchTargets.splice(index,1);}
        persistCommon();
    }
    function renderBatch(){
        plannedFlow();
        if(modalState?.kind==='schedule')schedulePanel.querySelector('[data-batch-rows]').replaceChildren(...batchTargets.map((row,index)=>renderTargetRow(row,null,persistCommon,()=>{batchTargets.splice(index,1);persistCommon();})));
        const connect=batch.querySelector('[data-connect-selected]');connect.disabled=Boolean(busy||activeJob);
    }
    function returnFilesToMain(names){const files=new Set(names);names.forEach(name=>overrides.delete(name));routeGroups=routeGroups.map(group=>({...group,files:group.files.filter(file=>!files.has(file))})).filter(group=>group.files.length);}
    const inheritAll=element('button','Dùng cấu hình lô cho video đã chọn','btn secondary');inheritAll.type='button';
    overridePanel.querySelector(':scope > p').after(inheritAll);
    inheritAll.addEventListener('click',async()=>{
        if(busy||activeJob)return;
        if(!batchTargets.length){report('Chọn tài khoản trên map trước khi thay thiết lập riêng.',true);return;}
        const names=selectedCards().map(card=>field(card,'.file-name').textContent).filter(name=>overrides.has(name));
        if(!names.length)return;
        if(!await window.AutoPostConfirm('Xác nhận', `Thay nơi đăng và lịch riêng của ${names.length} video đã chọn bằng cấu hình lô?`))return;
        returnFilesToMain(names);persistCommon();
    });
    async function saveOverride(name){
        overrides.add(name);invalidate();
        if(await persistSettings())await save(name);else failedSaves.add(name);
        plannedFlow();
    }
    for(const selector of ['[data-batch-start]','[data-batch-zone]','[data-batch-spacing]'])schedulePanel.querySelector(selector).addEventListener('change',()=>{
        if(busy||activeJob)return;
        if(selector==='[data-batch-start]')batchTargets.forEach(row=>{row.scheduled_for=schedulePanel.querySelector('[data-batch-start]').value;});
        if(selector==='[data-batch-zone]')batchTargets.forEach(row=>{row.timezone=schedulePanel.querySelector('[data-batch-zone]').value;});
        persistCommon();
    });
    editor.querySelector('[data-save-retry]').addEventListener('click',async()=>{
        if(!await persistCommon())return;
        for(const name of [...failedSaves])if(overrides.has(name))await save(name);
        renderTargets();
    });
    batch.querySelector('[data-connect-selected]').addEventListener('click',async()=>{
        if(busy||activeJob)return;busy=true;const version=identity;
        let manualAccount=null;
        try{
            for(const row of batchTargets){
                const item=accounts.find(account=>account.id===row.account_id);if(!item||readyAccount(item))continue;
                if(!item.enabled)continue;
                report('Đăng nhập '+item.name+' trong trình duyệt rồi quay lại xác nhận.');
                const result=await loginAccount(item.id);if(version!==identity)return;accounts=result.items;
                const detected=accounts.find(account=>account.id===item.id);
                if(!readyAccount(detected)){manualAccount=item.id;openAccounts(item.platform);accountReport('Chưa đọc được tên tài khoản. Hãy đăng nhập lại.',true);throw new Error('Chưa đọc được tài khoản; hãy đăng nhập lại.');}
            }
            report('Các tài khoản đã chọn đã sẵn sàng. Kiểm tra lô trước khi đăng.');
        }catch(error){if(version===identity)report(error.message,true);}finally{busy=false;if(version===identity){renderAccounts();renderTargets();if(manualAccount){const node=$('workflow-account-'+manualAccount);node?.scrollIntoView({block:'center'});node?.focus({preventScroll:true});}}}
    });

    function renderTargets() {
        renderBatch();
        if(modalState?.kind!=='overrides')return;
        const area=overridePanel.querySelector('[data-target-videos]');
        area.querySelectorAll('.target-video-details').forEach(details=>{if(details.open)expandedVideos.add(details.dataset.filename);else expandedVideos.delete(details.dataset.filename);});
        area.replaceChildren();
        const selected=selectedCards();
        if(!selected.length)area.append(element('p','Chọn video ở bước 2 để thiết lập nơi đăng.'));
        selected.forEach(card=>{
            const name=field(card,'.file-name').textContent,box=element('article',undefined,'target-video');
            box.append(element('h3',name));
            const rows=drafts[name]||[];
            const summary = element('p',`${rows.length} tài khoản · ${overrides.has(name)?'Thiết lập riêng':'Theo cấu hình lô'}`);
            box.append(summary);
            if(overrides.has(name)){const inherit=element('button','Dùng cấu hình lô','btn secondary');inherit.type='button';inherit.addEventListener('click',async()=>{if(busy||activeJob||!await window.AutoPostConfirm('Xác nhận', 'Thay nơi đăng và lịch riêng của video này bằng cấu hình lô?'))return;returnFilesToMain([name]);persistCommon();});box.append(inherit);}
            const details=element('details',undefined,'target-video-details');
            details.dataset.filename=name;
            details.open=expandedVideos.has(name);
            details.append(element('summary','Chỉnh riêng'));
            details.addEventListener('toggle',()=>{
                if(!details.isConnected)return;
                if(details.open)expandedVideos.add(name);else expandedVideos.delete(name);
            });
            box.append(details);
            const choices=element('select');choices.setAttribute('aria-label','Thêm tài khoản đăng cho '+name);
            fillAccountChoices(choices,rows);
            choices.disabled=choices.options.length===1 || rows.length>=20;
            choices.addEventListener('change',()=>{
                const item=accounts.find(a=>a.id===choices.value);if(!item)return;
                const defaults=field(card,'.time-input')?.value||'';
                (drafts[name]??=[]).push(makeTarget(item,defaults));saveOverride(name);renderTargets();
            });details.append(choices);
            rows.forEach((row,index)=>{
                details.append(renderTargetRow(row,name,()=>{
                    summary.textContent=rows.map(row=>`${accounts.find(account=>account.id===row.account_id)?.name || 'Tài khoản không khả dụng'} · ${row.scheduled_for.replace('T',' ') || 'Chưa có giờ'}`).join(' / ');
                    saveOverride(name);
                },()=>{drafts[name].splice(index,1);saveOverride(name);renderTargets();}));
            });area.append(box);
        });
    }
    function renderTargetRow(row,name,onChange,onRemove) {
                const item=accounts.find(a=>a.id===row.account_id),line=element('div',undefined,name?'target-row':'target-row batch-target-row');
                line.append(element('strong',item?`${platformNames[item.platform]} · ${item.name}`:'Tài khoản không còn khả dụng'));
                const addField=(label,node)=>{const wrapper=element('label',label);wrapper.append(node);line.append(wrapper);};
                const type=element('select');(types[item?.platform]||[]).forEach(([value,label])=>type.add(new Option(label,value)));type.value=row.post_type;addField('Loại bài',type);
                const date=element('input');date.type='datetime-local';date.value=row.scheduled_for;addField('Ngày giờ',date);
                date._autoPostTimeZone=()=>row.timezone;
                const zone=window.AutoPostTimeZones.fill(element('select'),row.timezone);addField('Múi giờ',zone);
                const accept=element('input');accept.type='checkbox';accept.checked=Boolean(row.compatibility_acknowledged);
                if(name)addField('Đã đọc cảnh báo/điều kiện chưa xác minh',accept);
                const change=event=>{
                    const minimum=event.target===date&&date.min||window.AutoPostMinimumScheduleTime(zone.value);
                    if(event.target!==type&&date.value<minimum){
                        date.value=row.scheduled_for;report('Chọn ngày giờ trong tương lai.',true);return;
                    }
                    Object.assign(row,{post_type:type.value,scheduled_for:date.value,timezone:zone.value,compatibility_acknowledged:false});accept.checked=false;onChange();
                };
                type.addEventListener('change',change);date.addEventListener('change',change);zone.addEventListener('change',change);
                accept.addEventListener('change',()=>{row.compatibility_acknowledged=accept.checked;onChange();});
                const remove=element('button','Bỏ nơi đăng','btn secondary');remove.type='button';remove.addEventListener('click',onRemove);line.append(remove);
                const verdict=metadata.get(name)?.compatibility?.[row.post_type];
                if(verdict)line.append(element('p',`${labels[verdict.status]}: ${verdict.issues.join(' ')||'Kết quả đăng còn phụ thuộc nền tảng.'}`,'target-verdict'));
                return line;
    }
    let lastPlan=null;
    function showPlan(data){
        lastPlan=data;renderFlow(data.targets);
        const area=reviewPanel;area.hidden=false;area.replaceChildren();
        area.append(element('h3','Kiểm tra trước khi đăng'));
        const summary=element('div',undefined,'batch-review-summary');
        for (const [platform,title] of Object.entries(platformNames)) {
            const rows = data.targets.filter(row=>row.platform===platform);
            if (!rows.length) continue;
            const apiCount = rows.filter(row=>row.connection==='api').length;
            const methods = [apiCount && `API: ${apiCount} lượt`, rows.length>apiCount && `RPA: ${rows.length-apiCount} lượt`]
                .filter(Boolean).join(' · ');
            summary.append(element('p', `${title} · ${new Set(rows.map(row=>row.account_id)).size} tài khoản · ${methods}`));
        }
        area.append(summary);
        const payload=runPayload();
        const unconnected=retryPayload?0:allTargets().filter(isUnconnectedDraft).length;
        if(unconnected)area.append(element('p',`${unconnected} video chưa có nơi đăng sẽ được giữ lại trong ô và không chạy trong lô này.`));
        const missing=data.targets.filter(target=>{const video=payload.find(row=>row.filename===target.filename),content=video?.content[target.platform];return !content?.description?.trim()||(target.platform==='youtube'&&!content?.title?.trim());});
        if(missing.length){const notice=element('p',`${missing.length} nơi đăng còn thiếu tiêu đề/mô tả. Mở lô video để bổ sung.`, 'batch-review-warning');area.append(notice);}
        const warnings=data.targets.filter(target=>['warning','unknown'].includes(target.compatibility.status));
        if(warnings.length){
            const details=element('details',undefined,'batch-review-warnings');details.open=true;details.append(element('summary',`${warnings.length} điều kiện cần kiểm tra`));
            warnings.forEach(target=>{const row=element('p',`${target.filename} → ${target.account_name}: ${labels[target.compatibility.status]}. ${target.compatibility.issues.join(' ')}`);if(target.compatibility.source){const link=element('a',' Điều kiện nền tảng');link.href=target.compatibility.source;link.target='_blank';link.rel='noopener noreferrer';row.append(link);}details.append(row);});area.append(details);
        }
        const unacknowledged=warnings.filter(target=>!(drafts[target.filename]||[]).some(row=>row.account_id===target.account_id&&row.compatibility_acknowledged));
        if(unacknowledged.length){const label=element('label',undefined,'batch-acknowledge');const check=element('input');check.type='checkbox';check.dataset.reviewAcknowledge='';label.append(check,element('span','Tôi đã đọc các cảnh báo / điều kiện chưa xác minh ở trên'));area.append(label);
            check.addEventListener('change',async()=>{
                if(!check.checked||busy||activeJob)return;busy=true;const version=identity,retry=retryPayload;const changed=new Set();
                try{for(const target of unacknowledged){const row=(drafts[target.filename]||[]).find(row=>row.account_id===target.account_id);if(row){row.compatibility_acknowledged=true;changed.add(target.filename);}}
                    for(const name of changed){if(!await save(name))throw new Error('Chưa lưu được xác nhận cảnh báo.');if(version!==identity)return;}
                    retryPayload=retry;await performPreview(version);
                }catch(error){if(version===identity)report(error.message,true);}finally{busy=false;if(version===identity&&lastPlan)renderFlow(lastPlan.targets);}
            });
        }
        const pendingReviews=renderContentReview(area,data.reviews,payload);
        const overLimit=renderPace(area,data.pace);
        const liveOff=renderLiveSwitch(area,data.live);
        area.append(element('p','Mỗi video đi lần lượt qua các tài khoản theo số thứ tự, có nghỉ giữa các lượt. Kiểm tra xong, nhấn Bắt đầu đăng lô.'));
        startButton.hidden=false;startButton.disabled=Boolean(missing.length||unacknowledged.length||pendingReviews||overLimit||liveOff||activeJob);
        editor.querySelector('[data-workflow-preview]').className='btn secondary';
        openMapDialog('review');
    }
    // Content approval: the server scores each video with TF-IDF against its script and
    // refuses to start while any video is unapproved or was edited after approval.
    const reviewStates={approved:'Đã duyệt',pending:'Chờ duyệt',changed:'Đã sửa sau khi duyệt'};
    const reviewBands={good:'Tốt',fair:'Khá',poor:'Thấp'};
    function renderContentReview(area,reviews,payload){
        if(!Array.isArray(reviews)||!reviews.length)return 0;
        const pending=reviews.filter(item=>item.state!=='approved');
        const box=element('section',undefined,'batch-content-review');box.dataset.contentReview='';
        box.append(element('h4','Duyệt nội dung'));
        box.append(element('p',pending.length?`${pending.length}/${reviews.length} video cần duyệt trước khi đăng. Điểm chất lượng so nội dung với kịch bản bằng TF-IDF và độ tương đồng cosin; dưới 50 là thấp, nội dung chép gần nguyên kịch bản cũng cần xác nhận.`
            :`Đã duyệt ${reviews.length}/${reviews.length} video.`,'batch-content-review-note'));
        const list=element('ul',undefined,'batch-content-review-list');
        for(const item of reviews){
            const row=element('li');row.dataset.reviewFile=item.filename;row.dataset.reviewState=item.state;
            const name=element('span',item.filename,'batch-content-review-name');name.title=item.filename;
            const quality=item.quality;
            const score=element('span',quality?`${Math.round(quality.overall)}/100 · ${reviewBands[quality.band]||''}`:'Chưa có kịch bản để chấm','batch-content-review-score');
            score.dataset.band=quality?.band||'none';
            if(quality)score.title=`Liên quan ${quality.relevance} · Từ khóa ${quality.keywords??'—'} · Nền tảng ${quality.platform}`+(quality.copied?' · Gần như chép nguyên kịch bản':'');
            if(quality?.copied)score.textContent+=' · Chép kịch bản';
            const state=element('span',reviewStates[item.state]||item.state,'batch-content-review-state');state.dataset.state=item.state;
            row.append(name,score,state);
            if(item.state!=='approved'&&(quality?.band==='poor'||quality?.copied)){
                const label=element('label',undefined,'batch-content-review-low');const check=element('input');check.type='checkbox';check.dataset.reviewLow=item.filename;
                label.append(check,element('span',quality.copied?'Vẫn duyệt dù nội dung gần như chép nguyên kịch bản':'Vẫn duyệt dù điểm thấp'));row.append(label);
            }
            list.append(row);
        }
        box.append(list);
        if(pending.length){
            const approve=element('button',`Duyệt nội dung (${pending.length} video)`,'btn primary');approve.type='button';approve.dataset.reviewApprove='';
            approve.addEventListener('click',async()=>{
                if(busy||activeJob)return;
                const confirmed=new Set([...box.querySelectorAll('[data-review-low]:checked')].map(node=>node.dataset.reviewLow));
                const low=new Set(pending.filter(item=>item.quality?.band==='poor'||item.quality?.copied).map(item=>item.filename));
                const names=new Set(pending.map(item=>item.filename).filter(name=>!low.has(name)||confirmed.has(name)));
                if(!names.size){report('Video điểm thấp hoặc chép kịch bản cần sửa nội dung hoặc tích ô “Vẫn duyệt”.',true);return;}
                busy=true;approve.disabled=true;const version=identity,retry=retryPayload;
                try{
                    await command('approve_content',{videos:payload.filter(video=>names.has(video.filename)),confirm_low:[...confirmed]});
                    if(version!==identity)return;
                    retryPayload=retry;await performPreview(version);
                    if(version===identity)report(low.size>confirmed.size?'Đã duyệt các video đạt điểm. Video điểm thấp hoặc chép kịch bản chưa xác nhận vẫn chờ duyệt.':'Đã duyệt nội dung. Kiểm tra lần cuối rồi bấm Bắt đầu đăng lô.');
                }catch(error){if(version===identity)report(error.message,true);}
                finally{busy=false;approve.disabled=false;if(version===identity&&lastPlan)renderFlow(lastPlan.targets);}
            });
            box.append(approve);
        }
        area.append(box);
        return pending.length;
    }
    // Posting pace: pauses between uploads, a daily cap per account (blocks Start) and
    // warnings for repeated content or schedules the paced batch may not reach in time.
    const paceTime=value=>{const date=new Date(value);return Number.isNaN(date.getTime())?String(value||''):date.toLocaleString('vi-VN',{hour:'2-digit',minute:'2-digit',day:'2-digit',month:'2-digit'});};
    function renderPace(area,pace){
        if(!pace)return false;
        const box=element('section',undefined,'batch-pace');box.dataset.pace='';
        const limits=pace.limits||[],duplicates=pace.duplicates||[],late=pace.late||[];
        box.dataset.state=limits.length?'blocked':duplicates.length||late.length?'warning':'ok';
        box.append(element('h4','Nhịp đăng'));
        const [low,high]=pace.gap_minutes||[],[sameLow,sameHigh]=pace.same_account_gap_minutes||[];
        box.append(element('p',`Nghỉ ngẫu nhiên ${low}–${high} phút giữa các lượt, ${sameLow}–${sameHigh} phút nếu cùng tài khoản đăng tiếp. Lô này mất khoảng ${pace.estimate_minutes} phút.`,'batch-pace-note'));
        const list=(rows,kind)=>{if(!rows.length)return;const ul=element('ul',undefined,'batch-pace-list');ul.dataset.paceKind=kind;rows.forEach(text=>ul.append(element('li',text)));box.append(ul);};
        list(limits.map(item=>`${item.account_name} (${platformNames[item.platform]||item.platform}): hôm nay đã đăng ${item.used}, lô này thêm ${item.planned}, giới hạn ${item.limit} bài/ngày. Bỏ bớt nơi đăng hoặc để sang ngày mai.`),'limit');
        list(duplicates.map(item=>item.kind==='same_batch'
            ?`${item.filename} đăng lên ${item.accounts.length} tài khoản ${platformNames[item.platform]||item.platform} (${item.accounts.join(', ')}). Cùng một video trên nhiều tài khoản cùng nền tảng dễ bị coi là spam.`
            :`${item.filename} đã đăng lên ${item.account_name} lúc ${paceTime(item.time)}. Đăng lại cùng video dễ bị coi là trùng lặp.`),'duplicate');
        list(late.map(item=>`${item.filename} → ${item.account_name}: lịch ${paceTime(item.scheduled_for)} có thể đến trước lúc tới lượt tải lên (khoảng ${paceTime(item.eta)}). Nên dời lịch muộn hơn.`),'late');
        area.append(box);
        return limits.length>0;
    }
    // Real posting is off by default; the user turns it on here, with a confirmation.
    function renderLiveSwitch(area,live){
        if(!live)return false;
        const box=element('section',undefined,'batch-live-switch');box.dataset.liveSwitch='';box.dataset.state=live.enabled?'on':'off';
        const text=element('div');
        text.append(element('strong',live.enabled?'Đăng thật: Đang bật':'Đăng thật: Đang tắt'));
        text.append(element('p',live.managed_by_server?'Máy chủ đang bật đăng thật cho lô này.'
            :!live.available?'Bản này chỉ cho lưu và xem trước, không đăng lên nền tảng.'
            :live.enabled?'Bấm Bắt đầu đăng lô sẽ đăng lên tài khoản thật theo lịch đã chọn.'
            :'Bật để đăng lên tài khoản thật. Khi tắt, bạn vẫn duyệt và xem trước được.'));
        box.append(text);
        if(live.available&&!live.managed_by_server){
            const toggle=element('button',live.enabled?'Tắt đăng thật':'Bật đăng thật',live.enabled?'btn secondary':'btn primary');
            toggle.type='button';toggle.dataset.liveToggle='';
            toggle.addEventListener('click',async()=>{
                if(busy||activeJob)return;
                const turnOn=!live.enabled;
                if(turnOn&&!await window.AutoPostConfirm('Xác nhận', 'Bật đăng thật? Khi bấm Bắt đầu đăng lô, video sẽ được đăng lên các tài khoản thật đã chọn.'))return;
                busy=true;toggle.disabled=true;const version=identity,retry=retryPayload;
                try{await command('live_set',{enabled:turnOn,confirm:turnOn});if(version!==identity)return;retryPayload=retry;await performPreview(version);}
                catch(error){if(version===identity)report(error.message,true);}
                finally{busy=false;toggle.disabled=false;if(version===identity&&lastPlan)renderFlow(lastPlan.targets);}
            });
            box.append(toggle);
        }
        area.append(box);
        return !live.enabled;
    }
    async function performPreview(version){
        await Promise.all([...saveTails.values(),settingsTail]);
        if(failedSaves.size||batchSaveFailed)throw new Error('Có cấu hình chưa lưu được. Bấm Thử lưu lại trước khi đăng.');
        const payload=runPayload();
        const paused=retryPayload?0:allTargets().reduce((sum,video)=>sum+video.targets.filter(row=>!accountEnabled(row.account_id)).length,0);
        if(!payload.length)throw new Error(paused?'Tất cả nơi đăng đã chọn đang tắt. Bật tài khoản hoặc chọn nơi đăng khác.':'Chưa có video sẵn sàng. Nối ô đăng tới nền tảng và đặt lịch trước.');
        const data=await command('preview',{videos:payload});if(version!==identity)return;
        const snapshot=JSON.stringify(payload);if(preview!==snapshot)requestId=null;preview=snapshot;showPlan(data);report(paused?`Đã kiểm tra lô. Bỏ qua ${paused} lượt của tài khoản đang tắt.`:'Đã kiểm tra lô. Đối chiếu lịch và tài khoản trên map trước khi bắt đầu.');
    }
    editor.querySelector('[data-workflow-preview]').addEventListener('click',async()=>{
        if(busy||activeJob)return;
        if(!retryPayload&&!await persistCommon())return;
        busy=true;const version=identity;
        try{await performPreview(version);}
        catch(error){if(version===identity)report(error.message,true);}finally{busy=false;if(version===identity&&lastPlan)renderFlow(lastPlan.targets);}
    });
    $('btn-start-batch').addEventListener('click',async event=>{
        event.preventDefault();event.stopImmediatePropagation();
        if(busy||activeJob)return;
        const payload=runPayload();
        if(!preview||JSON.stringify(payload)!==preview){report('Nội dung/nơi đăng đã thay đổi. Hãy xem trước lại.',true);return;}
        busy=true;const version=identity;
        try{
            if(!await window.AutoPostConfirm('Xác nhận', 'Gửi lịch thực tế cho các tài khoản/kênh trong bản xem trước?'))return;
            if(version!==identity||preview!==JSON.stringify(payload)||JSON.stringify(runPayload())!==preview)return;
            requestId??=([1e7]+-1e3+-4e3+-8e3+-1e11).replace(/[018]/g,c=>(c^crypto.getRandomValues(new Uint8Array(1))[0]&15>>c/4).toString(16));
            const data=await command('start',{videos:payload,request_id:requestId});if(version!==identity)return;activeJob=data.job.id;startButton.hidden=true;closeMapDialog();renderFlow(data.job.targets,true);report('Đã tiếp nhận tác vụ. Đang theo dõi từng nơi đăng…');pollJob(version);
        }
        catch(error){if(version===identity)report(error.message,true);}finally{busy=false;}
    },true);
    async function pollJob(version) {
        if(!activeJob||version!==identity)return;
        const jobId = activeJob;
        try{const data=await command('status',{id:jobId});if(version!==identity||activeJob!==jobId)return;
            lastJob=data.job;renderFlow(data.job.targets,true);
            if(data.job.status==='running'&&!data.job.stop_requested&&data.job.resting_until)report(`Đang nghỉ đến ${paceTime(data.job.resting_until)} trước lượt tiếp theo để giãn nhịp đăng. Bấm Dừng nếu muốn huỷ phần còn lại.`);
            if(data.job.status==='running'&&!data.job.stop_requested&&data.job.waiting_network)report(`Mất kết nối mạng từ ${paceTime(data.job.waiting_network)}. Lô đang chờ có mạng lại (tối đa 15 phút) rồi tự đăng tiếp. Bấm Dừng nếu muốn huỷ phần còn lại.`,true);
            if(data.job.status!=='running'&&data.job.stop_reason==='offline'){report('Lô đã dừng vì mất mạng quá 15 phút. Các lượt còn lại được ghi “chưa thực hiện”, không phải thất bại. Có mạng lại thì xem trước và đăng tiếp các lượt đó.',true);activeJob=null;renderFlow(data.job.targets,true);if(commonPending)persistCommon();return;}
            if(data.job.status!=='running'){
                report((data.job.status==='stopped'?'Đã dừng lô. ':'')+completionSummary(data.job.targets));
                activeJob=null;renderFlow(data.job.targets,true);renderAccounts();if(commonPending)persistCommon();return;
            }
            setTimeout(()=>pollJob(version),1500);
        }catch(error){
            if(version!==identity||activeJob!==jobId)return;
            report('Tạm mất theo dõi tác vụ. App sẽ kiểm tra lại trạng thái, không gửi lại lượt đăng.',true);
            setTimeout(()=>{if(activeJob===jobId)pollJob(version);},3500);
        }
    }
    function renderMedia(onlyCard) {
        for(const card of onlyCard?[onlyCard]:cards()) {
            const data=metadata.get(field(card,'.file-name').textContent);if(!data?.metadata)continue;
            let node=card.querySelector('.video-media-info');if(!node){node=element('div','','video-media-info');card.querySelector('.video-summary-title-wrap').append(node);}
            const m=data.metadata;node.textContent=m.status==='ready'?`${m.orientation==='vertical'?'Dọc':m.orientation==='horizontal'?'Ngang':'Vuông'} · ${m.width}×${m.height} · ${Math.floor(m.duration_seconds/60)}:${String(Math.floor(m.duration_seconds%60)).padStart(2,'0')} · ${m.codec}`:m.reason;
            let places=card.querySelector('.video-target-info');if(!places){places=element('div','','video-target-info');node.after(places);}
            const rows=drafts[field(card,'.file-name').textContent]||[];
            places.textContent=rows.length?`${rows.length} nơi đăng · ${rows.map(row=>`${accounts.find(a=>a.id===row.account_id)?.name||'Tài khoản không khả dụng'}: ${row.scheduled_for.replace('T',' ')||'chưa chọn giờ'}`).join(' · ')}`:'Chưa chọn tài khoản/kênh đích';
        }
    }
    function mediaCaption(media){
        if(!media)return '';
        if(media.status!=='ready')return media.reason||'Chưa đọc được thông số';
        return `${({vertical:'Dọc',horizontal:'Ngang',square:'Vuông'})[media.orientation]||'Video'} · ${Math.round(media.duration_seconds)} giây`;
    }
    function inspectCards(){
        if(inspectionScheduled)return;
        inspectionScheduled=true;
        requestAnimationFrame(()=>{
            inspectionScheduled=false;
            if(['ADMIN','SUPPORT'].includes(document.body.dataset.workspaceRole)||native&&!batchLoaded){inspectionQueue=[];return;}
            if(modalState?.kind==='route'){
                inspectionQueue=[...routePanel.querySelectorAll('[data-media-file]')].map(frame=>[frame.dataset.mediaFile,true]);
            }else if(modalState?.kind==='videos'||videoPanel.checkVisibility()){
                inspectionQueue=cards().filter(card=>!card.hidden).map(card=>[field(card,'.file-name').textContent,false]);
            }else if(!modalState){
                const surface=uploadView==='map'?flow:simple;
                const previews=[...new Set([...surface.querySelectorAll('[data-group-preview]')].map(node=>node.dataset.groupPreview))];
                inspectionQueue=previews.slice(0,40).map(filename=>[filename,true]);
            }else inspectionQueue=[];
            void readVisibleMedia();
        });
    }
    // Each read decodes a video frame (~0.1 s). Several readers fill a page of cards in parallel.
    const MEDIA_READERS=4,mediaRetries=new Map();
    window.addEventListener('focus',()=>inspectCards());  // Fill anything still missing when the user comes back.
    async function readVisibleMedia(){
        if(inspectionRunning)return;
        inspectionRunning=true;
        const reader=async()=>{
            while(inspectionQueue.length){
                const [filename,withThumbnail]=inspectionQueue.shift(),version=identity;
                if(!libraryCards.has(filename)||metadata.has(filename)&&(!withThumbnail||thumbnails.has(filename)))continue;
                try{
                    const {thumbnail,...inspection}=await command('inspect',{filename,include_thumbnail:withThumbnail,thumbnail_variant:'grid'});
                    if(version!==identity||!libraryCards.has(filename))continue;
                    metadata.set(filename,inspection);mediaRetries.delete(filename);
                    if(withThumbnail){
                        thumbnails.delete(filename);thumbnails.set(filename,thumbnail||null);
                        if(thumbnails.size>64)thumbnails.delete(thumbnails.keys().next().value);
                    }
                    renderMedia(libraryCards.get(filename));workspaceEditor?.refreshMedia(filename);
                    for(const frame of editor.querySelectorAll('[data-group-preview]')){
                        if(frame.dataset.groupPreview!==filename)continue;
                        if(frame.parentElement.matches('.publishing-list-video'))frame.parentElement.querySelector('small').textContent=mediaCaption(inspection.metadata);
                        if(thumbnail&&frame.tagName!=='IMG'){
                            const image=element('img');image.decoding='async';image.alt='';image.dataset.groupPreview=filename;image.src=thumbnail;frame.replaceWith(image);
                        }
                    }
                }catch(error){
                    // A file still being copied or a busy decoder often succeeds a moment later.
                    const tries=(mediaRetries.get(filename)||0)+1;mediaRetries.set(filename,tries);
                    if(tries<=2){setTimeout(()=>{if(version!==identity)return;inspectionQueue.push([filename,withThumbnail]);void readVisibleMedia();},1500*tries);continue;}
                    if(withThumbnail&&version===identity){thumbnails.set(filename,null);workspaceEditor?.refreshMedia(filename);}
                    if(version===identity){
                        const card=libraryCards.get(filename);
                        if(card&&!card.querySelector('.video-media-info'))card.querySelector('.video-summary-title-wrap').append(element('div','Chưa đọc được thông số video.','video-media-info'));
                    }
                }
                await new Promise(resolve=>setTimeout(resolve,16));
            }
        };
        try{await Promise.all(Array.from({length:MEDIA_READERS},reader));}finally{inspectionRunning=false;}
    }
    const staffHome=element('section',undefined,'panel glass staff-role-home');staffHome.hidden=true;
    const staffTitle=element('h2'),staffDescription=element('p'),staffOpen=element('button','Mở giao diện làm việc','btn primary');staffOpen.type='button';
    staffHome.append(staffTitle,staffDescription,staffOpen);document.querySelector('.workspace-tabs').before(staffHome);
    staffOpen.addEventListener('click',()=>$(document.body.dataset.workspaceRole==='ADMIN'?'central-admin-nav':'central-support-nav')?.click());
    function applyIdentity(detail) {
        closeMapDialog(false,true);accountPlatform=null;libraryScanRequested=false;document.body.classList.toggle('preview-parity',!['ADMIN','SUPPORT'].includes(detail?.role));if(workspaceEditor)workspaceEditor.draft=null;routePanel.replaceChildren();mapEdges=[];mapPlatforms=[];commonSchedules=[];batchName='Lô đăng chính';search.value='';simpleGroups.replaceChildren();listSnapshot={groups:[],targets:[],executing:false};
        connectionModes.clear();apiRead=null;apiState=null;apiPages=null;apiEditing=false;
        retryPayload=null;
        uploadMap.reset();
        const role=detail?.role||'';document.body.dataset.workspaceRole=role;
        staffHome.hidden=!['ADMIN','SUPPORT'].includes(role);
        staffTitle.textContent=role==='ADMIN'?'Trung tâm quản trị':'Trung tâm chăm sóc khách hàng';
        staffDescription.textContent=role==='ADMIN'?'Quản lý người dùng, giám sát và tiếp quản sự cố kỹ thuật khi cần.':'Tiếp nhận yêu cầu, phân công, xử lý và xác minh kết quả trước khi hoàn tất.';

        identity++;accounts=[];drafts={};groups=[];groupLoaded=false;lastJob=null;closeGroup();groupMessage('');preview=null;requestId=null;activeJob=null;saveTails.clear();failedSaves.clear();metadata.clear();thumbnails.clear();inspectionQueue=[];loginReady.clear();batchTargets.length=0;expandedVideos.clear();schedulePanel.querySelector('[data-batch-spacing]').value='1';schedulePanel.querySelector('[data-batch-start]').value='';window.AutoPostTimeZones.fill(schedulePanel.querySelector('[data-batch-zone]'));batchLoaded=false;batchSaveFailed=false;commonPending=false;overrides.clear();routeGroups=[];editingRoute=null;settingsTail=Promise.resolve();lastPlan=null;accountFormInitialized=false;accountPanel.querySelector('form').reset();renderAccounts();renderTargets();
        if(detail?.role==='USER'){homeMap();reload();}else accountReport('Đăng nhập USER để quản lý video, tài khoản và lịch.');
    }
    document.addEventListener('autopost-identity',event=>applyIdentity(event.detail));
    list.addEventListener('video-library-page',()=>{
        const items=cards();
        const replaced=items.length!==libraryCards.size||items.some(card=>libraryCards.get(field(card,'.file-name').textContent)!==card);
        if(replaced){
            libraryCards.clear();for(const card of items)libraryCards.set(field(card,'.file-name').textContent,card);
            for(const filename of metadata.keys())if(!libraryCards.has(filename)){metadata.delete(filename);thumbnails.delete(filename);}
            workspaceEditor?.libraryChanged();renderMedia();renderTargets();
        }
        inspectCards();
    });
    list.addEventListener('video-library-change',()=>{workspaceEditor?.libraryChanged();invalidate();renderTargets();inspectCards();if(batchLoaded&&batchTargets.length)persistCommon();});
    list.addEventListener('video-import-status',event=>workspaceEditor?.importStatus(event.detail));
    list.addEventListener('video-import-finished',event=>workspaceEditor?.imported(event.detail.files));
    $('video-upload-input').addEventListener('cancel',()=>{if(workspaceEditor)workspaceEditor.uploadDraft=null;});
    function queueSelectionRefresh(){
        if(selectionRefreshPending)return;
        selectionRefreshPending=true;
        queueMicrotask(()=>{selectionRefreshPending=false;renderTargets();persistCommon();});
    }
    list.addEventListener('change',event=>{invalidate();if(event.target.matches('.video-select-checkbox'))queueSelectionRefresh();});
    $('select-all-checkbox').addEventListener('change',()=>{invalidate();queueSelectionRefresh();});
    $('targets-tab').addEventListener('click',()=>{renderTargets();inspectCards();});
    const oldNext=$('video-page').querySelector('.dashboard-panel .workflow-next');if(oldNext)oldNext.addEventListener('click',()=>$('targets-tab').click());
    const platformsFor=filename=>{
        const rows=drafts[filename]||[];
        return rows.length?[...new Set(rows.map(row=>accounts.find(a=>a.id===row.account_id)?.platform).filter(Boolean))]:null;
    };
    function mediaFor(filename,card=libraryCards.get(filename)){const m=metadata.get(filename)?.metadata;return {filename,title:(card?field(card,'.yt-title')?.value?.trim():'')||filename.replace(/\.[^.]+$/,''),thumbnail:thumbnails.get(filename)||null,thumbnailState:thumbnails.has(filename)?(thumbnails.get(filename)?'ready':'none'):'loading',description:card?(field(card,'.yt-desc')?.value||field(card,'.script-input')?.value||'').trim().slice(0,140):'',durationLabel:m?.status==='ready'?`${Math.floor(m.duration_seconds/60)}:${String(Math.floor(m.duration_seconds%60)).padStart(2,'0')}`:'',metadataLabel:m?.status==='ready'?`${m.width} × ${m.height} · ${filename.split('.').at(-1).toUpperCase()}`:filename};}
    function workspaceState(){
        const assigned=new Set(routeGroups.flatMap(group=>group.files));
        const selected=selectedCards().map(card=>field(card,'.file-name').textContent);
        const files=selected.filter(file=>!assigned.has(file)&&(batchTargets.length||(drafts[file]||[]).length));
        const editorDrafts={...drafts};
        for(const file of files){
            if(!overrides.has(file)&&!(drafts[file]||[]).length&&batchTargets.length){
                editorDrafts[file]=inheritRows(selected.indexOf(file),file);
            }
        }
        let start=schedulePanel.querySelector('[data-batch-start]').value;
        if(!start){const date=new Date();date.setDate(date.getDate()+1);date.setHours(9,0,0,0);start=new Date(date-date.getTimezoneOffset()*60000).toISOString().slice(0,16);}
        const spacing=schedulePanel.querySelector('[data-batch-spacing]').valueAsNumber;
        return {accounts,platforms:platformNames,postTypes:types,videos:cards().map(card=>mediaFor(field(card,'.file-name').textContent,card)),drafts:editorDrafts,groups:[{id:'batch',name:batchName,files,schedules:commonSchedules},...routeGroups],edges:mapEdges,busy:Boolean(busy||activeJob),start,spacing:Number.isFinite(spacing)?spacing:1,timezone:schedulePanel.querySelector('[data-batch-zone]').value||window.AutoPostTimeZones.detect()};
    }
    function resumeWizardButton(parent){parent.querySelector('[data-resume-wizard]')?.remove();const back=element('button','← Quay lại ô đăng','btn secondary');back.type='button';back.dataset.resumeWizard='';back.onclick=()=>workspaceEditor.resume();parent.prepend(back);}
    window.AutoPostHasUnsavedRoute = () => Boolean(workspaceEditor?.hasChanges());
    async function saveWorkspaceGroup(payload){
        if(busy||activeJob)throw new Error('Chờ tác vụ hiện tại hoàn tất.');const version=identity;busy=true;
        try{await Promise.all([...saveTails.values(),settingsTail.catch(()=>{})]);if(version!==identity)throw new Error('Phiên đã thay đổi.');
            // Unticking accounts only cuts wires: every platform card on the map stays until the
            // user removes the card itself.
            const shownPlatforms=new Set([...mapPlatforms,...mapDrafts().map(row=>row.platform).filter(Boolean)]);
            const rows=Object.values(payload.rows).flat();
            // The implicit main batch disappears when it has no targets. Preserve
            // its videos in a regular group when the last wire is removed.
            const detachedBatch=payload.id==='batch'&&!rows.length;
            const id=(!detachedBatch&&payload.id)||'route-'+Date.now().toString(36)+Array.from(crypto.getRandomValues(new Uint32Array(2)),v=>v.toString(16)).join('');
            const old=routeGroups.find(g=>g.id===id),oldFiles=old?.files||[];
            if(workspaceEditor.draft)workspaceEditor.draft.id=id;
            if(detachedBatch){batchTargets.length=0;commonSchedules=[];}
            if(id==='batch'){batchName=payload.name;commonSchedules=payload.schedules;const ids=[...new Set(rows.map(row=>row.account_id))];batchTargets.splice(0,batchTargets.length,...orderedAccounts().filter(a=>ids.includes(a.id)).map(a=>{const rule=commonSchedules.find(r=>r.platform===a.platform);const first=rows.find(r=>r.account_id===a.id);return {...first,scheduled_for:rule?.start||first.scheduled_for,compatibility_acknowledged:false};}));schedulePanel.querySelector('[data-batch-start]').value=commonSchedules[0]?.start||'';}
            else{routeGroups=routeGroups.filter(g=>g.id!==id);routeGroups.push({id,name:payload.name,files:payload.files,schedules:payload.schedules});}
            const destinations=new Set(rows.map(row=>accounts.find(account=>account.id===row.account_id)?.platform));
            mapEdges=payload.edges.map(edge=>({...edge,group:edge.group===null?id:edge.group})).filter(edge=>
                !(detachedBatch&&edge.group==='batch')&&(edge.group!==id||destinations.has(edge.platform)));
            mapPlatforms=Object.keys(platformNames).filter(platform=>shownPlatforms.has(platform));
            const prepared=[];
            for(const filename of payload.files){const rows=payload.rows[filename]||[];drafts[filename]=rows;const normal=id==='batch'?inheritRows(payload.files.indexOf(filename),filename):null;const signature=value=>JSON.stringify(value.map(r=>[r.account_id,r.post_type,r.scheduled_for,r.timezone]).sort((a,b)=>a[0].localeCompare(b[0])));if(normal&&signature(normal)===signature(rows))overrides.delete(filename);else overrides.add(filename);failedSaves.add(filename);prepared.push(filename);}
            const assigned=new Set(routeGroups.flatMap(g=>g.files));
            for(const filename of oldFiles.filter(f=>!payload.files.includes(f))){overrides.delete(filename);const index=selectedCards().map(c=>field(c,'.file-name').textContent).filter(f=>!assigned.has(f)).indexOf(filename);drafts[filename]=index>=0?inheritRows(index,filename):[];failedSaves.add(filename);prepared.push(filename);}
            for(const card of cards()){const filename=field(card,'.file-name').textContent,check=field(card,'.video-select-checkbox');if(payload.files.includes(filename)&&!check.checked){check.checked=true;check.dispatchEvent(new Event('change',{bubbles:true}));}else if((id==='batch'||(!batchTargets.length&&!(drafts[filename]||[]).length))&&!assigned.has(filename)&&!payload.files.includes(filename)&&check.checked){check.checked=false;check.dispatchEvent(new Event('change',{bubbles:true}));}}
            invalidate();if(!await persistSettings())throw new Error('Chưa lưu được cấu hình ô đăng. Bấm Thử lưu lại trước khi đăng.');for(const filename of prepared){if(version!==identity)throw new Error('Phiên đã thay đổi.');if(!await save(filename))throw new Error('Có video chưa lưu được. Bấm Thử lưu lại trước khi đăng.');}report('Đã lưu ô đăng. Danh sách và Map đã đồng bộ.');
        }finally{busy=false;if(version===identity){renderTargets();if(commonPending)persistCommon();}}
    }
    async function removeWorkspaceGroup(id){if(busy||activeJob)throw new Error('Chờ tác vụ kết thúc trước khi xóa.');const state=workspaceState(),item=state.groups.find(g=>g.id===id);if(!item)return;busy=true;const version=identity;try{routeGroups=routeGroups.filter(g=>g.id!==id);mapEdges=mapEdges.filter(e=>e.group!==id);if(id==='batch'){batchTargets.length=0;commonSchedules=[];}for(const file of item.files){drafts[file]=[];overrides.add(file);failedSaves.add(file);const card=cards().find(c=>field(c,'.file-name').textContent===file);if(card)field(card,'.video-select-checkbox').checked=false;}invalidate();if(!await persistSettings())throw new Error('Chưa lưu được thao tác xóa.');for(const file of item.files){if(version!==identity)return;if(!await save(file))throw new Error('Có video chưa lưu được.');}report('Đã xóa ô đăng; video vẫn ở thư viện.');}finally{busy=false;if(version===identity)renderTargets();}}
    workspaceEditor=new window.AutoPostUploadWorkspaceEditor(routePanel,{state:workspaceState,media:mediaFor,makeTarget,footer:modalFooter,mount:(node,title)=>{openMapDialog('route');modalTitle.textContent=title;},close:()=>closeMapDialog(),step:step=>{mapOverlay.dataset.step=String(step);modalEyebrow.textContent=`0${step+1} / ${['CHỌN VIDEO','CHỌN TÀI KHOẢN','THIẾT LẬP LỊCH'][step]}`;inspectCards();},upload:()=>$('video-upload-input').click(),canOpenFolder:()=>typeof window.pywebview?.api?.open_video_folder==='function',openFolder:()=>$('btn-open-video-folder').click(),editVideo:file=>{const card=cards().find(c=>field(c,'.file-name').textContent===file);card?.querySelector('.video-open-detail')?.click();},prepare:()=>{openMapDialog('videos');resumeWizardButton(videoPanel);},manageAccounts:platform=>openAccounts(platform,{fromRoute:true}),save:saveWorkspaceGroup,remove:removeWorkspaceGroup});
    document.body.classList.add('preview-parity');
    window.AutoPostPublishingWorkflow={snapshot:()=>({drafts:JSON.parse(JSON.stringify(drafts)),accounts:JSON.parse(JSON.stringify(accounts)),batch:{targets:JSON.parse(JSON.stringify(batchTargets)),route_groups:JSON.parse(JSON.stringify(routeGroups)),overrides:[...overrides],saving:busy,save_failed:batchSaveFailed}}),canSwitchAccount:()=>!busy&&!activeJob,platformsFor,command};
    document.dispatchEvent(new Event('target-schedule-change'));
    homeMap();
    if(native&&window.AutoPostWorkspaceIdentity!==undefined)applyIdentity(window.AutoPostWorkspaceIdentity);
    if(native)document.addEventListener('pywebviewready',reload,{once:true});else reload();
});
