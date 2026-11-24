/* Entry point for the isolated ADMIN WebView2 window. */
(function (root) {
    'use strict';
    let initialized = false;
    async function initialize() {
        if (initialized) return;
        const api = root.pywebview?.api;
        if (!api?.central_accounts_status || !api?.central_accounts_admin_snapshot) return;
        initialized = true;
        const notice = document.getElementById('admin-page-denied');
        const principalLabel = document.getElementById('admin-page-principal');
        const roleBadge = document.getElementById('admin-page-role');
        const controller = root.AutoPostNativeAdminPortal?.install();
        if (!controller) {
            notice.textContent = 'Không thể khởi tạo giao diện quản trị.';
            return;
        }
        try {
            const session = await api.central_accounts_status();
            if (!session?.authenticated || session.role !== 'ADMIN') {
                notice.textContent = 'Quyền truy cập bị từ chối. Hãy đăng nhập bằng ADMIN trong AutoPost Pro.';
                return;
            }
            principalLabel.textContent = session.email || 'Tài khoản ADMIN';
            roleBadge.hidden = false;
            controller.setPrincipal(session);
            notice.hidden = true;
            controller.open();
        } catch (_error) {
            notice.textContent = 'Không thể xác minh phiên ADMIN trên Hyperix Server.';
        }
    }
    root.addEventListener('pywebviewready', initialize, {once:true});
    if (root.pywebview?.api?.central_accounts_status) initialize();
})(window);
