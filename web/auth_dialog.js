(function (root) {
    'use strict';
    let workflowIdentity;
    function install({trigger, onAuthenticated, canSubmit = () => true, onBusyChange = () => {}}) {
        const overlay = document.getElementById('account-auth-overlay');
        if (!trigger || !overlay) return;
        const $ = id => document.getElementById('account-auth-' + id);
        const tabs = [$('login-tab'), $('register-tab')];
        const forms = [$('login'), $('register')];
        const message = $('message');
        let previousFocus, busy = false, mode = 0;
        const centralLogout = $('central-logout');
        const centralProfile = $('profile');
        const tabStrip = $('tabs');
        const rememberedStatus=document.createElement('p');
        rememberedStatus.className='account-auth-session-note';
        const profileDetails=centralProfile?.querySelector('.account-auth-profile-details') || centralProfile;
        profileDetails?.append(rememberedStatus);
        let defaultTriggerText = trigger.textContent;
        let adminPortal = null;
        let supportPortal = null;
        let centralInitPromise = null;
        let unifiedNativeMode = false;
        let centralUser = null;
        let sessionRequired = false;
        let switching = false;
        const switchAccount = document.createElement('button');
        switchAccount.type = 'button';
        switchAccount.className = 'btn secondary';
        switchAccount.textContent = 'Chuyển tài khoản';
        centralLogout?.before(switchAccount);
        const savedAccounts = document.createElement('fieldset');
        savedAccounts.className = 'account-auth-saved';
        savedAccounts.hidden = true;
        const savedTitle = document.createElement('legend');
        savedTitle.textContent = 'Tài khoản đã lưu';
        const savedItems = document.createElement('div');
        savedAccounts.append(savedTitle, savedItems);
        forms[0].prepend(savedAccounts);
        let savedRequest = 0;
        async function refreshSavedAccounts() {
            const request = ++savedRequest;
            const api = root.pywebview?.api;
            savedAccounts.hidden = true;
            if (!unifiedNativeMode || sessionRequired || (!switching && centralUser) ||
                !api?.central_accounts_saved || !api?.central_accounts_use_saved) return;
            try {
                const result = await api.central_accounts_saved();
                if (request !== savedRequest || !result?.success || !result.items.length) return;
                savedItems.replaceChildren(...result.items.map(account => {
                    const button = document.createElement('button');
                    button.type = 'button';
                    button.className = 'btn secondary';
                    button.textContent = account.active ? `${account.email} · Đang dùng` : account.email;
                    button.disabled = account.active;
                    button.onclick = () => centralAction(false, account);
                    return button;
                }));
                savedAccounts.hidden = false;
            } catch (_error) { /* The email form remains available. */ }
        }
        const cancelSwitch = switchAccount.cloneNode();
        cancelSwitch.textContent = 'Quay lại tài khoản';
        cancelSwitch.hidden = true;
        forms[0].append(cancelSwitch);
        switchAccount.onclick = () => {
            if (busy || !canSubmit()) {
                message.textContent = 'Hãy chờ tác vụ hiện tại hoàn tất.';
                return;
            }
            switching = true;
            showChange(false);
            centralProfile.hidden = true;
            forms[0].hidden = false;
            cancelSwitch.hidden = false;
            $('title').textContent = 'Chuyển tài khoản AutoPost Pro';
            $('email').value = '';
            clearPasswords();
            $('email').focus();
            refreshSavedAccounts();
        };
        cancelSwitch.onclick = () => setCentralState(centralUser);
        // Change password: native accounts use the bridge, web (Local) accounts use /api/auth.
        const changeForm = $('change');
        const changeToggle = $('password-toggle');
        const changeInputs = ['current-password', 'changed-password', 'confirm-password'].map($);
        let localUser = null, changeOnly = false;
        function clearChange() { changeInputs.forEach(input => { if (input) input.value = ''; }); }
        function clearPasswords() { $('password').value = ''; $('new-password').value = ''; clearChange(); }
        function showChange(show) {
            if (!changeForm) return;
            changeForm.hidden = !show;
            changeToggle?.setAttribute('aria-expanded', String(show));
            clearChange();
            if (!show) return;
            message.textContent = ''; message.dataset.kind = '';
            $('password-user').value = (centralUser || localUser)?.email || '';
            changeInputs[0].focus({preventScroll:true});
        }
        function resetChangeOnly() {
            if (!changeOnly) return;
            changeOnly = false;
            tabStrip.hidden = false; $('intro').hidden = false;
            $('title').textContent = 'Tài khoản & hỗ trợ';
            showChange(false);
        }
        function setUnifiedNativeMode() {
            unifiedNativeMode = true;
            overlay.dataset.authMode = 'central';
            defaultTriggerText = 'Đăng nhập';
            // Native account control is an in-app action, not a link to the
            // legacy /login page (which has a separate Local account flow).
            trigger.removeAttribute('href');
            trigger.setAttribute('role', 'button');
            trigger.tabIndex = 0;
            $('login').querySelector('button[type=submit]').textContent = 'Đăng nhập';
            $('register').querySelector('button[type=submit]').textContent = 'Tạo tài khoản';
            $('intro').textContent = 'Sử dụng một tài khoản AutoPost Pro để truy cập các chức năng được phân quyền.';
            setCentralState(null);
        }
        // The Native app marks its loopback URL before WebView2 finishes
        // attaching the Python bridge. Never fall back to Local credentials
        // during that short startup window.
        if (new URLSearchParams(root.location.search).get('native_central') === '1')
            setUnifiedNativeMode();
        function setCentralState(user, preserveWorkspace = false) {
            sessionRequired = preserveWorkspace;
            switching = false;
            cancelSwitch.hidden = true;
            switchAccount.hidden = !root.pywebview?.api?.central_accounts_switch;
            centralUser = user?.authenticated === false ? null : user;
            savedAccounts.hidden = true;
            ++savedRequest;
            if (!centralUser && !changeOnly) showChange(false);
            if (unifiedNativeMode) {
                message.textContent = '';
                message.dataset.kind = '';
                const role = ['ADMIN', 'SUPPORT', 'USER'].includes(centralUser?.role) ? centralUser.role : null;
                overlay.dataset.sessionState = role ? 'authenticated' : 'guest';
                trigger.textContent = role || defaultTriggerText;
                trigger.title = role ? `Tài khoản ${centralUser.email || ''} · ${role}` : '';
                trigger.setAttribute('aria-label', role
                    ? `Tài khoản ${role}, mở thông tin tài khoản` : defaultTriggerText);
                tabStrip.hidden = Boolean(role);
                centralProfile.hidden = !role;
                $('intro').hidden = Boolean(role);
                rememberedStatus.textContent=role?(centralUser.remembered===true
                    ?'Đã lưu đăng nhập trên máy này.'
                    :'Chưa lưu được phiên trên máy. Lần mở sau có thể cần đăng nhập lại.') : '';
                forms.forEach((form, index) => { form.hidden = Boolean(role) || index !== mode; });
                $('title').textContent = role ? 'Tài khoản AutoPost Pro' : 'Đăng nhập AutoPost Pro';
                if (role) {
                    $('profile-email').textContent = centralUser.email || '';
                    $('profile-role').textContent = role;
                    $('profile-initial').textContent = (centralUser.email || role).charAt(0).toUpperCase();
                } else {
                    $('profile-email').textContent = '';
                    $('profile-role').textContent = '';
                }
            }
            adminPortal?.setPrincipal(centralUser);
            supportPortal?.setPrincipal(centralUser);
            if (centralUser) document.dispatchEvent(new Event('autopost-session-ready'));
            if (preserveWorkspace) return;
            const workflowKey=centralUser?`${centralUser.id}:${centralUser.role}`:'';
            if(workflowKey!==workflowIdentity){workflowIdentity=workflowKey;
                root.AutoPostWorkspaceIdentity=centralUser?{id:centralUser.id,role:centralUser.role}:null;
                document.dispatchEvent(new CustomEvent("autopost-identity",{detail:root.AutoPostWorkspaceIdentity}));}
        }
        async function initializeCentral() {
            if (centralInitPromise) return centralInitPromise;
            const api = root.pywebview?.api;
            if (!api?.central_accounts_available) return;
            centralInitPromise = (async () => {
                try {
                    if (!(await api.central_accounts_available())?.enabled) return;
                    setUnifiedNativeMode();
                    setCentralState(null);
                    if (api.central_accounts_status) {
                        const state = await api.central_accounts_status();
                        if (state?.authenticated) setCentralState(state);
                        else {
                            if (state?.retry) {message.textContent=state.error;centralInitPromise=null;}
                            if (!overlay.hidden) refreshSavedAccounts();
                        }
                    }
                } catch (_error) { /* Native bridge unavailable; Local stays unchanged. */ }
            })();
            return centralInitPromise;
        }
        root.addEventListener('pywebviewready', initializeCentral, {once:true});
        document.addEventListener('autopost-session-required', () => {
            if (!unifiedNativeMode || sessionRequired) return;
            setCentralState(null, true);
        });
        document.addEventListener('autopost-session-role', ({detail}) => {
            if (unifiedNativeMode && ['ADMIN','SUPPORT'].includes(detail?.role)) setCentralState(detail);
        });
        document.addEventListener('autopost-open-reauth', open);
        if (root.pywebview?.api?.central_accounts_available) initializeCentral();
        async function centralAction(logout, savedAccount = null) {
            const api = root.pywebview?.api;
            if (busy) return;
            if (!api || (logout ? !api.central_accounts_logout : !api.central_accounts_login)) {
                message.textContent = 'Đang kết nối Native Bridge. Vui lòng thử lại.';
                message.dataset.kind = 'error';
                return;
            }
            if (!canSubmit()) { message.textContent = 'Hãy chờ tác vụ đang chạy hoàn tất trước khi đổi tài khoản.'; return; }
            const email = $('email').value.trim();
            const password = $('password').value;
            if (!logout && !savedAccount && (!email || !password)) {
                message.textContent = 'Nhập email và mật khẩu ở trên để đăng nhập Internet.';
                return;
            }
            busy = true; onBusyChange(true);
            message.dataset.kind = '';
            message.textContent = logout ? 'Đang đăng xuất Internet…' : 'Đang đăng nhập Internet…';
            const controls = [...tabs, ...forms.flatMap(node => [...node.querySelectorAll('button:not([disabled]),input:not([disabled])')])];
            controls.forEach(node => node.disabled = true);
            try {
                const result = logout ? await api.central_accounts_logout()
                    : savedAccount ? await api.central_accounts_use_saved(savedAccount.id)
                    : switching ? await api.central_accounts_switch(email, password)
                    : await api.central_accounts_login(email, password);
                if (savedAccount && result?.reauthentication_required) {
                    $('email').value = savedAccount.email;
                    controls.forEach(node => node.disabled = false);
                    $('password').focus();
                    throw new Error('Phiên đã lưu đã hết hạn hoặc đã đăng xuất. Nhập mật khẩu để đăng nhập lại.');
                }
                if (!result?.success) throw new Error(result?.error || 'Không thể xác thực Internet.');
                setCentralState(logout ? null : result);
                if (unifiedNativeMode) close();
                else {
                    message.textContent = logout ? 'Đã đăng xuất tài khoản AutoPost Pro.'
                        : 'Đăng nhập AutoPost Pro thành công.';
                    message.dataset.kind = 'success';
                }
            } catch (error) {
                message.textContent = error?.message || 'Máy chủ xác thực Internet không khả dụng.';
                message.dataset.kind = 'error';
            } finally {
                clearPasswords();
                busy = false; onBusyChange(false);
                controls.forEach(node => node.disabled = false);
            }
        }
        centralLogout?.addEventListener('click', () => centralAction(true));
        function changeError(status, data) {
            if (status === 400) return 'Mật khẩu hiện tại không đúng hoặc mật khẩu mới trùng mật khẩu cũ.';
            if (status === 401) return 'Phiên đăng nhập đã hết. Hãy đăng nhập lại.';
            if (status === 422) return 'Mật khẩu mới phải có từ 10 đến 256 ký tự.';
            if (status === 429) return 'Tạm giới hạn thao tác. Hãy thử lại sau.';
            return root.AutoPostVi?.message(data?.detail || data?.error || '') || 'Không thể đổi mật khẩu.';
        }
        function signedOutAfterChange(text, kind, email) {
            if (unifiedNativeMode) setCentralState(null);
            else { localUser = null; resetChangeOnly(); onAuthenticated(null); }
            showChange(false);
            select(0);
            $('email').value = email || '';
            message.textContent = text; message.dataset.kind = kind;
            $('password').focus({preventScroll:true});
        }
        async function changePassword() {
            if (busy) return;
            const [current, next, confirm] = changeInputs.map(input => input.value);
            const fail = text => { message.textContent = text; message.dataset.kind = 'error'; };
            if (!current) return fail('Nhập mật khẩu hiện tại.');
            if (next.length < 10 || next.length > 256) return fail('Mật khẩu mới phải có từ 10 đến 256 ký tự.');
            if (next !== confirm) return fail('Hai lần nhập mật khẩu mới không khớp.');
            if (next === current) return fail('Mật khẩu mới phải khác mật khẩu hiện tại.');
            if (!canSubmit()) return fail('Hãy chờ tác vụ đang chạy hoàn tất trước khi đổi mật khẩu.');
            const email = (centralUser || localUser)?.email || '';
            busy = true; onBusyChange(true);
            message.dataset.kind = ''; message.textContent = 'Đang đổi mật khẩu…';
            const controls = [...changeForm.querySelectorAll('button,input'), changeToggle, centralLogout].filter(Boolean);
            controls.forEach(node => node.disabled = true);
            let changed = false, signedOut = false;
            try {
                if (unifiedNativeMode) {
                    const api = root.pywebview?.api;
                    if (!api?.central_accounts_change_password) throw new Error('Đang kết nối Native Bridge. Vui lòng thử lại.');
                    const result = await api.central_accounts_change_password(current, next);
                    signedOut = Boolean(result?.signed_out);
                    if (!result?.success) throw new Error(result?.error || 'Không thể đổi mật khẩu.');
                } else {
                    const response = await fetch('/api/auth/change-password', {
                        method:'POST', credentials:'same-origin', headers:{'Content-Type':'application/json'},
                        body:JSON.stringify({current_password:current, new_password:next}),
                    });
                    const data = await response.json().catch(() => ({}));
                    signedOut = response.status === 401;
                    if (!response.ok || !data.success) throw new Error(changeError(response.status, data));
                }
                changed = true;
            } catch (error) {
                fail(error?.message || 'Không thể kết nối máy chủ tài khoản.');
            } finally {
                busy = false; onBusyChange(false);
                controls.forEach(node => node.disabled = false);
                clearChange();
            }
            if (changed) signedOutAfterChange('Đã đổi mật khẩu. Hãy đăng nhập lại bằng mật khẩu mới.', 'success', email);
            else if (signedOut) signedOutAfterChange('Phiên đăng nhập đã hết. Hãy đăng nhập lại.', 'error', email);
        }
        changeToggle?.addEventListener('click', () => {
            if (busy) return;
            const show = changeForm.hidden;
            showChange(show);
            if (!show) changeToggle.focus({preventScroll:true});
        });
        $('password-cancel')?.addEventListener('click', () => {
            if (busy) return;
            if (changeOnly) { close(); return; }
            showChange(false);
            changeToggle?.focus({preventScroll:true});
        });
        changeForm?.addEventListener('submit', event => { event.preventDefault(); changePassword(); });
        async function centralRegister() {
            const api = root.pywebview?.api;
            if (busy) return;
            if (!api?.central_accounts_register) {
                message.textContent = 'Đang kết nối Native Bridge. Vui lòng thử lại.';
                message.dataset.kind = 'error';
                return;
            }
            if (!canSubmit()) {
                message.textContent = 'Hãy chờ tác vụ đang chạy hoàn tất trước khi đổi tài khoản.';
                return;
            }
            const body = {full_name:$('name').value.trim(), email:$('new-email').value.trim(),
                password:$('new-password').value};
            busy = true; onBusyChange(true);
            message.dataset.kind = '';
            message.textContent = 'Đang tạo tài khoản AutoPost Pro…';
            const controls = [...tabs, ...forms.flatMap(node => [...node.querySelectorAll('button:not([disabled]),input:not([disabled])')])];
            controls.forEach(node => node.disabled = true);
            try {
                setCentralState(null);
                const result = await api.central_accounts_register(body.email, body.password, body.full_name);
                if (!result?.success) throw new Error(result?.error || 'Không thể tạo tài khoản.');
                setCentralState(result);
                if (unifiedNativeMode) close();
                else {
                    message.textContent = 'Đăng ký thành công. Bạn đã đăng nhập tài khoản AutoPost Pro.';
                    message.dataset.kind = 'success';
                }
            } catch (error) {
                message.textContent = error?.message || 'Không thể kết nối máy chủ tài khoản.';
                message.dataset.kind = 'error';
            } finally {
                clearPasswords();
                busy = false; onBusyChange(false);
                controls.forEach(node => node.disabled = false);
            }
        }
        function select(index, focus = false) {
            if (busy || (unifiedNativeMode && centralUser)) return;
            mode = index;
            tabs.forEach((tab, i) => {
                tab.setAttribute('aria-selected', String(i === index)); tab.tabIndex = i === index ? 0 : -1;
                forms[i].hidden = i !== index;
            });
            message.textContent = ''; message.dataset.kind = ''; clearPasswords();
            if (unifiedNativeMode && index === 0) refreshSavedAccounts();
            if (focus) tabs[index].focus();
        }
        function open() {
            initializeCentral();
            if (!busy) { resetChangeOnly(); showChange(false); }
            previousFocus = document.activeElement;
            overlay.hidden = false; document.body.classList.add('app-modal-open');
            requestAnimationFrame(() => overlay.classList.add('is-open'));
            if (!busy && !(unifiedNativeMode && centralUser)) select(0);
            if (sessionRequired) {
                message.textContent = 'Đăng nhập lại cùng tài khoản để tiếp tục lưu lô đang chỉnh.';
                message.dataset.kind = 'error';
            }
            (busy ? $('close') : unifiedNativeMode && centralUser ? centralLogout
                : mode ? $('name') : $('email')).focus({preventScroll:true});
        }
        function close() {
            const wasOpen = !overlay.hidden;
            overlay.hidden = true; overlay.classList.remove('is-open'); clearPasswords();
            if (!busy) {
                resetChangeOnly();
                if (switching) setCentralState(centralUser);
            }
            if (!document.querySelector('.app-modal-overlay.is-open')) document.body.classList.remove('app-modal-open');
            const fallback = document.getElementById('account-portal-link');
            const target = previousFocus?.isConnected && previousFocus.checkVisibility() ? previousFocus : fallback?.checkVisibility() ? fallback : trigger;
            if (wasOpen) target.focus({preventScroll:true});
        }
        adminPortal = root.AutoPostNativeAdminPortal?.install({closeAuthDialog: close}) || null;
        supportPortal = root.AutoPostNativeSupportPortal?.install({closeAuthDialog: close}) || null;
        if (root.AutoPostNativeSupportPortal) root.AutoPostNativeSupportPortal.instance = supportPortal;
        trigger.addEventListener('click', event => {
            // Modified clicks retain the standalone /login fallback.
            if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
            event.preventDefault(); open();
        });
        trigger.addEventListener('keydown', event => {
            if (!unifiedNativeMode || !['Enter', ' '].includes(event.key)) return;
            event.preventDefault();
            open();
        });
        $('close').addEventListener('click', close);
        overlay.addEventListener('click', event => { if (event.target === overlay) close(); });
        tabs.forEach((tab, index) => {
            tab.addEventListener('click', () => select(index));
            tab.addEventListener('keydown', event => {
                if (['ArrowLeft','ArrowRight','Home','End'].includes(event.key)) {
                    event.preventDefault(); select(event.key === 'Home' ? 0 : event.key === 'End' ? 1 : 1 - index, true);
                }
            });
        });
        overlay.addEventListener('keydown', event => {
            if (event.key === 'Escape') { event.preventDefault(); event.stopPropagation(); close(); return; }
            if (event.key !== 'Tab') return;
            const nodes = Array.from(overlay.querySelectorAll('button:not([disabled]),input:not([disabled])'))
                .filter(node => node.checkVisibility() && node.tabIndex >= 0);
            const first = nodes[0], last = nodes[nodes.length - 1];
            if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last?.focus(); }
            else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first?.focus(); }
        });
        forms.forEach((form, index) => form.addEventListener('submit', async event => {
            event.preventDefault();
            if (unifiedNativeMode) {
                if (index) await centralRegister();
                else await centralAction(false);
                return;
            }
            if (busy) return;
            if (!canSubmit()) { message.textContent = 'Hãy chờ tác vụ đang chạy hoàn tất trước khi đổi tài khoản.'; return; }
            const body = index ? {full_name:$('name').value.trim() || null, email:$('new-email').value.trim(), password:$('new-password').value}
                : {email:$('email').value.trim(), password:$('password').value};
            busy = true; message.textContent = index ? 'Đang tạo tài khoản…' : 'Đang đăng nhập…';
            onBusyChange(true);
            const controls = [...tabs, ...forms.flatMap(node => [...node.querySelectorAll('button,input')])];
            controls.forEach(node => node.disabled = true);
            try {
                const response = await fetch(index ? '/api/auth/register' : '/api/auth/login', {
                    method:'POST', credentials:'same-origin', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body),
                });
                const data = await response.json().catch(() => ({}));
                if (!response.ok || !data.success || !data.user) throw new Error(root.AutoPostVi?.message(data.detail || data.error || 'Không thể xử lý yêu cầu.') || 'Không thể xử lý yêu cầu.');
                await onAuthenticated(data.user);
                close();
            } catch (error) { message.textContent = error.message || 'Không thể kết nối đăng nhập. Vui lòng thử lại.'; }
            finally { busy = false; onBusyChange(false); clearPasswords(); controls.forEach(node => node.disabled = false); }
        }));
        // Web (Local) accounts have no profile panel in this dialog; show only the form.
        function openChangePassword(user) {
            if (unifiedNativeMode || !user) { open(); if (centralUser) showChange(true); return; }
            if (busy) { open(); return; }
            open();
            localUser = user; changeOnly = true;
            tabStrip.hidden = true; $('intro').hidden = true;
            forms.forEach(form => { form.hidden = true; });
            $('title').textContent = 'Đổi mật khẩu';
            showChange(true);
        }
        return {open, close, openChangePassword};
    }
    root.AutoPostAccountDialog = {install};
})(window);
