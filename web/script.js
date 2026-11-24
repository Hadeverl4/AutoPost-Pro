document.addEventListener('DOMContentLoaded', () => {
    const vi = window.AutoPostVi;
    const videoDetailOverlays = new WeakMap();
    const videoContentActivity = new WeakMap();
    function cardContentActivity(card) {
        if (!videoContentActivity.has(card)) videoContentActivity.set(card, {stt: '', ai: '', sttError: '', aiError: ''});
        return videoContentActivity.get(card);
    }
    function videoField(card, selector) {
        const node = card?.querySelector(selector);
        if (node) return node;
        const overlay = videoDetailOverlays.get(card);
        return overlay?.matches(selector) ? overlay : overlay?.querySelector(selector) || null;
    }
    function videoFields(card, selector) {
        if (!card) return [];
        const nodes = [...card.querySelectorAll(selector)];
        const overlay = videoDetailOverlays.get(card);
        if (overlay && !card.contains(overlay)) nodes.push(...overlay.querySelectorAll(selector));
        return nodes;
    }
    window.AutoPostVideoFields = {one: videoField, all: videoFields};

    // Preserve existing inputs, listeners and IDs while presenting a clear publish workflow.
    const workspace = document.querySelector('.workspace');
    const channelPanel = workspace?.querySelector('.settings-panel');
    const videoPanel = document.querySelector('.dashboard-panel');
    if (workspace && channelPanel && videoPanel) {
        const scheduleFields = channelPanel.querySelector(':scope > .form-row:not(.profile-row)');
        const scheduleStrategy = channelPanel.querySelector(':scope > .schedule-strategy');
        const promptFields = channelPanel.querySelector(':scope > .ai-prompt-group');
        const aiActions = channelPanel.querySelector(':scope > .action-buttons');
        const publishActions = videoPanel.querySelector('.dashboard-header-actions');
        const createStep = (number, heading, description, className) => {
            const section = document.createElement('section');
            section.className = `panel glass workflow-step ${className}`;
            const header = document.createElement('div');
            header.className = 'section-heading';
            header.innerHTML = `<span class="section-index">${number}</span><div><h2>${heading}</h2><p>${description}</p></div>`;
            section.append(header);
            return section;
        };
        channelPanel.classList.add('workflow-step');
        const channelHeading = channelPanel.querySelector('.section-heading');
        if (channelHeading) {
            channelHeading.querySelector('h2').textContent = '1. Chọn hồ sơ và nền tảng đăng';
            channelHeading.querySelector('p').textContent = 'Chọn kênh, đăng nhập và chọn các nền tảng cần đăng.';
        }
        videoPanel.classList.add('workflow-step');
        videoPanel.querySelector('.dashboard-header-summary h2').childNodes[0].textContent = '2. Upload video và kịch bản ';
        const schedulePanel = createStep('03', '3. Thiết lập lịch đăng', 'Chọn chiến lược, ngày giờ bắt đầu, xem trước và áp dụng lịch trong cùng một chỗ.', 'workflow-schedule');
        const aiPanel = createStep('04', '4. Xử lý nội dung video', 'Chuyển giọng nói thành kịch bản bằng Whisper STT, tạo hoặc tạo lại tiêu đề và mô tả bằng Gemini.', 'workflow-ai');
        const publishPanel = createStep('05', '5. Kiểm tra và bắt đầu đăng', 'Xác nhận video, kênh, nội dung và lịch trước khi chạy chuỗi đăng.', 'workflow-publish');
        if (scheduleStrategy) schedulePanel.append(scheduleStrategy);
        if (scheduleFields) schedulePanel.append(scheduleFields);
        if (promptFields) aiPanel.append(promptFields);
        if (aiActions) aiPanel.append(aiActions);
        const sttActions = document.createElement('div');
        sttActions.className = 'batch-stt-actions';
        sttActions.innerHTML = '<button id="btn-batch-stt" type="button" class="btn secondary" title="Chép lời hàng loạt các video đã chọn chưa có kịch bản">STT video đã chọn</button><span id="batch-stt-status" role="status">Chỉ chạy với video chưa có kịch bản; không ghi đè bản đã có.</span>';
        aiActions?.prepend(sttActions.querySelector('#btn-batch-stt'));
        aiActions?.append(sttActions.querySelector('#batch-stt-status'));
        if (publishActions) publishPanel.append(publishActions);
        channelPanel.after(publishPanel);
        videoPanel.after(schedulePanel, aiPanel);
        const chooseVideos = document.createElement('button');
        chooseVideos.type = 'button';
        chooseVideos.className = 'btn primary workflow-next';
        chooseVideos.textContent = 'Bước 2: Chọn video →';
        chooseVideos.addEventListener('click', () => {
            document.getElementById('video-tab').click();
            document.getElementById('video-tab').focus();
        });
        channelPanel.append(chooseVideos);
        const continueSchedule = document.createElement('button');
        continueSchedule.type = 'button';
        continueSchedule.className = 'btn primary workflow-next';
        continueSchedule.textContent = 'Bước 3: Thiết lập lịch đăng →';
        continueSchedule.addEventListener('click', () => {
            schedulePanel.scrollIntoView({ block: 'start' });
            schedulePanel.querySelector('button')?.focus({ preventScroll: true });
        });
        videoPanel.append(continueSchedule);
        const videoHeader = videoPanel.querySelector('.dashboard-header');
        videoHeader?.insertAdjacentHTML('afterend', '<p class="workflow-hint">Bước 2: Upload và chọn video, mở chi tiết để xem hoặc chỉnh kịch bản. Sau đó thiết lập lịch đăng ở bước 3 ngay bên dưới.</p>');
    }
    // Activity feed uses textContent, never injects log text as HTML.
    const activityFeed = document.getElementById('activity-feed');
    const activityConnection = document.getElementById('activity-connection');
    const activityModes=[...document.querySelectorAll('[data-activity-view]')];
    let activityView='friendly';
    try{const saved=localStorage.getItem('autopost.activity.view');if(['friendly','terminal'].includes(saved))activityView=saved;}catch(_){/* View preferences are optional. */}
    function setActivityView(mode){
        if(!activityFeed)return;activityFeed.dataset.view=mode;
        activityModes.forEach(button=>button.setAttribute('aria-pressed',String(button.dataset.activityView===mode)));
        try{localStorage.setItem('autopost.activity.view',mode);}catch(_){}
    }
    activityModes.forEach(button=>button.addEventListener('click',()=>setActivityView(button.dataset.activityView)));
    setActivityView(activityView);
    let lastActivityId = 0;
    let activityRequestRunning = false;
    async function pollActivity() {
        if (!activityFeed || activityRequestRunning || document.hidden) return;
        activityRequestRunning = true;
        try {
            const response = await fetch(`/api/activity-log?after=${lastActivityId}`);
            if (!response.ok) throw new Error('Không đọc được nhật ký.');
            const data = await response.json();
            if (data.events?.length) {
                const follow=activityFeed.scrollHeight-activityFeed.scrollTop-activityFeed.clientHeight<40;
                activityFeed.querySelector('.activity-empty')?.remove();
                for (const entry of data.events) {
                    const row = document.createElement('div');
                    row.className = 'activity-entry';
                    row.dataset.level = entry.level;
                    const time = document.createElement('time');
                    time.dateTime=entry.time||'';
                    const clock=document.createElement('span');clock.className='activity-clock';clock.textContent=(entry.time||'').slice(11,19);
                    const timestamp=document.createElement('span');timestamp.className='activity-timestamp';timestamp.textContent=entry.time||'';time.append(clock,timestamp);
                    const category = document.createElement('span');
                    category.className = 'activity-category';
                    category.textContent = ({stt:'Whisper',upload:'Upload',ai:'Gemini',draft:'Nháp',system:'Hệ thống',terminal:'Tiến trình đăng'})[entry.category] || 'Hoạt động';
                    const message = document.createElement('span');
                    message.className='activity-message';
                    message.textContent = entry.message || '';
                    const level=document.createElement('span');level.className='activity-level';level.textContent=({info:'Thông tin',success:'Hoàn tất',warning:'Cần chú ý',error:'Lỗi'})[entry.level]||'Thông tin';
                    const code=document.createElement('span');code.className='activity-code';code.textContent='['+(({info:'INFO',success:'SUCCESS',warning:'WARN',error:'ERROR'})[entry.level]||'INFO')+']';
                    row.append(time,level,code,category,message);
                    row.dataset.category = entry.category;
                    activityFeed.appendChild(row);
                    lastActivityId = Math.max(lastActivityId, Number(entry.id) || 0);
                }
                while (activityFeed.children.length > 100) activityFeed.firstElementChild.remove();
                if(follow)activityFeed.scrollTop = activityFeed.scrollHeight;
            }
            activityConnection.textContent = 'Đang theo dõi';
        } catch (error) { activityConnection.textContent = 'Mất kết nối nhật ký'; }
        finally { activityRequestRunning = false; }
    }
    pollActivity();
    setInterval(pollActivity, 2500);
    const workspaceTabs = Array.from(document.querySelectorAll('.workspace-tabs [role="tab"]'));
    function activateWorkspaceTab(tab) {
        for (const item of workspaceTabs) {
            const selected = item === tab;
            item.setAttribute('aria-selected', String(selected));
            item.tabIndex = selected ? 0 : -1;
            document.getElementById(item.getAttribute('aria-controls')).hidden = !selected;
        }
        if (tab.id === 'activity-tab') {
            pollActivity();
            activityFeed.scrollTop = activityFeed.scrollHeight;
        }
    }
    workspaceTabs.forEach((tab, index) => {
        tab.addEventListener('click', () => activateWorkspaceTab(tab));
        tab.addEventListener('keydown', event => {
            let nextIndex;
            if (event.key === 'ArrowRight') nextIndex = (index + 1) % workspaceTabs.length;
            else if (event.key === 'ArrowLeft') nextIndex = (index - 1 + workspaceTabs.length) % workspaceTabs.length;
            else if (event.key === 'Home') nextIndex = 0;
            else if (event.key === 'End') nextIndex = workspaceTabs.length - 1;
            else return;
            event.preventDefault();
            activateWorkspaceTab(workspaceTabs[nextIndex]);
            workspaceTabs[nextIndex].focus();
        });
    });
    const iconPaths = {
        sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M4.9 4.9l1.4 1.4m11.4 11.4 1.4 1.4M2 12h2m16 0h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
        moon: '<path d="M20.9 13a9 9 0 0 1-9.9-9.9A9 9 0 1 0 20.9 13Z"/>',
        refresh: '<path d="M20 11a8 8 0 0 0-14-5L3 9m0-6v6h6M4 13a8 8 0 0 0 14 5l3-3m0 6v-6h-6"/>',
        stop: '<rect x="6" y="6" width="12" height="12" rx="2"/>',
        sparkles: '<path d="m12 3 1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8L12 3Zm7 13 .8 2.2L22 19l-2.2.8L19 22l-.8-2.2L16 19l2.2-.8L19 16Z"/>',
        microphone: '<rect x="9" y="2" width="6" height="12" rx="3"/><path d="M5 10a7 7 0 0 0 14 0M12 17v5m-4 0h8"/>',
        save: '<path d="M4 3h13l3 3v15H4zM8 3v7h8V3M8 21v-8h8v8"/>',
        folder: '<path d="M3 7V5a2 2 0 0 1 2-2h5l2 3h7a2 2 0 0 1 2 2v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z"/>',
        edit: '<path d="m4 16 12-12 4 4-12 12-5 1 1-5Zm10-10 4 4"/>',
        key: '<circle cx="8" cy="15" r="5"/><path d="m11.5 11.5 8-8 2 2-2 2 1.5 1.5-2 2-1.5-1.5-2 2"/>',
        play: '<path d="m8 5 12 7-12 7V5Z"/>',
        send: '<path d="m22 2-7 20-4-9-9-4 20-7ZM11 13 22 2"/>',
        lock: '<rect x="5" y="10" width="14" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3"/>',
        unlock: '<rect x="5" y="10" width="14" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0"/>',
    };
    const iconSvg = name => `<svg class="ui-icon" viewBox="0 0 24 24" aria-hidden="true">${iconPaths[name] || iconPaths.sparkles}</svg>`;
    const installButtonIcon = (id, name) => {
        const button = document.getElementById(id);
        if (!button || button.querySelector('.ui-icon')) return;
        const initial = button.firstChild;
        if (initial?.nodeType === Node.TEXT_NODE) initial.textContent = initial.textContent.replace(/^\s*[\p{Extended_Pictographic}\uFE0F\u20E3↻⏹⚙☀☾]+\s*/u, '');
        button.insertAdjacentHTML('afterbegin', iconSvg(name) + ' ');
    };
    Object.entries({
        'btn-rename-profile': 'edit', 'btn-setup-profile': 'key',
        'btn-stop-ai-gen': 'stop', 'btn-ai-gen': 'sparkles',
        'btn-stop-batch': 'stop', 'btn-start-batch': 'play',
        'btn-refresh-publishing-health': 'refresh',
        'btn-save-profile-platforms': 'save', 'btn-save-ai-settings': 'save',
        'btn-choose-stt-model': 'folder', 'btn-save-stt-model': 'save',
        'btn-save-telegram': 'save', 'btn-test-telegram': 'send',
    }).forEach(([id, name]) => installButtonIcon(id, name));
    const themeToggle = document.getElementById('theme-toggle');
    const themeIcon = document.getElementById('theme-icon');

    function applyTheme(theme) {
        const selectedTheme = theme === 'light' ? 'light' : 'dark';
        document.documentElement.dataset.theme = selectedTheme;
        themeIcon.innerHTML = iconSvg(selectedTheme === 'dark' ? 'sun' : 'moon');
        themeToggle.setAttribute(
            'aria-label',
            selectedTheme === 'dark' ? 'Chuyển sang giao diện sáng' : 'Chuyển sang giao diện tối'
        );
        localStorage.setItem('autopostTheme', selectedTheme);
    }

    const savedTheme = localStorage.getItem('autopostTheme');
    const preferredTheme = 'dark';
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
    const accountChangePassword = document.getElementById('account-change-password');
    let accountUser = null;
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

    let accountSessionRevision = 0;
    const nativeCentralIdentity = new URLSearchParams(window.location.search).get('native_central') === '1';
    function applyAccountSession(user) {
        const revision = ++accountSessionRevision;
        ++persistentPublishingLoadSequence;
        setPersistentPanelVisible(false);
        currentPublishingUser = null;
        accountLoginLink.hidden = !nativeCentralIdentity && Boolean(user);
        accountPortalLink.hidden = nativeCentralIdentity || !user;
        accountUserChip.hidden = nativeCentralIdentity || !user;
        accountLogout.hidden = nativeCentralIdentity || !user;
        if (accountChangePassword) accountChangePassword.hidden = nativeCentralIdentity || !user;
        accountUser = nativeCentralIdentity ? null : user || null;
        for (const list of [platformHealthList, scheduleStatusList, publishTaskStatusList, publishingAttentionList, publishingScheduleCalendar]) list?.replaceChildren();
        for (const count of [persistentAccountCount, persistentScheduleCount, persistentTaskCount, persistentAttentionCount]) if (count) count.textContent = '0';
        persistentAttentionCard?.classList.remove('is-alert');
        if (persistentRuntimeState) persistentRuntimeState.textContent = '—';
        renderPublishingMonitoringMetrics(null);
        if (!user) {
            accountUserChip.textContent = '';
            accountUserChip.removeAttribute('title');
            return;
        }
        const target = portalForRole(user.role);
        accountPortalLink.href = target.href;
        accountPortalLink.textContent = target.label;
        accountUserChip.textContent = user.full_name || user.email;
        accountUserChip.title = `${user.email} · ${vi.label(user.role)}`;
        if (hasPermission(user, 'publish.read')) {
            loadPersistentPublishingStatus(user).then(() => {
                if (revision === accountSessionRevision) startPersistentPublishingRefresh(user);
            });
        }
    }

    async function loadAccountSession() {
        const revision = accountSessionRevision;
        try {
            const response = await fetch('/api/auth/session', {credentials:'same-origin', cache:'no-store'});
            const data = await response.json();
            if (revision !== accountSessionRevision) return;
            applyAccountSession(response.ok && data.authenticated ? data.user : null);
        } catch (error) {
            console.warn('Không đọc được trạng thái tài khoản; giữ Guest UI.');
            if (revision === accountSessionRevision) applyAccountSession(null);
        }
    }

    let accountTransitionPending = false;
    const accountDialog = window.AutoPostAccountDialog.install({
        trigger: accountLoginLink,
        onAuthenticated: applyAccountSession,
        canSubmit: () => currentProcessMode === 'idle' && !accountTransitionPending &&
            (window.AutoPostPublishingWorkflow?.canSwitchAccount() ?? true),
        onBusyChange: pending => { accountTransitionPending = pending; },
    });
    document.addEventListener('click', event => {
        if (accountTransitionPending && event.target.closest('#btn-ai-gen,#btn-retry-missing-ai,#btn-start-batch,#btn-batch-stt,.local-stt-btn,.video-ai-generate')) {
            event.preventDefault(); event.stopImmediatePropagation();
            if (accountLogout.disabled && !accountLogout.hidden) showCustomAlert('Đang đăng xuất', 'Hãy chờ đăng xuất hoàn tất trước khi chạy tác vụ video.');
            else accountDialog.open();
        }
    }, true);

    accountChangePassword?.addEventListener('click', () => {
        if (accountUser) accountDialog.openChangePassword(accountUser);
    });

    accountLogout?.addEventListener('click', async () => {
        if (currentProcessMode !== 'idle') {
            await showCustomAlert('Đang xử lý video', 'Hãy chờ tác vụ đang chạy hoàn tất trước khi đổi tài khoản.');
            return;
        }
        accountLogout.disabled = true;
        accountTransitionPending = true;
        try {
            const response = await fetch('/api/auth/logout', {method:'POST', credentials:'same-origin'});
            const data = await response.json();
            if (!response.ok || !data.success) throw new Error(vi.message(data.detail || data.error || 'Không thể đăng xuất.'));
            applyAccountSession(null);
            accountLoginLink.focus({preventScroll:true});
        } catch (error) { await showCustomAlert('Đăng xuất', error.message || 'Không thể kết nối đăng xuất.'); }
        finally { accountTransitionPending = false; accountLogout.disabled = false; }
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

    let shutdownConfirmOpen = false;
    async function requestShutdown() {
        if (shutdownConfirmOpen || document.querySelector('#custom-modal.show')) return;
        shutdownConfirmOpen = true;
        let statusLabel = 'idle';
        try {
            const statusRes = await fetch('/api/batch-status', {signal: AbortSignal.timeout(2000)});
            const statusData = await statusRes.json();
            statusLabel = statusData.status || 'idle';
        } catch (error) {
            console.warn('Không đọc được batch status trước khi tắt tool:', error);
        }

        const message = [
            'Phiên AutoPost Pro hiện tại sẽ được tắt hoàn toàn.',
            'Backend local sẽ dừng, giao diện này sẽ mất kết nối cho đến khi bạn mở tool lại.',
            statusLabel === 'running' || statusLabel === 'stopping'
                ? 'Tắt app lúc này có thể làm gián đoạn tiến trình đang chạy.'
                : 'Hiện không có batch đang chạy.',
            '',
            window.AutoPostHasUnsavedRoute?.() ? 'Ô đăng có thay đổi chưa lưu. Thay đổi sẽ bị bỏ khi tắt.' : '',
            'Xác nhận tắt tool?'
        ].join('\n');

        const confirmed = await showCustomConfirm('Tắt AutoPost Pro', message);
        shutdownConfirmOpen = false;
        if (!confirmed) return;

        if (shutdownToggle) {
            shutdownToggle.disabled = true;
            shutdownToggle.style.opacity = '0.65';
        }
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
                if (shutdownToggle) {
                    shutdownToggle.disabled = false;
                    shutdownToggle.style.opacity = '';
                }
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
                if (shutdownToggle) {
                    shutdownToggle.disabled = false;
                    shutdownToggle.style.opacity = '';
                }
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
    }
    shutdownToggle?.addEventListener('click', () => void requestShutdown());
    window.AutoPostRequestShutdown = requestShutdown;

    let settingsCloseTimer;
    let settingsPreviousFocus;
    function openSettings() {
        clearTimeout(settingsCloseTimer);
        settingsPreviousFocus = document.activeElement;
        settingsOverlay.hidden = false;
        settingsOverlay.querySelector('.settings-modal-body').scrollTop = 0;
        document.body.classList.add('settings-open');
        requestAnimationFrame(() => settingsOverlay.classList.add('is-open'));
        settingsClose.focus({preventScroll:true});
        loadAISettings();
        loadTelegramSettings();
        loadSttModelSettings();
    }

    function closeSettings() {
        settingsOverlay.hidden = true;
        settingsOverlay.classList.remove('is-open');
        document.body.classList.remove('settings-open');
        (settingsPreviousFocus?.isConnected ? settingsPreviousFocus : settingsToggle).focus({preventScroll:true});
    }

    settingsToggle.addEventListener('click', openSettings);
    settingsClose.addEventListener('click', closeSettings);
    settingsOverlay.addEventListener('click', event => {
        if (event.target === settingsOverlay) closeSettings();
    });
    settingsOverlay.addEventListener('keydown', event => {
        if (event.key !== 'Tab') return;
        const nodes = Array.from(settingsOverlay.querySelectorAll('button:not([disabled]),input:not([disabled]),select:not([disabled]),summary'))
            .filter(node => node.checkVisibility() && node.tabIndex >= 0);
        const first = nodes[0], last = nodes[nodes.length - 1];
        if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last?.focus(); }
        else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first?.focus(); }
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

    let dialogTail = Promise.resolve();
    function appDialog(title, message, kind, initial = '') {
        const show = () => new Promise(resolve => {
            const previousFocus = document.activeElement;
            const prompt = kind === 'prompt';
            modalTitle.textContent = title;
            modalMessage.textContent = message;
            modalInput.style.display = prompt ? 'block' : 'none';
            modalInput.value = initial;
            modalBtnCancel.style.display = kind === 'alert' ? 'none' : 'inline-block';
            modalBtnCancel.textContent = 'Hủy';
            modalBtnOk.textContent = prompt ? 'Lưu' : kind === 'alert' ? 'Đồng ý' : 'Xác nhận';
            customModal.style.display = 'flex';
            customModal.classList.add('show');
            (prompt ? modalInput : kind === 'alert' ? modalBtnOk : modalBtnCancel).focus();
            if (prompt) modalInput.select();
            function finish(accepted) {
                customModal.classList.remove('show');
                modalBtnOk.removeEventListener('click', accept);
                modalBtnCancel.removeEventListener('click', cancel);
                customModal.removeEventListener('keydown', keydown);
                const result = prompt ? accepted ? modalInput.value : null : accepted;
                modalInput.style.display = 'none';
                setTimeout(() => {
                    if (!customModal.classList.contains('show')) customModal.style.display = 'none';
                }, 160);
                previousFocus?.focus({preventScroll:true});
                resolve(result);
            }
            const accept = () => finish(true), cancel = () => finish(false);
            function keydown(event) {
                if (event.key === 'Escape') {
                    event.preventDefault(); event.stopPropagation(); cancel();
                } else if (event.key === 'Enter' && event.target === modalInput) {
                    event.preventDefault(); accept();
                } else if (event.key === 'Tab') {
                    const controls = [modalInput, modalBtnCancel, modalBtnOk].filter(node =>
                        node.style.display !== 'none' && !node.disabled);
                    const index = controls.indexOf(document.activeElement);
                    event.preventDefault();
                    controls[(index + (event.shiftKey ? controls.length - 1 : 1)) % controls.length].focus();
                }
            }
            modalBtnOk.addEventListener('click', accept);
            modalBtnCancel.addEventListener('click', cancel);
            customModal.addEventListener('keydown', keydown);
        });
        const result = dialogTail.then(show);
        dialogTail = result.catch(() => {});
        return result;
    }
    function showCustomAlert(title, message) { return appDialog(title, message, 'alert'); }
    function showCustomConfirm(title, message) { return appDialog(title, message, 'confirm'); }
    function showCustomPrompt(title, message, initial = '') { return appDialog(title, message, 'prompt', initial); }
    window.AutoPostAlert = showCustomAlert;
    window.AutoPostConfirm = showCustomConfirm;
    window.AutoPostPrompt = showCustomPrompt;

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
            trigger.title = selectedOption?.text || '';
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
            const add = document.createElement('button');
            add.type = 'button'; add.className = 'themed-select-option';
            add.textContent = '+ Thêm hồ sơ kênh';
            add.addEventListener('click', () => { closeMenu(); document.getElementById('btn-add-profile')?.click(); });
            menu.appendChild(add);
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
    let dateTimeSequence=0;
    function minimumScheduleTime(zone, referenceTime = Date.now(), bufferMinutes = 0) {
        const nextMinute = new Date((Math.floor(referenceTime / 60000) + 1 + bufferMinutes) * 60000);
        let formatter;
        const options = {
            timeZone: zone || Intl.DateTimeFormat().resolvedOptions().timeZone,
            year:'numeric', month:'2-digit', day:'2-digit', hour:'2-digit', minute:'2-digit', hourCycle:'h23',
        };
        try { formatter = new Intl.DateTimeFormat('en-CA', options); }
        catch { delete options.timeZone; formatter = new Intl.DateTimeFormat('en-CA', options); }
        const parts = Object.fromEntries(formatter.formatToParts(nextMinute).map(part => [part.type, part.value]));
        return `${parts.year}-${parts.month}-${parts.day}T${parts.hour}:${parts.minute}`;
    }
    window.AutoPostMinimumScheduleTime = minimumScheduleTime;

    function enhanceDateTimeInput(input) {
        if (!input || input.dataset.themed === 'true') return input?._autoPostDateControl;
        input.dataset.themed = 'true';input.tabIndex=-1;input.setAttribute('aria-hidden','true');const lifetime=new AbortController();let closeTimer;
        const accessibleName=input.getAttribute('aria-label')||[...((input.labels?.[0]||input.closest('label'))?.childNodes||[])].filter(n=>n.nodeType===Node.TEXT_NODE).map(n=>n.textContent).join(' ').trim()||'Ngày và giờ';
        const shell = document.createElement('div');
        shell.className = 'themed-datetime-shell';
        input.parentNode.insertBefore(shell, input);
        shell.appendChild(input);
        input.classList.add('native-datetime-value');

        const trigger = document.createElement('button');
        trigger.type = 'button';
        trigger.className = 'themed-datetime-trigger';
        trigger.innerHTML = '<span class="themed-datetime-value"></span><span class="themed-datetime-icon" aria-hidden="true">▦</span>';
        shell.appendChild(trigger);trigger.setAttribute('aria-label',accessibleName);trigger.setAttribute('aria-haspopup','dialog');trigger.setAttribute('aria-expanded','false');

        const popover = document.createElement('div');
        popover.className = 'datetime-popover glass';
        popover.hidden = true;popover.id='autopost-date-picker-'+(++dateTimeSequence);popover.setAttribute('role','dialog');popover.setAttribute('aria-label',accessibleName);trigger.setAttribute('aria-controls',popover.id);
        document.body.appendChild(popover);

        let selectedDate = null;
        let visibleMonth = null;
        let pickerReference = null;
        function refreshMinimum() {
            const zone = input._autoPostTimeZone?.() || input.dataset.timezone;
            const reference = input._autoPostScheduleReference?.() ?? pickerReference ?? Date.now();
            input.min = minimumScheduleTime(zone, reference);
            return input.min;
        }
        function calendarDate(value) {
            const [date, time] = value.split('T');
            const [year, month, day] = date.split('-').map(Number);
            const [hour, minute] = time.split(':').map(Number);
            return new Date(year, month - 1, day, hour, minute);
        }

        function parseInputValue() {
            if (!input.value) return new Date();
            const [datePart, timePart = '09:00'] = input.value.split('T');
            const [year, month, day] = datePart.split('-').map(Number);
            const [hour, minute] = timePart.split(':').map(Number);
            return new Date(year, month - 1, day, hour, minute, 0, 0);
        }

        function updateTrigger() {
            refreshMinimum();
            trigger.setAttribute('aria-invalid',String(Boolean(input.value&&input.value<input.min)));
            if(trigger.disabled!==input.disabled)trigger.disabled=input.disabled;const valueNode=trigger.querySelector('.themed-datetime-value');
            let text='Chọn ngày và giờ';if(input.value){const value=parseInputValue();if(!Number.isNaN(value.getTime()))text=`${String(value.getDate()).padStart(2,'0')}/${String(value.getMonth()+1).padStart(2,'0')}/${value.getFullYear()} ${String(value.getHours()).padStart(2,'0')}:${String(value.getMinutes()).padStart(2,'0')}`;}
            if(valueNode.textContent!==text)valueNode.textContent=text;
        }

        function sameDate(a, b) {
            return a && b
                && a.getFullYear() === b.getFullYear()
                && a.getMonth() === b.getMonth()
                && a.getDate() === b.getDate();
        }

        function renderCalendar() {
            const restoreCalendarFocus=popover.contains(document.activeElement);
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
            const today = calendarDate(refreshMinimum());
            for (let index = 0; index < 42; index += 1) {
                const date = new Date(gridStart);
                date.setDate(gridStart.getDate() + index);
                const dayButton = document.createElement('button');
                dayButton.type = 'button';
                dayButton.className = 'datetime-day';
                dayButton.textContent = date.getDate();dayButton.setAttribute('aria-label',date.toLocaleDateString('vi-VN',{day:'2-digit',month:'2-digit',year:'numeric'}));
                dayButton.disabled = new Date(date.getFullYear(),date.getMonth(),date.getDate()+1) <= new Date(today.getFullYear(),today.getMonth(),today.getDate());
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
                const now = calendarDate(refreshMinimum());
                selectedDate = now;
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
                const value = `${yearValue}-${monthValue}-${dayValue}T${hourValue}:${minuteValue}`;
                if (value < refreshMinimum()) return;
                input.value = value;
                input.dispatchEvent(new Event('change', { bubbles: true }));
                updateTrigger();
                closePicker();
            });
            function updateTimeLimits() {
                const minimum = calendarDate(refreshMinimum());
                const dropdowns = [...popover.querySelectorAll('.time-dropdown')];
                const values = dropdowns.map(dropdown => Number(dropdown.dataset.value));
                const pm = popover.querySelector('[data-period].active')?.dataset.period === 'pm';
                function allowed(hour, minute) {
                    const candidate = new Date(selectedDate);
                    candidate.setHours(hour % 12 + (pm ? 12 : 0), minute, 0, 0);
                    return candidate >= minimum;
                }
                dropdowns.forEach((dropdown, index) => dropdown.querySelectorAll('button[data-value]').forEach(button => {
                    button.disabled = index === 0 ? !allowed(Number(button.dataset.value), 59) :
                        !allowed(values[0], Number(button.dataset.value));
                }));
                popover.querySelector('.datetime-apply').disabled = !allowed(values[0], values[1]);
            }
            popover.onclick = updateTimeLimits;
            popover.oninput = updateTimeLimits;
            popover.onchange = updateTimeLimits;
            updateTimeLimits();
            if(restoreCalendarFocus)(popover.querySelector('.datetime-day.selected')||popover.querySelector('button'))?.focus({preventScroll:true});
        }

        function positionPopover() {
            const rect = trigger.getBoundingClientRect();
            const width = Math.min(360, window.innerWidth - 24);
            const left = Math.min(Math.max(12, rect.left), window.innerWidth - width - 12);
            popover.style.width=`${width}px`;popover.style.maxHeight=`${window.innerHeight-24}px`;
            const estimatedHeight = popover.getBoundingClientRect().height||Math.min(470,window.innerHeight-24);
            const top = rect.bottom + estimatedHeight <= window.innerHeight
                ? rect.bottom + 8
                : Math.max(12, rect.top - estimatedHeight - 8);
            popover.style.width = `${width}px`;
            popover.style.left = `${left}px`;
            popover.style.top = `${top}px`;
        }

        function closePicker() {
            if(trigger.getAttribute('aria-expanded')!=='true'&&!popover.classList.contains('is-open'))return;
            clearTimeout(closeTimer);trigger.setAttribute('aria-expanded','false');if(popover.contains(document.activeElement)&&trigger.isConnected&&trigger.checkVisibility())trigger.focus({preventScroll:true});
            pickerReference = null;
            popover.classList.remove('is-open');
            trigger.classList.remove('is-open');
            closeTimer=setTimeout(() => {popover.hidden = true;}, 140);
            if (closeActiveDateTimePicker === closePicker) closeActiveDateTimePicker = null;
        }

        trigger.addEventListener('click', event => {
            event.stopPropagation();if(input.disabled||input.closest('[inert]'))return;clearTimeout(closeTimer);
            if (trigger.getAttribute('aria-expanded')==='true') {
                closePicker();
                return;
            }
            if (closeActiveDateTimePicker) closeActiveDateTimePicker();
            closeActiveDateTimePicker = closePicker;
            pickerReference = Date.now();
            selectedDate = parseInputValue();
            const minimum = calendarDate(refreshMinimum());
            if (!input.value || selectedDate < minimum) selectedDate = minimum;
            visibleMonth = new Date(selectedDate.getFullYear(), selectedDate.getMonth(), 1);
            renderCalendar();
            popover.hidden = false;positionPopover();trigger.setAttribute('aria-expanded','true');
            requestAnimationFrame(() => {
                popover.classList.add('is-open');popover.querySelector('button')?.focus({preventScroll:true});
                trigger.classList.add('is-open');
            });
        });
        popover.addEventListener('click', event => event.stopPropagation());
        document.addEventListener('click', () => {if (!popover.hidden) closePicker();},{signal:lifetime.signal});
        window.addEventListener('resize', () => {if (!popover.hidden) positionPopover();},{signal:lifetime.signal});
        window.addEventListener('scroll', () => {if (!popover.hidden) positionPopover();},{capture:true,signal:lifetime.signal});
        popover.addEventListener('keydown',event=>{if(event.key==='Escape'){event.preventDefault();event.stopPropagation();closePicker();return;}if(event.key==='Tab'){const items=[...popover.querySelectorAll('button,input')].filter(n=>!n.disabled&&n.checkVisibility()),first=items[0],last=items.at(-1);if(event.shiftKey&&document.activeElement===first){event.preventDefault();last?.focus();}else if(!event.shiftKey&&document.activeElement===last){event.preventDefault();first?.focus();}}});
        input.addEventListener('change', updateTrigger);input.addEventListener('invalid',event=>{event.preventDefault();trigger.focus();trigger.setAttribute('aria-invalid','true');});
        const controller={refresh:updateTrigger,close:closePicker,input,trigger,popover,destroy(){lifetime.abort();clearTimeout(closeTimer);if(closeActiveDateTimePicker===closePicker)closeActiveDateTimePicker=null;popover.remove();}};input._autoPostDateControl=controller;
        updateTrigger();return controller;
    }
    window.AutoPostControlFactory={enhanceDateTimeInput,closeDateTimePicker:()=>closeActiveDateTimePicker?.()};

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
        const input = videoField(card, '.time-input');
        if (input) input.classList.remove('is-invalid');
        const warning = videoField(card, '.schedule-warning');
        if (warning) warning.hidden = true;
    }

    function markScheduleCardInvalid(card, message = '') {
        card.classList.remove('schedule-valid');
        card.classList.add('schedule-invalid');
        setCardBorderState(card, "var(--danger)");
        const input = videoField(card, '.time-input');
        if (input) input.classList.add('is-invalid');
        const warning = videoField(card, '.schedule-warning');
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
        const input = videoField(card, '.time-input');
        if (input) input.classList.remove('is-invalid');
        const warning = videoField(card, '.schedule-warning');
        if (warning) warning.hidden = true;
    }

    function refreshScheduleCardState(card) {
        if (!card) return;
        clearScheduleCardState(card);

        const timeVal = videoField(card, '.time-input')?.value;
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
        // Scheduling validation must not paint an empty video as fully ready.
        refreshVideoContentState(card);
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
            videoFields(card, '.platforms-group input[type="checkbox"]').forEach(input => {
                input.checked = activeProfilePlatformSettings.platforms.includes(input.value);
            });
            const metaLabel = videoField(card, '.meta-platform-label');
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

    let promptLoadRevision = 0;
    async function loadPromptForProfile() {
        const revision = ++promptLoadRevision;
        const selectedProfile = profileSelect.value;
        const before = aiPromptInput.value;
        try {
            const store = await window.AutoPostPromptStore.load();
            if (revision !== promptLoadRevision || selectedProfile !== profileSelect.value || aiPromptInput.value !== before) return;
            const draft = store.profiles[selectedProfile];
            aiPromptInput.value = draft ? draft.text : DEFAULT_PROMPT;
            setPromptLocked(Boolean(draft?.locked));
            document.dispatchEvent(new CustomEvent('prompt-profile-loaded', {detail: draft || {}}));
        } catch (_) { /* The prompt toolbar displays the persistence error. */ }
    }

    function savePromptForProfile() {
        window.AutoPostPromptStore.saveProfile(profileSelect.value, {text: aiPromptInput.value, locked: aiPromptInput.readOnly}).catch(() => {});
    }

    // Save prompt on change
    aiPromptInput.addEventListener('input', savePromptForProfile);

    // Load prompt when profile changes and reset setup button state
    profileSelect.addEventListener('change', () => {
        loadPromptForProfile();
        loadProfilePlatformSettings();
        
        const btnSetup = document.getElementById('btn-setup-profile');
        if (btnSetup) {
            btnSetup.innerHTML = ' Đăng nhập Kênh';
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
            Object.entries(serverNames).forEach(([key, name]) => {
                if (/^browser_profile_kenh_[0-9]+$/.test(key) && !Array.from(options).some(option => option.value === key)) profileSelect.add(new Option(String(name), key));
            });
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

    const addProfile = document.createElement('button');
    addProfile.id = 'btn-add-profile'; addProfile.type = 'button'; addProfile.hidden = true;
    profileSelect.parentElement.append(addProfile);
    addProfile.addEventListener('click', async () => {
        const name = await showCustomPrompt('Thêm hồ sơ kênh', 'Tên kênh mới:', 'Kênh mới');
        if (!name?.trim()) return;
        const existing = new Set(Array.from(profileSelect.options, opt => opt.value));
        let index = 2;
        while (existing.has(`browser_profile_kenh_${index}`)) index++;
        const key = `browser_profile_kenh_${index}`;
        try {
            const response = await fetch('/api/rename-profile', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({profile:key,name:name.trim()})});
            if (!response.ok) throw new Error('Không thể lưu kênh mới');
            profileSelect.add(new Option(name.trim(), key));
            profileSelect.value = key;
            profileSelect.dispatchEvent(new Event('change',{bubbles:true}));
            refreshProfileDropdown();
        } catch (error) { await showCustomAlert('Không thể thêm kênh', error.message); }
    });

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
    const aiProvider = document.getElementById('ai-provider');
    const aiLocalModel = document.getElementById('ai-local-model');
    const aiSettingsStatus = document.getElementById('ai-settings-status');
    const btnSaveAISettings = document.getElementById('btn-save-ai-settings');
    const btnPullAIModel = document.getElementById('btn-pull-ai-model');
    const btnRemoveAIModel = document.getElementById('btn-remove-ai-model');
    let loadingAISettings = false;
    let changingLocalModel = false;
    let savedAISettings = {};
    let installedAIModels = new Set();
    let modelListVersion = 0;

    const sttModelPath = document.getElementById('stt-model-path');
    const sttModelStatus = document.getElementById('stt-model-status');
    const gpuAdapter = document.getElementById('stt-gpu-adapter');
    const gpuStatus = document.getElementById('stt-gpu-status');
    async function loadGpuSettings() {
        try {
            const [settingsResponse, adaptersResponse] = await Promise.all([
                fetch('/api/local-stt/gpu-settings'), fetch('/api/local-stt/adapters')
            ]);
            if (!settingsResponse.ok) throw new Error('Không thể tải GPU settings');
            const settings = (await settingsResponse.json()).gpu;
            const detection = adaptersResponse.ok ? await adaptersResponse.json() : {adapters: [], message: 'Không thể kết nối API dò GPU'};
            const devices = detection.adapters || [];
            gpuAdapter.replaceChildren(new Option('Tự động (mặc định)', ''));
            for (const name of devices) gpuAdapter.add(new Option(name, name));
            if (settings.adapter && !devices.includes(settings.adapter)) gpuAdapter.add(new Option(settings.adapter + ' (chưa phát hiện)', settings.adapter));
            gpuAdapter.value = settings.adapter || '';
            document.getElementById('stt-shader').value = settings.shader || 'default';
            document.getElementById('stt-matrix').value = settings.matrix || 'default';
            gpuStatus.textContent = devices.length ? `Đã phát hiện ${devices.length} GPU` : (detection.message || 'WhisperPS không trả về GPU');
        } catch (error) { gpuStatus.textContent = 'Không tải được cấu hình GPU'; }
    }
    document.getElementById('btn-refresh-stt-gpu')?.addEventListener('click', loadGpuSettings);
    document.getElementById('btn-save-stt-gpu')?.addEventListener('click', async () => {
        try {
            const response = await fetch('/api/local-stt/gpu-settings', {
                method: 'POST', headers: {'Content-Type':'application/json'},
                body: JSON.stringify({implementation:'gpu', adapter:gpuAdapter.value,
                    shader:document.getElementById('stt-shader').value,
                    matrix:document.getElementById('stt-matrix').value})
            });
            const data = await response.json();
            if (!response.ok) throw new Error(data.error || 'Không lưu được GPU');
            gpuStatus.textContent = 'Đã lưu · Áp dụng ở lần STT tiếp theo';
        } catch (error) { gpuStatus.textContent = error.message; }
    });
    loadGpuSettings();
    async function loadSttModelSettings() {
        try {
            const res = await fetch('/api/local-stt/model-settings');
            if (!res.ok) throw new Error('Không thể đọc model STT.');
            const data = await res.json();
            sttModelPath.value = data.model_path || '';
            sttModelStatus.textContent = data.ready ? 'Sẵn sàng' : (data.model_found ? 'Thiếu engine' : 'Không tìm thấy model');
        } catch (error) { sttModelStatus.textContent = 'Không đọc được'; }
    }
    document.getElementById('btn-choose-stt-model')?.addEventListener('click', async () => {
        const chooser = window.pywebview?.api?.choose_whisper_model;
        if (!chooser) {
            sttModelStatus.textContent = 'Dán đường dẫn model khi dùng giao diện web.';
            sttModelPath.focus();
            return;
        }
        try {
            const selected = await chooser();
            if (selected?.success && selected.path) sttModelPath.value = selected.path;
        } catch (error) { sttModelStatus.textContent = 'Không thể chọn model'; }
    });
    document.getElementById('btn-save-stt-model')?.addEventListener('click', async event => {
        const button = event.currentTarget;
        button.disabled = true;
        sttModelStatus.textContent = 'Đang lưu...';
        try {
            const response = await fetch('/api/local-stt/model-settings', {
                method: 'POST', headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ model_path: sttModelPath.value.trim() }),
            });
            const data = await response.json();
            if (!response.ok || !data.success) throw new Error(data.error || 'Không thể lưu model.');
            sttModelPath.value = data.model_path;
            sttModelStatus.textContent = data.ready ? 'Sẵn sàng' : 'Đã lưu · cần engine';
        } catch (error) { sttModelStatus.textContent = error.message || 'Lưu thất bại'; }
        finally { button.disabled = false; }
    });

    function updateAISettingsStatus(data) {
        savedAISettings = data;
        aiApiKey.placeholder = data.gemini_configured
            ? 'Đã lưu khóa API, để trống nếu không thay đổi'
            : 'Dán khóa API Gemini';
        aiSettingsStatus.textContent = data.provider === 'ollama'
            ? data.local_model ? 'Local · ' + data.local_model : 'Local · Chưa chọn model'
            : data.configured ? 'Gemini · Đã lưu API key' : 'Gemini · Chưa có API key';
    }

    function renderLocalModelActions() {
        const disabled = loadingAISettings || changingLocalModel || btnSaveAISettings.disabled;
        btnPullAIModel.disabled = disabled || !aiLocalModel.value;
        btnRemoveAIModel.hidden = !installedAIModels.has(aiLocalModel.value);
        btnRemoveAIModel.disabled = disabled;
    }
    aiLocalModel.addEventListener('change', renderLocalModelActions);

    async function refreshInstalledModels() {
        const version = ++modelListVersion;
        try {
            const response = await fetch('/api/ai-settings/models');
            const data = await response.json();
            if (version !== modelListVersion) return;
            installedAIModels = new Set(response.ok && Array.isArray(data.models) ? data.models : []);
        } catch (_) {
            if (version !== modelListVersion) return;
            installedAIModels.clear();
        }
        renderLocalModelActions();
    }

    function setLocalModelBusy(busy) {
        changingLocalModel = busy;
        [btnSaveAISettings, aiProvider, aiLocalModel].forEach(control => {control.disabled = busy;});
        renderLocalModelActions();
    }

    async function loadAISettings() {
        if (loadingAISettings || btnSaveAISettings.disabled) return;
        loadingAISettings = true;
        const fields = [aiApiKey, aiModel, aiProvider, aiLocalModel, btnSaveAISettings];
        fields.forEach(field => { field.disabled = true; });
        renderLocalModelActions();
        aiSettingsStatus.textContent = 'Đang đọc cấu hình…';
        try {
            const res = await fetch('/api/ai-settings');
            if (!res.ok) throw new Error('Không đọc được cấu hình AI.');
            const data = await res.json();
            aiApiKey.value = '';
            aiModel.value = data.model || 'gemma-4-31b-it';
            aiProvider.value = data.provider || 'gemini';
            aiLocalModel.value = data.local_model ?? 'qwen2.5:1.5b';
            updateAISettingsStatus(data);
        } catch (e) {
            aiSettingsStatus.textContent = 'Không đọc được';
        } finally {
            fields.forEach(field => { field.disabled = false; });
            loadingAISettings = false;
            renderLocalModelActions();
            void refreshInstalledModels();
        }
    }

    btnSaveAISettings.addEventListener('click', async () => {
        btnSaveAISettings.disabled = true;
        renderLocalModelActions();
        aiSettingsStatus.textContent = 'Đang lưu...';
        try {
            const res = await fetch('/api/ai-settings', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    api_key: aiApiKey.value.trim(),
                    model: aiModel.value.trim(),
                    provider: aiProvider.value,
                    local_model: aiLocalModel.value,
                })
            });
            const data = await res.json();
            if (!res.ok || !data.success) {
                throw new Error(data.error || data.detail || 'Không thể lưu cấu hình AI.');
            }
            aiApiKey.value = '';
            aiModel.value = data.model;
            updateAISettingsStatus(data);
            await showCustomAlert('Cấu hình AI', data.provider === 'ollama'
                ? data.local_model ? 'Đã chọn ' + data.local_model + ' qua Ollama.' : 'Chọn và tải một model để dùng AI local.'
                : 'Đã chọn Gemini API.');
        } catch (e) {
            aiSettingsStatus.textContent = 'Lưu thất bại';
            await showCustomAlert('Lỗi cấu hình AI', e.message);
        } finally {
            btnSaveAISettings.disabled = false;
            renderLocalModelActions();
        }
    });
    btnPullAIModel.addEventListener('click', async () => {
        const model = aiLocalModel.value;
        if (!model || btnPullAIModel.disabled) return;
        setLocalModelBusy(true);
        btnPullAIModel.textContent = 'Đang chuẩn bị ' + model + '…';
        try {
            const response = await fetch('/api/ai-settings/pull', {
                method:'POST', headers:{'Content-Type':'application/json'},
                body:JSON.stringify({local_model:model}),
            });
            const data = await response.json();
            if (!response.ok || !data.success) throw new Error(data.detail?.message || data.detail || 'Tải model thất bại.');
            aiProvider.value = data.provider;
            aiLocalModel.value = data.local_model;
            ++modelListVersion;
            installedAIModels.add(model);
            updateAISettingsStatus(data);
            renderLocalModelActions();
            aiProvider.dispatchEvent(new Event('change', {bubbles:true}));
            await showCustomAlert('Qwen đã sẵn sàng', model + ' đang được dùng để tạo tiêu đề và mô tả AI.');
        } catch(error) {
            await showCustomAlert('Tải model', error.message);
        } finally {
            setLocalModelBusy(false);
            btnPullAIModel.textContent = 'Tải và dùng Qwen';
        }
    });

    btnRemoveAIModel.addEventListener('click', async () => {
        const model = aiLocalModel.value;
        if (btnRemoveAIModel.disabled || !installedAIModels.has(model)) return;
        const active = savedAISettings.provider === 'ollama' && savedAISettings.local_model === model;
        const question = `Gỡ ${model} khỏi máy?` + (active
            ? ' Bạn cần chọn một model local khác trước khi tạo mô tả.'
            : '');
        if (!await showCustomConfirm('Gỡ model local', question)) return;
        if (btnRemoveAIModel.disabled || aiLocalModel.value !== model) return;
        setLocalModelBusy(true);
        try {
            const response = await fetch('/api/ai-settings/models', {
                method:'DELETE', headers:{'Content-Type':'application/json'},
                body:JSON.stringify({local_model:model}),
            });
            const data = await response.json();
            if (!response.ok || !data.success) throw new Error(data.detail || 'Gỡ model thất bại.');
            ++modelListVersion;
            installedAIModels.delete(model);
            aiLocalModel.value = data.local_model;
            aiLocalModel.dispatchEvent(new Event('change', {bubbles:true}));
            updateAISettingsStatus(data);
            await showCustomAlert('Đã gỡ model local', `${model} đã được gỡ khỏi máy.`);
        } catch (error) {
            await showCustomAlert('Gỡ model thất bại', error.message);
        } finally {
            setLocalModelBusy(false);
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

    let isPromptLocked = false;
    function setPromptLocked(locked) {
        isPromptLocked = locked;
        aiPromptInput.readOnly = isPromptLocked;
        if (isPromptLocked) {
            btnLockPrompt.innerHTML = iconSvg('lock');
            aiPromptInput.style.opacity = '0.7';
            aiPromptInput.style.cursor = 'not-allowed';
        } else {
            btnLockPrompt.innerHTML = iconSvg('unlock');
            aiPromptInput.style.opacity = '1';
            aiPromptInput.style.cursor = 'text';
        }
    }
    btnLockPrompt.addEventListener('click', () => {
        setPromptLocked(!isPromptLocked);
        savePromptForProfile();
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
            if (!result?.success) await showCustomAlert('Mở thư mục video', 'Không thể mở thư mục video.');
        } catch (_error) {
            await showCustomAlert('Mở thư mục video', 'Không thể mở thư mục video.');
        } finally {
            btnOpenVideoFolder.disabled = false;
        }
    });
    const btnAiGen = document.getElementById('btn-ai-gen');
    const btnStopAiGen = document.getElementById('btn-stop-ai-gen');
    const btnStopBatch = document.getElementById('btn-stop-batch');
    const btnStartBatch = document.getElementById('btn-start-batch');
    const videoList = document.getElementById('video-list');
    const contentLegend = document.createElement('div');
    contentLegend.className = 'video-content-legend';
    for (const [state, text] of [['empty', 'Trống'], ['error', 'Có lỗi'], ['working', 'AI / STT đang chạy'], ['transcribed', 'Đã có kịch bản'], ['complete', 'Đủ nội dung']]) {
        const item = document.createElement('span'); item.dataset.state = state;
        const dot = document.createElement('i'); dot.setAttribute('aria-hidden', 'true');
        item.append(dot, document.createTextNode(text)); contentLegend.append(item);
    }
    videoList.before(contentLegend);
    const videoCount = document.getElementById('video-count');
    const stopAiGenIdleHtml = btnStopAiGen ? btnStopAiGen.innerHTML : '';
    const stopAiGenStoppingHtml = '<span class="spinner"></span> Đang dừng...';
    const stopBatchIdleHtml = btnStopBatch ? btnStopBatch.innerHTML : '';
    const stopBatchStoppingHtml = '<span class="spinner"></span> Đang dừng...';
    const startBatchIdleHtml = btnStartBatch ? btnStartBatch.innerHTML : '';

    let videos = [];
    let savedVideoDrafts = {};
    const draftTimers = new Map();
    const draftWrites = new Map();
    const draftFields = ['script', 'yt_title', 'yt_desc', 'tt_desc', 'fb_desc', 'ig_desc', 'x_desc', 'th_desc'];
    const draftSelectors = ['.script-input', '.yt-title', '.yt-desc', '.tt-desc', '.fb-desc', '.ig-desc', '.x-desc', '.th-desc'];
    function collectVideoDraft(card) {
        const fields = {};
        draftFields.forEach((key, i) => { fields[key] = videoField(card, draftSelectors[i]).value; });
        fields.schedule_time = videoField(card, '.time-input').value;
        fields.schedule_group = card.dataset.scheduleGroup || '';
        fields.platforms = Array.from(videoFields(card, '.platforms-group input:checked')).map(input => input.value);
        fields.selected = videoField(card, '.video-select-checkbox').checked;
        return fields;
    }
    async function persistVideoDraft(card, video) {
        if (!card?.isConnected) return;
        const fields = collectVideoDraft(card);
        const filename = video.filename;
        const previous = draftWrites.get(filename) || Promise.resolve();
        const write = previous.catch(() => {}).then(async () => {
            const response = await fetch('/api/videos/draft', {
                method: 'POST', headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({filename, fields}),
            });
            if (!response.ok) throw new Error('Không thể lưu nội dung video.');
            savedVideoDrafts[filename] = fields;
        });
        draftWrites.set(filename, write);
        try { await write; }
        finally { if (draftWrites.get(filename) === write) draftWrites.delete(filename); }
    }
    function scheduleDraftSave(card, video, immediate = false) {
        refreshVideoContentState(card);
        clearTimeout(draftTimers.get(video.filename));
        const save = () => {
            draftTimers.delete(video.filename);
            return persistVideoDraft(card, video).catch(error => console.error('[Draft]', error));
        };
        if (immediate) return save();
        draftTimers.set(video.filename, setTimeout(save, 450));
    }
    let stopRequested = false;
    let currentProcessMode = 'idle';

    function setScanButtonState(label, disabled = false, spinning = false) {
        const icon = btnScan.querySelector('.scan-button-icon');
        const text = btnScan.querySelector('.scan-button-text');
        if (text && window.AutoPostStableLabel) window.AutoPostStableLabel.set(text, label, ['Quét lại', 'Đang quét']);
        else if (text) text.textContent = label;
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
            if (!btnStopBatch.dataset.workspaceJob) btnStopBatch.disabled = currentProcessMode !== 'batch';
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

    let refreshingVideoList = null;
    function refreshVideoList(skipDraftFlush = false) {
        if (refreshingVideoList) return refreshingVideoList;
        refreshingVideoList = loadVideoList(skipDraftFlush).finally(() => { refreshingVideoList = null; });
        return refreshingVideoList;
    }
    async function loadVideoList(skipDraftFlush) {
        setScanButtonState('Đang quét', true, true);
        try {
            if (openedVideoCard) closeVideoDetail(openedVideoCard);
            videoList.inert = true;
            // Flush edits only. Scanning should not rewrite every video in the library.
            if (!skipDraftFlush) {
                const pending = [...draftWrites.values()];
                videos.forEach((video, index) => {
                    if (!draftTimers.has(video.filename)) return;
                    clearTimeout(draftTimers.get(video.filename));
                    draftTimers.delete(video.filename);
                    pending.push(persistVideoDraft(document.getElementById(`video-card-${index}`), video));
                });
                await Promise.all(pending);
            }
            const res = await fetch('/api/videos');
            const data = await res.json();
            if (!res.ok || !Array.isArray(data.videos)) throw new Error(data.detail || 'Không đọc được thư viện video.');
            await renderVideos(data.videos, data.drafts || {});
            librarySignature = typeof data.signature === 'string' ? data.signature : null;
            videoCount.textContent = videos.length;
            const selectAllLabel = document.getElementById('select-all-label');
            const selectAllCheckbox = document.getElementById('select-all-checkbox');
            if (videos.length === 0) {
                videoList.innerHTML = `<div class="empty-state"><p>Chưa có video nào. Vui lòng thả video vào thư mục <code>uploads/</code> và quét lại.</p></div>`;
            }
            if (selectAllLabel) selectAllLabel.style.display = videos.length ? 'flex' : 'none';
            if (selectAllCheckbox) selectAllCheckbox.checked = videos.length > 0 && [...videoList.querySelectorAll('.video-select-checkbox')].every(input => input.checked);
            return true;
        } catch (error) {
            console.error(error);
            showCustomAlert('Không thể quét video', error.message || 'Không đọc được thư viện video.');
            return false;
        } finally {
            videoList.inert = false;
            setScanButtonState('Quét lại');
        }
    }
    btnScan.addEventListener('click', () => refreshVideoList());

    const btnUploadVideo = document.getElementById('btn-upload-video');
    const uploadInput = document.getElementById('video-upload-input');
    const uploadStatus = document.getElementById('video-upload-status');
    let importingVideos = false;
    // Auto-sync replaces a manual refresh: a cheap name signature decides when a full rescan is needed.
    // A rescan closes an open video detail, so it waits while the user edits a video or imports files.
    let librarySignature = null, librarySyncRunning = false;
    async function syncLibraryIfChanged() {
        if (librarySyncRunning || librarySignature === null || document.hidden || refreshingVideoList || importingVideos || openedVideoCard) return;
        librarySyncRunning = true;
        try {
            const response = await fetch('/api/videos/signature', { cache: 'no-store' });
            const data = response.ok ? await response.json() : null;
            if (typeof data?.signature === 'string' && data.signature !== librarySignature) await refreshVideoList();
        } catch (_error) {
            // Busy or offline: the next focus or timer tick tries again.
        } finally {
            librarySyncRunning = false;
        }
    }
    window.addEventListener('focus', () => void syncLibraryIfChanged());
    document.addEventListener('visibilitychange', () => { if (!document.hidden) void syncLibraryIfChanged(); });
    setInterval(() => void syncLibraryIfChanged(), 10000);
    let processingUploads = false;
    let lastImportSummary = '';
    window.AutoPostDeleteVideo = async filename => {
        if (importingVideos || !await showCustomConfirm('Xóa khỏi thư viện',
            `Chuyển “${filename}” vào thư mục deleted-videos để có thể khôi phục?`)) return;
        try {
            await window.AutoPostPublishingWorkflow.command('delete_video', {filename});
            pendingUploadTranscripts.delete(filename);
            await refreshVideoList();
        } catch (error) {
            await showCustomAlert('Chưa thể xóa video', error.message);
        }
    };
    const pendingUploadTranscripts = new Set();
    function reportVideoImport(message) {
        uploadStatus.textContent = message;
        videoList.dispatchEvent(new CustomEvent('video-import-status', {detail: {message, busy: importingVideos}}));
    }
    async function processUploadTranscripts() {
        if (processingUploads) return;
        processingUploads = true;
        try {
            while (pendingUploadTranscripts.size) {
                const filename = pendingUploadTranscripts.values().next().value;
                pendingUploadTranscripts.delete(filename);
                await new Promise(resolve => setTimeout(resolve, 30));
                if (refreshingVideoList) await refreshingVideoList;
                const index = videos.findIndex(video => video.filename === filename);
                const card = document.getElementById(`video-card-${index}`);
                if (!card?.isConnected || videoField(card, '.script-input')?.value.trim()) continue;
                if (!importingVideos) reportVideoImport(`${lastImportSummary} Đang chép lời nền: ${filename}`);
                await transcribeVideoCard(card, videos[index], '', true);
            }
        } finally {
            processingUploads = false;
            if (!importingVideos && uploadStatus.textContent.includes('Đang chép lời nền:')) {
                reportVideoImport(`${lastImportSummary} Đã xử lý hàng đợi chép lời. Xem trạng thái trên từng video.`);
            }
        }
    }
    btnUploadVideo?.addEventListener('click', () => uploadInput.click());
    uploadInput?.addEventListener('change', async () => {
        const files = Array.from(uploadInput.files || []);
        if (!files.length || importingVideos) return;
        importingVideos = true;
        btnUploadVideo.disabled = true;
        const imported = [], failures = [];
        let refreshed = false;
        try {
          for (const [index, file] of files.entries()) {
           try {
            reportVideoImport(`Đang tải ${index + 1}/${files.length}: ${file.name}`);
            const response = await fetch('/api/videos/upload', {
                method: 'POST',
                headers: { 'X-Video-Filename': encodeURIComponent(file.name), 'Content-Type': 'application/octet-stream' },
                body: file,
            });
            const result = await response.json();
            if (!response.ok || !result.success) throw new Error(result.detail || 'Không thể upload video.');
            imported.push(result.filename);
           } catch (error) { failures.push(`${file.name}: ${error.message}`); }
          }
          if (imported.length) {
              reportVideoImport(`Đã tải ${imported.length} video. Đang cập nhật thư viện…`);
              // A scan started before the last file was copied may not include it.
              if (refreshingVideoList) await refreshingVideoList;
              refreshed = await refreshVideoList();
          }
        } finally {
            uploadInput.value = '';
            importingVideos = false;
            btnUploadVideo.disabled = false;
        }
        const firstErrors = failures.slice(0, 3).join('; ');
        lastImportSummary=`Đã tải ${imported.length}/${files.length} video.` + (firstErrors ? ` Lỗi (${failures.length}): ${firstErrors}.` : '') +
            (imported.length && !refreshed ? ' Bấm Quét lại để cập nhật thư viện.' : '');
        reportVideoImport(lastImportSummary);
        videoList.dispatchEvent(new CustomEvent('video-import-finished', {detail: {files: refreshed ? imported : []}}));
        if (refreshed) {
            imported.forEach(filename => pendingUploadTranscripts.add(filename));
            void processUploadTranscripts();
        }
    });

    document.getElementById('btn-clear-drafts')?.addEventListener('click', async () => {
        const confirmed = await showCustomConfirm('Bắt đầu chuỗi đăng mới',
            'Xóa tất cả transcript STT, mô tả, tiêu đề, lịch và lựa chọn đã lưu? Video gốc và Excel sẽ được giữ nguyên.');
        if (!confirmed) return;
        draftTimers.forEach(timer => clearTimeout(timer));
        draftTimers.clear();
        try {
            await Promise.allSettled([...draftWrites.values()]);
            const response = await fetch('/api/videos/drafts/clear', {method: 'POST'});
            if (!response.ok) throw new Error('Không thể xóa nội dung đã lưu.');
            savedVideoDrafts = {};
            await refreshVideoList(true);
        } catch (error) { await showCustomAlert('Lỗi Clear', error.message); }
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
                const index = Number(cb.dataset.index);
                if (videos[index]) scheduleDraftSave(cb.closest('.video-card'), videos[index]);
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
            const el = videoField(card, sel);
            return el && el.value.trim() !== '';
        });
    }

    function cardContentBody(card) {
        return {
            youtube: {
                title: videoField(card, '.yt-title')?.value.trim() || '',
                description: videoField(card, '.yt-desc')?.value.trim() || '',
            },
            tiktok: {
                description: videoField(card, '.tt-desc')?.value.trim() || '',
            },
            facebook: {
                description: videoField(card, '.fb-desc')?.value.trim() || '',
            },
            instagram: {
                description: videoField(card, '.ig-desc')?.value.trim() || '',
            },
            x: {
                description: videoField(card, '.x-desc')?.value.trim() || '',
            },
            threads: {
                description: videoField(card, '.th-desc')?.value.trim() || '',
            },
        };
    }

    // The platforms a video is scored on: those of its ô đăng, else every platform with content.
    // The TF-IDF score here and the one at approval both use only those that have text.
    function cardScoredPlatforms(card, bodies = cardContentBody(card)) {
        const targets = window.AutoPostPublishingWorkflow?.platformsFor?.(videoField(card, '.file-name')?.textContent);
        const hasText = platform => Object.values(bodies[platform] || {}).some(Boolean);
        return Object.keys(bodies).filter(platform => (targets?.length ? targets.includes(platform) : true) && hasText(platform));
    }

    function cardQualityBody(card) {
        const bodies = cardContentBody(card);
        return Object.fromEntries(cardScoredPlatforms(card, bodies).map(platform => [platform, bodies[platform]]));
    }

    function cardQualityKeywords(card) {
        // Same parser as the approval step (seo_scoring.js), so both see the same keywords.
        const raw = videoField(card, '.quality-keywords')?.value || '';
        return window.AutoPostSEO ? window.AutoPostSEO.parseKeywords(raw) : raw.split(',').map(item => item.trim()).filter(Boolean);
    }

    function renderSeoOptimization(card) {
        const container = videoField(card, '.seo-optimization-results');
        if (!container || !window.AutoPostSEO) return;
        container.replaceChildren();
        const keywords = cardQualityKeywords(card);
        const bodies = cardContentBody(card);
        // Score the platforms of the video's ô đăng; otherwise every platform that already has content.
        const targets = window.AutoPostPublishingWorkflow?.platformsFor?.(videoField(card, '.file-name')?.textContent);
        const enabled = new Set(targets?.length ? targets : Object.keys(bodies).filter(platform => Object.values(bodies[platform] || {}).some(Boolean)));
        const platforms = Object.keys(window.AutoPostSEO.RULES).filter(platform => enabled.has(platform));
        if (!platforms.length) {
            container.textContent = 'Chưa có nền tảng để chấm: đưa video vào ô đăng hoặc nhập nội dung cho một nền tảng.';
            return;
        }
        for (const platform of platforms) {
            const result = window.AutoPostSEO.assess(platform, bodies[platform], keywords);
            const section = document.createElement('section');
            section.className = 'seo-platform-card';
            const heading = document.createElement('div');
            heading.className = 'seo-platform-heading';
            const name = document.createElement('strong'); name.textContent = result.label;
            const points = document.createElement('strong'); points.className = 'seo-platform-points';
            points.dataset.band = result.band; points.textContent = `${result.score}/100`;
            heading.append(name, points); section.append(heading);
            for (const check of result.checks) {
                const row = document.createElement('div'); row.className = 'seo-rule';
                const mark = document.createElement('span');
                mark.dataset.band = check.passed === null ? 'unrated' : check.passed ? 'good' : 'poor';
                mark.textContent = check.passed === null ? 'Chưa đo' : `${Math.round(check.earned)}/${check.max}`;
                const label = document.createElement('span');label.textContent=check.label;
                row.append(label, mark);
                if (check.passed !== true) {
                    const advice = document.createElement('small'); advice.textContent = check.advice;
                    row.append(advice);
                }
                section.append(row);
            }
            container.append(section);
        }
    }
    document.addEventListener('click', event => {
        const button = event.target.closest?.('.seo-evaluate-btn');
        if (!button) return;
        const card = button.closest('.video-card') ||
            (button.closest('.video-detail-overlay') === openedVideoOverlay ? openedVideoCard : null);
        if (!card) return;
        renderSeoOptimization(card);
    });

    function renderCardQuality(card, quality) {
        const panel = videoField(card, '.quality-analysis');
        if (!panel) return;
        const scoreBand = value => value === null || value === undefined || !Number.isFinite(Number(value))
            ? 'unrated' : Number(value) < 50 ? 'poor' : Number(value) < 75 ? 'moderate' : 'good';
        const setMetric = (name, value) => {
            const element = panel.querySelector(`[data-quality-metric="${name}"]`);
            if (!element) return;
            const band = scoreBand(value);
            element.dataset.band = band;
            element.textContent = value === null || value === undefined
                ? 'Chưa đánh giá'
                : `${Number(value).toFixed(1)}/100`;
            const explanations = {
                relevance: 'TF-IDF + cosine giữa kịch bản và nội dung từng nền tảng (0–100).',
                keywords: 'Tỷ lệ từ khóa mục tiêu xuất hiện trong nội dung (0–100). Chưa nhập từ khóa sẽ không tính điểm này.',
                platform: 'Quy tắc nội bộ: có nội dung, trường không rỗng, giới hạn độ dài theo nền tảng (0–100).',
                overall: 'Trọng số: liên quan 70%, từ khóa 20%, nền tảng 10%. Nếu thiếu từ khóa, chuẩn hóa lại phần trọng số còn lại.'
            };
            element.title = `${explanations[name]} Mức điểm: đỏ < 50; vàng 50–74,9; xanh từ 75. ${band === 'unrated' ? 'Chưa có dữ liệu.' : ''}`;
        };

        setMetric('relevance', quality.relevance_score);
        setMetric('keywords', quality.keyword_coverage);
        setMetric('platform', quality.platform_compliance);
        setMetric('overall', quality.overall_score);

        const status = panel.querySelector('.quality-status');
        const score = Number(quality.overall_score);
        status.textContent = score >= 75 ? 'TỐT' : score >= 50 ? 'CẦN CẢI THIỆN' : 'YẾU';
        status.classList.remove('pass', 'needs-review', 'stale', 'loading', 'error');
        status.classList.add(score >= 75 ? 'pass' : 'needs-review');
        status.dataset.band = scoreBand(quality.overall_score);

        const warnings = quality.details?.warnings || [];
        const hint = panel.querySelector('.quality-hint');
        hint.textContent = warnings.length
            ? `Cần kiểm tra: ${warnings.map(code => ({LOW_RELEVANCE:'Nội dung chưa sát kịch bản',LOW_KEYWORD_COVERAGE:'Thiếu từ khóa mục tiêu',PLATFORM_REVIEW_NEEDED:'Thiếu trường hoặc vượt giới hạn nội bộ',COPIED_FROM_SCRIPT:'Nội dung gần như chép nguyên kịch bản; khi duyệt cần xác nhận'})[code] || code).join('; ')}. Đỏ <50, vàng 50–74, xanh ≥75.`
            : 'Đỏ 0–49 · Vàng 50–74 · Xanh 75–100. Đây là điểm heuristic nội bộ, không phải điểm SEO do nền tảng cung cấp.';
        // Which IDF the relevance used: the user's script library, or only this script/output pair.
        const idf = quality.details?.idf_source;
        if (idf) hint.textContent += idf.mode === 'library' ? ` IDF tính từ ${idf.documents} kịch bản trong thư viện.` : ' IDF tính từ cặp kịch bản–nội dung (thư viện chưa đủ 5 kịch bản).';
        const breakdown = panel.querySelector('.quality-breakdown');
        if (breakdown) {
            breakdown.replaceChildren();
            const platformResults = quality.details?.platforms || {};
            const relevanceResults = quality.details?.relevance_by_platform || {};
            const keywordResults = quality.details?.keyword_coverage_by_platform || {};
            Object.entries(platformResults).forEach(([platform, result]) => {
                const line = document.createElement('p');
                const rules = result.rules || {};
                const missing = Object.entries(rules).filter(([, rule]) => !rule.passed).map(([key]) => ({has_content:'thiếu nội dung',non_empty_fields:'có trường trống',within_length_limit:'ngoài giới hạn độ dài'})[key] || key);
                line.textContent = `${platform}: ${Number(result.score).toFixed(0)}/100 quy tắc · liên quan ${relevanceResults[platform] === undefined ? 'chưa đo' : Number(relevanceResults[platform]).toFixed(0)+'/100'} · từ khóa ${keywordResults[platform] == null ? 'chưa đo' : Number(keywordResults[platform]).toFixed(0)+'/100'}${missing.length ? ' · '+missing.join(', ') : ''}`;
                breakdown.append(line);
            });
        }
        panel.dataset.qualityFresh = 'true';
        renderSeoOptimization(card);
    }

    function markCardQualityStale(card) {
        const panel = videoField(card, '.quality-analysis');
        if (!panel || panel.dataset.qualityFresh !== 'true') return;
        panel.dataset.qualityFresh = 'false';
        const status = panel.querySelector('.quality-status');
        status.textContent = 'ĐÃ CHỈNH SỬA';
        status.classList.remove('pass', 'needs-review', 'loading', 'error');
        status.classList.add('stale');
        const hint = panel.querySelector('.quality-hint');
        hint.textContent = 'Nội dung đã thay đổi. Bấm “Đánh giá lại” để cập nhật điểm.';
        const seo = panel.querySelector('.seo-optimization-results');
        if (seo) seo.textContent = 'Nội dung đã thay đổi. Đánh giá lại để cập nhật điểm tối ưu SEO.';
    }

    async function evaluateCardQuality(card, video, options = {}) {
        const panel = videoField(card, '.quality-analysis');
        if (!card || !panel) return null;
        const sourceText = videoField(card, '.script-input')?.value.trim() || video?.script || '';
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
        if (!cardScoredPlatforms(card).length) {
            if (!options.silent) {
                await showCustomAlert('Phân tích chất lượng nội dung', 'Nền tảng trong ô đăng của video chưa có nội dung. Nhập nội dung cho nền tảng đó trước khi đánh giá.');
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
                    body: cardQualityBody(card),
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
        if (currentProcessMode !== 'idle') return;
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
            const isChecked = card ? videoField(card, '.video-select-checkbox').checked : true;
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

        // Explicit confirmation for regeneration; Cancel must never overwrite drafts.
        if (filledCount > 0) {
            const regenerate = await showCustomConfirm('Xác nhận tạo lại nội dung',
                `${filledCount}/${activeCount} video đã có nội dung AI. Bạn đã tạo nội dung trước đó. Bạn có muốn TẠO LẠI và thay thế title/description hiện có không?\n\nXác nhận: tạo lại toàn bộ video được chọn. Hủy: giữ nguyên nội dung và không chạy AI.`);
            if (!regenerate) { resetStopState(); return; }
        }
        
        const promptTemplate = document.getElementById('ai-prompt').value;
        const btnText = btnAiGen.innerHTML;
        btnAiGen.disabled = true;
        if (btnStopAiGen) btnStopAiGen.disabled = false;

        const targets = videos.map((video, index) => ({video, card: document.getElementById(`video-card-${index}`)}))
            .filter(({card}) => videoField(card, '.video-select-checkbox')?.checked);
        try {
            const result = await runAiContentQueue(targets, promptTemplate, btnAiGen, false);
            if (result.stopped) await showCustomAlert('Đã dừng', 'Đã dừng tạo nội dung AI. Các nội dung đã lưu được giữ nguyên.');
            else await showCustomAlert('Hoàn tất AI', `Đã tạo đủ nội dung ${result.completed}/${targets.length} video · Khôi phục ${result.recovered} · Còn lỗi ${result.failed.length}. Có thể nhấn “Bổ sung mô tả AI” để tiếp tục.`);
        } catch (error) {
            await showCustomAlert('Lỗi tạo nội dung', error.message || 'Không thể tiếp tục tạo nội dung.');
        } finally {
            btnAiGen.innerHTML = btnText;
            btnAiGen.disabled = false;
            resetStopAiGenLabel();
            resetStopState();
        }
    });

    const AI_BUSY_LABELS = ['Đang tạo mô tả…', 'Đang thử lại AI…'];
    function setAiButtonLabel(button, label) {
        button.dataset.idleLabel ??= button.textContent.trim();
        if (window.AutoPostStableLabel) window.AutoPostStableLabel.set(button, label, [button.dataset.idleLabel, ...AI_BUSY_LABELS]);
        else button.textContent = label;
    }
    async function runAiContentQueue(targets, promptTemplate, button, fillOnly, fallbackPlatforms = []) {
        try { return await window.AutoPostAiContentQueue.run(targets, {
            shouldStop: () => stopRequested,
            generate: async ({video, card}, {recovery}) => {
                if (!card.isConnected) throw new Error('Video đã được tải lại hoặc xóa.');
                const data = await window.AutoPostAIJobs.generate(
                    {...video, script: videoField(card, '.script-input').value}, promptTemplate, {
                        shouldStop: () => stopRequested,
                        onProgress: job => {
                            const labels = {queued:'Đang xếp hàng AI', starting:'Đang chuẩn bị AI',
                                waiting_slot:'Đang chờ lượt gọi AI', waiting_quota:'Đang chờ hạn mức AI',
                                waiting_retry:'Đang chờ thử lại AI', reconnecting:'Đang kết nối lại tác vụ AI',
                                waiting_provider:'Google phản hồi chậm, đang chờ kết quả',
                                switching_model:'Đang chuyển model dự phòng', attempt:'Đang gọi AI', calling:'Đang tạo mô tả AI'};
                            cardContentActivity(card).aiPhase = [labels[job.phase] || 'Đang xử lý AI', job.model, job.fallback_reason ? `Đã chuyển vì ${job.fallback_reason}` : ''].filter(Boolean).join(' · ');
                            refreshVideoContentState(card);
                        },
                    });
                const generated = data.results[0];
                if (fillOnly || recovery) fillEmptyContentForAuto(card, generated);
                else {
                    const fields = {'.yt-title': generated.youtube?.title, '.yt-desc': generated.youtube?.description,
                        '.tt-desc': generated.tiktok?.description, '.fb-desc': generated.facebook?.description,
                        '.ig-desc': generated.instagram?.description, '.x-desc': generated.x?.description, '.th-desc': generated.threads?.description};
                    for (const [selector, value] of Object.entries(fields)) {
                        if (typeof value === 'string' && value.trim()) videoField(card, selector).value = value;
                    }
                }
                await scheduleDraftSave(card, video, true);
                const selectedPlatforms = getCheckedPlatformsForAuto(card);
                const platforms = selectedPlatforms.length ? selectedPlatforms : fallbackPlatforms;
                if (!platforms.length || getMissingFieldsForAuto(card, platforms).length) throw new Error('AI chưa bổ sung đủ nội dung cho các nền tảng đã chọn.');
                await evaluateCardQuality(card, video, {silent: true});
            },
            onEvent: (event, {card, video}, details) => {
                const state = cardContentActivity(card);
                if (event === 'running') { state.ai = 'running'; state.aiError = ''; setAiButtonLabel(button, details.round ? 'Đang thử lại AI…' : 'Đang tạo mô tả…'); }
                if (event === 'completed') { state.ai = 'done'; state.aiError = ''; state.aiPhase = ''; }
                if (event === 'failed') { state.ai = 'error'; state.aiError = details.message || 'Tạo mô tả AI thất bại'; }
                if (event === 'stopped') state.ai = '';
                refreshVideoContentState(card);
            },
        }); } finally { refreshAiDiagnostics(); }
    }

    async function generateVideoContent(card, video, button) {
        const status = videoField(card, '.video-ai-status');
        if (currentProcessMode !== 'idle') {
            status.textContent = 'Hãy chờ tác vụ đang chạy hoàn tất.';
            return;
        }
        if (!videoField(card, '.script-input').value.trim()) {
            status.textContent = 'Hãy thêm kịch bản hoặc chép lời trước khi tạo mô tả.';
            return;
        }
        button.disabled = true;
        setProcessMode('ai');
        try {
            if (videoFields(card, '.platform-content-grid input, .platform-content-grid textarea').some(field => field.value.trim()) &&
                !await showCustomConfirm('Tạo lại nội dung AI', 'Tạo lại tiêu đề và mô tả của video này?')) return;
            stopRequested = false;
            status.textContent = 'Đang xử lý…';
            const result = await runAiContentQueue([{card, video}], document.getElementById('ai-prompt').value,
                button, false, ['youtube', 'tiktok', 'meta', 'x', 'threads']);
            status.textContent = result.stopped ? 'Đã dừng.' : result.completed ? 'Đã tạo và lưu nội dung.' :
                cardContentActivity(card).aiError || 'Chưa tạo được nội dung.';
        } catch (error) {
            status.textContent = error.message || 'Chưa tạo được nội dung.';
        } finally {
            button.disabled = false;
            setAiButtonLabel(button, 'Tạo mô tả AI');
            resetStopState();
        }
    }

    async function refreshAiDiagnostics() {
        const label = document.getElementById('ai-diagnostics');
        if (!label) return;
        try {
            const response = await fetch('/api/ai-jobs/diagnostics');
            if (!response.ok) return;
            const data = await response.json(), counts = data.counters || {};
            const reasons = [['RATE_LIMIT','giới hạn tần suất'],['PROVIDER_TEMPORARY','lỗi dịch vụ'],['TIMEOUT','timeout'],
                ['NETWORK','lỗi kết nối'],['INVALID_RESPONSE','sai cấu trúc'],['QUOTA_EXHAUSTED','hết quota ngày'],
                ['AUTH_OR_PERMISSION','lỗi key/quyền'],['BILLING_REQUIRED','lỗi thanh toán'],['MODEL_UNAVAILABLE','model không khả dụng'],
                ['REQUEST_REJECTED','yêu cầu bị từ chối'],['PROVIDER_ERROR','lỗi Google khác'],['UNKNOWN','lỗi chưa phân loại']];
            const errors = reasons.filter(([code]) => counts[code]).map(([code, text]) => `${counts[code]} ${text}`).join(' · ');
            label.textContent = `AI trong phiên này: ${counts.attempts || 0} lượt thử · ${counts.successes || 0} thành công · ${errors || 'chưa ghi nhận lỗi'}`;
        } catch (_) {}
    }

    const retryAiButton = document.createElement('button');
    retryAiButton.type = 'button';
    retryAiButton.className = 'btn secondary';
    retryAiButton.id = 'btn-retry-missing-ai';
    retryAiButton.textContent = 'Bổ sung mô tả AI';
    retryAiButton.title = 'Chỉ bổ sung nội dung AI còn thiếu hoặc bị lỗi cho video đã chọn';
    btnAiGen.after(retryAiButton);
    const aiDiagnostics = document.createElement('span');
    aiDiagnostics.id = 'ai-diagnostics'; aiDiagnostics.className = 'ai-diagnostics';
    aiDiagnostics.setAttribute('role', 'status');
    aiDiagnostics.textContent = 'Thống kê kết nối AI sẽ cập nhật sau mỗi lượt chạy.';
    btnAiGen.parentElement.append(aiDiagnostics);
    refreshAiDiagnostics();
    retryAiButton.addEventListener('click', async () => {
        if (currentProcessMode !== 'idle' || btnAiGen.disabled) return;
        const targets = videos.map((video, index) => ({video, card: document.getElementById(`video-card-${index}`)}))
            .filter(({card}) => videoField(card, '.video-select-checkbox')?.checked && getMissingFieldsForAuto(card, getCheckedPlatformsForAuto(card)).length);
        if (!targets.length) { await showCustomAlert('Bổ sung AI', 'Các video đã chọn đã đủ nội dung cho nền tảng đang chọn.'); return; }
        stopRequested = false;
        setProcessMode('ai');
        const oldText = retryAiButton.dataset.idleLabel || retryAiButton.textContent.trim();
        retryAiButton.disabled = true;
        btnAiGen.disabled = true;
        if (btnStopAiGen) btnStopAiGen.disabled = false;
        try {
            const result = await runAiContentQueue(targets, document.getElementById('ai-prompt').value, retryAiButton, true);
            await showCustomAlert(result.stopped ? 'Đã dừng' : 'Bổ sung AI', `Hoàn tất ${result.completed}/${targets.length} · Khôi phục ${result.recovered} · Còn thiếu ${targets.length - result.completed}. Nội dung đã có được giữ nguyên.`);
        } catch (error) { await showCustomAlert('Lỗi bổ sung AI', error.message); }
        finally { setAiButtonLabel(retryAiButton, oldText); retryAiButton.disabled = false; btnAiGen.disabled = false; resetStopAiGenLabel(); resetStopState(); }
    });

    if (btnStopAiGen) {
        btnStopAiGen.addEventListener('click', async () => {
            requestLocalStop();
            btnStopAiGen.innerHTML = stopAiGenStoppingHtml;
            try { await window.AutoPostAIJobs.cancelActive(); } catch (error) { console.warn('Chưa gửi được yêu cầu dừng AI.'); }
            btnStopAiGen.disabled = true;
        });
    }

    if (btnStopBatch) {
        btnStopBatch.addEventListener('click', async () => {
            const current = latestBatchStatus?.current_video;
            const message = current
                ? `Yêu cầu dừng khi đang xử lý “${current}”? Kiểm tra nền tảng nếu lượt này đã được gửi.`
                : 'Dừng tiến trình trước lượt đăng tiếp theo?';
            if (!await showCustomConfirm('Dừng tiến trình đăng', message) || currentProcessMode !== 'batch') return;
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
        success: { label: 'Hoàn tất', symbol: 'OK', className: 'success' },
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
        return Array.from(videoFields(card, '.platforms-group input[type="checkbox"]:checked'))
            .map(input => input.value);
    }

    let openedVideoOverlay = null;
    function openVideoDetail(card) {
        if (!card || refreshingVideoList) return;
        if (openedVideoCard && openedVideoCard !== card) {
            closeVideoDetail(openedVideoCard);
        }
        const overlay = videoField(card, '.video-detail-overlay');
        if (!overlay) return;
        openedVideoCard = card;
        openedVideoOverlay = overlay;
        // Portal outside the scrollable library modal so this nested dialog is never clipped.
        videoDetailOverlays.set(card, overlay);
        document.body.appendChild(overlay);
        overlay.hidden = false;
        document.body.classList.add('video-detail-open');
        requestAnimationFrame(() => {overlay.classList.add('is-open'); overlay.querySelector('.video-detail-close')?.focus();});
    }

    function closeVideoDetail(card = openedVideoCard) {
        if (!card) return;
        const overlay = openedVideoOverlay || videoField(card, '.video-detail-overlay');
        if (!overlay) return;
        overlay.classList.remove('is-open');
        document.body.classList.remove('video-detail-open');
        setTimeout(() => {
            if (!overlay.classList.contains('is-open')) {
                overlay.hidden = true;
                if (card.isConnected) card.appendChild(overlay);
                if (openedVideoOverlay === overlay) openedVideoOverlay = null;
            }
        }, 150);
        if (openedVideoCard === card) openedVideoCard = null;
    }

    function renderPlatformProgress(card, progressPlatforms = null) {
        const summary = videoField(card, '.video-summary-platforms');
        const detail = videoField(card, '.video-progress-platforms');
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

        videoFields(card, '.video-summary-status, .video-detail-status').forEach(element => {
            element.textContent = statusMeta.label;
            element.className = `${element.classList.contains('video-detail-status') ? 'video-detail-status' : 'video-summary-status'} ${statusMeta.className}`;
        });

        videoFields(card, '.video-progress-fill').forEach(fill => {
            fill.style.width = `${percent}%`;
        });
        videoFields(card, '.video-progress-text').forEach(text => {
            text.textContent = total > 0 ? `${done}/${total} nền tảng · ${percent}%` : 'Chưa chọn nền tảng';
        });

        const errorBox = videoField(card, '.video-detail-error');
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
        const timeValue = videoField(card, '.time-input')?.value || progress?.schedule_time || '';
        const scheduleLabel = videoField(card, '.video-summary-schedule');
        if (scheduleLabel) scheduleLabel.textContent = formatCompactSchedule(timeValue);
        updateVideoProgressVisuals(card, progress);
        refreshVideoContentState(card, progress);
    }

    function refreshVideoContentState(card, progress) {
        if (!card) return;
        const activity = cardContentActivity(card);
        if (progress === undefined) progress = latestBatchStatus?.videos?.find(item => item.filename === videoField(card, '.file-name')?.textContent);
        const platforms = window.AutoPostPublishingWorkflow?.platformsFor(videoField(card,'.file-name')?.textContent) || getCheckedPlatformsForAuto(card);
        const selectors = [];
        if (platforms.includes('youtube')) selectors.push('.yt-desc');
        if (platforms.includes('tiktok')) selectors.push('.tt-desc');
        if (platforms.includes('meta')) {
            if (activeProfilePlatformSettings.meta_targets.includes('facebook')) selectors.push('.fb-desc');
            if (activeProfilePlatformSettings.meta_targets.includes('instagram')) selectors.push('.ig-desc');
        }
        if (platforms.includes('facebook')) selectors.push('.fb-desc');
        if (platforms.includes('instagram')) selectors.push('.ig-desc');
        if (platforms.includes('x')) selectors.push('.x-desc');
        if (platforms.includes('threads')) selectors.push('.th-desc');
        const hasLocalAi = Boolean(activity.ai);
        const failed = card.classList.contains('schedule-invalid') ||
            ['failed', 'completed_with_errors'].includes(progress?.status) ||
            (!hasLocalAi && progress?.status === 'skipped_ai') ||
            Object.values(progress?.platforms || {}).some(item => item.status === 'error');
        const state = window.AutoPostVideoContentState.derive({
            script: videoField(card, '.script-input')?.value || '',
            descriptions: selectors.map(selector => videoField(card, selector)?.value || ''),
            titleReady: !platforms.includes('youtube') || Boolean(videoField(card, '.yt-title')?.value.trim()),
            stt: activity.stt, ai: activity.ai || (progress?.ai_status === 'running' ? 'running' : ''),
            failed: failed || (!hasLocalAi && progress?.ai_status === 'error'),
        });
        card.dataset.contentState = state.state;
        card.style.removeProperty('border-color');
        const label = videoField(card, '.video-content-label');
        if (label) { label.textContent = state.state === 'working' && activity.ai === 'running' ? activity.aiPhase || state.label : state.label; label.title = activity.aiError || activity.sttError || progress?.error || state.label; }
        for (const [name, ready, text] of [
            ['script', state.scriptReady, state.scriptReady ? 'Đã có kịch bản' : 'Chưa có kịch bản'],
            ['description', state.descriptionReady, state.total ? `Mô tả: ${state.filled}/${state.total} nền tảng đã có` : 'Chưa chọn nền tảng mô tả'],
        ]) {
            const indicator = videoField(card, `[data-content-indicator="${name}"]`);
            if (indicator) {
                indicator.dataset.ready = String(ready);
                indicator.title = text; indicator.setAttribute('aria-label', text);
                if (name === 'description') {
                    indicator.dataset.partial = String(state.filled > 0 && !ready);
                    indicator.style.setProperty('--content-fraction', `${state.total ? 360 * state.filled / state.total : 0}deg`);
                    indicator.querySelector('span').textContent = state.total ? `Mô tả ${state.filled}/${state.total}` : 'Mô tả';
                }
            }
        }
    }

    document.addEventListener('target-schedule-change',()=>{
        videoList.querySelectorAll('.video-card').forEach(card=>refreshVideoContentState(card));
    });

    function applyBatchProgress(statusData) {
        if (!statusData) return;
        latestBatchStatus = statusData;
        const byFilename = new Map((statusData.videos || []).map(item => [item.filename, item]));
        videos.forEach((video, index) => {
            const card = document.getElementById(`video-card-${index}`);
            if (!card) return;
            const progress = byFilename.get(video.filename) || null;
            const activity = cardContentActivity(card);
            if (progress?.content) {
                const signature = JSON.stringify(progress.content);
                if (activity.backendContent !== signature) {
                    activity.backendContent = signature;
                    fillEmptyContentForAuto(card, progress.content);
                    scheduleDraftSave(card, video);
                }
            }
            if (progress?.ai_status === 'running' && activity.backendAi !== 'running' && currentProcessMode !== 'ai') activity.ai = '';
            activity.backendAi = progress?.ai_status;
            refreshVideoCardSummary(card, progress);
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

    async function transcribeVideoCard(card, vid, preparation = '', protectDraft = false) {
        const sttButton = videoField(card, '.local-stt-btn');
        if (!sttButton || (sttButton.disabled && !preparation)) return;
        if ((preparation || protectDraft) && (!card.isConnected || videoField(card, '.script-input')?.value.trim())) return {skipped: true};
        const state = videoField(card, '.local-stt-state');
        const progress = videoField(card, '.local-stt-progress');
        const elapsedLabel = videoField(card, '.local-stt-elapsed');
        const started = performance.now();
        progress.hidden = false;
        progress.dataset.running = 'true';
        const showElapsed = () => {
            const seconds = Math.floor((performance.now() - started) / 1000);
            elapsedLabel.textContent = `Đang nhận dạng · ${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')} · chưa có % từ WhisperPS`;
        };
        showElapsed();
        const clock = setInterval(showElapsed, 1000);
        sttButton.disabled = true;
        const activity = cardContentActivity(card);
        activity.stt = 'running'; activity.sttError = '';
        refreshVideoContentState(card);
        state.textContent = 'Đang xử lý STT cục bộ...';
        try {
            const response = await fetch('/api/local-stt/transcribe', {
                method: 'POST', headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ filename: vid.filename, preparation }),
            });
            const result = await response.json();
            if (!response.ok || !result.success) throw new Error(result.error || 'STT không thành công.');
            if (protectDraft && refreshingVideoList) await refreshingVideoList;
            if ((preparation || protectDraft) && (!card.isConnected || videoField(card, '.script-input')?.value.trim())) {
                elapsedLabel.textContent = 'Đã bỏ qua';
                return {skipped: true};
            }
            vid.script = result.transcript;
            if (!result.transcript?.trim()) throw new Error('STT không trả về kịch bản.');
            videoField(card, '.script-input').value = result.transcript;
            activity.stt = 'done';
            await scheduleDraftSave(card, vid, true);
            const language = result.timing?.language;
            const confidence = result.timing?.language_probability;
            const label = language ? `${language.toUpperCase()}${Number.isFinite(confidence) ? ` · ${Math.round(confidence * 100)}%` : ''}` : '';
            state.textContent = `Đã nhận bản chép lời${label ? ` (${label})` : ''}. Hãy kiểm tra lại trước khi tạo nội dung.`;
            elapsedLabel.textContent = 'Hoàn tất · 100%';
            return result;
        } catch (error) {
            activity.stt = 'error'; activity.sttError = error.message || 'STT thất bại';
            state.textContent = error.message || 'Không thể chạy STT.';
            elapsedLabel.textContent = 'STT thất bại';
            if (preparation) throw error;
        } finally {
            if (activity.stt === 'running') activity.stt = '';
            refreshVideoContentState(card);
            clearInterval(clock);
            progress.dataset.running = 'false';
            sttButton.disabled = false;
        }
    }

    const batchSttButton = document.getElementById('btn-batch-stt');
    const batchSttStatus = document.getElementById('batch-stt-status');
    batchSttButton?.addEventListener('click', async () => {
        if (batchSttButton.disabled || currentProcessMode !== 'idle') return;
        const targets = videos.map((video, index) => ({video, card: document.getElementById(`video-card-${index}`)}))
            .filter(({card}) => card?.querySelector('.video-select-checkbox')?.checked);
        if (!targets.length) { await showCustomAlert('STT hàng loạt', 'Vui lòng chọn ít nhất một video.'); return; }
        const pending = targets.filter(({card}) => !videoField(card, '.script-input')?.value.trim());
        if (!pending.length) { await showCustomAlert('STT hàng loạt', 'Các video đã chọn đều có kịch bản. Không có nội dung nào bị ghi đè.'); return; }
        const accepted = await showCustomConfirm('STT hàng loạt', `Dò và gom nhóm ngôn ngữ cho ${pending.length}/${targets.length} video chưa có kịch bản, rồi chép lời lần lượt từng nhóm? Các kịch bản có sẵn được giữ nguyên.`);
        if (!accepted) return;
        batchSttButton.disabled = true;
        let completed = 0, failed = 0, detected = 0, activeLanguage = '';
        for (const {card} of pending) videoField(card, '.local-stt-btn').disabled = true;
        try {
            const result = await window.AutoPostSttQueue.run(pending, {
                prepare: async ({video, card}) => {
                    if (!card.isConnected) throw new Error('Video đã được tải lại hoặc xóa khỏi danh sách.');
                    const response = await fetch('/api/local-stt/prepare', {
                        method: 'POST', headers: {'Content-Type': 'application/json'},
                        body: JSON.stringify({filename: video.filename}),
                    });
                    const result = await response.json();
                    if (!response.ok || !result.success || !result.preparation) throw new Error(result.error || 'Không dò được ngôn ngữ.');
                    return result;
                },
                transcribe: ({video, card}, prepared) => transcribeVideoCard(card, video, prepared.preparation),
                onEvent: (event, {card}, details) => {
                    const state = videoField(card, '.local-stt-state');
                    const activity = cardContentActivity(card);
                    if (event === 'detecting') { activity.stt = 'running'; activity.sttError = ''; }
                    if (event === 'completed') activity.stt = 'done';
                    if (event === 'skipped') activity.stt = '';
                    if (event === 'failed') { activity.stt = 'error'; activity.sttError = details.message || 'STT thất bại'; }
                    refreshVideoContentState(card);
                    if (event === 'detecting') state.textContent = 'Đang dò ngôn ngữ…';
                    if (event === 'queued') { detected++; state.textContent = `Đã xếp nhóm ${details.language.toUpperCase()} · chờ chép lời`; }
                    if (event === 'transcribing') activeLanguage = details.language.toUpperCase();
                    if (event === 'completed') completed++;
                    if (event === 'skipped') state.textContent = 'Đã bỏ qua để giữ kịch bản hiện có hoặc video đã tải lại.';
                    if (event === 'failed') { failed++; state.textContent = details.message || 'STT thất bại.'; }
                    batchSttStatus.textContent = `Dò ngôn ngữ: ${detected}/${pending.length} · Nhóm: ${activeLanguage || 'đang chuẩn bị'} · Hoàn tất: ${completed} · Lỗi: ${failed}`;
                },
            });
            batchSttStatus.textContent = `Đã hoàn thành ${result.completed}/${pending.length} · Lỗi ${result.failed} · Bỏ qua ${result.skipped}`;
        } catch (error) {
            batchSttStatus.textContent = error.message || 'STT hàng loạt gặp lỗi.';
        } finally {
            batchSttButton.disabled = false;
            for (const {card} of pending) videoField(card, '.local-stt-btn').disabled = false;
        }
    });

    async function renderVideos(nextVideos, nextDrafts) {
        const fragment = document.createDocumentFragment();
        const scheduleStart = Date.parse(document.getElementById('start-time').value);
        const scheduleGap = Number.parseInt(document.getElementById('interval-days').value, 10) || 1;
        const metaTargets = activeProfilePlatformSettings.meta_targets.map(value => value === 'facebook' ? 'FB' : 'IG').join('/');
        for (const [index, vid] of nextVideos.entries()) {
            const card = document.createElement('div');
            card.className = 'video-card';
            card.id = `video-card-${index}`;
            card.innerHTML = `
                <div class="video-card-summary" tabindex="0" role="button" aria-label="Mở chi tiết video">
                    <div class="video-summary-top">
                        <input type="checkbox" class="video-select-checkbox" checked data-index="${index}" aria-label="Chọn video">
                        <div class="video-summary-icon" aria-hidden="true">${String(index + 1).padStart(2, '0')}</div>
                        <div class="video-summary-title-wrap">
                            <div class="file-name"></div>
                            <div class="video-summary-schedule">Chưa đặt lịch</div>
                        </div>
                        <span class="video-summary-status queued">Chờ xử lý</span>
                    </div>
                    <div class="video-summary-platforms"></div>
                    <div class="video-content-indicators">
                        <span class="video-content-indicator" data-content-indicator="script"><i aria-hidden="true"></i><span>Kịch bản</span></span>
                        <span class="video-content-indicator" data-content-indicator="description"><i aria-hidden="true"></i><span>Mô tả</span></span>
                        <span class="video-content-label" role="status"></span>
                    </div>
                    <div class="video-summary-progress-row">
                        <div class="video-progress-track"><span class="video-progress-fill"></span></div>
                        <span class="video-progress-text">0/0 nền tảng · 0%</span>
                    </div>
                    <div class="video-summary-actions">
                        <button type="button" class="video-open-detail">Xem chi tiết</button>
                        <button type="button" class="btn danger video-delete">Xóa</button>
                    </div>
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
                                    <span class="schedule-warning-icon"></span>
                                    <span class="schedule-warning-text"></span>
                                </div>
                            </div>

                            <div class="video-detail-section">
                                <div class="form-group">
                                    <label>Kịch bản nguồn (Excel hoặc Whisper STT):</label>
                                    <textarea class="script-input" rows="4" placeholder="Kịch bản video..."></textarea>
                                    <div class="local-stt-controls">
                                        <button type="button" class="btn secondary local-stt-btn" title="Chuyển giọng nói thành văn bản bằng model STT cục bộ">${iconSvg('microphone')} Chép lời (STT)</button>
                                        <span class="local-stt-state" role="status"></span>
                                    </div>
                                    <div class="local-stt-progress" hidden data-running="false" role="group" aria-label="Tiến trình Whisper STT">
                                        <div class="local-stt-progress-track"><span class="local-stt-progress-fill"></span></div>
                                        <span class="local-stt-elapsed">Đang chuẩn bị...</span>
                                    </div>
                                </div>
                            </div>

                            <div class="video-detail-section platform-content-grid">
                        <div class="video-ai-controls">
                            <button type="button" class="btn secondary video-ai-generate">Tạo mô tả AI</button>
                            <span class="video-ai-status" role="status"></span>
                        </div>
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
                            <label>Facebook (mô tả):</label>
                            <textarea class="fb-desc" rows="2" placeholder="Mô tả Facebook..."></textarea>
                        </div>
                        <div class="form-group">
                            <label>Instagram (mô tả):</label>
                            <textarea class="ig-desc" rows="2" placeholder="Mô tả Instagram..."></textarea>
                        </div>
                        <div class="form-group">
                            <label>X (Twitter):</label>
                            <textarea class="x-desc" rows="2" placeholder="Mô tả X (Twitter)..."></textarea>
                        </div>
                        <div class="form-group">
                            <label>Threads:</label>
                            <textarea class="th-desc" rows="2" placeholder="Mô tả Threads..."></textarea>
                        </div>
                    </div>

                            <div class="video-detail-section quality-analysis" data-quality-fresh="false">
                        <div class="quality-analysis-header">
                            <div>
                                <strong>Phân tích chất lượng nội dung</strong>
                                <span>Thang 0–100: đỏ &lt; 50, vàng 50–74, xanh ≥ 75 · heuristic nội bộ</span>
                            </div>
                            <span class="quality-status">CHƯA ĐÁNH GIÁ</span>
                        </div>
                        <div class="quality-metrics">
                            <div><span>Mức độ liên quan (TF-IDF cosine)</span><strong data-quality-metric="relevance">—</strong></div>
                            <div><span>Độ phủ từ khóa mục tiêu</span><strong data-quality-metric="keywords">—</strong></div>
                            <div><span>Quy tắc nền tảng</span><strong data-quality-metric="platform">—</strong></div>
                            <div><span>Điểm tổng hợp có trọng số</span><strong data-quality-metric="overall">—</strong></div>
                        </div>
                        <div class="quality-controls">
                            <input class="quality-keywords" type="text" placeholder="Từ khóa mục tiêu, phân cách bằng dấu phẩy (tùy chọn)">
                            <button type="button" class="btn secondary quality-evaluate-btn">Đánh giá lại</button>
                        </div>
                        <p class="quality-hint">Điểm hỗ trợ bước duyệt; không tự động phê duyệt hoặc đăng nội dung.</p>
                        <div class="quality-breakdown" aria-label="Giải thích điểm theo nền tảng"></div>
                        <div class="seo-optimization">
                            <div class="quality-analysis-header"><div><strong>SEO Optimization Score · theo nền tảng</strong><span>Tiêu đề, mô tả, từ khóa, hashtag và độ tự nhiên. Chỉ là tiêu chí nội bộ, không dự báo lượt xem hoặc thứ hạng.</span></div></div>
                            <button type="button" class="btn secondary seo-evaluate-btn">Chấm SEO riêng</button>
                            <div class="seo-optimization-results">Bấm Chấm SEO riêng để chấm theo nền tảng trong ô đăng của video. Không cần kịch bản nguồn.</div>
                        </div>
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
            window.AutoPostVideoDetail.install(card, index);
            videoField(card, '.file-name').textContent = vid.filename;
            videoField(card, '.video-detail-title').textContent = vid.filename;
            videoField(card, '.script-input').value = vid.script || '';
            const draft = nextDrafts[vid.filename];
            if (draft && typeof draft === 'object') {
                draftFields.forEach((key, i) => {
                    if (typeof draft[key] === 'string') videoField(card, draftSelectors[i]).value = draft[key];
                });
                if (typeof draft.script === 'string') vid.script = draft.script;
                card.dataset.scheduleGroup = typeof draft.schedule_group === 'string' ? draft.schedule_group : '';
                if (typeof draft.schedule_time === 'string') videoField(card, '.time-input').value = draft.schedule_time;
                if (Array.isArray(draft.platforms)) videoFields(card, '.platforms-group input').forEach(input => {
                    input.checked = draft.platforms.includes(input.value);
                });
                if (typeof draft.selected === 'boolean') videoField(card, '.video-select-checkbox').checked = draft.selected;
            }
            if (!draft?.schedule_time && Number.isFinite(scheduleStart)) {
                const date = new Date(scheduleStart);
                date.setDate(date.getDate() + index * scheduleGap);
                if (Number.isFinite(date.getTime())) {
                    videoField(card, '.time-input').value = new Date(date.getTime() - date.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
                }
            }
            const platforms = Array.isArray(draft?.platforms) ? draft.platforms : activeProfilePlatformSettings.platforms;
            videoFields(card, '.platforms-group input[type="checkbox"]').forEach(input => { input.checked = platforms.includes(input.value); });
            videoField(card, '.meta-platform-label').textContent = `Meta (${metaTargets || 'chưa chọn'})`;
            card.addEventListener('input', () => scheduleDraftSave(card, vid));
            card.addEventListener('change', () => scheduleDraftSave(card, vid));
            const sttButton = videoField(card, '.local-stt-btn');
            const aiButton = videoField(card, '.video-ai-generate');
            aiButton.addEventListener('click', () => generateVideoContent(card, vid, aiButton));
            sttButton.addEventListener('click', () => transcribeVideoCard(card, vid));

            const summary = videoField(card, '.video-card-summary');
            const openButton = videoField(card, '.video-open-detail');
            const deleteButton = videoField(card, '.video-delete');
            deleteButton.setAttribute('aria-label', 'Xóa ' + vid.filename);
            deleteButton.addEventListener('click', event => {
                event.stopPropagation();
                void window.AutoPostDeleteVideo(vid.filename);
            });
            const closeButton = videoField(card, '.video-detail-close');
            const detailOverlay = videoField(card, '.video-detail-overlay');
            ['input', 'change'].forEach(type => detailOverlay.addEventListener(type, () => {
                if (!card.contains(detailOverlay)) {
                    scheduleDraftSave(card, vid);
                    videoList.dispatchEvent(new Event('video-library-change'));
                }
            }));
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

            const timeInput = videoField(card, '.time-input');
            timeInput.addEventListener('change', () => {
                refreshScheduleCardState(card);
                refreshVideoCardSummary(card, latestBatchStatus?.videos?.find(item => item.filename === vid.filename) || null);
            });
            videoField(card, '.quality-evaluate-btn').addEventListener('click', () => {
                evaluateCardQuality(card, vid);
            });
            videoField(card, '.quality-keywords').addEventListener('input', () => markCardQualityStale(card));
            videoFields(card, '.yt-title, .yt-desc, .tt-desc, .fb-desc, .ig-desc, .x-desc, .th-desc').forEach(field => {
                field.addEventListener('input', () => markCardQualityStale(card));
            });
            videoFields(card, '.platforms-group input[type="checkbox"]').forEach(checkbox => {
                checkbox.addEventListener('change', () => {
                    refreshScheduleCardState(card);
                    refreshVideoCardSummary(card, latestBatchStatus?.videos?.find(item => item.filename === vid.filename) || null);
                });
            });
            videoField(card, '.video-select-checkbox').addEventListener('change', event => {
                card.classList.toggle('is-unselected', !event.target.checked);
            });
            refreshScheduleCardState(card);
            refreshVideoCardSummary(card);
            fragment.append(card);
            // Leave input and painting time between batches without exposing a half-built list.
            if ((index + 1) % 12 === 0) await new Promise(resolve => setTimeout(resolve, 0));
        }
        if (openedVideoCard) closeVideoDetail(openedVideoCard);
        videos = nextVideos;
        savedVideoDrafts = nextDrafts;
        videoList.replaceChildren(fragment);
        syncBatchProgressOnce();
    }

    function applySchedule(preserveSaved = false) {
        if (videos.length === 0) return;
        
        const startStr = document.getElementById('start-time').value;
        if (!startStr) return;
        
        const startDate = new Date(startStr);
        const intervalDays = parseInt(document.getElementById('interval-days').value) || 1;

        const timeInputs = document.querySelectorAll('.time-input');
        timeInputs.forEach((input, index) => {
            if (preserveSaved && savedVideoDrafts[videos[index]?.filename]?.schedule_time) return;
            const targetDate = new Date(startDate);
            targetDate.setDate(targetDate.getDate() + (index * intervalDays));
            
            const tzoffset = targetDate.getTimezoneOffset() * 60000;
            const localISOTime = (new Date(targetDate - tzoffset)).toISOString().slice(0, 16);
            input.value = localISOTime;
            input.dispatchEvent(new Event('change', { bubbles: true }));
        });
    }
    
    // Schedule preview is deliberately side-effect-free until user explicitly applies it.
    const scheduleMode = document.getElementById('schedule-mode');
    const previewButton = document.getElementById('btn-preview-schedule');
    const applyButton = document.getElementById('btn-apply-schedule');
    const scheduleMessage = document.getElementById('schedule-strategy-message');
    const previewCalendar = document.getElementById('schedule-preview-calendar');
    const previewWrap = document.querySelector('.schedule-preview-wrap');
    let schedulePreview = null;
    const scheduleControls = ['start-time', 'interval-days', 'schedule-mode', 'schedule-interval-unit',
        'schedule-group-size', 'schedule-group-gap', 'schedule-group-days', 'schedule-slots'];
    function invalidateSchedulePreview() {
        schedulePreview = null;
        applyButton.disabled = true;
        previewWrap.hidden = true;
        previewCalendar.replaceChildren();
        scheduleMessage.textContent = 'Thiết lập đã thay đổi. Hãy xem trước lịch để áp dụng.';
    }
    function updateScheduleMode() {
        document.querySelectorAll('[data-schedule-mode]').forEach(item => {
            item.hidden = item.dataset.scheduleMode !== scheduleMode.value;
        });
        invalidateSchedulePreview();
    }
    function selectedScheduleCards() {
        return videos.map((video, index) => ({ video, card: document.getElementById(`video-card-${index}`) }))
            .filter(item => item.card?.querySelector('.video-select-checkbox')?.checked);
    }
    scheduleControls.forEach(id => {
        document.getElementById(id)?.addEventListener('input', invalidateSchedulePreview);
        document.getElementById(id)?.addEventListener('change', () => {
            if (id === 'schedule-mode') updateScheduleMode();
            else invalidateSchedulePreview();
        });
    });
    previewButton.addEventListener('click', () => {
        try {
            const targets = selectedScheduleCards();
            if (!targets.length) throw new Error('Hãy chọn ít nhất một video ở bước 2.');
            const config = {
                start: document.getElementById('start-time').value,
                mode: scheduleMode.value,
                interval: document.getElementById('interval-days').value,
                unit: document.getElementById('schedule-interval-unit').value,
                groupSize: document.getElementById('schedule-group-size').value,
                groupGap: document.getElementById('schedule-group-gap').value,
                groupDays: document.getElementById('schedule-group-days').value,
                slots: document.getElementById('schedule-slots').value,
            };
            const dates = window.SchedulePlanner.generate(config, targets.length);
            const violations = [];
            schedulePreview = targets.map((target, i) => {
                const platforms = getCheckedPlatformsForAuto(target.card);
                const issues = getScheduleViolations(dates[i], platforms);
                if (issues.length) violations.push(`${target.video.filename}: ${issues.map(issue => issue.message).join('; ')}`);
                return { ...target, date: dates[i] };
            });
            window.AutoPostScheduleCalendar.render(previewCalendar, schedulePreview.map(item => ({
                filename:item.video.filename, date:item.date,
            })));
            previewWrap.hidden = false;
            applyButton.disabled = violations.length > 0;
            scheduleMessage.textContent = violations.length ? `Lịch chưa hợp lệ: ${violations.slice(0, 3).join(' | ')}` : `Đã xem trước ${targets.length} video. Nhấn Áp dụng để cập nhật lịch.`;
        } catch (error) {
            invalidateSchedulePreview();
            scheduleMessage.textContent = error.message || 'Không thể tạo lịch xem trước.';
        }
    });
    applyButton.addEventListener('click', async () => {
        if (!schedulePreview?.length) return;
        const current = selectedScheduleCards();
        if (current.length !== schedulePreview.length || current.some((item, i) => item.video.filename !== schedulePreview[i].video.filename)) {
            invalidateSchedulePreview();
            scheduleMessage.textContent = 'Danh sách video đã thay đổi, vui lòng xem trước lại.';
            return;
        }
        for (const item of schedulePreview) {
            const input = videoField(item.card, '.time-input');
            input.value = item.date;
            input.dispatchEvent(new Event('change', { bubbles: true }));
            await scheduleDraftSave(item.card, item.video, true);
        }
        scheduleMessage.textContent = `Đã áp dụng lịch cho ${schedulePreview.length} video. Có thể chỉnh riêng từng video trước khi đăng.`;
        applyButton.disabled = true;
        schedulePreview = null;
    });
    updateScheduleMode();

    // Group selection is independent of posting checkboxes; use the same policy and draft store.
    window.AutoPostGroupSchedule = {
        validate(cards, dates) {
            if (currentProcessMode !== 'idle' || accountTransitionPending) throw new Error('Hãy chờ tiến trình hiện tại kết thúc trước khi đổi lịch nhóm.');
            if (!cards.length || cards.length !== dates.length) throw new Error('Nhóm video không hợp lệ.');
            for (let i = 0; i < cards.length; i++) {
                const card = cards[i];
                if (!card.isConnected || !videoList.contains(card)) throw new Error('Danh sách video đã thay đổi. Hãy chọn lại.');
                const issues = getScheduleViolations(dates[i], getCheckedPlatformsForAuto(card));
                if (issues.length) throw new Error(`${videoField(card, '.file-name').textContent}: ${issues.map(x => x.message).join('; ')}`);
            }
        },
        async apply(cards, dates, group) {
            this.validate(cards, dates);
            let saved = 0;
            for (let i = 0; i < cards.length; i++) {
                if (!cards[i].isConnected || !videoList.contains(cards[i])) {
                    throw new Error(`Đã lưu ${saved}/${cards.length} video. Danh sách đã thay đổi; hãy đóng và chọn lại nhóm.`);
                }
                const card = cards[i], input = videoField(card, '.time-input');
                const video = videos[Number(card.id.replace('video-card-', ''))];
                const old = {date: input.value, group: card.dataset.scheduleGroup || ''};
                clearTimeout(draftTimers.get(video.filename));
                input.value = dates[i]; card.dataset.scheduleGroup = group;
                try {
                    await persistVideoDraft(card, video);
                    saved++;
                } catch (error) {
                    input.value = old.date; card.dataset.scheduleGroup = old.group;
                    throw new Error(`Đã lưu ${saved}/${cards.length} video. Không lưu được ${video.filename}; hãy thử lại. Các video chưa lưu giữ lịch cũ.`);
                } finally {
                    refreshScheduleCardState(card);
                    refreshVideoCardSummary(card);
                    videoList.dispatchEvent(new Event('video-library-change'));
                    document.dispatchEvent(new Event('video-group-schedule-change'));
                }
            }
        },
    };

    // Removed old btn-start-batch listener to prevent duplicate API calls
    function getCheckedPlatformsForAuto(card) {
        // A video in an ô đăng uses its accounts' platforms; the old per-video checkboxes are hidden there.
        const targets = window.AutoPostPublishingWorkflow?.platformsFor?.(videoField(card, '.file-name')?.textContent);
        if (targets?.length) return [...new Set(targets.map(platform => ['facebook', 'instagram'].includes(platform) ? 'meta' : platform))];
        return Array.from(videoFields(card, '.platforms-group input[type="checkbox"]:checked')).map(cb => cb.value);
    }

    function getMissingFieldsForAuto(card, platforms) {
        const missing = [];
        if (platforms.includes('youtube')) {
            if (!videoField(card, '.yt-title').value.trim()) missing.push('YouTube title');
            if (!videoField(card, '.yt-desc').value.trim()) missing.push('YouTube description');
        }
        if (platforms.includes('tiktok') && !videoField(card, '.tt-desc').value.trim()) missing.push('TikTok description');
        if (platforms.includes('meta')) {
            if (activeProfilePlatformSettings.meta_targets.includes('facebook') && !videoField(card, '.fb-desc').value.trim()) {
                missing.push('Facebook description');
            }
            if (activeProfilePlatformSettings.meta_targets.includes('instagram') && !videoField(card, '.ig-desc').value.trim()) {
                missing.push('Instagram description');
            }
        }
        if (platforms.includes('x') && !videoField(card, '.x-desc').value.trim()) missing.push('X description');
        if (platforms.includes('threads') && !videoField(card, '.th-desc').value.trim()) missing.push('Threads description');
        return missing;
    }

    function fillEmptyContentForAuto(card, data) {
        if (!videoField(card, '.yt-title').value.trim()) videoField(card, '.yt-title').value = data.youtube?.title || '';
        if (!videoField(card, '.yt-desc').value.trim()) videoField(card, '.yt-desc').value = data.youtube?.description || '';
        if (!videoField(card, '.tt-desc').value.trim()) videoField(card, '.tt-desc').value = data.tiktok?.description || '';
        if (!videoField(card, '.fb-desc').value.trim()) videoField(card, '.fb-desc').value = data.facebook?.description || '';
        if (!videoField(card, '.ig-desc').value.trim()) videoField(card, '.ig-desc').value = data.instagram?.description || '';
        if (!videoField(card, '.x-desc').value.trim()) videoField(card, '.x-desc').value = data.x?.description || '';
        if (!videoField(card, '.th-desc').value.trim()) videoField(card, '.th-desc').value = data.threads?.description || '';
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
        await scheduleDraftSave(card, video, true);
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
                    btnStart.innerHTML = '<span class="spinner"></span> Đang lên lịch…';
                    setProcessMode('batch');
                    continue;
                }

                if (status === 'stopping') {
                    btnStart.innerHTML = '<span class="spinner"></span> Đang dừng…';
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
                btnStart.innerHTML = '<span class="spinner"></span> Chờ máy chủ…';
            }
        }
    }

    function reviewBatchVideos(profileLabel) {
        const targets = videos.map((video, index) => ({video, card: document.getElementById(`video-card-${index}`)}))
            .filter(({card}) => Boolean(card));
        const overlay = document.createElement('div');
        overlay.className = 'batch-review-overlay';
        overlay.setAttribute('role', 'presentation');
        const dialog = document.createElement('section');
        dialog.className = 'batch-review-dialog';
        dialog.setAttribute('role', 'dialog');
        dialog.setAttribute('aria-modal', 'true');
        dialog.setAttribute('aria-label', 'Rà soát trước khi đăng hàng loạt');
        const title = document.createElement('h2');
        title.textContent = `Kiểm tra trước khi đăng · ${profileLabel}`;
        const intro = document.createElement('p');
        intro.textContent = `Chọn những video sẽ đăng trong ${targets.length} video. Kiểm tra kịch bản, nội dung và thời gian. Smart Batch có thể dùng Gemini bổ sung title/description còn thiếu, nhưng không tự tạo script.`;
        const list = document.createElement('div');
        list.className = 'batch-review-list';
        const chosen = new Set(targets.filter(item => videoField(item.card, '.video-select-checkbox')?.checked).map(item => item.video.filename));
        const calendar = document.createElement('div');
        calendar.className = 'batch-review-calendar';
        const dayDetails = document.createElement('div');
        dayDetails.className = 'batch-review-day-details';
        let visibleCalendarMonth = null;
        function drawCalendar() {
            calendar.replaceChildren();
            const scheduled = targets.filter(item => chosen.has(item.video.filename) && videoField(item.card, '.time-input')?.value);
            if (!scheduled.length) { dayDetails.textContent = 'Chưa có video nào có lịch đăng.'; return; }
            const dates = scheduled.map(item => videoField(item.card, '.time-input').value.slice(0,10)).sort();
            if (!visibleCalendarMonth) visibleCalendarMonth = dates[0].slice(0,7);
            const [year, month] = visibleCalendarMonth.split('-').map(Number);
            const navigation = document.createElement('div'); navigation.className='batch-calendar-navigation';
            const prev = document.createElement('button'); prev.type='button'; prev.className='btn secondary';prev.textContent='Trước';
            const next = document.createElement('button'); next.type='button'; next.className='btn secondary';next.textContent='Sau';
            const shiftMonth = offset => {
                const target = new Date(year, month - 1 + offset, 1);
                visibleCalendarMonth = `${target.getFullYear()}-${String(target.getMonth()+1).padStart(2,'0')}`;
                drawCalendar();
            };
            prev.addEventListener('click',()=>shiftMonth(-1));
            next.addEventListener('click',()=>shiftMonth(1));
            const heading = document.createElement('strong');
            heading.textContent = `Lịch đăng · ${String(month).padStart(2,'0')}/${year}`;
            navigation.append(prev,heading,next);calendar.append(navigation);
            const grid = document.createElement('div');grid.className='batch-calendar-grid';
            for (const title of ['T2','T3','T4','T5','T6','T7','CN']) {
                const label=document.createElement('span');label.textContent=title;grid.append(label);
            }
            const offset=(new Date(year,month-1,1).getDay()+6)%7;
            for(let i=0;i<offset;i++) grid.append(document.createElement('span'));
            const count=new Date(year,month,0).getDate();
            for(let day=1;day<=count;day++){
                const iso=`${year}-${String(month).padStart(2,'0')}-${String(day).padStart(2,'0')}`;
                const matches=scheduled.filter(item=>videoField(item.card, '.time-input').value.startsWith(iso));
                const button=document.createElement('button');button.type='button';button.className='batch-calendar-day';
                button.textContent=String(day);
                if(matches.length){button.classList.add('has-video');button.setAttribute('aria-label',`${day}/${month}: ${matches.length} video`);}
                button.addEventListener('click',()=>{
                    dayDetails.replaceChildren();
                    const heading=document.createElement('strong');heading.textContent=`Ngày ${day}/${month}/${year}`;dayDetails.append(heading);
                    matches.forEach(item=>{const line=document.createElement('p');line.textContent=`${videoField(item.card, '.time-input').value.slice(11)} · ${item.video.filename}`;dayDetails.append(line);});
                    if(!matches.length){const none=document.createElement('p');none.textContent='Không có video';dayDetails.append(none);}
                });
                grid.append(button);
            }
            calendar.append(grid);
            dayDetails.textContent=`${scheduled.length} video có lịch. Chọn ngày có dấu xanh để xem danh sách.`;
        }
        let openDetailFromReview = () => {};
        let needsAttention = 0;
        const needsReview = new Map();
        for (const {video, card} of targets) {
            const platforms = getCheckedPlatformsForAuto(card);
            const missing = getMissingFieldsForAuto(card, platforms);
            if (!videoField(card, '.script-input')?.value.trim()) missing.unshift('Kịch bản nguồn (script/STT)');
            if (!platforms.length) missing.unshift('Chưa chọn nền tảng');
            const time = videoField(card, '.time-input')?.value || '';
            if (!time) missing.push('Ngày giờ đăng');
            else for (const violation of getScheduleViolations(time, platforms)) missing.push(`Lịch: ${violation.message}`);
            if (missing.length) needsAttention++;
            needsReview.set(video.filename, missing.length > 0);
            const row = document.createElement('article');
            row.className = 'batch-review-item';
            const checkbox=document.createElement('input');checkbox.type='checkbox';checkbox.checked=chosen.has(video.filename);
            checkbox.setAttribute('aria-label',`Đăng ${video.filename}`);
            checkbox.addEventListener('change',()=>{
                if(checkbox.checked)chosen.add(video.filename);else chosen.delete(video.filename);
                drawCalendar();
                summary.textContent = `Đã chọn ${chosen.size}/${targets.length} video · ${Array.from(chosen).filter(filename => needsReview.get(filename)).length} video cần kiểm tra thông tin.`;
            });
            const top = document.createElement('div'); top.className='review-card-top';
            const badge = document.createElement('span'); badge.className='review-card-status';
            badge.dataset.ready=String(!missing.length); badge.textContent=missing.length?'Cần bổ sung':'Sẵn sàng';
            top.append(checkbox,badge);
            const name = document.createElement('strong'); name.className='review-card-title';
            name.textContent=video.filename; name.title=video.filename;
            const schedule = document.createElement('div'); schedule.className='review-card-schedule';
            const date = document.createElement('strong'); date.textContent=time?`${time.slice(8,10)}/${time.slice(5,7)}/${time.slice(0,4)}`:'Chưa đặt ngày';
            const clock = document.createElement('span'); clock.textContent=time?time.slice(11,16):'Chưa đặt giờ';
            schedule.append(date,clock);
            const checks = document.createElement('div'); checks.className='review-card-checks';
            const scriptOk=Boolean(videoField(card,'.script-input')?.value.trim());
            const scheduleOk=Boolean(time)&&!getScheduleViolations(time,platforms).length;
            for(const [label,ok] of [['Kịch bản',scriptOk],['Lịch đăng',scheduleOk]]) {
                const chip=document.createElement('span');chip.dataset.ready=String(ok);chip.textContent=`${ok?'✓':'!'} ${label}`;checks.append(chip);
            }
            const platformGrid=document.createElement('div');platformGrid.className='review-platform-grid';
            for(const key of platforms) {
                const tile=document.createElement('div');tile.className='review-platform-tile';
                const fields=getMissingFieldsForAuto(card,[key]);tile.dataset.ready=String(!fields.length);
                const label=document.createElement('strong');label.textContent=({youtube:'YouTube',tiktok:'TikTok',meta:'Meta',x:'X',threads:'Threads'})[key]||key;
                const status=document.createElement('small');status.textContent=fields.length?`Thiếu ${fields.length} mục`:'Đủ nội dung';
                tile.title=fields.length?fields.join(', '):'Đầy đủ nội dung';tile.append(label,status);platformGrid.append(tile);
            }
            if(!platforms.length){const empty=document.createElement('span');empty.className='review-card-empty';empty.textContent='Chưa chọn nền tảng';platformGrid.append(empty);}
            const detail=document.createElement('button');detail.type='button';detail.className='btn secondary';detail.textContent='Xem chi tiết';
            detail.addEventListener('click',()=>openDetailFromReview(card));
            row.append(top,name,schedule,checks,platformGrid,detail);
            list.append(row);
        }
        const summary = document.createElement('p');
        summary.className = 'batch-review-summary';
        summary.textContent = `Đã chọn ${chosen.size}/${targets.length} video · ${Array.from(chosen).filter(filename => needsReview.get(filename)).length} video cần kiểm tra thông tin.`;
        const footer = document.createElement('div');
        footer.className = 'batch-review-actions';
        const cancel = document.createElement('button');
        cancel.type = 'button'; cancel.className = 'btn secondary'; cancel.textContent = 'Quay lại chỉnh sửa';
        const confirm = document.createElement('button');
        confirm.type = 'button'; confirm.className = 'btn success'; confirm.textContent = 'Xác nhận chạy'; confirm.title = 'Xác nhận chạy Smart Batch cho video đã chọn';
        footer.append(cancel, confirm);
        drawCalendar();
        const header=document.createElement('header');header.className='batch-review-header';header.append(title,intro,summary);
        const body=document.createElement('div');body.className='batch-review-body';
        const sidebar=document.createElement('aside');sidebar.className='batch-review-sidebar';sidebar.append(calendar,dayDetails);
        body.append(sidebar,list);dialog.append(header,body,footer);
        overlay.append(dialog);
        document.body.append(overlay);
        document.body.classList.add('batch-review-open');
        const previousFocus = document.activeElement;
        return new Promise(resolve => {
            let settled = false;
            function keydown(event) {
                if (event.key === 'Escape') finish(false);
                if (event.key === 'Tab') {
                    const focusable = Array.from(dialog.querySelectorAll('button:not([disabled]),input:not([disabled])'));
                    const first = focusable[0], last = focusable[focusable.length - 1];
                    if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
                    else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
                }
            }
            function finish(approved, detailCard = null) {
                if (settled) return;
                settled = true;
                document.removeEventListener('keydown', keydown, true);
                overlay.remove();
                document.body.classList.remove('batch-review-open');
                if (detailCard) openVideoDetail(detailCard);
                else previousFocus?.focus?.();
                resolve(approved);
            }
            openDetailFromReview = card => finish(false, card);
            cancel.addEventListener('click', () => finish(false));
            confirm.addEventListener('click', () => {
                if (!chosen.size) { dayDetails.textContent='Chọn ít nhất một video trước khi tiếp tục.'; return; }
                targets.forEach(item=>{
                    const checkbox=videoField(item.card, '.video-select-checkbox');
                    checkbox.checked=chosen.has(item.video.filename);
                    checkbox.dispatchEvent(new Event('change',{bubbles:true}));
                });
                finish(true);
            });
            overlay.addEventListener('click', event => { if (event.target === overlay) finish(false); });
            document.addEventListener('keydown', keydown, true);
            cancel.focus();
        });
    }

    document.getElementById('btn-start-batch').addEventListener('click', async (event) => {
        if (window.AutoPostPublishingWorkflow) return;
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
            const isChecked = card ? videoField(card, '.video-select-checkbox').checked : true;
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

        const reviewed = await reviewBatchVideos(selectedProfileText);
        if (!reviewed) { resetStopState(); return; }

        const scheduleErrors = [];
        for (let i = 0; i < videos.length; i++) {
            const card = document.getElementById(`video-card-${i}`);
            const isChecked = card ? videoField(card, '.video-select-checkbox').checked : true;
            if (!isChecked || !card) continue;

            refreshScheduleCardState(card);
            if (!card.classList.contains('schedule-invalid')) continue;

            const timeVal = videoField(card, '.time-input').value;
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
                const isChecked = card ? videoField(card, '.video-select-checkbox').checked : true;
                if (!isChecked) continue;

                const timeVal = videoField(card, '.time-input').value;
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
                    refreshVideoContentState(card);
                }

                payload.push({
                    filename: videos[i].filename,
                    schedule_time: timeVal.replace('T', ' '),
                    content: {
                        youtube: {
                            title: videoField(card, '.yt-title').value,
                            description: videoField(card, '.yt-desc').value
                        },
                        tiktok: {
                            title: '',
                            description: videoField(card, '.tt-desc').value
                        },
                        facebook: {
                            title: '',
                            description: videoField(card, '.fb-desc').value
                        },
                        instagram: {
                            title: '',
                            description: videoField(card, '.ig-desc').value
                        },
                        x: {
                            title: '',
                            description: videoField(card, '.x-desc').value
                        },
                        threads: {
                            title: '',
                            description: videoField(card, '.th-desc').value
                        }
                    },
                    platforms: platforms,
                    meta_targets: activeProfilePlatformSettings.meta_targets
                });
            }

            const autoShutdown = document.getElementById('auto-shutdown-checkbox')?.checked || false;
            btnStart.innerHTML = '<span class="spinner"></span> Đang gửi…';
            const res = await fetch('/api/start-smart-batch', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ batch: payload, prompt: promptTemplate, click_post: true, profile: selectedProfile, auto_shutdown: autoShutdown })
            });
            const data = await res.json();
            if (data.success) {
                btnStart.innerHTML = '<span class="spinner"></span> Đang lên lịch…';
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
                btnSetup.innerHTML = ' Đã thiết lập';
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
