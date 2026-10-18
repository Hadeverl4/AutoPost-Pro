(() => {
    const role = (document.body.dataset.supportRole || '').toUpperCase();
    const ticketList = document.getElementById('ticket-list');
    const ticketHead = document.getElementById('ticket-head');
    const chatMessages = document.getElementById('chat-messages');
    const messageForm = document.getElementById('message-form');
    const messageBody = document.getElementById('message-body');
    const staffControls = document.getElementById('staff-controls');
    const filter = document.getElementById('ticket-filter');
    let tickets = [];
    let selectedTicketId = null;
    let sessionUser = null;
    let staffDirectory = [];
    let pollTimer = null;

    const esc = (value) => String(value ?? '')
        .replaceAll('&', '&amp;')
        .replaceAll('<', '&lt;')
        .replaceAll('>', '&gt;')
        .replaceAll('"', '&quot;')
        .replaceAll("'", '&#039;');

    const formatTime = (value) => {
        if (!value) return '';
        const date = new Date(value);
        return Number.isNaN(date.getTime()) ? String(value) : date.toLocaleString('vi-VN');
    };

    const badgeClass = (status) => String(status || '').toLowerCase();
    const vi = window.AutoPostVi;

    async function request(url, options = {}) {
        const response = await fetch(url, {
            credentials: 'same-origin',
            ...options,
            headers: {
                ...(options.body ? {'Content-Type': 'application/json'} : {}),
                ...(options.headers || {}),
            },
        });
        const data = await response.json().catch(() => ({}));
        if (!response.ok) {
            if (response.status === 401) {
                window.location.assign('/login');
                throw new Error('Phiên đăng nhập đã hết hạn.');
            }
            throw new Error(vi.message(data.detail || data.error || 'Yêu cầu không thành công.'));
        }
        return data;
    }

    function showTransient(message, success = false) {
        let alert = document.getElementById('portal-alert');
        if (!alert) {
            alert = document.createElement('div');
            alert.id = 'portal-alert';
            alert.className = 'portal-alert';
            document.querySelector('.portal-shell')?.prepend(alert);
        }
        alert.className = 'portal-alert' + (success ? ' success' : '');
        alert.textContent = message;
        clearTimeout(alert._timer);
        alert._timer = setTimeout(() => alert.remove(), 4200);
    }

    function portalForRole(userRole) {
        switch ((userRole || '').toUpperCase()) {
            case 'ADMIN': return '/admin';
            case 'SUPPORT': return '/staff/support';
            case 'TECHNICIAN': return '/staff/technical';
            case 'USER': return '/support';
            default: return '/';
        }
    }

    async function loadSession() {
        const data = await request('/api/auth/session');
        if (!data.authenticated || !data.user) {
            window.location.assign('/login');
            return false;
        }
        sessionUser = data.user;
        if (role !== 'ADMIN' && sessionUser.role !== role && sessionUser.role !== 'ADMIN') {
            window.location.assign(portalForRole(sessionUser.role));
            return false;
        }
        return true;
    }

    async function logout() {
        await request('/api/auth/logout', {method: 'POST'});
        window.location.assign('/');
    }

    function filteredTickets() {
        const wanted = filter?.value || '';
        return wanted ? tickets.filter(item => item.status === wanted) : tickets;
    }

    function renderTicketList() {
        const items = filteredTickets();
        if (!ticketList) return;
        if (!items.length) {
            ticketList.innerHTML = '<div class="portal-empty">Chưa có yêu cầu hỗ trợ phù hợp.</div>';
            return;
        }
        ticketList.innerHTML = items.map(ticket => {
            const owner = ticket.created_by?.full_name || ticket.created_by?.email || '';
            const assigned = ticket.assigned_to?.full_name || ticket.assigned_to?.email || 'Chưa gán';
            const meta = role === 'USER'
                ? `${esc(vi.label(ticket.category))} · ${formatTime(ticket.updated_at)}`
                : `${esc(owner)} · ${esc(vi.label(ticket.category))} · ${esc(assigned)}`;
            return `
                <button class="ticket-card ${ticket.id === selectedTicketId ? 'active' : ''}" data-ticket-id="${esc(ticket.id)}">
                    <div class="ticket-card-top">
                        <div class="ticket-card-title">${esc(ticket.subject)}</div>
                        <span class="ticket-badge ${badgeClass(ticket.status)}" title="${esc(ticket.status)}">${esc(vi.label(ticket.status))}</span>
                    </div>
                    <div class="ticket-card-meta">${meta}</div>
                </button>
            `;
        }).join('');
        ticketList.querySelectorAll('[data-ticket-id]').forEach(button => {
            button.addEventListener('click', () => selectTicket(button.dataset.ticketId));
        });
    }

    function renderTicketHead(ticket) {
        if (!ticketHead) return;
        const owner = ticket.created_by?.full_name || ticket.created_by?.email || '';
        const assigned = ticket.assigned_to?.full_name || ticket.assigned_to?.email || 'Chưa gán';
        const diagnostics = ticket.diagnostic_context && Object.keys(ticket.diagnostic_context).length
            ? `<div class="code-box">${esc(JSON.stringify(ticket.diagnostic_context, null, 2))}</div>`
            : '';
        ticketHead.innerHTML = `
            <div style="min-width:0;flex:1">
                <h2>${esc(ticket.subject)}</h2>
                <p>#${esc(ticket.id.slice(0, 8))} · ${esc(vi.label(ticket.category))} · ${esc(vi.label(ticket.priority))}</p>
                <div class="ticket-meta-grid">
                    <div class="meta-chip"><span>Trạng thái</span><strong title="${esc(ticket.status)}">${esc(vi.label(ticket.status))}</strong></div>
                    <div class="meta-chip"><span>Người báo</span><strong>${esc(owner)}</strong></div>
                    <div class="meta-chip"><span>Phụ trách</span><strong>${esc(assigned)}</strong></div>
                    <div class="meta-chip"><span>Chuyển xử lý đến</span><strong>${esc(vi.label(ticket.escalated_to_role || '—'))}</strong></div>
                </div>
                ${diagnostics}
            </div>
        `;
    }

    function renderMessages(ticket) {
        if (!chatMessages) return;
        const messages = ticket.messages || [];
        if (!messages.length) {
            chatMessages.innerHTML = '<div class="portal-empty">Chưa có tin nhắn.</div>';
            return;
        }
        chatMessages.innerHTML = messages.map(message => {
            const mine = message.sender?.id === sessionUser?.id;
            const internal = message.visibility === 'INTERNAL';
            const author = message.sender?.full_name || message.sender?.email || 'Chưa rõ người gửi';
            return `
                <div class="message-row ${mine ? 'mine' : ''} ${internal ? 'internal' : ''}">
                    <div class="message-bubble">
                        <div class="message-author">
                            <span>${esc(author)}</span>
                            <span class="ticket-badge">${esc(message.sender?.role ? vi.label(message.sender.role) : '')}</span>
                            ${internal ? '<span class="ticket-badge">Ghi chú nội bộ</span>' : ''}
                            <span class="message-time">${esc(formatTime(message.created_at))}</span>
                        </div>
                        <div class="message-body">${esc(message.body)}</div>
                    </div>
                </div>
            `;
        }).join('');
        chatMessages.scrollTop = chatMessages.scrollHeight;
    }

    function populateStaff(ticket) {
        const select = document.getElementById('assign-user');
        if (!select) return;
        const current = ticket.assigned_to?.id || '';
        select.innerHTML = '<option value="">Chưa gán</option>' + staffDirectory
            .map(user => `<option value="${esc(user.id)}" ${user.id === current ? 'selected' : ''}>${esc(vi.label(user.role))} · ${esc(user.full_name || user.email)}</option>`)
            .join('');
    }

    function renderControls(ticket) {
        if (messageForm) messageForm.classList.remove('hidden');
        if (staffControls) staffControls.classList.remove('hidden');
        populateStaff(ticket);
        const statusSelect = document.getElementById('ticket-status');
        if (statusSelect && [...statusSelect.options].some(opt => opt.value === ticket.status)) {
            statusSelect.value = ticket.status;
        }
        const closeButton = document.getElementById('close-ticket');
        if (closeButton) closeButton.disabled = ['CLOSED'].includes(ticket.status);
    }

    async function selectTicket(ticketId, {silent = false} = {}) {
        selectedTicketId = ticketId;
        try {
            const data = await request(`/api/support/tickets/${encodeURIComponent(ticketId)}`);
            const ticket = data.ticket;
            renderTicketList();
            renderTicketHead(ticket);
            renderMessages(ticket);
            renderControls(ticket);
            if (!silent && chatMessages) chatMessages.scrollTop = chatMessages.scrollHeight;
        } catch (error) {
            if (!silent) showTransient(error.message);
        }
    }

    async function loadTickets({keepSelection = true} = {}) {
        try {
            const data = await request('/api/support/tickets');
            tickets = data.items || [];
            if (keepSelection && selectedTicketId && !tickets.some(x => x.id === selectedTicketId)) {
                selectedTicketId = null;
            }
            renderTicketList();
            if (selectedTicketId) await selectTicket(selectedTicketId, {silent: true});
        } catch (error) {
            showTransient(error.message);
        }
    }

    async function loadStaff() {
        if (role !== 'SUPPORT' && role !== 'ADMIN') return;
        try {
            const data = await request('/api/support/staff');
            staffDirectory = data.items || [];
        } catch (error) {
            showTransient(error.message);
        }
    }

    async function collectDiagnosticContext() {
        const context = {
            page: window.location.pathname,
            user_agent: navigator.userAgent,
            captured_at: new Date().toISOString(),
        };
        try {
            const runtime = await request('/api/runtime-info');
            context.app_version = runtime.app_version;
            context.runtime_token = runtime.runtime_token;
            context.frozen = runtime.frozen;
        } catch (_) {}
        return context;
    }

    document.getElementById('portal-logout')?.addEventListener('click', () => logout().catch(error => showTransient(error.message)));
    document.getElementById('refresh-tickets')?.addEventListener('click', () => loadTickets());
    filter?.addEventListener('change', renderTicketList);

    const newToggle = document.getElementById('new-ticket-toggle');
    const newForm = document.getElementById('new-ticket-form');
    newToggle?.addEventListener('click', () => newForm?.classList.toggle('hidden'));
    newForm?.addEventListener('submit', async event => {
        event.preventDefault();
        try {
            const diagnostics = await collectDiagnosticContext();
            const data = await request('/api/support/tickets', {
                method: 'POST',
                body: JSON.stringify({
                    subject: document.getElementById('ticket-subject').value,
                    category: document.getElementById('ticket-category').value,
                    priority: document.getElementById('ticket-priority').value,
                    description: document.getElementById('ticket-description').value,
                    diagnostic_context: diagnostics,
                }),
            });
            newForm.reset();
            newForm.classList.add('hidden');
            selectedTicketId = data.ticket.id;
            await loadTickets();
            await selectTicket(selectedTicketId);
            showTransient('Đã gửi yêu cầu hỗ trợ.', true);
        } catch (error) {
            showTransient(error.message);
        }
    });

    messageForm?.addEventListener('submit', async event => {
        event.preventDefault();
        if (!selectedTicketId || !messageBody.value.trim()) return;
        try {
            const visibility = document.getElementById('internal-note')?.checked ? 'INTERNAL' : 'CUSTOMER';
            await request(`/api/support/tickets/${encodeURIComponent(selectedTicketId)}/messages`, {
                method: 'POST',
                body: JSON.stringify({body: messageBody.value.trim(), visibility}),
            });
            messageBody.value = '';
            await selectTicket(selectedTicketId, {silent: true});
            await loadTickets();
        } catch (error) {
            showTransient(error.message);
        }
    });

    document.getElementById('close-ticket')?.addEventListener('click', async () => {
        if (!selectedTicketId) return;
        try {
            await request(`/api/support/tickets/${encodeURIComponent(selectedTicketId)}/status`, {
                method: 'PUT',
                body: JSON.stringify({status: 'CLOSED'}),
            });
            await loadTickets();
            await selectTicket(selectedTicketId, {silent: true});
        } catch (error) {
            showTransient(error.message);
        }
    });

    document.getElementById('assign-ticket')?.addEventListener('click', async () => {
        if (!selectedTicketId) return;
        try {
            const value = document.getElementById('assign-user')?.value || null;
            await request(`/api/support/tickets/${encodeURIComponent(selectedTicketId)}/assign`, {
                method: 'POST',
                body: JSON.stringify({assigned_to_user_id: value || null}),
            });
            await loadTickets();
            showTransient('Đã cập nhật người phụ trách.', true);
        } catch (error) {
            showTransient(error.message);
        }
    });

    async function escalate(targetRole) {
        if (!selectedTicketId) return;
        try {
            const selected = document.getElementById('assign-user')?.value || null;
            const selectedStaff = staffDirectory.find(item => item.id === selected);
            const compatible = selectedStaff && selectedStaff.role === 'ADMIN';
            await request(`/api/support/tickets/${encodeURIComponent(selectedTicketId)}/escalate`, {
                method: 'POST',
                body: JSON.stringify({
                    target_role: targetRole,
                    assigned_to_user_id: compatible ? selected : null,
                    note: 'CSKH đã phân loại và chuyển sự cố cần sửa mã nguồn cho Developer.',
                }),
            });
            await loadTickets();
            await selectTicket(selectedTicketId, {silent: true});
            showTransient(`Đã chuyển yêu cầu đến ${vi.label(targetRole)}.`, true);
        } catch (error) {
            showTransient(error.message);
        }
    }

    document.getElementById('escalate-admin')?.addEventListener('click', () => escalate('ADMIN'));

    document.getElementById('update-status')?.addEventListener('click', async () => {
        if (!selectedTicketId) return;
        try {
            const status = document.getElementById('ticket-status')?.value;
            await request(`/api/support/tickets/${encodeURIComponent(selectedTicketId)}/status`, {
                method: 'PUT',
                body: JSON.stringify({status}),
            });
            await loadTickets();
            await selectTicket(selectedTicketId, {silent: true});
            showTransient('Đã cập nhật trạng thái.', true);
        } catch (error) {
            showTransient(error.message);
        }
    });

    async function init() {
        if (!await loadSession()) return;
        await loadStaff();
        await loadTickets({keepSelection: false});
        const targetId = new URLSearchParams(window.location.search).get('ticket_id');
        if (targetId && tickets.some(ticket => ticket.id === targetId)) {
            selectedTicketId = targetId;
        }
        if (tickets.length) {
            selectedTicketId = selectedTicketId || tickets[0].id;
            await selectTicket(selectedTicketId);
        }
        pollTimer = setInterval(async () => {
            if (document.hidden) return;
            await loadTickets();
            if (selectedTicketId) await selectTicket(selectedTicketId, {silent: true});
        }, 3500);
    }

    window.addEventListener('beforeunload', () => {
        if (pollTimer) clearInterval(pollTimer);
    });
    init().catch(error => showTransient(error.message));
})();