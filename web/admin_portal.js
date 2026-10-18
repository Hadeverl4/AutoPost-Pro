(() => {
    const vi = window.AutoPostVi;
    const activeRoles = new Set(['ADMIN', 'SUPPORT', 'USER']);
    const esc = (value) => String(value ?? '')
        .replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;')
        .replaceAll('"','&quot;').replaceAll("'",'&#039;');
    let users = [];
    let roles = [];
    let tickets = [];

    async function request(url, options = {}) {
        const response = await fetch(url, {
            credentials: 'same-origin',
            ...options,
            headers: {
                ...(options.body ? {'Content-Type':'application/json'} : {}),
                ...(options.headers || {}),
            },
        });
        const data = await response.json().catch(() => ({}));
        if (!response.ok) {
            if (response.status === 401) window.location.assign('/login');
            throw new Error(vi.message(data.detail || data.error || 'Yêu cầu không thành công.'));
        }
        return data;
    }

    function alertMessage(message, success=false) {
        let el = document.getElementById('portal-alert');
        if (!el) {
            el = document.createElement('div');
            el.id='portal-alert';
            document.querySelector('.portal-shell')?.prepend(el);
        }
        el.className = 'portal-alert' + (success ? ' success':'');
        el.textContent = message;
        clearTimeout(el._timer);
        el._timer = setTimeout(() => el.remove(), 4200);
    }

    async function verifySession() {
        const data = await request('/api/auth/session');
        if (!data.authenticated || data.user?.role !== 'ADMIN') {
            window.location.assign('/');
            return false;
        }
        return true;
    }

    function renderUsers() {
        const tbody = document.getElementById('admin-users');
        if (!tbody) return;
        tbody.innerHTML = users.map(user => {
            const roleOptions = roles.filter(role =>
                activeRoles.has(role.name) || role.name === user.role
            ).map(role =>
                `<option value="${esc(role.name)}" ${role.name===user.role?'selected':''}>${esc(vi.label(role.name))}</option>`
            ).join('');
            return `
                <tr>
                    <td>${esc(user.email)}</td>
                    <td>${esc(user.full_name || '—')}</td>
                    <td><select class="portal-field admin-role" data-user-id="${esc(user.id)}">${roleOptions}</select></td>
                    <td>${user.is_active ? 'Đang hoạt động' : 'Đã vô hiệu hóa'}</td>
                    <td>
                        <button class="portal-btn admin-save-role" data-user-id="${esc(user.id)}">Lưu vai trò</button>
                        <button class="portal-btn ${user.is_active?'danger':'success'} admin-toggle-user" data-user-id="${esc(user.id)}" data-active="${user.is_active}">
                            ${user.is_active ? 'Vô hiệu hóa' : 'Kích hoạt'}
                        </button>
                    </td>
                </tr>
            `;
        }).join('');

        tbody.querySelectorAll('.admin-save-role').forEach(button => button.addEventListener('click', async () => {
            const id = button.dataset.userId;
            const role = tbody.querySelector(`.admin-role[data-user-id="${CSS.escape(id)}"]`)?.value;
            try {
                await request(`/api/auth/users/${encodeURIComponent(id)}/role`, {
                    method:'PUT', body:JSON.stringify({role_name:role}),
                });
                await loadUsers();
                alertMessage('Đã cập nhật vai trò.', true);
            } catch (error) { alertMessage(error.message); }
        }));

        tbody.querySelectorAll('.admin-toggle-user').forEach(button => button.addEventListener('click', async () => {
            const id=button.dataset.userId;
            const current=button.dataset.active==='true';
            try {
                await request(`/api/auth/users/${encodeURIComponent(id)}/status`, {
                    method:'PUT', body:JSON.stringify({is_active:!current}),
                });
                await loadUsers();
                alertMessage('Đã cập nhật trạng thái tài khoản.', true);
            } catch (error) { alertMessage(error.message); }
        }));
    }

    function renderTickets() {
        const target=document.getElementById('admin-tickets');
        if (!target) return;
        target.innerHTML = tickets.length ? tickets.slice(0,30).map(ticket => `
            <a class="ticket-card" href="/staff/support?ticket_id=${encodeURIComponent(ticket.id)}" style="text-decoration:none">
                <div class="ticket-card-top">
                    <div class="ticket-card-title">${esc(ticket.subject)}</div>
                    <span class="ticket-badge ${String(ticket.status||'').toLowerCase()}" title="${esc(ticket.status)}">${esc(vi.label(ticket.status))}</span>
                </div>
                <div class="ticket-card-meta">${esc(ticket.created_by?.email || '')} · ${esc(vi.label(ticket.category))} · ${esc(ticket.assigned_to?.email || 'Chưa gán')}</div>
            </a>
        `).join('') : '<div class="portal-empty">Chưa có yêu cầu hỗ trợ.</div>';
        document.getElementById('admin-open-count').textContent =
            tickets.filter(x => !['RESOLVED','CLOSED'].includes(x.status)).length;
        document.getElementById('admin-escalated-count').textContent =
            tickets.filter(x => x.status==='ESCALATED' || x.escalated_to_role).length;
    }

    async function loadUsers() {
        const [userData, roleData] = await Promise.all([
            request('/api/auth/users'),
            request('/api/auth/roles'),
        ]);
        users=userData.users||[];
        roles=roleData.roles||[];
        document.getElementById('admin-user-count').textContent=users.length;
        renderUsers();
    }

    async function loadTickets() {
        const data=await request('/api/support/tickets');
        tickets=data.items||[];
        renderTickets();
    }

    document.getElementById('portal-logout')?.addEventListener('click', async () => {
        await request('/api/auth/logout',{method:'POST'});
        window.location.assign('/');
    });

    document.getElementById('admin-create-user')?.addEventListener('submit', async event => {
        event.preventDefault();
        try {
            await request('/api/auth/users', {
                method:'POST',
                body:JSON.stringify({
                    email:document.getElementById('admin-new-email').value,
                    password:document.getElementById('admin-new-password').value,
                    full_name:document.getElementById('admin-new-name').value || null,
                    role_name:document.getElementById('admin-new-role').value,
                }),
            });
            event.currentTarget.reset();
            await loadUsers();
            alertMessage('Đã tạo tài khoản.', true);
        } catch (error) { alertMessage(error.message); }
    });

    async function init() {
        if (!await verifySession()) return;
        await Promise.all([loadUsers(),loadTickets()]);
        setInterval(() => {
            if (!document.hidden) loadTickets().catch(()=>{});
        },5000);
    }
    init().catch(error=>alertMessage(error.message));
})();