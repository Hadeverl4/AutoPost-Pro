// Public Beta update checks are always user-initiated: never auto-install.
document.addEventListener('DOMContentLoaded', async () => {
    const checkButton = document.getElementById('beta-update-check');
    const releaseLink = document.getElementById('beta-update-release');
    const updateStatus = document.getElementById('beta-update-status');
    if (!checkButton || !releaseLink || !updateStatus) return;

    function setStatus(message) {
        updateStatus.textContent = message;
        updateStatus.title = message;
        updateStatus.setAttribute('role','status');
        updateStatus.hidden = !message;
    }

    // A local-only status query, NOT a request to GitHub.
    try {
        const response = await fetch('/api/beta-update/status', {cache: 'no-store'});
        if (!response.ok) return;
        const data = await response.json();
        if (!data.enabled || !data.installed_version) return;
        checkButton.hidden = false;
        checkButton.textContent = 'Kiểm tra cập nhật';
        checkButton.title = `AutoPost Pro Beta ${data.installed_version}`;
    } catch (_) {
        return;
    }

    checkButton.addEventListener('click', async () => {
        checkButton.disabled = true;
        releaseLink.hidden = true;
        releaseLink.removeAttribute('href');
        setStatus('Đang kiểm tra bản cập nhật Beta...');
        try {
            const response = await fetch('/api/beta-update/check', {cache: 'no-store'});
            if (!response.ok) throw new Error('Cannot query update service.');
            const data = await response.json();
            if (data.check_failed) {
                setStatus(data.message || 'Không kiểm tra được bản cập nhật.');
            } else if (data.update_available && data.release_url) {
                setStatus(`Có bản mới: ${data.version}. Xem trang phát hành để tải an toàn.`);
                releaseLink.href = data.release_url;
                releaseLink.hidden = false;
            } else {
                setStatus(data.message || 'Bạn đang sử dụng phiên bản Beta mới nhất.');
            }
        } catch (_) {
            setStatus('Không thể kiểm tra bản cập nhật. Hãy thử lại sau.');
        } finally {
            checkButton.disabled = false;
        }
    });
});
