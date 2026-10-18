document.addEventListener('DOMContentLoaded', () => {
    const vi = window.AutoPostVi;
    const themeToggle = document.getElementById('theme-toggle');
    const themeIcon = document.getElementById('theme-icon');

    function applyTheme(theme) {
        const selectedTheme = theme === 'light' ? 'light' : 'dark';
        document.documentElement.dataset.theme = selectedTheme;
        themeIcon.textContent = selectedTheme === 'dark' ? '☀' : '☾';
        themeToggle.setAttribute(
            'aria-label',
            selectedTheme === 'dark' ? 'Chuyển sang giao diện sáng' : 'Chuyển sang giao diện tối'
        );
        localStorage.setItem('autopostTheme', selectedTheme);
    }

    const savedTheme = localStorage.getItem('autopostTheme');
    const preferredTheme = window.matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark';
    applyTheme(savedTheme || preferredTheme);

    themeToggle.addEventListener('click', () => {
        applyTheme(document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark');
    });

    const settingsToggle = document.getElementById('settings-toggle');
    const shutdownToggle = document.getElementById('shutdown-toggle');
    const settingsOverlay = document.getElementById('settings-overlay');
    const settingsClose = document.getElementById('settings-close');
    const runtimeStamp = document.getElementById('runtime-stamp');
    async function loadRuntimeInfo(options = {}) {
        if (!runtimeStamp) return;
        const { silentPending = false } = options;
        if (!silentPending) {
            runtimeStamp.textContent = 'Trạng thái ứng dụng: đang kết nối máy chủ...';
        }

        const controller = new AbortController();
        const timeoutId = setTimeout(() => controller.abort(), 2500);
        try {
            const res = await fetch(`/api/runtime-info?_=${Date.now()}`, {
                signal: controller.signal,
                cache: 'no-store',
            });
            clearTimeout(timeoutId);
            const data = await res.json();
            if (!data.success) throw new Error('Không lấy được thông tin phiên chạy.');
            runtimeStamp.textContent =
                `Ứng dụng đang hoạt động · phiên bản ${data.app_version} | Mã tiến trình ${data.pid} | ${data.runtime_started_at} | ${data.runtime_token}`;
            console.info('[AutoPost Runtime]', data);
        } catch (error) {
            clearTimeout(timeoutId);
            console.error('Không tải được runtime info:', error);
            const reason = error?.name === 'AbortError'
                ? 'backend phản hồi quá chậm'
                : 'không kết nối được backend';
            runtimeStamp.textContent =
                `Ứng dụng gặp lỗi: ${reason}. Hãy tải lại trang hoặc khởi động lại ứng dụng.`;
        }
    }

    loadRuntimeInfo();

    const accountLoginLink = document.getElementById('account-login-link');
    const accountPortalLink = document.getElementById('account-portal-link');
    const accountUserChip = document.getElementById('account-user-chip');
    const accountLogout = document.getElementById('account-logout');
    const publishingHealthPanel = document.getElementById('publishing-health-panel');
    const refreshPublishingHealthButton = document.getElementById('btn-refresh-publishing-health');
    const publishingHealthMessage = document.getElementById('publishing-health-message');
    const persistentAccountCount = document.getElementById('persistent-account-count');
    const persistentScheduleCount = document.getElementById('persistent-schedule-count');
    const persistentTaskCount = document.getElementById('persistent-task-count');
    const persistentAttentionCard = document.getElementById('persistent-attention-card');
    const persistentAttentionCount = document.getElementById('persistent-attention-count');
    const persistentRuntimeState = document.getElementById('persistent-runtime-state');
    const publishingAttentionList = document.getElementById('publishing-attention-list');
    const platformHealthList = document.getElementById('platform-health-list');
    const scheduleStatusList = document.getElementById('schedule-status-list');
    const publishTaskStatusList = document.getElementById('publish-task-status-list');
    const publishingScheduleCalendar = document.getElementById('publishing-schedule-calendar');
    const monitoringTerminalPublishedRatio = document.getElementById('monitoring-terminal-published-ratio');
    const monitoringInterventionCount = document.getElementById('monitoring-intervention-count');
    const monitoringRetryingCount = document.getElementById('monitoring-retrying-count');
    const monitoringAttemptErrorCount = document.getElementById('monitoring-attempt-error-count');
    const monitorPlatformFilter = document.getElementById('monitor-platform-filter');
    const monitorTaskStatusFilter = document.getElementById('monitor-task-status-filter');
    const monitorErrorCategoryFilter = document.getElementById('monitor-error-category-filter');
    const monitorScheduleStatusFilter = document.getElementById('monitor-schedule-status-filter');
    const monitorCalendarMonth = document.getElementById('monitor-calendar-month');
    const clearMonitoringFiltersButton = document.getElementById('btn-clear-monitoring-filters');
    const monitoringFilterSummary = document.getElementById('monitoring-filter-summary');
    let currentPublishingUser = null;
    let currentPublishingRuntime = null;
    let currentPublishingMonitoring = null;
    let persistentPublishingTimer = null;
    let persistentPublishingLoadSequence = 0;

    function portalForRole(role) {
        switch (String(role || '').toUpperCase()) {
            case 'ADMIN': return { href: '/admin', label: 'Quản trị' };
            case 'SUPPORT': return { href: '/staff/support', label: 'CSKH' };
            case 'TECHNICIAN': return { href: '/staff/technical', label: 'Kỹ thuật' };
            case 'USER': return { href: '/support', label: 'Hỗ trợ' };
            default: return { href: '/', label: 'Tài khoản' };
        }
    }

    function hasPermission(user, permission) {
        return Array.isArray(user?.permissions) && user.permissions.includes(permission);
    }

    function setPersistentPanelVisible(visible) {
        if (!publishingHealthPanel) return;
        publishingHealthPanel.hidden = !visible;
        if (!visible) {
            currentPublishingRuntime = null;
            currentPublishingMonitoring = null;
        }
        if (!visible && persistentPublishingTimer) {
            clearInterval(persistentPublishingTimer);
            persistentPublishingTimer = null;
        }
    }

    function createStateChip(statusValue) {
        const status = String(statusValue || 'UNKNOWN').toUpperCase();
        const chip = document.createElement('span');
        chip.className = 'persistent-state-chip';
        chip.textContent = vi.label(status);
        chip.title = status;
        if (['FAILED', 'AUTH_REQUIRED', 'USER_ACTION_REQUIRED', 'BLOCKED', 'DISABLED'].includes(status)) {
            chip.classList.add('is-danger');
        } else if (['PROCESSING', 'RETRYING', 'SCHEDULED', 'ESCALATED', 'VERIFYING'].includes(status)) {
            chip.classList.add('is-warning');
        }
        return chip;
    }

    function createPersistentEmpty(message) {
        const empty = document.createElement('p');
        empty.className = 'persistent-empty';
        empty.textContent = message;
        return empty;
    }

    function formatPersistentDate(value) {
        if (!value) return '—';
        const date = new Date(value);
        if (Number.isNaN(date.getTime())) return String(value);
        return date.toLocaleString('vi-VN');
    }

    function currentMonitoringFilters() {
        return {
            platform: monitorPlatformFilter?.value || '',
            taskStatus: monitorTaskStatusFilter?.value || '',
            failureCategory: monitorErrorCategoryFilter?.value || '',
            scheduleStatus: monitorScheduleStatusFilter?.value || '',
            calendarMonth: monitorCalendarMonth?.value || '',
        };
    }

    function monitoringMonthRange(monthValue) {
        if (!monthValue || !/^\d{4}-\d{2}$/.test(monthValue)) {
            return { from: null, to: null };
        }
        const [yearValue, monthNumber] = monthValue.split('-').map(Number);
        const from = new Date(yearValue, monthNumber - 1, 1, 0, 0, 0, 0);
        const to = new Date(yearValue, monthNumber, 1, 0, 0, 0, 0);
        return {
            from: from.toISOString(),
            to: to.toISOString(),
        };
    }

    function buildPersistentMonitoringUrls() {
        const filters = currentMonitoringFilters();
        const taskParams = new URLSearchParams({ limit: '100' });
        const scheduleParams = new URLSearchParams({ limit: '100' });
        if (filters.platform) {
            taskParams.set('platform', filters.platform);
            scheduleParams.set('platform', filters.platform);
        }
        if (filters.taskStatus) taskParams.set('status', filters.taskStatus);
        if (filters.failureCategory) taskParams.set('failure_category', filters.failureCategory);
        if (filters.scheduleStatus) scheduleParams.set('status', filters.scheduleStatus);
        const monthRange = monitoringMonthRange(filters.calendarMonth);
        if (monthRange.from) scheduleParams.set('scheduled_from', monthRange.from);
        if (monthRange.to) scheduleParams.set('scheduled_to', monthRange.to);
        return {
            taskUrl: '/api/publish-tasks?' + taskParams.toString(),
            scheduleUrl: '/api/publish-schedules?' + scheduleParams.toString(),
        };
    }

    function syncMonitoringSelect(select, values) {
        if (!select) return;
        const previous = select.value;
        const normalizedValues = Array.from(
            new Set((values || []).filter(Boolean).map(value => String(value)))
        ).sort((a, b) => a.localeCompare(b));
        select.replaceChildren();
        const all = document.createElement('option');
        all.value = '';
        all.textContent = 'Tất cả';
        select.appendChild(all);
        normalizedValues.forEach(value => {
            const option = document.createElement('option');
            option.value = value;
            option.textContent = select === monitorErrorCategoryFilter
                ? vi.failureCategory(value) : vi.label(value);
            select.appendChild(option);
        });
        if (previous && normalizedValues.includes(previous)) {
            select.value = previous;
        }
    }

    function renderPublishingMonitoringMetrics(snapshot) {
        currentPublishingMonitoring = snapshot || null;
        const tasks = snapshot?.tasks || {};
        const attempts = snapshot?.attempts || {};
        const ratio = tasks.terminal_published_ratio;
        if (monitoringTerminalPublishedRatio) {
            monitoringTerminalPublishedRatio.textContent = ratio === null || ratio === undefined
                ? '—'
                : (Number(ratio) * 100).toFixed(1) + '% (' + (tasks.published_count || 0) + '/' + (tasks.terminal_count || 0) + ')';
        }
        if (monitoringInterventionCount) {
            monitoringInterventionCount.textContent = String(tasks.intervention_count || 0);
        }
        if (monitoringRetryingCount) {
            monitoringRetryingCount.textContent = String(tasks.retrying_count || 0);
        }
        if (monitoringAttemptErrorCount) {
            monitoringAttemptErrorCount.textContent = String(attempts.with_errors || 0) + '/' + String(attempts.total || 0);
        }
        const available = snapshot?.available_filters || {};
        syncMonitoringSelect(monitorPlatformFilter, available.platforms);
        syncMonitoringSelect(monitorTaskStatusFilter, available.task_statuses);
        syncMonitoringSelect(monitorErrorCategoryFilter, available.failure_categories);
        syncMonitoringSelect(monitorScheduleStatusFilter, available.schedule_statuses);
    }

    function renderMonitoringFilterSummary(schedules, tasks) {
        if (!monitoringFilterSummary) return;
        const filters = currentMonitoringFilters();
        const active = [
            filters.platform ? 'Nền tảng: ' + filters.platform : null,
            filters.taskStatus ? 'Trạng thái tác vụ: ' + vi.label(filters.taskStatus) : null,
            filters.failureCategory ? 'Nhóm lỗi: ' + vi.failureCategory(filters.failureCategory) : null,
            filters.scheduleStatus ? 'Trạng thái lịch: ' + vi.label(filters.scheduleStatus) : null,
            filters.calendarMonth ? 'Tháng: ' + filters.calendarMonth : null,
        ].filter(Boolean);
        monitoringFilterSummary.textContent = active.length
            ? 'Bộ lọc: ' + active.join(' · ') + ' · ' + tasks.length + ' tác vụ · ' + schedules.length + ' lịch đăng đang hiển thị.'
            : tasks.length + ' tác vụ · ' + schedules.length + ' lịch đăng gần nhất; thống kê phía trên thuộc tài khoản đang đăng nhập.';
    }

    function formatEvidenceValue(value) {
        if (value === null || value === undefined) return '—';
        if (typeof value === 'string') return value;
        if (typeof value === 'number' || typeof value === 'boolean') return String(value);
        try {
            const serialized = JSON.stringify(value);
            return serialized.length > 420
                ? serialized.slice(0, 417) + '...'
                : serialized;
        } catch {
            return String(value);
        }
    }

    function createAttemptHistoryDetails(task) {
        const attempts = Array.isArray(task?.attempts) ? task.attempts : [];
        const details = document.createElement('details');
        details.className = 'persistent-attempt-details';
        const summary = document.createElement('summary');
        summary.textContent = 'Lịch sử thực hiện và bằng chứng (' + attempts.length + ')';
        details.appendChild(summary);

        const body = document.createElement('div');
        body.className = 'persistent-attempt-history';
        if (!attempts.length) {
            body.appendChild(createPersistentEmpty('Tác vụ chưa có lần thực hiện nào.'));
        }
        attempts.forEach(attempt => {
            const card = document.createElement('article');
            card.className = 'persistent-attempt-card';
            const header = document.createElement('div');
            header.className = 'persistent-attempt-header';
            const title = document.createElement('strong');
            title.textContent = 'Lần thực hiện #' + (attempt.attempt_number || '?');
            header.append(title, createStateChip(attempt.status));

            const meta = document.createElement('div');
            meta.className = 'persistent-attempt-meta';
            [
                'Chế độ: ' + vi.label(attempt.publishing_mode || '—'),
                'Bắt đầu: ' + formatPersistentDate(attempt.started_at),
                'Kết thúc: ' + formatPersistentDate(attempt.finished_at),
                attempt.error_code ? 'Mã lỗi: ' + attempt.error_code : null,
                attempt.error_message ? 'Lỗi: ' + vi.message(attempt.error_message) : null,
            ].filter(Boolean).forEach(value => {
                const row = document.createElement('span');
                row.textContent = value;
                meta.appendChild(row);
            });

            const evidenceEntries = Object.entries(attempt.evidence || {})
                .sort(([left], [right]) => left.localeCompare(right));
            if (evidenceEntries.length) {
                const evidence = document.createElement('dl');
                evidence.className = 'persistent-evidence-grid';
                evidenceEntries.forEach(([key, value]) => {
                    const term = document.createElement('dt');
                    const description = document.createElement('dd');
                    term.textContent = vi.field(key);
                    term.title = key;
                    description.textContent = key === 'failure_category'
                        ? vi.failureCategory(value)
                        : ['publishing_mode', 'readiness'].includes(key)
                            ? vi.label(value) : formatEvidenceValue(value);
                    evidence.append(term, description);
                });
                card.append(header, meta, evidence);
            } else {
                card.append(header, meta);
            }
            body.appendChild(card);
        });

        if (task?.result) {
            const resultCard = document.createElement('article');
            resultCard.className = 'persistent-attempt-card persistent-result-card';
            const title = document.createElement('strong');
            title.textContent = 'Kết quả xuất bản';
            const meta = document.createElement('div');
            meta.className = 'persistent-attempt-meta';
            [
                'Trạng thái: ' + vi.label(task.result.status || '—'),
                'Đã xuất bản: ' + formatPersistentDate(task.result.published_at),
                'Đã xác minh: ' + formatPersistentDate(task.result.verified_at),
                task.result.external_post_id ? 'Mã bài đăng trên nền tảng: ' + task.result.external_post_id : null,
            ].filter(Boolean).forEach(value => {
                const row = document.createElement('span');
                row.textContent = value;
                meta.appendChild(row);
            });
            resultCard.append(title, meta);
            body.appendChild(resultCard);
        }

        details.appendChild(body);
        return details;
    }

    function renderScheduleCalendar(schedules) {
        if (!publishingScheduleCalendar) return;
        publishingScheduleCalendar.replaceChildren();
        if (!schedules.length) {
            publishingScheduleCalendar.appendChild(
                createPersistentEmpty('Không có lịch đăng trong khoảng thời gian hiện tại.')
            );
            return;
        }
        const grouped = new Map();
        [...schedules]
            .sort((left, right) => new Date(left.scheduled_for) - new Date(right.scheduled_for))
            .forEach(schedule => {
                const date = new Date(schedule.scheduled_for);
                const key = Number.isNaN(date.getTime())
                    ? 'unknown'
                    : date.getFullYear() + '-' + String(date.getMonth() + 1).padStart(2, '0') + '-' + String(date.getDate()).padStart(2, '0');
                if (!grouped.has(key)) grouped.set(key, []);
                grouped.get(key).push(schedule);
            });

        grouped.forEach((daySchedules, key) => {
            const day = document.createElement('article');
            day.className = 'persistent-calendar-day';
            const header = document.createElement('div');
            header.className = 'persistent-calendar-day-header';
            const dateLabel = document.createElement('strong');
            const firstDate = new Date(daySchedules[0].scheduled_for);
            dateLabel.textContent = key === 'unknown'
                ? 'Không xác định ngày'
                : firstDate.toLocaleDateString('vi-VN', {
                    weekday: 'short',
                    day: '2-digit',
                    month: '2-digit',
                    year: 'numeric',
                });
            const count = document.createElement('span');
            count.textContent = daySchedules.length + ' lịch đăng';
            header.append(dateLabel, count);
            day.appendChild(header);

            daySchedules.forEach(schedule => {
                const entry = document.createElement('div');
                entry.className = 'persistent-calendar-entry';
                const time = document.createElement('strong');
                const scheduleDate = new Date(schedule.scheduled_for);
                time.textContent = Number.isNaN(scheduleDate.getTime())
                    ? '—'
                    : scheduleDate.toLocaleTimeString('vi-VN', {
                        hour: '2-digit',
                        minute: '2-digit',
                    });
                const detail = document.createElement('span');
                const platforms = (schedule.targets || [])
                    .map(target => target.platform)
                    .filter(Boolean);
                detail.textContent = platforms.length
                    ? platforms.join(' · ')
                    : 'Lịch đăng ' + String(schedule.id || '').slice(0, 8);
                entry.append(time, detail, createStateChip(schedule.status));
                day.appendChild(entry);
            });
            publishingScheduleCalendar.appendChild(day);
        });
    }

    async function fetchPersistentJson(url, options = {}) {
        const response = await fetch(url, {
            credentials: 'same-origin',
            cache: 'no-store',
            ...options,
        });
        const data = await response.json().catch(() => ({}));
        if (!response.ok || data.success === false) {
            throw new Error(data.detail || data.message || `HTTP ${response.status}`);
        }
        return data;
    }

    async function runPlatformHealthAction(account, action) {
        if (!currentPublishingUser || !hasPermission(currentPublishingUser, 'platform.manage')) return;
        if (
            ['resume', 'enable'].includes(action)
            && currentPublishingRuntime?.execution_enabled !== false
        ) {
            await showCustomAlert(
                'Khôi phục đang được khóa để bảo đảm an toàn',
                'Chỉ được tiếp tục hoặc bật lại khi đã xác nhận chức năng đăng bài đang TẮT. Trạng thái hiện tại đang bật hoặc chưa xác minh; thao tác bị khóa để tránh tự động đăng bài.'
            );
            return;
        }
        const labels = {
            disable: 'Tạm dừng tài khoản nền tảng này?',
            enable: 'Bật lại tài khoản nền tảng này?',
            resume: 'Khôi phục tài khoản và các tác vụ đang chờ của tài khoản này?',
        };
        const confirmed = await showCustomConfirm(
            'Tình trạng tài khoản mạng xã hội',
            labels[action] || 'Xác nhận thao tác tài khoản nền tảng?'
        );
        if (!confirmed) return;
        try {
            await fetchPersistentJson(`/api/platform-accounts/${account.id}/${action}`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    note: 'Thao tác quản lý tài khoản trên bảng điều khiển',
                    details: { source: 'publishing-health-ui' },
                }),
            });
            await loadPersistentPublishingStatus(currentPublishingUser, { silent: true });
        } catch (error) {
            await showCustomAlert('Không thể cập nhật tài khoản mạng xã hội', vi.message(error.message || String(error)));
        }
    }

    async function runLocalAccountProbe(account) {
        try {
            const data = await fetchPersistentJson(`/api/platform-accounts/${account.id}/probe`);
            const probe = data.probe || {};
            const message = [
                `Mức độ sẵn sàng: ${vi.label(probe.readiness || 'UNKNOWN')}`,
                probe.message || 'Không có ghi chú.',
                `Đã mở trình duyệt: ${probe.browser_opened ? 'có' : 'không'}`,
                `Đã truy cập mạng: ${probe.network_accessed ? 'có' : 'không'}`,
                `Đã xác minh đăng nhập thực tế: ${probe.login_verified ? 'có' : 'không'}`,
            ].join('\n');
            await showCustomAlert('Kiểm tra phiên đăng nhập trên máy', message);
            await loadPersistentPublishingStatus(currentPublishingUser, { silent: true });
        } catch (error) {
            await showCustomAlert('Không thể kiểm tra cục bộ', vi.message(error.message || String(error)));
        }
    }

    function latestTaskAttempt(task) {
        if (task?.latest_attempt) return task.latest_attempt;
        const attempts = Array.isArray(task?.attempts) ? task.attempts : [];
        return attempts.length ? attempts[attempts.length - 1] : null;
    }

    async function runTaskResumeAction(task) {
        if (!currentPublishingUser || !hasPermission(currentPublishingUser, 'publish.execute')) return;
        if (currentPublishingRuntime?.execution_enabled !== false) {
            await showCustomAlert(
                'Khôi phục đang được khóa để bảo đảm an toàn',
                'Chỉ được khôi phục tác vụ khi đã xác nhận chức năng đăng bài đang TẮT. Trạng thái hiện tại đang bật hoặc chưa xác minh; tác vụ không thể được khôi phục.'
            );
            return;
        }
        const confirmed = await showCustomConfirm(
            'Khôi phục tác vụ đăng bài',
            'Chỉ tiếp tục sau khi đã xử lý nguyên nhân gây lỗi. Thao tác này chuyển tác vụ về trạng thái Đang thử lại; bảng điều khiển không tự đăng bài.'
        );
        if (!confirmed) return;
        try {
            await fetchPersistentJson(`/api/publish-tasks/${task.id}/resume`, {
                method: 'POST',
            });
            await loadPersistentPublishingStatus(currentPublishingUser, { silent: true });
        } catch (error) {
            await showCustomAlert('Không thể khôi phục tác vụ', vi.message(error.message || String(error)));
        }
    }

    function interventionGuidance(type, item, account = null) {
        const status = String(item?.status || '').toUpperCase();
        if (type === 'account') {
            if (status === 'DISABLED') return 'Tài khoản đang tạm dừng. Chỉ bật lại khi bạn muốn tiếp tục hàng đợi.';
            if (status === 'AUTH_REQUIRED') return 'Đăng nhập hoặc xác minh lại tài khoản, sau đó khôi phục tài khoản trong bảng điều khiển.';
            if (status === 'USER_ACTION_REQUIRED') return 'Hoàn tất xác minh CAPTCHA, hai lớp hoặc kiểm tra thủ công trước khi khôi phục tài khoản.';
            if (status === 'BLOCKED') return 'Tài khoản bị khóa an toàn vì lỗi lặp lại. Hãy kiểm tra nguyên nhân trước khi tiếp tục.';
        }
        if (type === 'task') {
            const attempt = latestTaskAttempt(item) || {};
            const category = String(attempt.evidence?.failure_category || '').toUpperCase();
            if (status === 'FAILED' && category === 'SELECTOR_OR_UI_CONTRACT') {
                return 'Tác vụ đã kết thúc do thay đổi thành phần giao diện. Cần sửa bộ chọn hoặc bộ kết nối rồi tạo lịch mới; không tự khôi phục.';
            }
            if (status === 'FAILED') {
                return 'Tác vụ đã kết thúc. Hãy xử lý nguyên nhân và tạo tác vụ hoặc lịch mới thay vì tự động thử lại.';
            }
            if (status === 'RETRYING') {
                return `Tác vụ dự kiến thử lại lúc ${formatPersistentDate(item.next_attempt_at)}. Theo dõi lỗi lặp lại và cảnh báo khóa an toàn; không tự ép chạy sớm.`;
            }
            if (['AUTH_REQUIRED', 'USER_ACTION_REQUIRED'].includes(status)) {
                const accountStatus = String(account?.status || item.platform_account_status || '').toUpperCase();
                if (accountStatus === 'ACTIVE') {
                    return 'Tài khoản nền tảng đang hoạt động. Sau khi hoàn tất thao tác thủ công, bạn có thể tiếp tục riêng tác vụ này.';
                }
                return 'Tài khoản nền tảng đang chặn tác vụ. Hãy xử lý đăng nhập hoặc xác minh trước, sau đó khôi phục các tác vụ liên quan.';
            }
        }
        if (type === 'schedule') {
            if (status === 'BLOCKED') return 'Một hoặc nhiều tài khoản đích đang không hoạt động. Khôi phục chúng để lịch có thể tiếp tục.';
            if (status === 'FAILED') return 'Lịch đăng thất bại. Kiểm tra các tác vụ và tài khoản đích trước khi tạo lịch mới.';
        }
        return 'Kiểm tra bằng chứng và trạng thái đã lưu trước khi thực hiện bước tiếp theo.';
    }

    function collectPublishingAttention(accounts, schedules, tasks) {
        const items = [];
        accounts.forEach(account => {
            const status = String(account.status || '').toUpperCase();
            if (['AUTH_REQUIRED', 'USER_ACTION_REQUIRED', 'BLOCKED', 'DISABLED'].includes(status)) {
                items.push({ type: 'account', status, item: account });
            }
        });
        tasks.forEach(task => {
            const status = String(task.status || '').toUpperCase();
            if (['AUTH_REQUIRED', 'USER_ACTION_REQUIRED', 'RETRYING', 'FAILED'].includes(status)) {
                items.push({ type: 'task', status, item: task });
            }
        });
        schedules.forEach(schedule => {
            const status = String(schedule.status || '').toUpperCase();
            if (['BLOCKED', 'FAILED'].includes(status)) {
                items.push({ type: 'schedule', status, item: schedule });
            }
        });
        return items;
    }

    function renderPublishingAttention(accounts, schedules, tasks, user) {
        if (!publishingAttentionList) return 0;
        publishingAttentionList.replaceChildren();
        const attention = collectPublishingAttention(accounts, schedules, tasks);
        if (!attention.length) {
            publishingAttentionList.appendChild(
                createPersistentEmpty('Không có trạng thái nào đang yêu cầu can thiệp thủ công.')
            );
            return 0;
        }

        const accountMap = new Map(accounts.map(account => [String(account.id), account]));
        const canManage = hasPermission(user, 'platform.manage');
        const canExecute = hasPermission(user, 'publish.execute');

        attention.forEach(entry => {
            const item = entry.item;
            const card = document.createElement('article');
            card.className = 'publishing-attention-item';

            const header = document.createElement('div');
            header.className = 'persistent-card-header';
            const title = document.createElement('div');
            title.className = 'persistent-card-title';
            const strong = document.createElement('strong');
            const subtitle = document.createElement('span');
            let account = null;

            if (entry.type === 'account') {
                strong.textContent = item.display_name || item.platform || 'Tài khoản nền tảng';
                subtitle.textContent = `TÀI KHOẢN · ${item.platform || 'nền tảng'} · ${vi.label(item.publishing_mode || 'UNKNOWN')}`;
                account = item;
            } else if (entry.type === 'task') {
                strong.textContent = `Tác vụ ${String(item.id || '').slice(0, 8)}`;
                subtitle.textContent = `TÁC VỤ · ${item.platform || 'nền tảng'} · ${vi.label(item.publishing_mode || 'UNKNOWN')}`;
                account = accountMap.get(String(item.platform_account_id || '')) || null;
            } else {
                strong.textContent = `Lịch đăng ${String(item.id || '').slice(0, 8)}`;
                subtitle.textContent = `LỊCH ĐĂNG · ${formatPersistentDate(item.scheduled_for)}`;
            }
            title.append(strong, subtitle);
            header.append(title, createStateChip(entry.status));

            const meta = document.createElement('div');
            meta.className = 'persistent-meta';
            const metaRows = [];
            if (entry.type === 'account') {
                if (item.health_reason) metaRows.push(`Lý do khóa an toàn: ${vi.message(item.health_reason)}`);
                metaRows.push(`Số lần lỗi liên tiếp: ${item.consecutive_failures || 0}`);
            } else if (entry.type === 'task') {
                const attempt = latestTaskAttempt(item) || {};
                const evidence = attempt.evidence || {};
                metaRows.push(`Tài khoản: ${vi.label(item.platform_account_status || account?.status || 'UNKNOWN')}`);
                if (attempt.error_code) metaRows.push(`Mã lỗi: ${attempt.error_code}`);
                if (evidence.failure_category) metaRows.push(`Nhóm lỗi: ${vi.failureCategory(evidence.failure_category)}`);
                if (item.last_error || attempt.error_message) metaRows.push(`Lỗi: ${vi.message(item.last_error || attempt.error_message)}`);
            } else {
                const blockedTargets = (item.targets || [])
                    .filter(target => String(target.account_status || '').toUpperCase() !== 'ACTIVE')
                    .map(target => `${target.platform || 'nền tảng'}: ${vi.label(target.account_status || 'UNKNOWN')}`);
                if (blockedTargets.length) metaRows.push(`Đích đăng: ${blockedTargets.join(' · ')}`);
                metaRows.push(`Tác vụ: ${(item.publish_tasks || []).length}`);
            }
            metaRows.forEach(value => {
                const row = document.createElement('span');
                row.textContent = value;
                meta.appendChild(row);
            });

            const guidance = document.createElement('p');
            guidance.className = 'publishing-attention-guidance';
            guidance.textContent = interventionGuidance(entry.type, item, account);

            const actions = document.createElement('div');
            actions.className = 'persistent-card-actions';
            if (entry.type === 'account' && canManage) {
                const actionButton = document.createElement('button');
                actionButton.type = 'button';
                actionButton.className = 'btn primary';
                const action = entry.status === 'DISABLED' ? 'enable' : 'resume';
                actionButton.textContent = action === 'enable' ? 'Bật lại tài khoản' : 'Khôi phục tài khoản';
                actionButton.addEventListener('click', () => runPlatformHealthAction(item, action));
                actions.appendChild(actionButton);
            } else if (
                entry.type === 'task'
                && canExecute
                && ['AUTH_REQUIRED', 'USER_ACTION_REQUIRED'].includes(entry.status)
                && String(item.platform_account_status || account?.status || '').toUpperCase() === 'ACTIVE'
            ) {
                const taskButton = document.createElement('button');
                taskButton.type = 'button';
                taskButton.className = 'btn primary';
                taskButton.textContent = 'Khôi phục tác vụ';
                taskButton.addEventListener('click', () => runTaskResumeAction(item));
                actions.appendChild(taskButton);
            }

            card.append(header, meta, guidance);
            if (actions.childElementCount) card.appendChild(actions);
            publishingAttentionList.appendChild(card);
        });
        return attention.length;
    }

    function renderPlatformHealth(accounts, user) {
        if (!platformHealthList) return;
        platformHealthList.replaceChildren();
        if (!accounts.length) {
            platformHealthList.appendChild(createPersistentEmpty('Chưa có tài khoản mạng xã hội nào trong phạm vi tài khoản này.'));
            return;
        }

        const canManage = hasPermission(user, 'platform.manage');
        accounts.forEach(account => {
            const card = document.createElement('article');
            card.className = 'platform-health-card';

            const header = document.createElement('div');
            header.className = 'persistent-card-header';
            const title = document.createElement('div');
            title.className = 'persistent-card-title';
            const name = document.createElement('strong');
            name.textContent = account.display_name || account.platform || 'Tài khoản nền tảng';
            const platform = document.createElement('span');
            platform.textContent = `${account.platform || 'chưa xác định'} · ${vi.label(account.publishing_mode || 'ASSISTED')}`;
            title.append(name, platform);
            header.append(title, createStateChip(account.status));

            const probe = account.local_probe || {};
            const meta = document.createElement('div');
            meta.className = 'persistent-meta';
            const rows = [
                `Sẵn sàng cục bộ: ${vi.label(probe.readiness || 'UNKNOWN')}`,
                `Đăng nhập thực tế: ${probe.login_verified ? 'đã xác minh' : 'chưa xác minh'}`,
                probe.profile_directory_present === undefined
                    ? null
                    : `Hồ sơ trình duyệt: ${probe.profile_directory_present ? 'có trên máy' : 'không tìm thấy'}`,
                account.health_reason ? `Cảnh báo khóa an toàn: ${vi.message(account.health_reason)}` : 'Không có lỗi khóa an toàn',
                `Kiểm tra gần nhất: ${formatPersistentDate(account.health_checked_at || probe.checked_at)}`,
            ].filter(Boolean);
            rows.forEach(value => {
                const row = document.createElement('span');
                row.textContent = value;
                meta.appendChild(row);
            });

            const actions = document.createElement('div');
            actions.className = 'persistent-card-actions';
            const probeButton = document.createElement('button');
            probeButton.type = 'button';
            probeButton.className = 'btn secondary';
            probeButton.textContent = 'Kiểm tra cục bộ';
            probeButton.addEventListener('click', () => runLocalAccountProbe(account));
            actions.appendChild(probeButton);

            if (canManage) {
                const status = String(account.status || '').toUpperCase();
                const actionButton = document.createElement('button');
                actionButton.type = 'button';
                actionButton.className = status === 'ACTIVE' ? 'btn danger' : 'btn primary';
                if (status === 'DISABLED') {
                    actionButton.textContent = 'Bật lại';
                    actionButton.addEventListener('click', () => runPlatformHealthAction(account, 'enable'));
                } else if (['AUTH_REQUIRED', 'USER_ACTION_REQUIRED', 'BLOCKED'].includes(status)) {
                    actionButton.textContent = 'Khôi phục';
                    actionButton.addEventListener('click', () => runPlatformHealthAction(account, 'resume'));
                } else {
                    actionButton.textContent = 'Tạm dừng';
                    actionButton.addEventListener('click', () => runPlatformHealthAction(account, 'disable'));
                }
                actions.appendChild(actionButton);
            }

            card.append(header, meta, actions);
            platformHealthList.appendChild(card);
        });
    }

    function renderSchedules(schedules) {
        if (!scheduleStatusList) return;
        scheduleStatusList.replaceChildren();
        if (!schedules.length) {
            scheduleStatusList.appendChild(createPersistentEmpty('Chưa có lịch đăng nào được lưu trong phạm vi hiện tại.'));
            return;
        }
        schedules.forEach(schedule => {
            const item = document.createElement('div');
            item.className = 'persistent-list-item';
            const primary = document.createElement('div');
            primary.className = 'persistent-list-primary';
            const title = document.createElement('strong');
            const platforms = (schedule.targets || []).map(target => target.platform).filter(Boolean);
            title.textContent = platforms.length
                ? platforms.join(' · ')
                : `Lịch đăng ${String(schedule.id || '').slice(0, 8)}`;
            const meta = document.createElement('span');
            meta.textContent = `${formatPersistentDate(schedule.scheduled_for)} · ${(schedule.publish_tasks || []).length} tác vụ`;
            primary.append(title, meta);
            item.append(primary, createStateChip(schedule.status));
            scheduleStatusList.appendChild(item);
        });
    }

    function renderPublishTasks(tasks) {
        if (!publishTaskStatusList) return;
        publishTaskStatusList.replaceChildren();
        if (!tasks.length) {
            publishTaskStatusList.appendChild(createPersistentEmpty('Chưa có tác vụ xuất bản nào được lưu trong phạm vi hiện tại.'));
            return;
        }
        tasks.forEach(task => {
            const item = document.createElement('div');
            item.className = 'persistent-list-item';
            const primary = document.createElement('div');
            primary.className = 'persistent-list-primary';
            const title = document.createElement('strong');
            title.textContent = `${task.platform || 'nền tảng'} · ${vi.label(task.publishing_mode || 'UNKNOWN')}`;
            const meta = document.createElement('span');
            const latestAttempt = latestTaskAttempt(task) || {};
            const evidence = latestAttempt.evidence || {};
            const details = [
                `Số lần thử ${task.attempt_count || 0}/${task.max_attempts || 0}`,
                `Tài khoản: ${vi.label(task.platform_account_status || 'UNKNOWN')}`,
                evidence.failure_category ? `Nhóm lỗi: ${vi.failureCategory(evidence.failure_category)}` : null,
                latestAttempt.error_code ? `Mã lỗi: ${latestAttempt.error_code}` : null,
                formatPersistentDate(task.updated_at),
                vi.message(task.last_error || latestAttempt.error_message || '') || null,
            ].filter(Boolean);
            meta.textContent = details.join(' · ');
            primary.append(title, meta);
            item.append(
                primary,
                createStateChip(task.status),
                createAttemptHistoryDetails(task)
            );
            publishTaskStatusList.appendChild(item);
        });
    }

    async function loadPersistentPublishingStatus(user, options = {}) {
        if (!publishingHealthPanel || !user || !hasPermission(user, 'publish.read')) {
            setPersistentPanelVisible(false);
            return;
        }
        currentPublishingUser = user;
        setPersistentPanelVisible(true);
        currentPublishingRuntime = null;
        const loadSequence = ++persistentPublishingLoadSequence;
        const { silent = false } = options;
        if (!silent && publishingHealthMessage) {
            publishingHealthMessage.classList.remove('is-error');
            publishingHealthMessage.textContent = 'Đang đọc trạng thái đã lưu từ cơ sở dữ liệu...';
        }
        if (refreshPublishingHealthButton) refreshPublishingHealthButton.disabled = true;
        try {
            const urls = buildPersistentMonitoringUrls();
            const [healthData, scheduleData, taskData, runtimeData, monitoringData] = await Promise.all([
                fetchPersistentJson('/api/platform-accounts/health'),
                fetchPersistentJson(urls.scheduleUrl),
                fetchPersistentJson(urls.taskUrl),
                fetchPersistentJson('/api/publishing-runtime'),
                fetchPersistentJson('/api/publishing-monitoring'),
            ]);
            if (loadSequence !== persistentPublishingLoadSequence) return;
            const accounts = healthData.items || [];
            const schedules = scheduleData.items || [];
            const tasks = taskData.items || [];
            currentPublishingRuntime = runtimeData;
            renderPublishingMonitoringMetrics(monitoringData);
            if (persistentAccountCount) {
                persistentAccountCount.textContent = String(monitoringData.accounts?.total || 0);
            }
            if (persistentScheduleCount) {
                persistentScheduleCount.textContent = String(monitoringData.schedules?.total || 0);
            }
            if (persistentTaskCount) {
                persistentTaskCount.textContent = String(monitoringData.tasks?.total || 0);
            }
            renderPublishingAttention(accounts, schedules, tasks, user);
            const attentionCount = Number(monitoringData.attention_total || 0);
            if (persistentAttentionCount) persistentAttentionCount.textContent = String(attentionCount);
            if (persistentAttentionCard) {
                persistentAttentionCard.classList.toggle('is-alert', attentionCount > 0);
            }
            if (persistentRuntimeState) {
                const running = runtimeData.running ? 'ĐANG CHẠY' : 'ĐÃ DỪNG';
                const execution = runtimeData.execution_enabled ? 'CHO PHÉP ĐĂNG' : 'TẮT ĐĂNG BÀI';
                persistentRuntimeState.textContent = `${running} · ${execution}`;
            }
            renderPlatformHealth(accounts, user);
            renderSchedules(schedules);
            renderPublishTasks(tasks);
            renderScheduleCalendar(schedules);
            renderMonitoringFilterSummary(schedules, tasks);
            if (publishingHealthMessage) {
                publishingHealthMessage.classList.remove('is-error');
                publishingHealthMessage.textContent = `Cập nhật lúc ${new Date().toLocaleTimeString('vi-VN')} · dữ liệu chỉ thuộc tài khoản đang đăng nhập.`;
            }
        } catch (error) {
            if (loadSequence !== persistentPublishingLoadSequence) return;
            console.warn('Không tải được persistent publishing status:', error);
            currentPublishingRuntime = null;
            currentPublishingMonitoring = null;
            if (publishingHealthMessage) {
                publishingHealthMessage.classList.add('is-error');
                publishingHealthMessage.textContent = `Không đọc được trạng thái đã lưu: ${vi.message(error.message || error)}`;
            }
        } finally {
            if (loadSequence === persistentPublishingLoadSequence && refreshPublishingHealthButton) {
                refreshPublishingHealthButton.disabled = false;
            }
        }
    }

    function startPersistentPublishingRefresh(user) {
        if (persistentPublishingTimer) clearInterval(persistentPublishingTimer);
        persistentPublishingTimer = setInterval(() => {
            if (!document.hidden && currentPublishingUser) {
                loadPersistentPublishingStatus(currentPublishingUser, { silent: true });
            }
        }, 10000);
    }

    refreshPublishingHealthButton?.addEventListener('click', () => {
        if (currentPublishingUser) loadPersistentPublishingStatus(currentPublishingUser);
    });

    [
        monitorPlatformFilter,
        monitorTaskStatusFilter,
        monitorErrorCategoryFilter,
        monitorScheduleStatusFilter,
        monitorCalendarMonth,
    ].filter(Boolean).forEach(control => {
        control.addEventListener('change', () => {
            if (currentPublishingUser) {
                loadPersistentPublishingStatus(currentPublishingUser, { silent: true });
            }
        });
    });

    clearMonitoringFiltersButton?.addEventListener('click', () => {
        [
            monitorPlatformFilter,
            monitorTaskStatusFilter,
            monitorErrorCategoryFilter,
            monitorScheduleStatusFilter,
            monitorCalendarMonth,
        ].filter(Boolean).forEach(control => {
            control.value = '';
        });
        if (currentPublishingUser) {
            loadPersistentPublishingStatus(currentPublishingUser, { silent: true });
        }
    });

    async function loadAccountSession() {
        try {
            const response = await fetch('/api/auth/session', {
                credentials: 'same-origin',
                cache: 'no-store',
            });
            const data = await response.json().catch(() => ({}));
            if (!response.ok || !data.authenticated || !data.user) {
                currentPublishingUser = null;
                setPersistentPanelVisible(false);
                accountLoginLink.hidden = false;
                accountPortalLink.hidden = true;
                accountUserChip.hidden = true;
                accountLogout.hidden = true;
                return;
            }

            const target = portalForRole(data.user.role);
            accountLoginLink.hidden = true;
            accountPortalLink.hidden = false;
            accountPortalLink.href = target.href;
            accountPortalLink.textContent = target.label;
            accountUserChip.hidden = false;
            accountUserChip.textContent = data.user.full_name || data.user.email;
            accountUserChip.title = `${data.user.email} · ${vi.label(data.user.role)}`;
            accountLogout.hidden = false;
            if (hasPermission(data.user, 'publish.read')) {
                await loadPersistentPublishingStatus(data.user);
                startPersistentPublishingRefresh(data.user);
            } else {
                currentPublishingUser = null;
                setPersistentPanelVisible(false);
            }
        } catch (error) {
            console.warn('Không đọc được trạng thái tài khoản; giữ Guest UI:', error);
            currentPublishingUser = null;
            setPersistentPanelVisible(false);
            accountLoginLink.hidden = false;
            accountPortalLink.hidden = true;
            accountUserChip.hidden = true;
            accountLogout.hidden = true;
        }
    }

    accountLogout?.addEventListener('click', async () => {
        try {
            await fetch('/api/auth/logout', {
                method: 'POST',
                credentials: 'same-origin',
            });
        } finally {
            window.location.reload();
        }
    });

    loadAccountSession();

    function attemptCloseToolWindow() {
        if (runtimeStamp) {
            runtimeStamp.textContent = 'Máy chủ đã dừng, đang đóng giao diện...';
        }

        setTimeout(() => {
            try {
                window.open('', '_self');
                window.close();
            } catch (error) {
                console.warn('window.close bị chặn:', error);
            }
        }, 150);

        setTimeout(() => {
            try {
                document.body.innerHTML = `
                    <div style="min-height:100vh;display:grid;place-items:center;background:#05070b;color:#d7dde7;font-family:Inter,system-ui,sans-serif;padding:24px;">
                        <div style="max-width:520px;text-align:center;line-height:1.6;">
                            <h1 style="margin:0 0 12px;font-size:1.4rem;">AutoPost Pro đã tắt</h1>
                            <p style="margin:0;color:#98a2b3;">Phiên giao diện này đã được đóng khỏi backend. Bạn có thể đóng tab này hoặc mở lại tool khi cần.</p>
                        </div>
                    </div>
                `;
            } catch (error) {
                console.warn('Không thay được giao diện sau khi tắt tool:', error);
            }
        }, 1200);

        setTimeout(() => {
            try {
                window.location.replace('about:blank');
            } catch (error) {
                console.warn('Không chuyển được sang about:blank:', error);
            }
        }, 1800);
    }

    shutdownToggle?.addEventListener('click', async () => {
        let statusLabel = 'idle';
        try {
            const statusRes = await fetch('/api/batch-status');
            const statusData = await statusRes.json();
            statusLabel = statusData.status || 'idle';
        } catch (error) {
            console.warn('Không đọc được batch status trước khi tắt tool:', error);
        }

        const message = [
            'Phiên AutoPost Pro hiện tại sẽ được tắt hoàn toàn.',
            'Backend local sẽ dừng, giao diện này sẽ mất kết nối cho đến khi bạn mở tool lại.',
            statusLabel === 'running' || statusLabel === 'stopping'
                ? 'Có tiến trình đang chạy, hệ thống sẽ gửi tín hiệu dừng rồi tắt tool.'
                : 'Hiện không có batch đang chạy.',
            '',
            'Xác nhận tắt tool?'
        ].join('\n');

        const confirmed = await showCustomConfirm('Tắt AutoPost Pro', message);
        if (!confirmed) return;

        shutdownToggle.disabled = true;
        shutdownToggle.style.opacity = '0.65';
        if (runtimeStamp) {
            runtimeStamp.textContent = 'Đang tắt ứng dụng theo yêu cầu...';
        }

        // Native Beta: close only the owning WebView2 window through its
        // one-method JS bridge. Never relax the read-only HTTP API firewall.
        if (typeof window.pywebview?.api?.request_close === 'function') {
            try {
                const result = await window.pywebview.api.request_close();
                if (!result?.success) {
                    throw new Error('Native window is not available');
                }
            } catch (error) {
                console.warn('Không thể đóng cửa sổ Native:', error);
                shutdownToggle.disabled = false;
                shutdownToggle.style.opacity = '';
                if (runtimeStamp) {
                    runtimeStamp.textContent = 'Chưa thể tắt ứng dụng. Hãy dùng nút X trên titlebar.';
                }
            }
            return;
        }

        try {
            const res = await fetch('/api/shutdown-app', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' }
            });
            const data = await res.json();
            if (!res.ok || data?.success !== true) {
                shutdownToggle.disabled = false;
                shutdownToggle.style.opacity = '';
                if (runtimeStamp) {
                    runtimeStamp.textContent = 'Không thể tắt tool. Hãy kiểm tra kết nối.';
                }
                return;
            }
            console.info('[AutoPost Shutdown]', data);
            attemptCloseToolWindow();
        } catch (error) {
            console.warn('Kết nối bị ngắt trong lúc tắt tool, nhiều khả năng backend đã đóng:', error);
            attemptCloseToolWindow();
        }
    });

    function openSettings() {
        settingsOverlay.hidden = false;
        document.body.classList.add('settings-open');
        requestAnimationFrame(() => settingsOverlay.classList.add('is-open'));
        loadAISettings();
        loadTelegramSettings();
    }

    function closeSettings() {
        settingsOverlay.classList.remove('is-open');
        document.body.classList.remove('settings-open');
        setTimeout(() => {
            settingsOverlay.hidden = true;
        }, 180);
    }

    settingsToggle.addEventListener('click', openSettings);
    settingsClose.addEventListener('click', closeSettings);
    settingsOverlay.addEventListener('click', event => {
        if (event.target === settingsOverlay) closeSettings();
    });
    document.addEventListener('keydown', event => {
        if (event.key === 'Escape' && !settingsOverlay.hidden) closeSettings();
    });

    // Custom Modal Helpers
    const customModal = document.getElementById('custom-modal');
    const modalTitle = document.getElementById('modal-title');
    const modalMessage = document.getElementById('modal-message');
    const modalBtnCancel = document.getElementById('modal-btn-cancel');
    const modalBtnOk = document.getElementById('modal-btn-ok');
    const modalInput = document.getElementById('modal-input');

    function showCustomAlert(title, message) {
        return new Promise((resolve) => {
            modalTitle.textContent = title;
            modalMessage.textContent = message;
            modalBtnCancel.style.display = 'none';
            modalBtnOk.textContent = 'Đồng ý';
            
            customModal.style.display = 'flex';
            setTimeout(() => customModal.classList.add('show'), 10);
            
            const handleOk = () => {
                cleanup();
                resolve();
            };
            
            const cleanup = () => {
                customModal.classList.remove('show');
                setTimeout(() => customModal.style.display = 'none', 250);
                modalBtnOk.removeEventListener('click', handleOk);
            };
            
            modalBtnOk.addEventListener('click', handleOk);
        });
    }

    function showCustomConfirm(title, message) {
        return new Promise((resolve) => {
            modalTitle.textContent = title;
            modalMessage.textContent = message;
            modalBtnCancel.style.display = 'inline-block';
            modalBtnCancel.textContent = 'Hủy';
            modalBtnOk.textContent = 'Xác nhận';
            
            customModal.style.display = 'flex';
            setTimeout(() => customModal.classList.add('show'), 10);
            
            const handleOk = () => {
                cleanup();
                resolve(true);
            };
            
            const handleCancel = () => {
                cleanup();
                resolve(false);
            };
            
            const cleanup = () => {
                customModal.classList.remove('show');
                setTimeout(() => customModal.style.display = 'none', 250);
                modalBtnOk.removeEventListener('click', handleOk);
                modalBtnCancel.removeEventListener('click', handleCancel);
            };
            
            modalBtnOk.addEventListener('click', handleOk);
            modalBtnCancel.addEventListener('click', handleCancel);
        });
    }

    function showCustomPrompt(title, message, defaultValue = "") {
        return new Promise((resolve) => {
            modalTitle.textContent = title;
            modalMessage.textContent = message;
            modalInput.style.display = 'block';
            modalInput.value = defaultValue;
            modalBtnCancel.style.display = 'inline-block';
            modalBtnCancel.textContent = 'Hủy';
            modalBtnOk.textContent = 'Lưu';
            
            customModal.style.display = 'flex';
            setTimeout(() => {
                customModal.classList.add('show');
                modalInput.focus();
                modalInput.select();
            }, 10);
            
            const handleOk = () => {
                const val = modalInput.value;
                cleanup();
                resolve(val);
            };
            
            const handleCancel = () => {
                cleanup();
                resolve(null);
            };
            
            const handleKeyPress = (e) => {
                if (e.key === 'Enter') {
                    handleOk();
                }
            };
            
            const cleanup = () => {
                customModal.classList.remove('show');
                setTimeout(() => {
                    customModal.style.display = 'none';
                    modalInput.style.display = 'none';
                }, 250);
                modalBtnOk.removeEventListener('click', handleOk);
                modalBtnCancel.removeEventListener('click', handleCancel);
                modalInput.removeEventListener('keydown', handleKeyPress);
            };
            
            modalBtnOk.addEventListener('click', handleOk);
            modalBtnCancel.addEventListener('click', handleCancel);
            modalInput.addEventListener('keydown', handleKeyPress);
        });
    }

    // Set default start time to tomorrow at 9 AM
    const startTimeInput = document.getElementById('start-time');
    const tomorrow = new Date();
    tomorrow.setDate(tomorrow.getDate() + 1);
    tomorrow.setHours(9, 0, 0, 0);
    
    // Format for datetime-local
    const tzoffset = tomorrow.getTimezoneOffset() * 60000;
    const localISOTime = (new Date(tomorrow - tzoffset)).toISOString().slice(0, 16);
    startTimeInput.value = localISOTime;

    // AI Prompt LocalStorage & Lock/Unlock
    const aiPromptInput = document.getElementById('ai-prompt');
    const btnLockPrompt = document.getElementById('btn-lock-prompt');
    const profileSelect = document.getElementById('profile-select');
    const profileSelectShell = profileSelect.closest('.select-shell');
    let refreshProfileDropdown = () => {};

    function initializeProfileDropdown() {
        const trigger = document.createElement('button');
        trigger.type = 'button';
        trigger.className = 'themed-select-trigger';
        trigger.setAttribute('aria-haspopup', 'listbox');
        trigger.innerHTML = '<span class="themed-select-value"></span><span class="themed-select-arrow">⌄</span>';

        const menu = document.createElement('div');
        menu.className = 'themed-select-menu';
        menu.setAttribute('role', 'listbox');
        menu.hidden = true;
        profileSelectShell.append(trigger, menu);

        function closeMenu() {
            menu.classList.remove('is-open');
            trigger.classList.remove('is-open');
            setTimeout(() => {
                menu.hidden = true;
            }, 140);
        }

        refreshProfileDropdown = () => {
            const selectedOption = profileSelect.options[profileSelect.selectedIndex];
            trigger.querySelector('.themed-select-value').textContent = selectedOption?.text || '';
            menu.innerHTML = '';
            Array.from(profileSelect.options).forEach(option => {
                const item = document.createElement('button');
                item.type = 'button';
                item.className = 'themed-select-option';
                item.setAttribute('role', 'option');
                item.setAttribute('aria-selected', String(option.value === profileSelect.value));
                item.textContent = option.text;
                item.addEventListener('click', () => {
                    profileSelect.value = option.value;
                    profileSelect.dispatchEvent(new Event('change', { bubbles: true }));
                    refreshProfileDropdown();
                    closeMenu();
                });
                menu.appendChild(item);
            });
        };

        trigger.addEventListener('click', () => {
            if (menu.hidden) {
                menu.hidden = false;
                requestAnimationFrame(() => {
                    menu.classList.add('is-open');
                    trigger.classList.add('is-open');
                });
            } else {
                closeMenu();
            }
        });
        document.addEventListener('click', event => {
            if (!profileSelectShell.contains(event.target) && !menu.hidden) closeMenu();
        });
        refreshProfileDropdown();
    }

    let closeActiveDateTimePicker = null;

    function enhanceDateTimeInput(input) {
        if (!input || input.dataset.themed === 'true') return;
        input.dataset.themed = 'true';
        const shell = document.createElement('div');
        shell.className = 'themed-datetime-shell';
        input.parentNode.insertBefore(shell, input);
        shell.appendChild(input);
        input.classList.add('native-datetime-value');

        const trigger = document.createElement('button');
        trigger.type = 'button';
        trigger.className = 'themed-datetime-trigger';
        trigger.innerHTML = '<span class="themed-datetime-value"></span><span class="themed-datetime-icon" aria-hidden="true">▦</span>';
        shell.appendChild(trigger);

        const popover = document.createElement('div');
        popover.className = 'datetime-popover glass';
        popover.hidden = true;
        document.body.appendChild(popover);

        let selectedDate = null;
        let visibleMonth = null;

        function parseInputValue() {
            if (!input.value) return new Date();
            const [datePart, timePart = '09:00'] = input.value.split('T');
            const [year, month, day] = datePart.split('-').map(Number);
            const [hour, minute] = timePart.split(':').map(Number);
            return new Date(year, month - 1, day, hour, minute, 0, 0);
        }

        function updateTrigger() {
            if (!input.value) {
                trigger.querySelector('.themed-datetime-value').textContent = 'Chọn ngày và giờ';
                return;
            }
            const value = parseInputValue();
            trigger.querySelector('.themed-datetime-value').textContent =
                `${String(value.getDate()).padStart(2, '0')}/${String(value.getMonth() + 1).padStart(2, '0')}/${value.getFullYear()} ` +
                `${String(value.getHours()).padStart(2, '0')}:${String(value.getMinutes()).padStart(2, '0')}`;
        }

        function sameDate(a, b) {
            return a && b
                && a.getFullYear() === b.getFullYear()
                && a.getMonth() === b.getMonth()
                && a.getDate() === b.getDate();
        }

        function renderCalendar() {
            const year = visibleMonth.getFullYear();
            const month = visibleMonth.getMonth();
            const firstDay = new Date(year, month, 1);
            const gridStart = new Date(year, month, 1 - ((firstDay.getDay() + 6) % 7));
            const hour24 = selectedDate.getHours();
            const hour12 = hour24 % 12 || 12;
            const period = hour24 >= 12 ? 'pm' : 'am';
            const minuteValue = selectedDate.getMinutes();
            const hourOptions = Array.from({ length: 12 }, (_, index) => index + 1);
            const minuteOptions = Array.from({ length: 60 }, (_, index) => index);

            popover.innerHTML = `
                <div class="datetime-calendar-header">
                    <button type="button" class="datetime-nav prev-month" title="Tháng trước">‹</button>
                    <strong>Tháng ${month + 1}, ${year}</strong>
                    <button type="button" class="datetime-nav next-month" title="Tháng sau">›</button>
                </div>
                <div class="datetime-weekdays">
                    <span>T2</span><span>T3</span><span>T4</span><span>T5</span><span>T6</span><span>T7</span><span>CN</span>
                </div>
                <div class="datetime-days"></div>
                <div class="datetime-time-row">
                    <label>
                        <span>Giờ</span>
                        <div class="time-dropdown" data-value="${hour12}">
                            <div class="time-dropdown-control">
                                <input class="time-dropdown-input" type="text" inputmode="numeric" maxlength="2" aria-label="Giờ" value="${String(hour12).padStart(2, '0')}">
                                <button type="button" class="time-dropdown-toggle" aria-label="Mở danh sách giờ"><span class="time-dropdown-arrow">⌄</span></button>
                            </div>
                            <div class="time-dropdown-menu" hidden>
                                ${hourOptions.map(value => `<button type="button" data-value="${value}" class="${value === hour12 ? 'selected' : ''}">${String(value).padStart(2, '0')}</button>`).join('')}
                            </div>
                        </div>
                    </label>
                    <span class="datetime-time-separator">:</span>
                    <label>
                        <span>Phút</span>
                        <div class="time-dropdown" data-value="${minuteValue}">
                            <div class="time-dropdown-control">
                                <input class="time-dropdown-input" type="text" inputmode="numeric" maxlength="2" aria-label="Phút" value="${String(minuteValue).padStart(2, '0')}">
                                <button type="button" class="time-dropdown-toggle" aria-label="Mở danh sách phút"><span class="time-dropdown-arrow">⌄</span></button>
                            </div>
                            <div class="time-dropdown-menu" hidden>
                                ${minuteOptions.map(value => `<button type="button" data-value="${value}" class="${value === minuteValue ? 'selected' : ''}">${String(value).padStart(2, '0')}</button>`).join('')}
                            </div>
                        </div>
                    </label>
                    <div class="datetime-period" aria-label="Buổi">
                        <button type="button" data-period="am" class="${period === 'am' ? 'active' : ''}">SA</button>
                        <button type="button" data-period="pm" class="${period === 'pm' ? 'active' : ''}">CH</button>
                    </div>
                </div>
                <div class="datetime-actions">
                    <button type="button" class="datetime-today">Hôm nay</button>
                    <button type="button" class="btn primary datetime-apply">Áp dụng</button>
                </div>
            `;

            const daysContainer = popover.querySelector('.datetime-days');
            const today = new Date();
            for (let index = 0; index < 42; index += 1) {
                const date = new Date(gridStart);
                date.setDate(gridStart.getDate() + index);
                const dayButton = document.createElement('button');
                dayButton.type = 'button';
                dayButton.className = 'datetime-day';
                dayButton.textContent = date.getDate();
                if (date.getMonth() !== month) dayButton.classList.add('outside');
                if (sameDate(date, today)) dayButton.classList.add('today');
                if (sameDate(date, selectedDate)) dayButton.classList.add('selected');
                dayButton.addEventListener('click', () => {
                    selectedDate.setFullYear(date.getFullYear(), date.getMonth(), date.getDate());
                    visibleMonth = new Date(date.getFullYear(), date.getMonth(), 1);
                    renderCalendar();
                });
                daysContainer.appendChild(dayButton);
            }

            popover.querySelector('.prev-month').addEventListener('click', () => {
                visibleMonth.setMonth(visibleMonth.getMonth() - 1);
                renderCalendar();
            });
            popover.querySelector('.next-month').addEventListener('click', () => {
                visibleMonth.setMonth(visibleMonth.getMonth() + 1);
                renderCalendar();
            });
            popover.querySelector('.datetime-today').addEventListener('click', () => {
                const now = new Date();
                selectedDate.setFullYear(now.getFullYear(), now.getMonth(), now.getDate());
                visibleMonth = new Date(now.getFullYear(), now.getMonth(), 1);
                renderCalendar();
            });

            function closeTimeDropdowns(except = null) {
                popover.querySelectorAll('.time-dropdown').forEach(dropdown => {
                    if (dropdown === except) return;
                    dropdown.classList.remove('is-open');
                    dropdown.querySelector('.time-dropdown-menu').hidden = true;
                });
            }

            popover.querySelectorAll('.time-dropdown').forEach(dropdown => {
                const dropdownInput = dropdown.querySelector('.time-dropdown-input');
                const dropdownToggle = dropdown.querySelector('.time-dropdown-toggle');
                const dropdownMenu = dropdown.querySelector('.time-dropdown-menu');
                const isHourDropdown = dropdownInput.getAttribute('aria-label') === 'Giờ';
                const minimum = isHourDropdown ? 1 : 0;
                const maximum = isHourDropdown ? 12 : 59;

                function commitTypedValue() {
                    const parsed = Number(dropdownInput.value);
                    const fallback = Number(dropdown.dataset.value);
                    const normalized = Number.isFinite(parsed)
                        ? Math.min(maximum, Math.max(minimum, parsed))
                        : fallback;
                    dropdown.dataset.value = String(normalized);
                    dropdownInput.value = String(normalized).padStart(2, '0');
                    dropdownMenu.querySelectorAll('button').forEach(item => {
                        item.classList.toggle('selected', Number(item.dataset.value) === normalized);
                    });
                }

                dropdownInput.addEventListener('input', () => {
                    dropdownInput.value = dropdownInput.value.replace(/\D/g, '').slice(0, 2);
                });
                dropdownInput.addEventListener('focus', () => {
                    closeTimeDropdowns();
                    dropdownInput.select();
                });
                dropdownInput.addEventListener('blur', commitTypedValue);
                dropdownInput.addEventListener('keydown', event => {
                    if (event.key === 'Enter') {
                        event.preventDefault();
                        commitTypedValue();
                        dropdownInput.blur();
                    }
                });

                dropdownToggle.addEventListener('click', () => {
                    const shouldOpen = dropdownMenu.hidden;
                    closeTimeDropdowns(dropdown);
                    dropdownMenu.hidden = !shouldOpen;
                    dropdown.classList.toggle('is-open', shouldOpen);
                    if (shouldOpen) {
                        dropdownMenu.querySelector('.selected')?.scrollIntoView({ block: 'center' });
                    }
                });
                dropdownMenu.querySelectorAll('button[data-value]').forEach(option => {
                    option.addEventListener('click', () => {
                        dropdown.dataset.value = option.dataset.value;
                        dropdownInput.value = String(Number(option.dataset.value)).padStart(2, '0');
                        dropdownMenu.querySelectorAll('button').forEach(item => item.classList.remove('selected'));
                        option.classList.add('selected');
                        closeTimeDropdowns();
                    });
                });
            });

            popover.querySelectorAll('[data-period]').forEach(button => {
                button.addEventListener('click', () => {
                    closeTimeDropdowns();
                    popover.querySelectorAll('[data-period]').forEach(item => item.classList.remove('active'));
                    button.classList.add('active');
                });
            });
            popover.querySelector('.datetime-apply').addEventListener('click', () => {
                const timeDropdowns = popover.querySelectorAll('.time-dropdown');
                let hour = Number(timeDropdowns[0].dataset.value) || 12;
                const minute = Number(timeDropdowns[1].dataset.value) || 0;
                const selectedPeriod = popover.querySelector('[data-period].active')?.dataset.period || 'am';
                if (selectedPeriod === 'am' && hour === 12) hour = 0;
                if (selectedPeriod === 'pm' && hour !== 12) hour += 12;
                selectedDate.setHours(hour, minute, 0, 0);

                const yearValue = selectedDate.getFullYear();
                const monthValue = String(selectedDate.getMonth() + 1).padStart(2, '0');
                const dayValue = String(selectedDate.getDate()).padStart(2, '0');
                const hourValue = String(selectedDate.getHours()).padStart(2, '0');
                const minuteValue = String(selectedDate.getMinutes()).padStart(2, '0');
                input.value = `${yearValue}-${monthValue}-${dayValue}T${hourValue}:${minuteValue}`;
                input.dispatchEvent(new Event('change', { bubbles: true }));
                updateTrigger();
                closePicker();
            });
        }

        function positionPopover() {
            const rect = trigger.getBoundingClientRect();
            const width = Math.min(360, window.innerWidth - 24);
            const left = Math.min(Math.max(12, rect.left), window.innerWidth - width - 12);
            const estimatedHeight = 470;
            const top = rect.bottom + estimatedHeight <= window.innerHeight
                ? rect.bottom + 8
                : Math.max(12, rect.top - estimatedHeight - 8);
            popover.style.width = `${width}px`;
            popover.style.left = `${left}px`;
            popover.style.top = `${top}px`;
        }

        function closePicker() {
            popover.classList.remove('is-open');
            trigger.classList.remove('is-open');
            setTimeout(() => {
                popover.hidden = true;
            }, 140);
            if (closeActiveDateTimePicker === closePicker) closeActiveDateTimePicker = null;
        }

        trigger.addEventListener('click', event => {
            event.stopPropagation();
            if (!popover.hidden) {
                closePicker();
                return;
            }
            if (closeActiveDateTimePicker) closeActiveDateTimePicker();
            closeActiveDateTimePicker = closePicker;
            selectedDate = parseInputValue();
            visibleMonth = new Date(selectedDate.getFullYear(), selectedDate.getMonth(), 1);
            renderCalendar();
            positionPopover();
            popover.hidden = false;
            requestAnimationFrame(() => {
                popover.classList.add('is-open');
                trigger.classList.add('is-open');
            });
        });
        popover.addEventListener('click', event => event.stopPropagation());
        document.addEventListener('click', () => {
            if (!popover.hidden) closePicker();
        });
        window.addEventListener('resize', () => {
            if (!popover.hidden) positionPopover();
        });
        window.addEventListener('scroll', () => {
            if (!popover.hidden) positionPopover();
        }, true);
        input.addEventListener('change', updateTrigger);
        updateTrigger();
    }

    initializeProfileDropdown();
    enhanceDateTimeInput(startTimeInput);
    const profilePlatformOptions = document.getElementById('profile-platform-options');
    const metaTargetOptions = document.getElementById('meta-target-options');
    const profilePlatformSummary = document.getElementById('profile-platform-summary');
    const btnSaveProfilePlatforms = document.getElementById('btn-save-profile-platforms');
    const schedulePolicySummary = document.getElementById('schedule-policy-summary');
    let activeProfilePlatformSettings = {
        platforms: ['youtube', 'tiktok', 'meta', 'x', 'threads'],
        meta_targets: ['facebook', 'instagram']
    };
    const DEFAULT_SCHEDULE_POLICY = {
        youtube: { kind: 'months_end', value: 24, label: 'Cuối tháng sau 24 tháng' },
        tiktok: { kind: 'days', value: 30, label: '30 ngày kể từ hiện tại' },
        meta: { kind: 'days', value: 28, label: '28 ngày kể từ hiện tại' },
        x: { kind: 'months', value: 18, label: '18 tháng kể từ hiện tại' },
        threads: { kind: 'days', value: 75, label: '75 ngày kể từ hiện tại' }
    };
    let schedulePolicy = { ...DEFAULT_SCHEDULE_POLICY };

    function selectedValues(container) {
        return Array.from(container.querySelectorAll('input[type="checkbox"]:checked')).map(input => input.value);
    }

    function pad2(value) {
        return String(value).padStart(2, '0');
    }

    function addMonths(baseDate, months) {
        const date = new Date(baseDate.getTime());
        const targetMonth = date.getMonth() + months;
        date.setMonth(targetMonth, 1);
        const daysInTargetMonth = new Date(date.getFullYear(), date.getMonth() + 1, 0).getDate();
        date.setDate(Math.min(baseDate.getDate(), daysInTargetMonth));
        return date;
    }

    function endOfMonth(baseDate) {
        return new Date(
            baseDate.getFullYear(),
            baseDate.getMonth() + 1,
            0,
            23,
            59,
            0,
            0
        );
    }

    function formatDateTimeForDisplay(date) {
        return `${pad2(date.getDate())}/${pad2(date.getMonth() + 1)}/${date.getFullYear()} ${pad2(date.getHours())}:${pad2(date.getMinutes())}`;
    }

    function getPlatformLabel(platform) {
        if (platform === 'youtube') return 'YouTube';
        if (platform === 'tiktok') return 'TikTok';
        if (platform === 'meta') return 'Meta';
        if (platform === 'x') return 'X';
        if (platform === 'threads') return 'Threads';
        return platform;
    }

    function getPlatformDeadline(platform, now = new Date()) {
        const policy = schedulePolicy[platform];
        if (!policy) return null;
        if (policy.kind === 'until' && policy.until) {
            return new Date(policy.until);
        }
        if (policy.kind === 'days' && Number.isFinite(Number(policy.value))) {
            const deadline = new Date(now.getTime());
            deadline.setDate(deadline.getDate() + Number(policy.value));
            return deadline;
        }
        if (policy.kind === 'months' && Number.isFinite(Number(policy.value))) {
            return addMonths(now, Number(policy.value));
        }
        if (policy.kind === 'months_end' && Number.isFinite(Number(policy.value))) {
            return endOfMonth(addMonths(now, Number(policy.value)));
        }
        return null;
    }

    function refreshSchedulePolicySummary() {
        if (!schedulePolicySummary) return;
        const parts = Object.keys(schedulePolicy)
            .map(platform => {
                const deadline = getPlatformDeadline(platform);
                if (!deadline) return null;
                return `${getPlatformLabel(platform)}: ${formatDateTimeForDisplay(deadline)}`;
            })
            .filter(Boolean);
        schedulePolicySummary.textContent = `Giới hạn hẹn lịch hiện hành:\n${parts.join('\n')}`;
    }

    function parseScheduleValue(value) {
        if (!value) return null;
        const normalized = value.replace('T', ' ');
        const [datePart, timePart = '00:00'] = normalized.split(' ');
        const [year, month, day] = datePart.split('-').map(Number);
        const [hour, minute] = timePart.split(':').map(Number);
        const parsed = new Date(year, month - 1, day, hour, minute, 0, 0);
        return Number.isNaN(parsed.getTime()) ? null : parsed;
    }

    function getScheduleViolations(scheduleValue, platforms) {
        const targetDate = parseScheduleValue(scheduleValue);
        if (!targetDate) {
            return [{ platform: 'system', label: 'Hệ thống', deadline: '', message: 'Ngày giờ hẹn lịch không hợp lệ.' }];
        }

        const now = new Date();
        const violations = [];
        platforms.forEach(platform => {
            const deadline = getPlatformDeadline(platform, now);
            if (deadline && targetDate > deadline) {
                violations.push({
                    platform,
                    label: getPlatformLabel(platform),
                    deadline,
                    message: `Vượt giới hạn của ${getPlatformLabel(platform)} (tối đa ${formatDateTimeForDisplay(deadline)}).`
                });
            }
        });
        return violations;
    }

    function clearScheduleCardState(card) {
        card.classList.remove('schedule-invalid');
        card.classList.remove('schedule-valid');
        const input = card.querySelector('.time-input');
        if (input) input.classList.remove('is-invalid');
        const warning = card.querySelector('.schedule-warning');
        if (warning) warning.hidden = true;
    }

    function markScheduleCardInvalid(card, message = '') {
        card.classList.remove('schedule-valid');
        card.classList.add('schedule-invalid');
        setCardBorderState(card, "var(--danger)");
        const input = card.querySelector('.time-input');
        if (input) input.classList.add('is-invalid');
        const warning = card.querySelector('.schedule-warning');
        if (warning) {
            warning.hidden = false;
            const text = warning.querySelector('.schedule-warning-text');
            if (text) text.textContent = message || 'Lịch hẹn đang vượt giới hạn của nền tảng đã chọn.';
        }
    }

    function markScheduleCardValid(card) {
        card.classList.remove('schedule-invalid');
        card.classList.add('schedule-valid');
        setCardBorderState(card, "var(--success)");
        const input = card.querySelector('.time-input');
        if (input) input.classList.remove('is-invalid');
        const warning = card.querySelector('.schedule-warning');
        if (warning) warning.hidden = true;
    }

    function refreshScheduleCardState(card) {
        if (!card) return;
        clearScheduleCardState(card);

        const timeVal = card.querySelector('.time-input')?.value;
        const platforms = getCheckedPlatformsForAuto(card);
        if (!timeVal || platforms.length === 0) {
            setCardBorderState(card, '');
            return;
        }

        const violations = getScheduleViolations(timeVal, platforms);
        if (violations.length > 0) {
            const firstViolation = violations[0];
            const warningText = firstViolation
                ? `${firstViolation.label}: ${firstViolation.message}`
                : 'Lịch hẹn đang vượt giới hạn của nền tảng đã chọn.';
            markScheduleCardInvalid(card, warningText);
        } else {
            markScheduleCardValid(card);
        }
    }

    function setCardBorderState(card, color) {
        if (!card) return;
        card.style.borderColor = color;
    }

    function updateMetaTargetVisibility() {
        const metaEnabled = profilePlatformOptions.querySelector('input[value="meta"]').checked;
        metaTargetOptions.style.display = metaEnabled ? 'flex' : 'none';
    }

    function applyProfileSettingsToControls(settings) {
        activeProfilePlatformSettings = {
            platforms: Array.isArray(settings.platforms) ? settings.platforms : [],
            meta_targets: Array.isArray(settings.meta_targets) ? settings.meta_targets : []
        };

        profilePlatformOptions.querySelectorAll('input[type="checkbox"]').forEach(input => {
            input.checked = activeProfilePlatformSettings.platforms.includes(input.value);
        });
        metaTargetOptions.querySelectorAll('input[type="checkbox"]').forEach(input => {
            input.checked = activeProfilePlatformSettings.meta_targets.includes(input.value);
        });
        updateMetaTargetVisibility();

        const metaLabel = activeProfilePlatformSettings.meta_targets
            .map(value => value === 'facebook' ? 'Facebook' : 'Instagram')
            .join(' + ');
        const platformLabels = activeProfilePlatformSettings.platforms.map(value => {
            if (value === 'meta') return `Meta (${metaLabel || 'chưa chọn'})`;
            if (value === 'youtube') return 'YouTube';
            if (value === 'tiktok') return 'TikTok';
            if (value === 'threads') return 'Threads';
            return 'X';
        });
        profilePlatformSummary.textContent = `Mặc định: ${platformLabels.join(', ') || 'chưa chọn nền tảng'}.`;
        applyProfileSettingsToVideoCards();
    }

    function applyProfileSettingsToVideoCards() {
        document.querySelectorAll('.video-card').forEach(card => {
            card.querySelectorAll('.platforms-group input[type="checkbox"]').forEach(input => {
                input.checked = activeProfilePlatformSettings.platforms.includes(input.value);
            });
            const metaLabel = card.querySelector('.meta-platform-label');
            if (metaLabel) {
                const targets = activeProfilePlatformSettings.meta_targets
                    .map(value => value === 'facebook' ? 'FB' : 'IG')
                    .join('/');
                metaLabel.textContent = `Meta (${targets || 'chưa chọn'})`;
            }
            refreshScheduleCardState(card);
            const index = Number(card.id.replace('video-card-', ''));
            const filename = videos[index]?.filename;
            const progress = latestBatchStatus?.videos?.find(item => item.filename === filename) || null;
            refreshVideoCardSummary(card, progress);
        });
    }

    async function loadProfilePlatformSettings() {
        try {
            const res = await fetch(`/api/profile-platform-settings/${encodeURIComponent(profileSelect.value)}`);
            if (!res.ok) throw new Error('Không tải được cấu hình nền tảng.');
            applyProfileSettingsToControls(await res.json());
        } catch (e) {
            console.error('Lỗi tải cấu hình nền tảng theo profile:', e);
        }
    }

    async function loadSchedulePolicy() {
        try {
            const res = await fetch('/api/schedule-policy');
            if (!res.ok) throw new Error('Không tải được giới hạn hẹn lịch.');
            const data = await res.json();
            if (data.success && data.policy) {
                schedulePolicy = { ...DEFAULT_SCHEDULE_POLICY, ...data.policy };
            }
        } catch (e) {
            console.warn('Không tải được schedule policy từ server, dùng cấu hình dự phòng.', e);
        } finally {
            refreshSchedulePolicySummary();
        }
    }

    profilePlatformOptions.addEventListener('change', updateMetaTargetVisibility);

    btnSaveProfilePlatforms.addEventListener('click', async () => {
        const platforms = selectedValues(profilePlatformOptions);
        const metaTargets = selectedValues(metaTargetOptions);
        if (platforms.includes('meta') && metaTargets.length === 0) {
            await showCustomAlert('Thiếu cấu hình Meta', 'Hãy chọn Facebook, Instagram hoặc cả hai.');
            return;
        }
        if (platforms.length === 0) {
            await showCustomAlert('Thiếu nền tảng', 'Hãy chọn ít nhất một nền tảng cho hồ sơ kênh.');
            return;
        }

        btnSaveProfilePlatforms.disabled = true;
        try {
            const res = await fetch('/api/profile-platform-settings', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    profile: profileSelect.value,
                    platforms,
                    meta_targets: metaTargets
                })
            });
            const data = await res.json();
            if (!res.ok || !data.success) throw new Error(data.error || 'Không lưu được cấu hình.');
            applyProfileSettingsToControls(data);
            await showCustomAlert('Đã lưu', 'Đã cập nhật cấu hình nền tảng của hồ sơ kênh.');
        } catch (e) {
            await showCustomAlert('Lỗi', e.message);
        } finally {
            btnSaveProfilePlatforms.disabled = false;
        }
    });

    const DEFAULT_PROMPT = `Bạn là một chuyên gia sáng tạo nội dung đa nền tảng.
Dưới đây là kịch bản (script) của một video ngắn. Hãy viết tiêu đề và mô tả (description) tối ưu nhất cho kịch bản này trên 6 nền tảng: YouTube, TikTok, Facebook, Instagram, X (Twitter), Threads.

Yêu cầu phong cách:
- NGÔN NGỮ: Xuất ra MỘT ngôn ngữ là Tiếng Anh (English) mặc định. CHỈ xuất tiếng Việt nếu kịch bản có yêu cầu rõ ràng.
- Cấu trúc Hashtag: Hàng hashtag LUÔN LUÔN nằm ở dưới cùng của phần mô tả. KHÔNG BAO GIỜ đặt hashtag ở phần Tiêu đề (Title).
- Instagram: Tuyệt đối KHÔNG lấy Tiêu đề đưa vào phần Mô tả. Viết mô tả trực tiếp đi vào nội dung.
- YouTube: Tiêu đề giật gân vừa phải, chuẩn SEO, mô tả chi tiết, ngắt dòng rõ ràng.
- TikTok: Ngắn gọn, cuốn hút ngay dòng đầu, nhiều hashtag trending.
- Facebook/Instagram: Thân thiện, khơi gợi tương tác, hashtag vừa phải.
- X (Twitter): ĐẢM BẢO TUYỆT ĐỐI tổng độ dài (bao gồm hashtag) phải DƯỚI 280 KÝ TỰ. Nếu vượt quá sẽ bị lỗi không thể đăng bài.
- Threads: Ở Threads, việc gõ #hashtag sẽ nhảy thành thẻ Cộng đồng/Chủ đề. Do đó, hãy viết tự nhiên và chỉ dùng 1-2 hashtag cốt lõi.
- Thêm 1 dòng disclaimer nội dung video được lấy từ các nguồn trên internet (pexels, google images...) và cả AI generated.

Kịch bản video:
"{video_script}"`;

    function loadPromptForProfile() {
        const selectedProfile = profileSelect.value;
        const savedPrompt = localStorage.getItem(`savedAiPrompt_${selectedProfile}`);
        if (savedPrompt) {
            aiPromptInput.value = savedPrompt;
        } else {
            // Check if there is an old generic 'savedAiPrompt' we can migrate for 'browser_profile'
            if (selectedProfile === 'browser_profile' && localStorage.getItem('savedAiPrompt')) {
                aiPromptInput.value = localStorage.getItem('savedAiPrompt');
                localStorage.setItem(`savedAiPrompt_browser_profile`, aiPromptInput.value);
            } else {
                aiPromptInput.value = DEFAULT_PROMPT;
            }
        }
    }

    function savePromptForProfile() {
        const selectedProfile = profileSelect.value;
        localStorage.setItem(`savedAiPrompt_${selectedProfile}`, aiPromptInput.value);
    }

    // Save prompt on change
    aiPromptInput.addEventListener('input', savePromptForProfile);

    // Load prompt when profile changes and reset setup button state
    profileSelect.addEventListener('change', () => {
        loadPromptForProfile();
        loadProfilePlatformSettings();
        
        const btnSetup = document.getElementById('btn-setup-profile');
        if (btnSetup) {
            btnSetup.innerHTML = '🔑 Đăng nhập Kênh';
            btnSetup.style.background = '';
            btnSetup.style.boxShadow = '';
            btnSetup.disabled = false;
        }
    });

    // Custom Profile Names Loading
    async function loadProfileNames() {
        const options = profileSelect.options;
        for (let i = 0; i < options.length; i++) {
            const opt = options[i];
            const savedName = localStorage.getItem(`profileName_${opt.value}`);
            if (savedName) {
                opt.text = savedName;
            }
        }
        
        try {
            const res = await fetch('/api/profile-names');
            const serverNames = await res.json();
            for (let i = 0; i < options.length; i++) {
                const opt = options[i];
                const serverName = serverNames[opt.value];
                if (serverName) {
                    opt.text = serverName;
                    localStorage.setItem(`profileName_${opt.value}`, serverName);
                }
            }
        } catch (e) {
            console.error("Lỗi đồng bộ tên profile từ máy chủ:", e);
        }
        refreshProfileDropdown();
    }

    // Rename Profile functionality
    const btnRename = document.getElementById('btn-rename-profile');
    if (btnRename) {
        btnRename.addEventListener('click', async () => {
            const selectedOption = profileSelect.options[profileSelect.selectedIndex];
            const currentValue = selectedOption.text;
            
            const newName = await showCustomPrompt("Đổi tên Kênh", `Nhập tên hiển thị mới cho Kênh [${currentValue}]:`, currentValue);
            if (newName && newName.trim() !== "") {
                const trimmedName = newName.trim();
                selectedOption.text = trimmedName;
                refreshProfileDropdown();
                localStorage.setItem(`profileName_${selectedOption.value}`, trimmedName);
                
                try {
                    await fetch('/api/rename-profile', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ profile: selectedOption.value, name: trimmedName })
                    });
                } catch (e) {
                    console.error("Lỗi đồng bộ tên profile lên máy chủ:", e);
                }
                
                await showCustomAlert("Thành công", `Đã đổi tên kênh thành: ${trimmedName}`);
            }
        });
    }

    // Initial load
    loadProfileNames();

    loadPromptForProfile();
    loadProfilePlatformSettings();
    loadSchedulePolicy();

    const telegramEnabled = document.getElementById('telegram-enabled');
    const telegramBotToken = document.getElementById('telegram-bot-token');
    const telegramChatId = document.getElementById('telegram-chat-id');
    const telegramStatus = document.getElementById('telegram-status');
    const btnSaveTelegram = document.getElementById('btn-save-telegram');
    const btnTestTelegram = document.getElementById('btn-test-telegram');
    const aiApiKey = document.getElementById('ai-api-key');
    const aiModel = document.getElementById('ai-model');
    const aiSettingsStatus = document.getElementById('ai-settings-status');
    const btnSaveAISettings = document.getElementById('btn-save-ai-settings');

    async function loadAISettings() {
        try {
            const res = await fetch('/api/ai-settings');
            const data = await res.json();
            aiApiKey.value = '';
            aiApiKey.placeholder = data.configured
                ? 'Đã lưu khóa API, để trống nếu không thay đổi'
                : 'Dán khóa API Gemini';
            aiModel.value = data.model || 'gemma-4-31b-it';
            aiSettingsStatus.textContent = data.configured ? 'Đã cấu hình' : 'Chưa cấu hình';
        } catch (e) {
            aiSettingsStatus.textContent = 'Không đọc được';
        }
    }

    btnSaveAISettings.addEventListener('click', async () => {
        btnSaveAISettings.disabled = true;
        aiSettingsStatus.textContent = 'Đang lưu...';
        try {
            const res = await fetch('/api/ai-settings', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    api_key: aiApiKey.value.trim(),
                    model: aiModel.value.trim()
                })
            });
            const data = await res.json();
            if (!res.ok || !data.success) {
                throw new Error(data.error || 'Không thể lưu cấu hình AI.');
            }
            aiApiKey.value = '';
            aiApiKey.placeholder = 'Đã lưu khóa API, để trống nếu không thay đổi';
            aiModel.value = data.model;
            aiSettingsStatus.textContent = data.configured ? 'Đã cấu hình' : 'Chưa cấu hình';
            await showCustomAlert('AI Gemini', 'Đã lưu khóa API và mô hình AI trên máy này.');
        } catch (e) {
            aiSettingsStatus.textContent = 'Lưu thất bại';
            await showCustomAlert('Lỗi cấu hình AI', e.message);
        } finally {
            btnSaveAISettings.disabled = false;
        }
    });

    async function loadTelegramSettings() {
        try {
            const res = await fetch('/api/telegram-settings');
            const data = await res.json();
            telegramEnabled.checked = true;
            telegramChatId.value = data.chat_id || '';
            telegramBotToken.value = '';
            telegramBotToken.placeholder = data.configured
                ? 'Mã truy cập đã lưu, để trống nếu không thay đổi'
                : 'Dán token từ BotFather';
            telegramStatus.textContent = data.configured ? 'Đã cấu hình' : 'Chưa cấu hình';
        } catch (e) {
            telegramStatus.textContent = 'Không đọc được cấu hình';
        }
    }

    async function saveTelegramSettings() {
        const res = await fetch('/api/telegram-settings', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                enabled: true,
                bot_token: telegramBotToken.value.trim(),
                chat_id: telegramChatId.value.trim()
            })
        });
        const data = await res.json();
        if (!res.ok || !data.success) {
            throw new Error(data.error || 'Không thể lưu cấu hình Telegram.');
        }
        telegramBotToken.value = '';
        telegramBotToken.placeholder = 'Mã truy cập đã lưu, để trống nếu không thay đổi';
        telegramStatus.textContent = data.configured ? 'Đã cấu hình' : 'Chưa đủ thông tin';
        return data;
    }

    btnSaveTelegram.addEventListener('click', async () => {
        btnSaveTelegram.disabled = true;
        telegramStatus.textContent = 'Đang lưu...';
        try {
            await saveTelegramSettings();
            await showCustomAlert('Telegram', 'Đã lưu cấu hình Telegram trên máy này.');
        } catch (e) {
            telegramStatus.textContent = 'Lưu thất bại';
            await showCustomAlert('Lỗi Telegram', e.message);
        } finally {
            btnSaveTelegram.disabled = false;
        }
    });

    btnTestTelegram.addEventListener('click', async () => {
        btnTestTelegram.disabled = true;
        telegramStatus.textContent = 'Đang gửi thử...';
        try {
            await saveTelegramSettings();
            const res = await fetch('/api/test-telegram', { method: 'POST' });
            const data = await res.json();
            if (!res.ok || !data.success) {
                throw new Error(data.error || 'Không thể gửi tin nhắn thử.');
            }
            telegramStatus.textContent = 'Gửi thử thành công';
            await showCustomAlert('Telegram', 'Đã gửi thông báo thử. Hãy kiểm tra điện thoại.');
        } catch (e) {
            telegramStatus.textContent = 'Gửi thử thất bại';
            await showCustomAlert('Lỗi Telegram', e.message);
        } finally {
            btnTestTelegram.disabled = false;
        }
    });

    loadTelegramSettings();
    loadAISettings();

    let isPromptLocked = false;
    btnLockPrompt.addEventListener('click', () => {
        isPromptLocked = !isPromptLocked;
        aiPromptInput.readOnly = isPromptLocked;
        if (isPromptLocked) {
            btnLockPrompt.textContent = '🔒';
            aiPromptInput.style.opacity = '0.7';
            aiPromptInput.style.cursor = 'not-allowed';
        } else {
            btnLockPrompt.textContent = '🔓';
            aiPromptInput.style.opacity = '1';
            aiPromptInput.style.cursor = 'text';
        }
    });

    // Elements
    const btnScan = document.getElementById('btn-scan');
    const btnOpenVideoFolder = document.getElementById('btn-open-video-folder');
    function activateNativeVideoFolder() {
        if (!btnOpenVideoFolder || typeof window.pywebview?.api?.open_video_folder !== 'function') return;
        btnOpenVideoFolder.hidden = false;
    }
    activateNativeVideoFolder();
    window.addEventListener('pywebviewready', activateNativeVideoFolder);
    btnOpenVideoFolder?.addEventListener('click', async () => {
        if (typeof window.pywebview?.api?.open_video_folder !== 'function') return;
        btnOpenVideoFolder.disabled = true;
        try {
            const result = await window.pywebview.api.open_video_folder();
            if (!result?.success) alert('Không thể mở thư mục video.');
        } catch (_error) {
            alert('Không thể mở thư mục video.');
        } finally {
            btnOpenVideoFolder.disabled = false;
        }
    });
    const btnAiGen = document.getElementById('btn-ai-gen');
    const btnStopAiGen = document.getElementById('btn-stop-ai-gen');
    const btnStopBatch = document.getElementById('btn-stop-batch');
    const btnStartBatch = document.getElementById('btn-start-batch');
    const videoList = document.getElementById('video-list');
    const videoCount = document.getElementById('video-count');
    const stopAiGenIdleHtml = btnStopAiGen ? btnStopAiGen.innerHTML : '';
    const stopAiGenStoppingHtml = '<span class="spinner"></span> Đang dừng...';
    const stopBatchIdleHtml = btnStopBatch ? btnStopBatch.innerHTML : '';
    const stopBatchStoppingHtml = '<span class="spinner"></span> Đang dừng...';
    const startBatchIdleHtml = btnStartBatch ? btnStartBatch.innerHTML : '';

    let videos = [];
    let stopRequested = false;
    let currentProcessMode = 'idle';

    function setScanButtonState(label, disabled = false, spinning = false) {
        const icon = btnScan.querySelector('.scan-button-icon');
        const text = btnScan.querySelector('.scan-button-text');
        if (text) text.textContent = label;
        if (icon) {
            icon.textContent = '↻';
            icon.classList.toggle('is-spinning', spinning);
        }
        btnScan.disabled = disabled;
    }

    function updateStopButtons() {
        if (btnStopAiGen) {
            btnStopAiGen.disabled = currentProcessMode !== 'ai';
        }
        if (btnStopBatch) {
            btnStopBatch.disabled = currentProcessMode !== 'batch';
        }
    }

    function setProcessMode(mode) {
        currentProcessMode = mode;
        updateStopButtons();
    }

    function requestLocalStop() {
        stopRequested = true;
        if (currentProcessMode === 'idle') {
            currentProcessMode = 'ai';
        }
        updateStopButtons();
    }

    async function requestRemoteStopIfNeeded() {
        try {
            const response = await fetch('/api/stop-batch', { method: 'POST' });
            return await response.json();
        } catch (e) {
            console.warn('Không dừng được batch từ server:', e);
            return null;
        }
    }

    function resetStopState() {
        stopRequested = false;
        currentProcessMode = 'idle';
        updateStopButtons();
    }

    function resetStopAiGenLabel() {
        if (btnStopAiGen) {
            btnStopAiGen.innerHTML = stopAiGenIdleHtml;
        }
    }

    function resetStopBatchLabel() {
        if (btnStopBatch) {
            btnStopBatch.innerHTML = stopBatchIdleHtml;
        }
    }

    function resetBatchUi() {
        if (btnStartBatch) {
            btnStartBatch.disabled = false;
            btnStartBatch.innerHTML = startBatchIdleHtml;
        }
        resetStopBatchLabel();
        resetStopState();
    }

    resetStopState();

    btnScan.addEventListener('click', async () => {
        try {
            setScanButtonState("Đang quét", true, true);
            const res = await fetch('/api/videos');
            const data = await res.json();
            videos = data.videos;
            videoCount.textContent = videos.length;
            
            const selectAllLabel = document.getElementById('select-all-label');
            const selectAllCheckbox = document.getElementById('select-all-checkbox');
            
            if (videos.length === 0) {
                videoList.innerHTML = `<div class="empty-state"><p>Chưa có video nào. Vui lòng thả video vào thư mục <code>uploads/</code> và quét lại.</p></div>`;
                setScanButtonState("Quét lại");
                if (selectAllLabel) selectAllLabel.style.display = 'none';
                return;
            }

            renderVideos();
            applySchedule();
            setScanButtonState("Quét lại");
            if (selectAllLabel) selectAllLabel.style.display = 'flex';
            if (selectAllCheckbox) selectAllCheckbox.checked = true;
        } catch (error) {
            console.error(error);
            await showCustomAlert("Lỗi", "Lỗi khi kết nối với máy chủ!");
            setScanButtonState("Quét lại");
        }
    });

    // Select/Deselect All Videos logic
    const selectAllCheckbox = document.getElementById('select-all-checkbox');
    if (selectAllCheckbox) {
        selectAllCheckbox.addEventListener('change', (e) => {
            const isChecked = e.target.checked;
            const checkboxes = document.querySelectorAll('.video-select-checkbox');
            checkboxes.forEach(cb => {
                cb.checked = isChecked;
                cb.closest('.video-card')?.classList.toggle('is-unselected', !isChecked);
            });
        });
    }

    // Update select-all checkbox when individual checkboxes are checked/unchecked
    document.addEventListener('change', (e) => {
        if (e.target.classList.contains('video-select-checkbox')) {
            const selectAll = document.getElementById('select-all-checkbox');
            if (selectAll) {
                const checkboxes = Array.from(document.querySelectorAll('.video-select-checkbox'));
                const allChecked = checkboxes.every(cb => cb.checked);
                selectAll.checked = allChecked;
            }
        }
    });

    function isCardGenerated(card) {
        if (!card) return false;
        const selectors = ['.yt-title', '.yt-desc', '.tt-desc', '.fb-desc', '.ig-desc', '.x-desc', '.th-desc'];
        return selectors.some(sel => {
            const el = card.querySelector(sel);
            return el && el.value.trim() !== '';
        });
    }

    function cardContentBody(card) {
        return {
            youtube: {
                title: card.querySelector('.yt-title')?.value.trim() || '',
                description: card.querySelector('.yt-desc')?.value.trim() || '',
            },
            tiktok: {
                description: card.querySelector('.tt-desc')?.value.trim() || '',
            },
            facebook: {
                description: card.querySelector('.fb-desc')?.value.trim() || '',
            },
            instagram: {
                description: card.querySelector('.ig-desc')?.value.trim() || '',
            },
            x: {
                description: card.querySelector('.x-desc')?.value.trim() || '',
            },
            threads: {
                description: card.querySelector('.th-desc')?.value.trim() || '',
            },
        };
    }

    function cardQualityKeywords(card) {
        const raw = card.querySelector('.quality-keywords')?.value || '';
        return raw
            .split(',')
            .map(item => item.trim())
            .filter(Boolean);
    }

    function renderCardQuality(card, quality) {
        const panel = card.querySelector('.quality-analysis');
        if (!panel) return;
        const setMetric = (name, value) => {
            const element = panel.querySelector(`[data-quality-metric="${name}"]`);
            if (!element) return;
            element.textContent = value === null || value === undefined
                ? 'Chưa có'
                : `${Number(value).toFixed(1)}`;
        };

        setMetric('relevance', quality.relevance_score);
        setMetric('keywords', quality.keyword_coverage);
        setMetric('platform', quality.platform_compliance);
        setMetric('overall', quality.overall_score);

        const status = panel.querySelector('.quality-status');
        status.textContent = quality.status === 'PASS' ? 'ĐẠT' : 'CẦN XEM LẠI';
        status.classList.remove('pass', 'needs-review', 'stale', 'loading', 'error');
        status.classList.add(quality.status === 'PASS' ? 'pass' : 'needs-review');

        const warnings = quality.details?.warnings || [];
        const hint = panel.querySelector('.quality-hint');
        hint.textContent = warnings.length
            ? `Cảnh báo: ${warnings.join(', ')}`
            : 'TF-IDF và độ tương đồng cosin · kết quả hỗ trợ bước duyệt nội dung.';
        panel.dataset.qualityFresh = 'true';
    }

    function markCardQualityStale(card) {
        const panel = card.querySelector('.quality-analysis');
        if (!panel || panel.dataset.qualityFresh !== 'true') return;
        panel.dataset.qualityFresh = 'false';
        const status = panel.querySelector('.quality-status');
        status.textContent = 'ĐÃ CHỈNH SỬA';
        status.classList.remove('pass', 'needs-review', 'loading', 'error');
        status.classList.add('stale');
        const hint = panel.querySelector('.quality-hint');
        hint.textContent = 'Nội dung đã thay đổi. Bấm “Đánh giá lại” để cập nhật điểm.';
    }

    async function evaluateCardQuality(card, video, options = {}) {
        const panel = card?.querySelector('.quality-analysis');
        if (!card || !panel) return null;
        const sourceText = card.querySelector('.script-input')?.value.trim() || video?.script || '';
        if (!sourceText) {
            if (!options.silent) {
                await showCustomAlert('Phân tích chất lượng nội dung', 'Video chưa có kịch bản nguồn để đánh giá mức độ liên quan.');
            }
            return null;
        }
        if (!isCardGenerated(card)) {
            if (!options.silent) {
                await showCustomAlert('Phân tích chất lượng nội dung', 'Hãy tạo hoặc nhập nội dung trước khi chạy đánh giá.');
            }
            return null;
        }

        const button = panel.querySelector('.quality-evaluate-btn');
        const status = panel.querySelector('.quality-status');
        const hint = panel.querySelector('.quality-hint');
        button.disabled = true;
        status.textContent = 'ĐANG TÍNH';
        status.classList.remove('pass', 'needs-review', 'stale', 'error');
        status.classList.add('loading');
        hint.textContent = 'Đang biểu diễn văn bản bằng TF-IDF và tính độ tương đồng cosin...';

        try {
            const keywords = cardQualityKeywords(card);
            const response = await fetch('/api/content-quality/evaluate', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    source_text: sourceText,
                    body: cardContentBody(card),
                    keywords: keywords.length ? keywords : null,
                    pass_threshold: 60,
                }),
            });
            const data = await response.json();
            if (!response.ok || !data.success) {
                throw new Error(vi.message(data.detail || data.error || 'Không thể đánh giá nội dung.'));
            }
            renderCardQuality(card, data.quality);
            return data.quality;
        } catch (error) {
            status.textContent = 'LỖI';
            status.classList.remove('pass', 'needs-review', 'stale', 'loading');
            status.classList.add('error');
            hint.textContent = error.message || 'Không thể tính điểm chất lượng.';
            if (!options.silent) {
                await showCustomAlert('Lỗi phân tích chất lượng', hint.textContent);
            }
            return null;
        } finally {
            button.disabled = false;
        }
    }

    btnAiGen.addEventListener('click', async () => {
        stopRequested = false;
        setProcessMode('ai');
        if (videos.length === 0) {
            await showCustomAlert("Thông báo", "Vui lòng quét video trước!");
            resetStopState();
            return;
        }
        
        let activeCount = 0;
        let filledCount = 0;
        for (let i = 0; i < videos.length; i++) {
            const card = document.getElementById(`video-card-${i}`);
            const isChecked = card ? card.querySelector('.video-select-checkbox').checked : true;
            if (isChecked) {
                activeCount++;
                if (isCardGenerated(card)) {
                    filledCount++;
                }
            }
        }
        
        if (activeCount === 0) {
            await showCustomAlert("Thông báo", "Vui lòng chọn ít nhất 1 video để tạo nội dung!");
            resetStopState();
            return;
        }

        // Ask the user if they want to skip existing content (default is Yes if resuming from crash)
        let skipExisting = false;
        if (filledCount > 0) {
            skipExisting = await showCustomConfirm(
                "Phát hiện nội dung có sẵn",
                `Có ${filledCount}/${activeCount} video đã có sẵn nội dung.\n\nBạn có muốn BỎ QUA chúng và chỉ tạo nội dung cho các video còn trống không?\n(Chọn "Xác nhận" để tiếp tục từ video bị treo trước đó, hoặc "Hủy" để viết lại toàn bộ từ đầu)`
            );
        }
        
        const promptTemplate = document.getElementById('ai-prompt').value;
        const btnText = btnAiGen.innerHTML;
        btnAiGen.disabled = true;
        if (btnStopAiGen) btnStopAiGen.disabled = false;

        let successCount = 0;
        let processedCount = 0;
        let consecutiveFailures = 0;
        const maxConsecutiveFailures = 5;

        for (let i = 0; i < videos.length; i++) {
            if (stopRequested) break;
            const card = document.getElementById(`video-card-${i}`);
            const isChecked = card ? card.querySelector('.video-select-checkbox').checked : true;
            if (!isChecked) continue;

            // Auto-skip filled cards if requested
            if (skipExisting && isCardGenerated(card)) {
                console.log(`Bỏ qua video đã có sẵn nội dung: ${videos[i].filename}`);
                setCardBorderState(card, "var(--success)");
                successCount++;
                continue;
            }

            processedCount++;
            
            // Apply delay between requests (skipping first processed card)
            if (processedCount > 1) {
                btnAiGen.textContent = `⏳ Giãn cách chống nghẽn API (${processedCount - 1}/${activeCount})...`;
                await new Promise(resolve => setTimeout(resolve, 5000));
                if (stopRequested) break;
            }

            let attempt = 0;
            const maxAttempts = 3;
            let success = false;

            while (attempt < maxAttempts && !success) {
                if (stopRequested) break;
                attempt++;
                btnAiGen.textContent = `⏳ Đang gọi AI (${processedCount}/${activeCount}) - Thử lần ${attempt}...`;
                setCardBorderState(card, "var(--warning)");

                try {
                    const controller = new AbortController();
                    const timeoutId = setTimeout(() => controller.abort(), 60000); // 60s timeout limit

                    const res = await fetch('/api/generate-content', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ videos: [videos[i]], prompt: promptTemplate }),
                        signal: controller.signal
                    });
                    clearTimeout(timeoutId);
                    
                    const data = await res.json();
                    if (res.status === 499 || data.stopped) {
                        stopRequested = true;
                        break;
                    }
                    
                    if (data.success && data.results.length > 0) {
                        const resData = data.results[0];
                        if (card) {
                            card.querySelector('.yt-title').value = resData.youtube?.title || '';
                            card.querySelector('.yt-desc').value = resData.youtube?.description || '';
                            card.querySelector('.tt-desc').value = resData.tiktok?.description || '';
                            card.querySelector('.fb-desc').value = resData.facebook?.description || '';
                            card.querySelector('.ig-desc').value = resData.instagram?.description || '';
                            card.querySelector('.x-desc').value = resData.x?.description || '';
                            card.querySelector('.th-desc').value = resData.threads?.description || '';
                        }
                        await evaluateCardQuality(card, videos[i], { silent: true });
                        setCardBorderState(card, "var(--success)");
                        successCount++;
                        success = true;
                        consecutiveFailures = 0; // Reset consecutive failures count
                    } else {
                        throw new Error(data.error || 'API trả về kết quả lỗi');
                    }
                } catch (e) {
                    console.error(`Lỗi lần thử ${attempt} cho video ${videos[i].filename}:`, e);
                    if (attempt < maxAttempts) {
                        btnAiGen.textContent = `⏳ Treo/Lỗi API. Tự động thử lại sau 10 giây...`;
                        await new Promise(resolve => setTimeout(resolve, 10000));
                        if (stopRequested) break;
                    } else {
                        // All attempts for this video failed
                        setCardBorderState(card, "red");
                        consecutiveFailures++;

                        if (consecutiveFailures >= maxConsecutiveFailures) {
                            btnAiGen.innerHTML = btnText;
                            btnAiGen.disabled = false;
                            resetStopAiGenLabel();
                            resetStopState();
                            await showCustomAlert("Lỗi Nghiêm Trọng", `Đã xảy ra lỗi liên tiếp ${maxConsecutiveFailures} video.\n\nTiến trình bị tạm dừng để kiểm tra mạng/API key.`);
                            return;
                        }

                        // Cooling period to let API recover, then proceed to next video automatically (unattended recovery)
                        btnAiGen.textContent = `⚠️ Lỗi video. Tự động chuyển video tiếp theo sau 30 giây...`;
                        await new Promise(resolve => setTimeout(resolve, 30000));
                        if (stopRequested) break;
                    }
                }
            }

            if (stopRequested) break;
        }

        if (stopRequested) {
            btnAiGen.innerHTML = btnText;
            btnAiGen.disabled = false;
            resetStopAiGenLabel();
            resetStopState();
            await showCustomAlert("Đã dừng", "Tiến trình tạo nội dung bằng AI đã được dừng.");
            return;
        }

        btnAiGen.textContent = `✅ Hoàn tất AI (${successCount}/${activeCount})`;
        setTimeout(() => {
            btnAiGen.innerHTML = btnText;
            btnAiGen.disabled = false;
            resetStopAiGenLabel();
            resetStopState();
        }, 3000);
    });

    if (btnStopAiGen) {
        btnStopAiGen.addEventListener('click', async () => {
            requestLocalStop();
            btnStopAiGen.innerHTML = stopAiGenStoppingHtml;
            await requestRemoteStopIfNeeded();
            btnStopAiGen.disabled = true;
        });
    }

    if (btnStopBatch) {
        btnStopBatch.addEventListener('click', async () => {
            requestLocalStop();
            setProcessMode('batch');
            btnStopBatch.innerHTML = stopBatchStoppingHtml;
            const stopData = await requestRemoteStopIfNeeded();
            if (stopData?.status === 'stopped') {
                resetBatchUi();
                return;
            }
            btnStopBatch.disabled = true;
        });
    }

    const VIDEO_STATUS_META = {
        queued: { label: 'Chờ xử lý', className: 'queued' },
        preparing: { label: 'Đang chuẩn bị AI', className: 'preparing' },
        running: { label: 'Đang đăng', className: 'running' },
        completed: { label: 'Hoàn tất', className: 'completed' },
        completed_with_errors: { label: 'Hoàn tất có lỗi', className: 'warning' },
        skipped_ai: { label: 'Bỏ qua do AI', className: 'warning' },
        failed: { label: 'Thất bại', className: 'error' },
        stopped: { label: 'Đã dừng', className: 'stopped' },
    };

    const PLATFORM_STATUS_META = {
        pending: { label: 'Chờ', symbol: '•', className: 'pending' },
        running: { label: 'Đang xử lý', symbol: '↻', className: 'running' },
        success: { label: 'Hoàn tất', symbol: '✓', className: 'success' },
        error: { label: 'Lỗi', symbol: '!', className: 'error' },
    };

    let openedVideoCard = null;
    let latestBatchStatus = null;

    function escapeHtmlText(value) {
        return String(value ?? '')
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#039;');
    }

    function platformLabelForCard(key) {
        if (key === 'youtube') return 'YouTube';
        if (key === 'tiktok') return 'TikTok';
        if (key === 'meta') return 'Meta';
        if (key === 'threads') return 'Threads';
        if (key === 'x') return 'X';
        return key;
    }

    function formatCompactSchedule(value) {
        const parsed = parseScheduleValue(value);
        if (!parsed) return 'Chưa đặt lịch';
        return new Intl.DateTimeFormat('vi-VN', {
            day: '2-digit',
            month: '2-digit',
            hour: '2-digit',
            minute: '2-digit',
        }).format(parsed);
    }

    function selectedPlatformKeys(card) {
        return Array.from(card.querySelectorAll('.platforms-group input[type="checkbox"]:checked'))
            .map(input => input.value);
    }

    function openVideoDetail(card) {
        if (!card) return;
        if (openedVideoCard && openedVideoCard !== card) {
            closeVideoDetail(openedVideoCard);
        }
        const overlay = card.querySelector('.video-detail-overlay');
        if (!overlay) return;
        openedVideoCard = card;
        overlay.hidden = false;
        document.body.classList.add('video-detail-open');
        requestAnimationFrame(() => overlay.classList.add('is-open'));
    }

    function closeVideoDetail(card = openedVideoCard) {
        if (!card) return;
        const overlay = card.querySelector('.video-detail-overlay');
        if (!overlay) return;
        overlay.classList.remove('is-open');
        document.body.classList.remove('video-detail-open');
        setTimeout(() => {
            if (!overlay.classList.contains('is-open')) overlay.hidden = true;
        }, 150);
        if (openedVideoCard === card) openedVideoCard = null;
    }

    function renderPlatformProgress(card, progressPlatforms = null) {
        const summary = card.querySelector('.video-summary-platforms');
        const detail = card.querySelector('.video-progress-platforms');
        const selected = progressPlatforms
            ? Object.keys(progressPlatforms)
            : selectedPlatformKeys(card);
        const items = selected.map(key => {
            const progress = progressPlatforms?.[key] || {
                key,
                label: platformLabelForCard(key),
                status: 'pending',
                error: null,
                duration: null,
            };
            const meta = PLATFORM_STATUS_META[progress.status] || PLATFORM_STATUS_META.pending;
            return { key, progress, meta };
        });

        if (summary) {
            summary.innerHTML = items.length
                ? items.map(({ key, progress, meta }) => `
                    <span class="video-platform-pill ${meta.className}" data-platform="${key}">
                        <span class="video-platform-dot">${meta.symbol}</span>${escapeHtmlText(progress.label || platformLabelForCard(key))}
                    </span>
                `).join('')
                : '<span class="video-platform-empty">Chưa chọn nền tảng</span>';
        }

        if (detail) {
            detail.innerHTML = items.length
                ? items.map(({ key, progress, meta }) => `
                    <div class="video-progress-row ${meta.className}" data-platform="${key}">
                        <div class="video-progress-platform-name">
                            <span class="video-progress-symbol">${meta.symbol}</span>
                            <span>${escapeHtmlText(progress.label || platformLabelForCard(key))}</span>
                        </div>
                        <div class="video-progress-platform-result">
                            <strong>${meta.label}</strong>
                            ${progress.duration ? `<span>${progress.duration}</span>` : ''}
                            ${progress.error ? `<span class="video-progress-error" title="${escapeHtmlText(progress.error)}">${escapeHtmlText(vi.message(progress.error))}</span>` : ''}
                        </div>
                    </div>
                `).join('')
                : '<div class="video-progress-empty">Chưa chọn nền tảng để đăng.</div>';
        }

        return items;
    }

    function updateVideoProgressVisuals(card, progress = null) {
        if (!card) return;
        const platforms = progress?.platforms || null;
        const platformItems = renderPlatformProgress(card, platforms);
        const total = platformItems.length;
        const done = platformItems.filter(({ progress: item }) => ['success', 'error'].includes(item.status)).length;
        let percent = total > 0 ? Math.round((done / total) * 100) : 0;
        if (progress?.status === 'completed' || progress?.status === 'completed_with_errors') percent = 100;

        const statusKey = progress?.status || 'queued';
        const statusMeta = VIDEO_STATUS_META[statusKey] || VIDEO_STATUS_META.queued;
        card.dataset.processStatus = statusKey;

        card.querySelectorAll('.video-summary-status, .video-detail-status').forEach(element => {
            element.textContent = statusMeta.label;
            element.className = `${element.classList.contains('video-detail-status') ? 'video-detail-status' : 'video-summary-status'} ${statusMeta.className}`;
        });

        card.querySelectorAll('.video-progress-fill').forEach(fill => {
            fill.style.width = `${percent}%`;
        });
        card.querySelectorAll('.video-progress-text').forEach(text => {
            text.textContent = total > 0 ? `${done}/${total} nền tảng · ${percent}%` : 'Chưa chọn nền tảng';
        });

        const errorBox = card.querySelector('.video-detail-error');
        const errorMessages = [];
        if (progress?.error) errorMessages.push(vi.message(progress.error));
        if (platforms) {
            Object.values(platforms).forEach(item => {
                if (item?.error) errorMessages.push(`${item.label || platformLabelForCard(item.key)}: ${vi.message(item.error)}`);
            });
        }
        if (errorBox) {
            errorBox.hidden = errorMessages.length === 0;
            errorBox.textContent = errorMessages.join('\n');
        }
    }

    function refreshVideoCardSummary(card, progress = null) {
        if (!card) return;
        const timeValue = card.querySelector('.time-input')?.value || progress?.schedule_time || '';
        const scheduleLabel = card.querySelector('.video-summary-schedule');
        if (scheduleLabel) scheduleLabel.textContent = formatCompactSchedule(timeValue);
        updateVideoProgressVisuals(card, progress);
    }

    function applyBatchProgress(statusData) {
        if (!statusData) return;
        latestBatchStatus = statusData;
        const byFilename = new Map((statusData.videos || []).map(item => [item.filename, item]));
        videos.forEach((video, index) => {
            const card = document.getElementById(`video-card-${index}`);
            if (!card) return;
            refreshVideoCardSummary(card, byFilename.get(video.filename) || null);
        });
    }

    async function syncBatchProgressOnce() {
        try {
            const response = await fetch('/api/batch-status', { cache: 'no-store' });
            if (!response.ok) return;
            applyBatchProgress(await response.json());
        } catch (error) {
            console.warn('Không đồng bộ được progress video:', error);
        }
    }

    document.addEventListener('keydown', event => {
        if (event.key === 'Escape' && openedVideoCard) {
            closeVideoDetail(openedVideoCard);
        }
    });

    function renderVideos() {
        videoList.innerHTML = '';
        videos.forEach((vid, index) => {
            const card = document.createElement('div');
            card.className = 'video-card';
            card.id = `video-card-${index}`;
            card.innerHTML = `
                <div class="video-card-summary" tabindex="0" role="button" aria-label="Mở chi tiết video">
                    <div class="video-summary-top">
                        <input type="checkbox" class="video-select-checkbox" checked data-index="${index}" aria-label="Chọn video">
                        <div class="video-summary-icon" aria-hidden="true">▶</div>
                        <div class="video-summary-title-wrap">
                            <div class="file-name"></div>
                            <div class="video-summary-schedule">Chưa đặt lịch</div>
                        </div>
                        <span class="video-summary-status queued">Chờ xử lý</span>
                    </div>
                    <div class="video-summary-platforms"></div>
                    <div class="video-summary-progress-row">
                        <div class="video-progress-track"><span class="video-progress-fill"></span></div>
                        <span class="video-progress-text">0/0 nền tảng · 0%</span>
                    </div>
                    <button type="button" class="video-open-detail">Xem chi tiết</button>
                </div>

                <div class="video-detail-overlay" hidden>
                    <section class="video-detail-modal" role="dialog" aria-modal="true" aria-labelledby="video-detail-title-${index}">
                        <div class="video-detail-header">
                            <div class="video-detail-heading">
                                <span class="video-detail-eyebrow">Video ${index + 1}</span>
                                <h3 id="video-detail-title-${index}" class="video-detail-title"></h3>
                            </div>
                            <div class="video-detail-header-actions">
                                <span class="video-detail-status queued">Chờ xử lý</span>
                                <button type="button" class="icon-button video-detail-close" aria-label="Đóng chi tiết">×</button>
                            </div>
                        </div>

                        <div class="video-detail-scroll">
                            <div class="video-detail-progress-card">
                                <div class="video-detail-progress-top">
                                    <div>
                                        <strong>Tiến trình đăng</strong>
                                        <span class="video-progress-text">0/0 nền tảng · 0%</span>
                                    </div>
                                    <div class="video-progress-track"><span class="video-progress-fill"></span></div>
                                </div>
                                <div class="video-progress-platforms"></div>
                                <div class="video-detail-error" hidden></div>
                            </div>

                            <div class="video-detail-section schedule-detail-section">
                                <div class="form-group schedule-time">
                                    <label>Ngày giờ đăng</label>
                                    <input type="datetime-local" class="time-input" data-index="${index}">
                                </div>
                                <div class="schedule-warning" hidden>
                                    <span class="schedule-warning-icon">⚠</span>
                                    <span class="schedule-warning-text"></span>
                                </div>
                            </div>

                            <div class="video-detail-section">
                                <div class="form-group">
                                    <label>Kịch bản (từ danh_sach_video.xlsx):</label>
                                    <textarea class="script-input" rows="4" placeholder="Kịch bản video..." readonly></textarea>
                                </div>
                            </div>

                            <div class="video-detail-section platform-content-grid">
                        <div class="form-group">
                            <label>YouTube (tiêu đề và mô tả):</label>
                            <input type="text" class="yt-title" placeholder="Tiêu đề YouTube...">
                            <textarea class="yt-desc" rows="2" placeholder="Mô tả YouTube..."></textarea>
                        </div>
                        <div class="form-group">
                            <label>TikTok (mô tả):</label>
                            <textarea class="tt-desc" rows="2" placeholder="Mô tả TikTok..."></textarea>
                        </div>
                        <div class="form-group">
                            <label>Meta (Facebook / Instagram):</label>
                            <textarea class="fb-desc" rows="2" placeholder="Mô tả Facebook..."></textarea>
                            <textarea class="ig-desc" rows="2" placeholder="Mô tả Instagram..."></textarea>
                        </div>
                        <div class="form-group">
                            <label>X & Threads:</label>
                            <textarea class="x-desc" rows="2" placeholder="Mô tả X (Twitter)..."></textarea>
                            <textarea class="th-desc" rows="2" placeholder="Mô tả Threads..."></textarea>
                        </div>
                    </div>

                            <div class="video-detail-section quality-analysis" data-quality-fresh="false">
                        <div class="quality-analysis-header">
                            <div>
                                <strong>Phân tích chất lượng nội dung</strong>
                                <span>TF-IDF và độ tương đồng cosin</span>
                            </div>
                            <span class="quality-status">CHƯA ĐÁNH GIÁ</span>
                        </div>
                        <div class="quality-metrics">
                            <div><span>Mức độ liên quan</span><strong data-quality-metric="relevance">—</strong></div>
                            <div><span>Độ phủ từ khóa</span><strong data-quality-metric="keywords">—</strong></div>
                            <div><span>Phù hợp nền tảng</span><strong data-quality-metric="platform">—</strong></div>
                            <div><span>Điểm tổng hợp</span><strong data-quality-metric="overall">—</strong></div>
                        </div>
                        <div class="quality-controls">
                            <input class="quality-keywords" type="text" placeholder="Từ khóa mục tiêu, phân cách bằng dấu phẩy (tùy chọn)">
                            <button type="button" class="btn secondary quality-evaluate-btn">Đánh giá lại</button>
                        </div>
                        <p class="quality-hint">Điểm hỗ trợ bước duyệt; không tự động phê duyệt hoặc đăng nội dung.</p>
                            </div>

                            <div class="video-detail-section">
                                <div class="form-group">
                                    <label>Đăng lên các nền tảng:</label>
                                    <div class="platforms-group" data-index="${index}">
                                        <label class="checkbox-label"><input type="checkbox" value="youtube" checked> YouTube</label>
                                        <label class="checkbox-label"><input type="checkbox" value="tiktok" checked> TikTok</label>
                                        <label class="checkbox-label"><input type="checkbox" value="meta" checked> <span class="meta-platform-label">Meta (FB/IG)</span></label>
                                        <label class="checkbox-label"><input type="checkbox" value="x" checked> X (Twitter)</label>
                                        <label class="checkbox-label"><input type="checkbox" value="threads" checked> Threads</label>
                                    </div>
                                </div>
                            </div>
                        </div>
                    </section>
                </div>
            `;
            videoList.appendChild(card);
            card.querySelector('.file-name').textContent = vid.filename;
            card.querySelector('.video-detail-title').textContent = vid.filename;
            card.querySelector('.script-input').value = vid.script || '';

            const summary = card.querySelector('.video-card-summary');
            const openButton = card.querySelector('.video-open-detail');
            const closeButton = card.querySelector('.video-detail-close');
            const detailOverlay = card.querySelector('.video-detail-overlay');
            const openDetail = () => openVideoDetail(card);
            openButton.addEventListener('click', event => {
                event.stopPropagation();
                openDetail();
            });
            summary.addEventListener('click', event => {
                if (event.target.closest('input, button, label')) return;
                openDetail();
            });
            summary.addEventListener('keydown', event => {
                if ((event.key === 'Enter' || event.key === ' ') && !event.target.closest('input, button')) {
                    event.preventDefault();
                    openDetail();
                }
            });
            closeButton.addEventListener('click', () => closeVideoDetail(card));
            detailOverlay.addEventListener('click', event => {
                if (event.target === detailOverlay) closeVideoDetail(card);
            });

            const timeInput = card.querySelector('.time-input');
            enhanceDateTimeInput(timeInput);
            timeInput.addEventListener('change', () => {
                refreshScheduleCardState(card);
                refreshVideoCardSummary(card, latestBatchStatus?.videos?.find(item => item.filename === vid.filename) || null);
            });
            card.querySelector('.quality-evaluate-btn').addEventListener('click', () => {
                evaluateCardQuality(card, vid);
            });
            card.querySelector('.quality-keywords').addEventListener('input', () => markCardQualityStale(card));
            card.querySelectorAll('.yt-title, .yt-desc, .tt-desc, .fb-desc, .ig-desc, .x-desc, .th-desc').forEach(field => {
                field.addEventListener('input', () => markCardQualityStale(card));
            });
            card.querySelectorAll('.platforms-group input[type="checkbox"]').forEach(checkbox => {
                checkbox.addEventListener('change', () => {
                    refreshScheduleCardState(card);
                    refreshVideoCardSummary(card, latestBatchStatus?.videos?.find(item => item.filename === vid.filename) || null);
                });
            });
            card.querySelector('.video-select-checkbox').addEventListener('change', event => {
                card.classList.toggle('is-unselected', !event.target.checked);
            });
            refreshVideoCardSummary(card);
        });
        applyProfileSettingsToVideoCards();
        document.querySelectorAll('.video-card').forEach(refreshScheduleCardState);
        document.querySelectorAll('.video-card').forEach(card => refreshVideoCardSummary(card));
        syncBatchProgressOnce();
    }

    function applySchedule() {
        if (videos.length === 0) return;
        
        const startStr = document.getElementById('start-time').value;
        if (!startStr) return;
        
        const startDate = new Date(startStr);
        const intervalDays = parseInt(document.getElementById('interval-days').value) || 1;

        const timeInputs = document.querySelectorAll('.time-input');
        timeInputs.forEach((input, index) => {
            const targetDate = new Date(startDate);
            targetDate.setDate(targetDate.getDate() + (index * intervalDays));
            
            const tzoffset = targetDate.getTimezoneOffset() * 60000;
            const localISOTime = (new Date(targetDate - tzoffset)).toISOString().slice(0, 16);
            input.value = localISOTime;
            input.dispatchEvent(new Event('change', { bubbles: true }));
        });
    }
    
    // Add event listener to start date or interval to auto-recalculate
    document.getElementById('start-time').addEventListener('change', applySchedule);
    document.getElementById('interval-days').addEventListener('change', applySchedule);

    // Removed old btn-start-batch listener to prevent duplicate API calls
    function getCheckedPlatformsForAuto(card) {
        return Array.from(card.querySelectorAll('.platforms-group input[type="checkbox"]:checked')).map(cb => cb.value);
    }

    function getMissingFieldsForAuto(card, platforms) {
        const missing = [];
        if (platforms.includes('youtube')) {
            if (!card.querySelector('.yt-title').value.trim()) missing.push('YouTube title');
            if (!card.querySelector('.yt-desc').value.trim()) missing.push('YouTube description');
        }
        if (platforms.includes('tiktok') && !card.querySelector('.tt-desc').value.trim()) missing.push('TikTok description');
        if (platforms.includes('meta')) {
            if (activeProfilePlatformSettings.meta_targets.includes('facebook') && !card.querySelector('.fb-desc').value.trim()) {
                missing.push('Facebook description');
            }
            if (activeProfilePlatformSettings.meta_targets.includes('instagram') && !card.querySelector('.ig-desc').value.trim()) {
                missing.push('Instagram description');
            }
        }
        if (platforms.includes('x') && !card.querySelector('.x-desc').value.trim()) missing.push('X description');
        if (platforms.includes('threads') && !card.querySelector('.th-desc').value.trim()) missing.push('Threads description');
        return missing;
    }

    function fillEmptyContentForAuto(card, data) {
        if (!card.querySelector('.yt-title').value.trim()) card.querySelector('.yt-title').value = data.youtube?.title || '';
        if (!card.querySelector('.yt-desc').value.trim()) card.querySelector('.yt-desc').value = data.youtube?.description || '';
        if (!card.querySelector('.tt-desc').value.trim()) card.querySelector('.tt-desc').value = data.tiktok?.description || '';
        if (!card.querySelector('.fb-desc').value.trim()) card.querySelector('.fb-desc').value = data.facebook?.description || '';
        if (!card.querySelector('.ig-desc').value.trim()) card.querySelector('.ig-desc').value = data.instagram?.description || '';
        if (!card.querySelector('.x-desc').value.trim()) card.querySelector('.x-desc').value = data.x?.description || '';
        if (!card.querySelector('.th-desc').value.trim()) card.querySelector('.th-desc').value = data.threads?.description || '';
    }

    async function generateMissingContentForAuto(video, card, promptTemplate) {
        const res = await fetch('/api/generate-content', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ videos: [video], prompt: promptTemplate })
        });
        const data = await res.json();
        if (res.status === 499 || data.stopped) {
            throw new Error('STOPPED');
        }
        if (!data.success || !data.results || data.results.length === 0) {
            throw new Error(data.error || 'AI không trả về nội dung hợp lệ.');
        }
        fillEmptyContentForAuto(card, data.results[0]);
        await evaluateCardQuality(card, video, { silent: true });
    }

    async function waitForBatchReset(btnStart, oldText) {
        btnStart.disabled = true;
        const pollIntervalMs = 3000;

        while (true) {
            await new Promise(resolve => setTimeout(resolve, pollIntervalMs));

            try {
                const statusRes = await fetch('/api/batch-status');
                const statusData = await statusRes.json();
                const status = statusData.status || 'idle';
                applyBatchProgress(statusData);

                if (status === 'running') {
                    btnStart.innerHTML = '<span class="spinner"></span> Đang chạy chuỗi hẹn lịch...';
                    setProcessMode('batch');
                    continue;
                }

                if (status === 'stopping') {
                    btnStart.innerHTML = '<span class="spinner"></span> Đang dừng, chờ queue hiện tại hoàn tất...';
                    setProcessMode('batch');
                    continue;
                }

                btnStart.disabled = false;
                btnStart.innerHTML = oldText;
                resetStopBatchLabel();
                resetStopState();

                if (status === 'completed') {
                    await showCustomAlert("Hoàn tất", "Chuỗi hẹn lịch đã hoàn tất. Hệ thống đã trở về trạng thái ban đầu.");
                } else if (status === 'failed') {
                    await showCustomAlert("Có lỗi", statusData.message || "Chuỗi hẹn lịch bị lỗi. Nút đã được reset để bạn có thể chạy lại.");
                } else if (status === 'stopped') {
                    await showCustomAlert("Đã dừng", statusData.message || "Chuỗi hẹn lịch đã được dừng.");
                }
                return;
            } catch (e) {
                console.error("Lỗi kiểm tra trạng thái batch:", e);
                btnStart.innerHTML = '<span class="spinner"></span> Đang chạy, chờ server phản hồi...';
            }
        }
    }

    document.getElementById('btn-start-batch').addEventListener('click', async (event) => {
        event.preventDefault();
        event.stopImmediatePropagation();
        stopRequested = false;
        setProcessMode('batch');

        if (videos.length === 0) {
            await showCustomAlert("Thông báo", "Vui lòng quét video trước!");
            resetStopState();
            return;
        }

        let activeCount = 0;
        for (let i = 0; i < videos.length; i++) {
            const card = document.getElementById(`video-card-${i}`);
            const isChecked = card ? card.querySelector('.video-select-checkbox').checked : true;
            if (isChecked) activeCount++;
        }
        if (activeCount === 0) {
            await showCustomAlert("Thông báo", "Vui lòng chọn ít nhất 1 video để tiến hành lên lịch!");
            resetStopState();
            return;
        }

        const profileSelect = document.getElementById('profile-select');
        const selectedProfile = profileSelect.value;
        const selectedProfileText = profileSelect.options[profileSelect.selectedIndex].text;

        const scheduleErrors = [];
        for (let i = 0; i < videos.length; i++) {
            const card = document.getElementById(`video-card-${i}`);
            const isChecked = card ? card.querySelector('.video-select-checkbox').checked : true;
            if (!isChecked || !card) continue;

            refreshScheduleCardState(card);
            if (!card.classList.contains('schedule-invalid')) continue;

            const timeVal = card.querySelector('.time-input').value;
            const platforms = getCheckedPlatformsForAuto(card);
            const violations = getScheduleViolations(timeVal, platforms);
            if (violations.length > 0) {
                const detailLines = violations
                    .map(item => `- ${item.label}: ${item.message}`)
                    .join('\n');
                scheduleErrors.push(`Video "${videos[i].filename}"\n${detailLines}`);
            }
        }

        if (scheduleErrors.length > 0) {
            await showCustomAlert(
                'Lỗi thời gian hẹn lịch',
                `Có video đang vượt giới hạn của nền tảng đã chọn:\n\n${scheduleErrors.join('\n\n')}`
            );
            resetStopState();
            return;
        }

        const warning = [
            `Nút này sẽ bắt đầu quy trình tự động trên Profile: [${selectedProfileText}]`,
            "1. Kiểm tra các nền tảng đã chọn của các video được chọn.",
            "2. Nếu nền tảng chưa có tiêu đề/mô tả, hệ thống sẽ gọi AI viết bổ sung.",
            "3. Sau đó chương trình sẽ tự động chạy đặt lịch/đăng bài trên Chrome.",
            "",
            "Hãy chắc chắn Chrome profile này đã đăng nhập đầy đủ các nền tảng.",
            "Tiếp tục chạy tự động?"
        ].join("\n");
        
        const confirmed = await showCustomConfirm("Xác nhận chạy tự động", warning);
        if (!confirmed) {
            resetStopState();
            return;
        }

        const btnStart = document.getElementById('btn-start-batch');
        const oldText = btnStart.innerHTML;
        const promptTemplate = document.getElementById('ai-prompt').value;
        const payload = [];
        const minTimeMs = Date.now() + (61 * 60 * 1000);

        btnStart.disabled = true;
        btnStart.innerHTML = '<span class="spinner"></span> Đang xử lý...';
        
        try {
            for (let i = 0; i < videos.length; i++) {
                const card = document.getElementById(`video-card-${i}`);
                const isChecked = card ? card.querySelector('.video-select-checkbox').checked : true;
                if (!isChecked) continue;

                const timeVal = card.querySelector('.time-input').value;
                if (!timeVal) {
                    await showCustomAlert("Thiếu thông tin", `Vui lòng chọn ngày giờ đăng cho video "${videos[i].filename}"!`);
                    btnStart.disabled = false;
                    btnStart.innerHTML = oldText;
                    return;
                }
                if (new Date(timeVal).getTime() < minTimeMs) {
                    await showCustomAlert("Lỗi thời gian", `Lỗi ở video "${videos[i].filename}":\nThời gian hẹn lịch phải sau ít nhất 1 tiếng kể từ hiện tại.`);
                    btnStart.disabled = false;
                    btnStart.innerHTML = oldText;
                    resetStopState();
                    return;
                }

                const platforms = getCheckedPlatformsForAuto(card);
                const missing = getMissingFieldsForAuto(card, platforms);
                if (missing.length > 0) {
                    card.style.borderColor = "var(--primary)";
                }

                payload.push({
                    filename: videos[i].filename,
                    schedule_time: timeVal.replace('T', ' '),
                    content: {
                        youtube: {
                            title: card.querySelector('.yt-title').value,
                            description: card.querySelector('.yt-desc').value
                        },
                        tiktok: {
                            title: '',
                            description: card.querySelector('.tt-desc').value
                        },
                        facebook: {
                            title: '',
                            description: card.querySelector('.fb-desc').value
                        },
                        instagram: {
                            title: '',
                            description: card.querySelector('.ig-desc').value
                        },
                        x: {
                            title: '',
                            description: card.querySelector('.x-desc').value
                        },
                        threads: {
                            title: '',
                            description: card.querySelector('.th-desc').value
                        }
                    },
                    platforms: platforms,
                    meta_targets: activeProfilePlatformSettings.meta_targets
                });
            }

            const autoShutdown = document.getElementById('auto-shutdown-checkbox')?.checked || false;
            btnStart.innerHTML = '<span class="spinner"></span> Đang gửi smart batch...';
            const res = await fetch('/api/start-smart-batch', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ batch: payload, prompt: promptTemplate, click_post: true, profile: selectedProfile, auto_shutdown: autoShutdown })
            });
            const data = await res.json();
            if (data.success) {
                btnStart.innerHTML = '<span class="spinner"></span> Đang chạy chuỗi hẹn lịch...';
                await syncBatchProgressOnce();
                await waitForBatchReset(btnStart, oldText);
            } else if (data.stopped) {
                resetBatchUi();
                await showCustomAlert("Đã dừng", data.error || "Tiến trình đã được dừng trước khi bắt đầu.");
            } else {
                const details = Array.isArray(data.details) && data.details.length
                    ? `\n\n${data.details.join('\n\n')}`
                    : '';
                await showCustomAlert("Lỗi", "Lỗi: " + (data.error || 'Không thể khởi chạy batch') + details);
                btnStart.disabled = false;
                btnStart.innerHTML = oldText;
                resetStopState();
            }
        } catch (e) {
            console.error(e);
            await showCustomAlert("Lỗi Hệ Thống", "Lỗi trong quá trình tự động viết mô tả hoặc gửi batch: " + e.message);
            btnStart.disabled = false;
            btnStart.innerHTML = oldText;
            resetStopState();
        }
    }, true);

    document.getElementById('btn-setup-profile').addEventListener('click', async () => {
        const profileSelect = document.getElementById('profile-select');
        const selectedProfile = profileSelect.value;
        const selectedProfileText = profileSelect.options[profileSelect.selectedIndex].text;
        
        const confirmed = await showCustomConfirm(
            "Đăng nhập & Thiết lập Kênh",
            `Hệ thống sẽ mở một cửa sổ Chrome mới để đăng nhập tài khoản cho Profile: [${selectedProfileText}].\n\nHãy đăng nhập thủ công các nền tảng mong muốn rồi TỰ TAY ĐÓNG cửa sổ Chrome đó để hoàn tất.\n\nTiến hành mở trình duyệt?`
        );
        if (!confirmed) return;
        
        const btnSetup = document.getElementById('btn-setup-profile');
        const oldHtml = btnSetup.innerHTML;
        btnSetup.disabled = true;
        btnSetup.innerHTML = '<span class="spinner"></span> Đang thiết lập...';
        btnSetup.style.background = 'var(--secondary-hover)';
        
        try {
            const res = await fetch('/api/setup-profile', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ profile: selectedProfile })
            });
            const data = await res.json();
            if (data.success) {
                btnSetup.innerHTML = '✅ Đã thiết lập';
                btnSetup.style.background = 'var(--success)';
                btnSetup.style.boxShadow = '0 0 10px rgba(16, 185, 129, 0.4)';
                await showCustomAlert("Hoàn tất", `Đã lưu trạng thái đăng nhập thành công cho Profile [${selectedProfileText}]!`);
            } else {
                await showCustomAlert("Lỗi", "Không thể hoàn tất thiết lập: " + data.error);
                btnSetup.innerHTML = oldHtml;
                btnSetup.style.background = '';
                btnSetup.style.boxShadow = '';
            }
        } catch (e) {
            console.error(e);
            await showCustomAlert("Lỗi", "Có lỗi xảy ra: " + e.message);
            btnSetup.innerHTML = oldHtml;
            btnSetup.style.background = '';
            btnSetup.style.boxShadow = '';
        } finally {
            btnSetup.disabled = false;
            // Restore button styling after 4 seconds
            setTimeout(() => {
                btnSetup.innerHTML = oldHtml;
                btnSetup.style.background = '';
                btnSetup.style.boxShadow = '';
            }, 4000);
        }
    });
});
