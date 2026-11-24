/* Native centralized CSKH: authenticated role-aware view, no Local cookie. */
(function (root) {
    'use strict';
    const STATUS_LABELS = {
        OPEN:'Mới', IN_PROGRESS:'Đang xử lý', WAITING_USER:'Chờ người dùng',
        ESCALATED:'Đã chuyển ADMIN', FIX_IN_PROGRESS:'Đang sửa lỗi',
        FIX_READY:'Đã sửa', VERIFYING:'Đang xác minh', RESOLVED:'Đã giải quyết',
        CLOSED:'Đã đóng'
    };
    const STATUS_BY_ROLE = {
        USER:[],
        SUPPORT:['IN_PROGRESS','WAITING_USER','VERIFYING','RESOLVED','CLOSED'],
        ADMIN:['FIX_IN_PROGRESS','FIX_READY','RESOLVED','CLOSED']
    };
    const ERROR_COMPONENTS = new Set([
        'script.js', 'auth_dialog.js', 'native_admin_portal.js',
        'native_support_portal.js', 'schedule_planner.js',
        'stt_batch_queue.js', 'ai_content_queue.js',
        'ai_job_client.js', 'video_detail_layout.js',
        'workspace_enhancements.js'
    ]);
    const ERROR_TYPES = new Set([
        'TypeError','ReferenceError','SyntaxError','RangeError',
        'NetworkError','AbortError','SecurityError'
    ]);
    const recentErrors = [];
    const safeError = (reason, file) => {
        // Classify messages in memory but NEVER include their contents,
        // stack traces, URLs, filenames outside this allowlist, or arguments.
        const raw = String(reason?.message || '').slice(0, 2048);
        const source = String(file || '').split(/[?#]/, 1)[0].split('/').pop();
        const type = ERROR_TYPES.has(reason?.name) ? reason.name : 'UnknownError';
        const code = /timeout|timed out/i.test(raw) ? 'TIMEOUT'
            : /network|failed to fetch|offline/i.test(raw) ? 'NETWORK'
            : /401|403|unauthorized|forbidden/i.test(raw) ? 'AUTHORIZATION'
            : /429|rate.limit|quota/i.test(raw) ? 'RATE_LIMIT'
            : /not found|undefined|is null|missing/i.test(raw) ? 'MISSING_ELEMENT'
            : raw ? 'RUNTIME_EXCEPTION' : 'UNKNOWN';
        recentErrors.push({type, code, component:ERROR_COMPONENTS.has(source) ? source : 'other'});
        if (recentErrors.length > 5) recentErrors.shift();
    };
    root.addEventListener('error', event => safeError(event.error, event.filename));
    root.addEventListener('unhandledrejection', event => safeError(event.reason, ''));
    function install({closeAuthDialog = () => {}} = {}) {
        const get = name => document.getElementById('central-support-' + name);
        const nav = get('nav'), overlay = get('overlay');
        if (!nav || !overlay) return null;
        const list = get('list'), thread = get('thread'), detailBox = get('detail');
        const status = get('status'), actions = get('actions'), message = get('message');
        const createForm = get('create'), replyForm = get('reply');
        let principal = null, selected = null, tickets = [], staff = [];
        let busy = false, generation = 0, previousFocus = null, staffReady = false;
        let preparedDiagnostics = null, diagnosticsLoading = null;
        const diagnosticsOptIn = get('diagnostics-opt-in');
        const diagnosticsPreview = get('diagnostics-preview');
        const text = (tag, value, className) => {
            const item = document.createElement(tag);
            item.textContent = String(value ?? '');
            if (className) item.className = className;
            return item;
        };
        const report = (value, error = false) => {
            message.textContent = value || '';
            message.dataset.kind = error ? 'error' : 'success';
        };
        const request = async (action, payload = {}) => {
            const api = root.pywebview?.api;
            if (!api?.central_support_request) throw new Error('Native CSKH không khả dụng.');
            const response = await api.central_support_request(action, payload);
            if (!response?.success) throw new Error(response?.error || 'Thao tác CSKH thất bại.');
            return response;
        };
        function clearDetail() {
            selected = null;
            detailBox.hidden = true;
            get('empty').hidden = false;
            thread.replaceChildren();
            replyForm.reset();
            get('ticket-title').textContent = '';
            get('ticket-meta').textContent = '';
            get('ticket-diagnostics').hidden = true;
            get('ticket-diagnostics-text').textContent = '';
            status.replaceChildren();
            get('assignee').replaceChildren();
            actions.hidden = true;
        }
        function setPrincipal(user) {
            const next = user && ['ADMIN','SUPPORT','USER'].includes(user.role)
                ? {role:user.role, email:user.email} : null;
            const changed = principal?.email !== next?.email || principal?.role !== next?.role;
            if (changed) {
                ++generation;
                tickets = []; staff = [];
                list.replaceChildren();
                clearDetail();
                preparedDiagnostics = null;
                diagnosticsPreview.hidden = true;
                diagnosticsPreview.textContent = '';
                get('role').textContent = '';
                report('');
            }
            principal = next;
            overlay.dataset.role=principal?.role||'';
            nav.hidden = !principal || principal.role==='ADMIN';
            if (principal) {
                nav.textContent = principal.role === 'USER' ? 'Hỗ trợ' : 'CSKH';
                kind.hidden=principal.role==='USER';if(principal.role==='USER')kind.value='CUSTOMER';
                get('create-section').querySelector('summary').textContent=principal.role==='USER'?'Gửi yêu cầu hỗ trợ':'Báo sự cố nội bộ';
                diagnosticsOptIn.closest('label').hidden=principal.role!=='USER';
                get('role').textContent = principal.role + ' · ' + (principal.email || '');
            } else {
                close();
                clearDetail();
            }
        }
        const filters = document.createElement('div');filters.className='support-queue-filters';
        const completion=document.createElement('select');completion.setAttribute('aria-label','Nhóm trạng thái ticket');
        [['pending','Chưa hoàn tất'],['completed','Đã hoàn tất']].forEach(([value,label])=>completion.add(new Option(label,value)));
        const kind=document.createElement('select');kind.setAttribute('aria-label','Nguồn yêu cầu');
        [['CUSTOMER','Yêu cầu khách hàng'],['INTERNAL','Sự cố nội bộ']].forEach(([value,label])=>kind.add(new Option(label,value)));
        filters.append(completion,kind);list.before(filters);
        completion.addEventListener('change',()=>{clearDetail();renderList();});kind.addEventListener('change',()=>{clearDetail();renderList();});
        function renderList() {
            list.replaceChildren();
            const filtered=tickets.filter(t=>((['RESOLVED','CLOSED'].includes(t.status)?'completed':'pending')===completion.value) && (t.kind || (t.related_entity_type==='INTERNAL_INCIDENT'?'INTERNAL':'CUSTOMER'))===kind.value);
            if (!filtered.length) {
                list.append(text('p','Chưa có yêu cầu hỗ trợ.'));
                return;
            }
            for (const ticket of filtered) {
                const button = text('button', '', 'central-support-ticket' +
                    (ticket.id === selected ? ' is-selected' : ''));
                button.type = 'button';
                button.append(text('strong', ticket.subject));
                button.append(text('span', (STATUS_LABELS[ticket.status] || ticket.status || '—') +
                    ' · ' + (ticket.created_by?.email || '')));
                button.addEventListener('click', () => selectTicket(ticket.id));
                list.append(button);
            }
        }
        function renderDetail(ticket) {
            selected = ticket.id;
            detailBox.hidden = false;
            get('empty').hidden = true;
            get('ticket-title').textContent = ticket.subject || 'Ticket';
            get('ticket-meta').textContent =
                (STATUS_LABELS[ticket.status] || ticket.status || '') + ' · ' +
                (ticket.created_by?.email || '') + ' · ' +
                (ticket.assigned_to?.email || 'Chưa phân công');
            const diagnostics = ticket.diagnostic_context;
            const hasDiagnostics = diagnostics && typeof diagnostics === 'object' &&
                !Array.isArray(diagnostics) && Object.keys(diagnostics).length > 0;
            get('ticket-diagnostics').hidden = !hasDiagnostics;
            get('ticket-diagnostics-text').textContent = hasDiagnostics
                ? JSON.stringify(diagnostics, null, 2) : '';
            thread.replaceChildren();
            const messages = Array.isArray(ticket.messages) ? ticket.messages : [];
            for (const item of messages) {
                const box = text('div', '', 'central-support-message-bubble');
                const author = item.sender?.email || 'Người gửi';
                box.append(text('strong', author +
                    (item.visibility === 'INTERNAL' ? ' · Ghi chú nội bộ' : '')));
                box.append(text('p', item.body));
                thread.append(box);
            }
            if (!messages.length) thread.append(text('p', 'Chưa có phản hồi.'));
            get('internal-wrap').hidden = principal.role === 'USER';
            get('internal').checked = false;
            const terminal=['RESOLVED','CLOSED'].includes(ticket.status);
            replyForm.hidden=terminal || (principal.role!=='USER' && ticket.can_work===false);
            const canClose=ticket.can_close ?? (principal.role==='ADMIN'||principal.role==='SUPPORT'&&ticket.can_work!==false);
            actions.hidden = principal.role==='USER'||ticket.status==='CLOSED'||(ticket.can_work===false&&!canClose);
            if(terminal){
                thread.append(text('p','Yêu cầu đã kết thúc. Nếu cần hỗ trợ thêm, hãy tạo yêu cầu mới.'));
            }
            const valid = ticket.status==='CLOSED'?[]:ticket.status==='RESOLVED'||ticket.can_work===false?(canClose?['CLOSED']:[]):STATUS_BY_ROLE[principal.role] || [];
            status.replaceChildren();
            for (const item of valid) {
                const option = text('option', STATUS_LABELS[item] || item);
                option.value = item;
                status.append(option);
            }
            if (valid.includes(ticket.status)) status.value = ticket.status;
            get('save-status').hidden = principal.role==='USER'||!valid.length;
            get('assignee-wrap').hidden = principal.role === 'USER'||terminal||ticket.can_work===false;
            get('save-assignee').hidden = principal.role === 'USER'||terminal||ticket.can_work===false;
            get('save-assignee').disabled = !staffReady;get('assignee').disabled=!staffReady;
            get('escalate').hidden = terminal||principal.role !== 'SUPPORT' || ticket.status === 'ESCALATED';
            const select = get('assignee');
            select.replaceChildren();
            const empty = text('option', 'Chưa phân công');
            empty.value = '';
            select.append(empty);
            for (const person of staff) {
                const option = text('option', (person.role || '') + ' · ' + (person.email || ''));
                option.value = person.id;
                select.append(option);
            }
            const currentAssignee=ticket.assigned_to?.id || '';
            if(currentAssignee && !staff.some(person=>person.id===currentAssignee)){
                const retained=text('option',(ticket.assigned_to?.email||'Người phụ trách hiện tại')+' · không có trong danh bạ');retained.value=currentAssignee;select.append(retained);
                get('save-assignee').disabled=true;
            }
            select.value = currentAssignee;
            renderList();
        }
        async function selectTicket(id) {
            if (!principal || busy) return;
            const version = ++generation;
            report('Đang tải nội dung ticket...');
            try {
                const data = await request('detail', {ticket_id:id});
                if (version !== generation || overlay.hidden) return;
                renderDetail(data.ticket);
                report('');
            } catch (error) { report(error.message, true); }
        }
        async function reload(preferId) {
            if (!principal || busy || overlay.hidden) return;
            const version = ++generation;
            report('Đang tải ticket từ server...');
            try {
                const result = await request('list');
                if (version !== generation || overlay.hidden) return;
                tickets = result.tickets || [];
                staff = [];staffReady=false;
                if (principal.role !== 'USER') {
                    try { staff = (await request('staff')).items || [];staffReady=true; }
                    catch (_error) { /* Ticket viewing still works without staff directory. */ }
                }
                if (version !== generation || overlay.hidden || !principal) return;
                renderList();
                const id = preferId || selected;
                if (id && tickets.some(x => x.id === id)) {
                    await selectTicket(id);
                } else {
                    clearDetail();
                    report('Đã tải ' + tickets.length + ' ticket.');
                }
            } catch (error) { report(error.message, true); }
        }
        async function mutate(action, payload, successMessage, selectId) {
            if (!principal || busy) return false;
            busy = true;
            report('Đang gửi yêu cầu...');
            let ok = false;
            try {
                await request(action, payload);
                ok = true;
            } catch (error) { report(error.message, true); }
            finally { busy = false; }
            if (ok) {
                await reload(selectId || selected);
                report(successMessage);
            }
            return ok;
        }
        function open(ticketId = null) {
            if (!principal) return;
            if (overlay.hidden) previousFocus = document.activeElement;
            closeAuthDialog();
            overlay.hidden = false;
            document.body.classList.add('app-modal-open');
            root.requestAnimationFrame(() => overlay.classList.add('is-open'));
            get('close').focus({preventScroll:true});
            reload(ticketId);
        }
        function close() {
            const wasOpen = !overlay.hidden;
            ++generation;
            overlay.hidden = true;
            overlay.classList.remove('is-open');
            if (!document.querySelector('.app-modal-overlay.is-open'))
                document.body.classList.remove('app-modal-open');
            get('reply-body').value = '';
            get('description').value = '';
            preparedDiagnostics = null;
            diagnosticsPreview.hidden = true;
            diagnosticsPreview.textContent = '';
            if (wasOpen) {
                const target = previousFocus?.isConnected && !previousFocus.hidden
                    ? previousFocus : document.getElementById('account-login-link');
                target?.focus({preventScroll:true});
            }
        }
        nav.addEventListener('click', () => open());
        get('close').addEventListener('click', close);
        overlay.addEventListener('click', event => { if (event.target === overlay) close(); });
        overlay.addEventListener('keydown', event => {
            if (event.key === 'Escape') { event.preventDefault(); close(); return; }
            if (event.key !== 'Tab') return;
            const controls = [...overlay.querySelectorAll(
                'button:not([disabled]),input:not([disabled]),select:not([disabled]),' +
                'textarea:not([disabled]),summary,[href]')].filter(element =>
                element.tabIndex >= 0 && element.getClientRects().length > 0 &&
                element.checkVisibility());
            const first = controls[0], last = controls[controls.length - 1];
            if (event.shiftKey && document.activeElement === first) {
                event.preventDefault(); last?.focus();
            } else if (!event.shiftKey && document.activeElement === last) {
                event.preventDefault(); first?.focus();
            }
        });
        get('refresh').addEventListener('click', () => reload());
        async function prepareDiagnostics() {
            if (!diagnosticsOptIn.checked || !principal) return null;
            if (preparedDiagnostics) return preparedDiagnostics;
            if (diagnosticsLoading) return diagnosticsLoading;
            const userAtStart = principal.email;
            diagnosticsLoading = (async () => {
                const api = root.pywebview?.api;
                if (!api?.central_support_diagnostics_preview)
                    throw new Error('Bản ứng dụng chưa hỗ trợ đính kèm chẩn đoán.');
                const result = await api.central_support_diagnostics_preview(recentErrors.slice());
                if (!result?.success || !result.diagnostics_token || !result.diagnostic_context)
                    throw new Error(result?.error || 'Không thể tạo dữ liệu chẩn đoán.');
                if (!diagnosticsOptIn.checked || principal?.email !== userAtStart || overlay.hidden)
                    return null;
                preparedDiagnostics = result;
                diagnosticsPreview.textContent = JSON.stringify(result.diagnostic_context, null, 2);
                diagnosticsPreview.hidden = false;
                return preparedDiagnostics;
            })();
            try { return await diagnosticsLoading; }
            finally { diagnosticsLoading = null; }
        }
        get('diagnostics-review').addEventListener('click', async () => {
            try {
                if (!diagnosticsOptIn.checked) return report('Hãy bật tùy chọn đính kèm trước.');
                await prepareDiagnostics();
                report('Đây là chính xác dữ liệu sẽ gửi kèm ticket, nếu bạn giữ tùy chọn bật.');
            } catch (error) { report(error.message, true); }
        });
        diagnosticsOptIn.addEventListener('change', () => {
            preparedDiagnostics = null;
            diagnosticsPreview.textContent = '';
            diagnosticsPreview.hidden = true;
            report(diagnosticsOptIn.checked ? 'Đã bật chẩn đoán. Có thể xem trước trước khi gửi.'
                : 'Sẽ chỉ gửi nội dung ticket, không có dữ liệu máy.');
        });
        get('create-section').addEventListener('toggle', async event => {
            if (!event.target.open || !diagnosticsOptIn.checked || principal?.role!=='USER') return;
            try { await prepareDiagnostics(); }
            catch (error) { report(error.message + ' Bạn có thể tắt tùy chọn để gửi ticket không kèm dữ liệu máy.', true); }
        });
        createForm.addEventListener('submit', async event => {
            event.preventDefault();
            if (!principal || busy) return;
            let token = null;
            if (diagnosticsOptIn.checked && principal?.role==='USER') {
                try {
                    const preview = await prepareDiagnostics();
                    if (!preview) throw new Error('Dữ liệu chẩn đoán chưa sẵn sàng.');
                    token = preview.diagnostics_token;
                } catch (error) {
                    return report(error.message + ' Hãy thử xem trước hoặc bỏ chọn đính kèm.', true);
                }
            }
            completion.value='pending';kind.value=principal.role==='USER'?'CUSTOMER':'INTERNAL';
            const ok = await mutate(principal.role==='USER'?'create':'incident', {
                subject:get('subject').value.trim(), category:get('category').value,
                priority:get('priority').value, description:get('description').value.trim(),
                diagnostics_token:token
            }, 'Đã gửi yêu cầu hỗ trợ.');
            preparedDiagnostics = null;
            diagnosticsPreview.textContent = '';
            diagnosticsPreview.hidden = true;
            if (ok) { createForm.reset(); get('create-section').open = false; }
        });
        replyForm.addEventListener('submit', async event => {
            event.preventDefault();
            if (!selected) return;
            const content = get('reply-body').value.trim();
            const ok = await mutate('reply', {
                ticket_id:selected, body:content,
                visibility: principal.role !== 'USER' && get('internal').checked
                    ? 'INTERNAL' : 'CUSTOMER'
            }, 'Đã gửi phản hồi.');
            if (ok) replyForm.reset();
        });
        get('save-status').addEventListener('click', async () => {
            if (!selected) return;
            const value = status.value;
            if (!await root.AutoPostConfirm('Xác nhận', 'Chuyển ticket sang trạng thái ' + (STATUS_LABELS[value] || value) + '?')) return;
            await mutate('status',{ticket_id:selected,status:value},'Đã cập nhật trạng thái.');
        });
        get('save-assignee').addEventListener('click', async () => {
            if (!selected || principal?.role === 'USER' || !staffReady) return;
            await mutate('assign',{ticket_id:selected,user_id:get('assignee').value || null},
                'Đã cập nhật phân công.');
        });
        get('escalate').addEventListener('click', async () => {
            if (!selected || principal?.role !== 'SUPPORT') return;
            if (!await root.AutoPostConfirm('Xác nhận', 'Chuyển ticket này lên ADMIN để xử lý?')) return;
            await mutate('escalate',{ticket_id:selected,note:''},
                'Đã chuyển yêu cầu lên ADMIN.');
        });
        setPrincipal(null);
        return {setPrincipal, open, close};
    }
    root.AutoPostNativeSupportPortal = {install, instance:null};
})(window);
