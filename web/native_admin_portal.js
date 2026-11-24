/* Native-only remote ADMIN dashboard. Never reuses or elevates Local login. */
(function (root) {
    'use strict';

    function install({closeAuthDialog = () => {}, mode = 'main', onScreenClose = () => {}} = {}) {
        const standalone = mode === 'screen' || document.body.dataset.nativeAdminPage === '1';
        const overlay = document.getElementById('central-admin-overlay');
        const nav = document.getElementById('central-admin-nav');
        if (!standalone) {
            if (!nav) return null;
            let authorized = false;
            let activeAdmin = null;
            let loading = null;
            let appScrollPosition = null;
            const screen = document.getElementById('native-admin-screen');
            const hideScreen = () => {
                if (screen) screen.hidden = true;
                document.body.classList.remove('native-admin-screen-active');
                document.documentElement.classList.remove('native-admin-screen-active');
                nav.focus({preventScroll:true});
                if (appScrollPosition) {
                    const position = appScrollPosition;
                    appScrollPosition = null;
                    root.scrollTo({left:position.x, top:position.y, behavior:'instant'});
                }
            };
            const setPrincipal = user => {
                authorized = Boolean(user && user.role === 'ADMIN');
                nav.hidden = !authorized;
                if (!authorized) {
                    activeAdmin?.setPrincipal(null);
                    hideScreen();
                }
            };
            const open = async () => {
                if (!authorized) return;
                // Capture the app's scroll position at the user action, not
                // after fetching and inserting the ADMIN HTML fragment.
                if (!appScrollPosition) {
                    appScrollPosition = {x:root.scrollX, y:root.scrollY};
                }
                closeAuthDialog();
                const api = root.pywebview?.api;
                if (!api?.central_accounts_status || !api?.central_accounts_admin_snapshot || !screen) {
                    await root.AutoPostAlert('Thông báo', 'Trang ADMIN chỉ khả dụng trong AutoPost Pro Native.');
                    return;
                }
                try {
                    const session = await api.central_accounts_status();
                    if (!authorized || !session?.authenticated || session.role !== 'ADMIN') {
                        setPrincipal(null);
                        await root.AutoPostAlert('Thông báo', 'Phiên ADMIN đã hết hạn hoặc không còn quyền truy cập.');
                        return;
                    }
                    if (!activeAdmin) {
                        if (!loading) loading = (async () => {
                            const response = await root.fetch('/native-admin', {cache:'no-store'});
                            if (!response.ok) throw Error('Không thể tải trang quản trị.');
                            const documentHtml = new DOMParser().parseFromString(await response.text(), 'text/html');
                            const workspace = documentHtml.querySelector('.admin-workspace');
                            if (!workspace) throw Error('Trang quản trị không hợp lệ.');
                            screen.replaceChildren(document.importNode(workspace, true));
                            const controller = install({mode:'screen', onScreenClose:hideScreen});
                            if (!controller) throw Error('Không thể khởi tạo trang quản trị.');
                            activeAdmin = controller;
                        })().finally(() => {loading = null;});
                        await loading;
                    }
                    if (!authorized) return;
                    screen.hidden = false;
                    document.documentElement.classList.add('native-admin-screen-active');
                    document.body.classList.add('native-admin-screen-active');
                    screen.scrollTop = 0;
                    const label = document.getElementById('admin-page-principal');
                    if (label) label.textContent = session.email || 'Tài khoản ADMIN';
                    const badge = document.getElementById('admin-page-role');
                    if (badge) badge.hidden = false;
                    const notice = document.getElementById('admin-page-denied');
                    if (notice) notice.hidden = true;
                    activeAdmin.setPrincipal(session);
                    activeAdmin.open();
                } catch (error) {
                    hideScreen();
                    await root.AutoPostAlert('Thông báo', error?.message || 'Không thể mở trang ADMIN.');
                }
            };
            nav.addEventListener('click', open);
            setPrincipal(null);
            return {setPrincipal, open};
        }
        if (!overlay) return null;
        const get = id => document.getElementById('central-admin-' + id);
        const closeButton = get('close');
        const message = get('message');
        const table = get('users');
        const ticketsElement = get('tickets');
        const createForm = get('create-form');
        let principal = null;
        let isBusy = false;
        let generation = 0;
        let previousFocus = null;

        function report(value, kind = '') {
            message.textContent = String(value || '');
            message.dataset.kind = kind;
        }

        function setPrincipal(user) {
            const isAdmin = Boolean(user && user.role === 'ADMIN');
            principal = isAdmin ? {email:String(user.email || ''), role:'ADMIN'} : null;
            if (nav) nav.hidden = !isAdmin;
            if (!isAdmin) {
                ++generation;
                overlay.hidden = true;
                overlay.classList.remove('is-open');
                if (!document.querySelector('.app-modal-overlay.is-open'))
                    document.body.classList.remove('app-modal-open');
                table.replaceChildren();
                ticketsElement.replaceChildren();
                createForm.reset();get('incident-form')?.reset();
                const detail = get('ticket-detail');
                if (detail) detail.hidden = true;
                const detailId = get('ticket-detail-id');
                if (detailId) detailId.value = '';
                get('ticket-detail-messages')?.replaceChildren();
                const diagnostics = get('ticket-detail-diagnostics');
                if (diagnostics) diagnostics.textContent = '';
                const ticketReply = get('ticket-detail-reply');
                if (ticketReply) ticketReply.reset();
            }
        }

        function node(tag, value, className) {
            const element = document.createElement(tag);
            if (value !== null && value !== undefined) element.textContent = String(value);
            if (className) element.className = className;
            return element;
        }
        function renderUsers(users, roles) {
            table.replaceChildren();
            const validRoles = (roles || []).map(item => item.name)
                .filter(role => ['ADMIN', 'SUPPORT', 'USER'].includes(role));
            for (const user of users) {
                const row = node('tr');
                const emailCell = node('td', user.email);
                emailCell.dataset.label = 'Email';
                const nameCell = node('td', user.full_name || '—');
                nameCell.dataset.label = 'Họ tên';
                row.append(emailCell, nameCell);
                const roleCell = node('td');
                roleCell.dataset.label = 'Vai trò';
                const select = node('select', null, 'central-admin-select');
                select.setAttribute('aria-label', 'Vai trò của ' + user.email);
                for (const role of validRoles) {
                    const option = node('option', role === 'SUPPORT' ? 'SUPPORT / CSKH' : role);
                    option.value = role;
                    option.selected = user.role === role;
                    select.append(option);
                }
                roleCell.append(select);
                const status = node('td', user.is_active ? 'Hoạt động' : 'Vô hiệu hóa');
                status.dataset.label = 'Trạng thái';
                const actions = node('td', null, 'central-admin-row-actions');
                actions.dataset.label = 'Thao tác';
                const save = node('button', 'Lưu vai trò', 'btn secondary');
                save.type = 'button';
                save.addEventListener('click', async () => {
                    if (select.value === user.role) return report('Vai trò không thay đổi.');
                    if (!await root.AutoPostConfirm('Xác nhận', 'Cập nhật quyền của ' + user.email + ' thành ' + select.value + '?')) return;
                    await mutate('central_accounts_admin_update_role', [user.id, select.value], 'Đã cập nhật vai trò.');
                });
                const toggle = node('button', user.is_active ? 'Vô hiệu hóa' : 'Kích hoạt', 'btn secondary');
                toggle.type = 'button';
                toggle.addEventListener('click', async () => {
                    const action = user.is_active ? 'vô hiệu hóa' : 'kích hoạt';
                    if (!await root.AutoPostConfirm('Xác nhận', 'Bạn chắc chắn muốn ' + action + ' ' + user.email + '?')) return;
                    await mutate('central_accounts_admin_update_status', [user.id, !user.is_active],
                                 'Đã cập nhật trạng thái tài khoản.');
                });
                actions.append(save, toggle);
                row.append(roleCell, status, actions);
                table.append(row);
            }
            if (!users.length) {
                const row = node('tr');
                const cell = node('td', 'Chưa có tài khoản.');
                cell.colSpan = 5;
                row.append(cell);
                table.append(row);
            }
        }

        let allTickets=[];
        const queue=document.createElement('select');queue.setAttribute('aria-label','Hàng đợi quản trị');
        [['technical','Cần ADMIN xử lý'],['pending','Giám sát · Chưa hoàn tất'],['completed','Giám sát · Đã hoàn tất'],['internal','Sự cố nội bộ']].forEach(([value,label])=>queue.add(new Option(label,value)));
        ticketsElement.before(queue);queue.addEventListener('change',()=>renderTickets(allTickets));
        function renderTickets(tickets) {
            allTickets=tickets;
            tickets=tickets.filter(t=>queue.value==='technical' ? t.escalated_to_role==='ADMIN' && !['RESOLVED','CLOSED'].includes(t.status) : queue.value==='internal' ? (t.kind==='INTERNAL'||t.related_entity_type==='INTERNAL_INCIDENT') : (['RESOLVED','CLOSED'].includes(t.status) === (queue.value==='completed')));
            ticketsElement.replaceChildren();
            for (const ticket of tickets.slice(0, 30)) {
                const item = node('div', null, 'central-admin-ticket');
                item.append(node('strong', ticket.subject || 'Không có tiêu đề'));
                item.append(node('span', (ticket.status || '—') + ' · ' +
                    (ticket.created_by?.email || 'Không rõ người gửi')));
                const action = node('button', 'Xem chi tiết', 'btn secondary');
                action.type = 'button';
                action.addEventListener('click', () => {
                    if (standalone) {
                        showStandaloneTicket(ticket.id);
                        return;
                    }
                    close();
                    root.AutoPostNativeSupportPortal?.instance?.open(ticket.id);
                });
                item.append(action);
                ticketsElement.append(item);
            }
            if (!tickets.length) ticketsElement.append(node('p', 'Chưa có yêu cầu hỗ trợ.'));
        }

        async function showStandaloneTicket(id) {
            const panel = get('ticket-detail');
            if (!panel) return;
            const requestedAt = generation;
            panel.hidden = false;
            get('ticket-detail-title').textContent = 'Đang tải ticket...';
            get('ticket-detail-messages').replaceChildren();
            try {
                const result = await root.pywebview?.api?.central_support_request?.('detail', {ticket_id:id});
                if (requestedAt !== generation || !principal || overlay.hidden) return;
                if (!result?.success || !result.ticket)
                    throw new Error(result?.error || 'Không đọc được ticket.');
                const ticket = result.ticket;
                get('ticket-detail-title').textContent = ticket.subject || 'Ticket';
                get('ticket-detail-meta').textContent = [ticket.status, ticket.created_by?.email,
                    ticket.assigned_to?.email || 'Chưa phân công'].filter(Boolean).join(' · ');
                const messages = get('ticket-detail-messages');
                for (const item of ticket.messages || []) {
                    const entry = node('article', null, 'admin-ticket-message');
                    entry.append(node('strong', (item.sender?.email || 'Người gửi') +
                        (item.visibility === 'INTERNAL' ? ' · Ghi chú nội bộ' : '')));
                    entry.append(node('p', item.body));
                    messages.append(entry);
                }
                const diag = get('ticket-detail-diagnostics');
                diag.textContent = ticket.diagnostic_context && Object.keys(ticket.diagnostic_context).length
                    ? JSON.stringify(ticket.diagnostic_context, null, 2) : 'Không có dữ liệu chẩn đoán.';
                get('ticket-detail-id').value = id;
                get('ticket-detail-reply').hidden=ticket.can_work!==true;
                get('ticket-detail-save-status').disabled=ticket.can_work!==true;
                let takeover=get('ticket-takeover');
                if(!takeover){takeover=node('button','Tiếp quản xử lý kỹ thuật','btn primary');takeover.id='central-admin-ticket-takeover';takeover.type='button';panel.prepend(takeover);
                    takeover.addEventListener('click',async()=>{
                        const identity=get('ticket-detail-id').value;
                        if(!identity||!await root.AutoPostConfirm('Xác nhận', 'Tiếp quản ticket này? Hệ thống sẽ ghi nhận người xử lý.'))return;
                        const result=await root.pywebview?.api?.central_support_request?.('takeover',{ticket_id:identity});
                        if(!result?.success)return report(result?.error||'Không thể tiếp quản.','error');
                        await showStandaloneTicket(identity);await refresh();
                    });}
                takeover.hidden=ticket.can_work===true || ['RESOLVED','CLOSED'].includes(ticket.status);
                const statuses = ['FIX_IN_PROGRESS','FIX_READY'];
                const status = get('ticket-detail-status');
                status.replaceChildren();
                for (const state of statuses) {
                    const option = node('option', state);
                    option.value = state;
                    status.append(option);
                }
                if (statuses.includes(ticket.status)) status.value = ticket.status;
                panel.scrollIntoView({block:'start', behavior:'smooth'});
            } catch (error) {
                get('ticket-detail-title').textContent = error.message || 'Không thể mở ticket.';
            }
        }

        if (standalone) {
            const incident=document.createElement('details');incident.className='central-admin-section';
            const heading=node('summary','Báo sự cố nội bộ');incident.append(heading);
            const form=node('form',null,'central-support-form');form.id='central-admin-incident-form';
            const subject=node('input');subject.required=true;subject.minLength=3;subject.maxLength=255;
            const description=node('textarea');description.required=true;description.maxLength=12000;
            for(const [label,input] of [['Tiêu đề sự cố',subject],['Mô tả nội bộ',description]]){const field=node('label',label);field.append(input);form.append(field);}
            const submit=node('button','Gửi sự cố nội bộ','btn primary');submit.type='submit';form.append(submit);incident.append(form);ticketsElement.parentElement.before(incident);
            form.addEventListener('submit',async event=>{event.preventDefault();submit.disabled=true;
                try{const result=await root.pywebview?.api?.central_support_request?.('incident',{subject:subject.value,description:description.value,category:'SYSTEM_LOGIC',priority:'NORMAL'});
                    if(!result?.success)throw new Error(result?.error||'Không gửi được sự cố.');form.reset();incident.open=false;queue.value='internal';await refresh();}
                catch(error){report(error.message,'error');}finally{submit.disabled=false;}});
            get('ticket-detail-reply')?.addEventListener('submit', async event => {
                event.preventDefault();
                const id = get('ticket-detail-id').value;
                const body = get('ticket-detail-reply-body').value.trim();
                if (!id || !body) return;
                const visibility = get('ticket-detail-internal').checked ? 'INTERNAL' : 'CUSTOMER';
                const result = await root.pywebview?.api?.central_support_request?.('reply',
                    {ticket_id:id, body, visibility});
                if (!result?.success) return report(result?.error || 'Không gửi được phản hồi.', 'error');
                get('ticket-detail-reply-body').value = '';
                await showStandaloneTicket(id);
                report('Đã gửi phản hồi ticket.', 'success');
            });
            get('ticket-detail-save-status')?.addEventListener('click', async () => {
                const id = get('ticket-detail-id').value;
                const status = get('ticket-detail-status').value;
                if (!id || !await root.AutoPostConfirm('Xác nhận', 'Chuyển ticket sang ' + status + '?')) return;
                const result = await root.pywebview?.api?.central_support_request?.('status',
                    {ticket_id:id, status});
                if (!result?.success) return report(result?.error || 'Không đổi được trạng thái.', 'error');
                await showStandaloneTicket(id);
                await refresh();
                report('Trạng thái ticket đã được cập nhật.', 'success');
            });
        }

        async function refresh() {
            if (!principal || isBusy || overlay.hidden) return;
            isBusy = true;
            const version = ++generation;
            const reload = get('refresh');
            reload.disabled = true;
            report('Đang tải dữ liệu quản trị từ Hyperix Server...');
            try {
                const api = root.pywebview?.api;
                const result = await api?.central_accounts_admin_snapshot?.();
                if (version !== generation || overlay.hidden) return;
                if (!result?.success || !Array.isArray(result.users) ||
                        !Array.isArray(result.roles) || !Array.isArray(result.tickets))
                    throw new Error(result?.error || 'Không nhận được dữ liệu quản trị.');
                get('users-count').textContent = String(result.users.length);
                get('tickets-count').textContent = String(result.tickets.length);
                get('open-count').textContent = String(result.tickets.filter(
                    x => !['RESOLVED', 'CLOSED'].includes(x.status)).length);
                renderUsers(result.users, result.roles);
                renderTickets(result.tickets);
                report('Dữ liệu cập nhật từ máy chủ.', 'success');
            } catch (error) {
                report(error?.message || 'Không thể kết nối hệ thống quản trị.', 'error');
            } finally {
                isBusy = false;
                reload.disabled = false;
            }
        }

        async function mutate(method, args, successMessage) {
            if (!principal || isBusy) return;
            isBusy = true;
            get('refresh').disabled = true;
            report('Đang gửi yêu cầu quản trị...');
            let ok = false;
            try {
                const api = root.pywebview?.api;
                const result = await api?.[method]?.(...args);
                if (!result?.success) throw new Error(result?.error || 'Yêu cầu thất bại.');
                ok = true;
            } catch (error) {
                report(error?.message || 'Không thể kết nối.', 'error');
            } finally {
                isBusy = false;
                get('refresh').disabled = false;
            }
            if (ok) {
                await refresh();
                report(successMessage, 'success');
            }
            return ok;
        }

        async function open() {
            if (!principal) return;
            previousFocus = document.activeElement;
            closeAuthDialog();
            overlay.hidden = false;
            if (!standalone) {
                document.body.classList.add('app-modal-open');
                root.requestAnimationFrame(() => overlay.classList.add('is-open'));
            }
            closeButton.focus({preventScroll:true});
            refresh();
        }
        function close() {
            if (mode === 'screen') {
                ++generation;
                get('new-password').value = '';
                onScreenClose();
                return;
            }
            if (standalone) {
                root.pywebview?.api?.close_admin_window?.();
                return;
            }
            ++generation;
            overlay.hidden = true;
            overlay.classList.remove('is-open');
            if (!document.querySelector('.app-modal-overlay.is-open'))
                document.body.classList.remove('app-modal-open');
            createForm.querySelector('input[type=password]').value = '';
            if (previousFocus?.isConnected && !previousFocus.hidden) previousFocus.focus({preventScroll:true});
            else nav.focus({preventScroll:true});
        }
        nav?.addEventListener('click', open);
        closeButton.addEventListener('click', close);
        if (!standalone) overlay.addEventListener('click', event => { if (event.target === overlay) close(); });
        overlay.addEventListener('keydown', event => {
            if (event.key === 'Escape') { event.preventDefault(); close(); }
        });
        get('refresh').addEventListener('click', refresh);
        createForm.addEventListener('submit', async event => {
            event.preventDefault();
            if (!principal || isBusy) return;
            const email = get('new-email').value.trim();
            const password = get('new-password').value;
            const fullName = get('new-name').value.trim();
            const role = get('new-role').value;
            if (role === 'ADMIN' && !await root.AutoPostConfirm('Xác nhận', 'Tạo thêm tài khoản có toàn quyền ADMIN trên Hyperix Server?')) {
                get('new-password').value = '';
                return;
            }
            const ok = await mutate('central_accounts_admin_create_user',
                [email, password, fullName, role], 'Đã tạo tài khoản mới.');
            get('new-password').value = '';
            if (ok) createForm.reset();
        });
        setPrincipal(null);
        return {setPrincipal, open, close};
    }
    root.AutoPostNativeAdminPortal = {install};
})(window);
