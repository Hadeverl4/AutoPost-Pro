document.addEventListener('DOMContentLoaded', () => {
    const $ = id => document.getElementById(id);
    const workspace = $('workspace-page'), list = $('video-list');
    if (!workspace || !list) return;
    workspace.classList.add('workspace-summary-page');
    const videoPage = $('video-page');
    videoPage.classList.add('video-library-page');
    // Keep the original nodes and listeners, but separate title from everyday actions.
    const videoHeader = videoPage.querySelector('.dashboard-header-summary');
    const title = document.createElement('div'); title.className = 'video-library-title';
    const actions = document.createElement('div'); actions.className = 'video-library-actions';
    [...videoHeader.children].forEach(node => {
        (node.matches('.section-index,h2') ? title : actions).append(node);
    });
    videoHeader.append(title,actions);
    const publish = workspace.querySelector('.workflow-publish');
    const context = document.createElement('dl'); context.className = 'publish-context';
    context.innerHTML = '<div><dt>Hồ sơ đăng</dt><dd id="summary-profile"></dd></div><div><dt>Nền tảng mặc định</dt><dd id="summary-platforms"></dd></div><div><dt>Trước khi bắt đầu</dt><dd id="summary-readiness"></dd></div>';
    publish.querySelector('.section-heading').after(context);
    const shortcuts = document.createElement('div'); shortcuts.className = 'summary-shortcuts';
    const schedule = document.createElement('button'); schedule.type = 'button'; schedule.className = 'btn secondary';schedule.textContent='Xem và thiết lập lịch';
    schedule.addEventListener('click',()=>{
        const modern=window.AutoPostPublishingWorkflow;
        $(modern?'targets-tab':'video-tab').click();
        if(modern){document.querySelector('[data-open-batch-schedule]')?.click();return;}
        const panel=document.querySelector('.workflow-schedule');
        panel.scrollIntoView({block:'start'});panel.querySelector(':scope > button')?.click();
    });
    shortcuts.append(schedule);$('summary-progress').after(shortcuts);
    $('summary-open-videos').addEventListener('click', () => {
        $('video-tab').click();
        $('video-tab').focus();
    });
    let queued = false;
    function refresh() {
        queued = false;
        // Include every page and filtered-out card; detail fields may be portaled.
        const cards = [...list.querySelectorAll('.video-card')];
        const field = (card, selector) => window.AutoPostVideoFields.one(card, selector);
        const selected = cards.filter(card => field(card, '.video-select-checkbox')?.checked);
        const scripts = selected.filter(card => field(card, '.script-input')?.value.trim()).length;
        const modern=window.AutoPostPublishingWorkflow?.snapshot();
        const complete = selected.filter(card => {
            if(!modern)return card.dataset.contentState==='complete';
            const rows=modern.drafts[field(card,'.file-name').textContent]||[];
            const selectors={youtube:'.yt-desc',tiktok:'.tt-desc',facebook:'.fb-desc',instagram:'.ig-desc',x:'.x-desc',threads:'.th-desc'};
            return rows.length>0&&rows.every(row=>{
                const platform=modern.accounts.find(account=>account.id===row.account_id)?.platform;
                return platform&&field(card,selectors[platform])?.value.trim()&&(platform!=='youtube'||field(card,'.yt-title')?.value.trim());
            });
        }).length;
        const targetRows=modern?selected.flatMap(card=>modern.drafts[field(card,'.file-name').textContent]||[]):[];
        const dates = (modern?targetRows.map(row=>row.scheduled_for):selected.map(card => field(card, '.time-input')?.value || '')).filter(Boolean).sort();
        const scheduledVideos=modern?selected.filter(card=>{const rows=modern.drafts[field(card,'.file-name').textContent]||[];return rows.length&&rows.every(row=>row.scheduled_for);}).length:dates.length;
        const errors = selected.filter(card => card.dataset.contentState === 'error').length;
        const active = selected.filter(card => card.dataset.contentState === 'working').length;
        const count = selected.length;
        const values = {
            'summary-selected': String(count),
            'summary-total': `Trong ${cards.length} video`,
            'summary-scripts': `${scripts}/${count}`,
            'summary-content': `${complete}/${count}`,
            'summary-scheduled': `${scheduledVideos}/${count}`,
            'summary-date-range': dates.length ? `${dates[0].replace('T', ' ')}${dates.at(-1) !== dates[0] ? ' → ' + dates.at(-1).replace('T', ' ') : ''}` : 'Chưa có lịch đăng',
            'summary-progress': count ? [
                `${count} video đã chọn`, `${complete} video đủ nội dung`,
                `${scheduledVideos} video đã đặt lịch${modern?` · ${targetRows.length} nơi đăng`:""}`,
                ...(active ? [`${active} video đang xử lý`] : []),
                ...(errors ? [`${errors} video có lỗi cần xem lại`] : []),
            ].join(' · ') : 'Chọn video trong Danh sách video để xem tổng quan.',
            'summary-profile': modern?`${targetRows.length} tài khoản/kênh đích đã chọn`:($('profile-select').selectedOptions[0]?.text || 'Chưa chọn hồ sơ'),
            'summary-platforms': modern?'Theo từng dòng ở bước 3 · kiểm tra tài khoản trong bản xem trước':([...document.querySelectorAll('#profile-platform-options input:checked')].map(node=>node.closest('label').textContent.trim()).join(' · ') || 'Chưa chọn nền tảng mặc định'),
            'summary-readiness': !count ? 'Chọn video trong tab Danh sách video.' : errors ? `${errors} video có lỗi cần xem lại trước khi đăng.` : complete < count || scheduledVideos < count ? `Còn ${count-complete} video thiếu nội dung · ${count-scheduledVideos} video chưa đặt lịch. Mở kiểm tra để xem chi tiết.` : 'Đã đủ nội dung và lịch. Bấm Tiến hành toàn bộ để kiểm tra lần cuối.',
        };
        for (const [id, text] of Object.entries(values)) {
            if ($(id).textContent !== text) $(id).textContent = text;
        }
        $('summary-progress').classList.toggle('has-errors', errors > 0);
    }
    function scheduleRefresh() {
        if (!queued) { queued = true; requestAnimationFrame(refresh); }
    }
    new MutationObserver(scheduleRefresh).observe(list, {
        childList: true, subtree: true, attributes: true,
        attributeFilter: ['data-content-state', 'data-ready'],
    });
    document.addEventListener('input', scheduleRefresh);
    document.addEventListener('change', scheduleRefresh);
    list.addEventListener('video-library-change', scheduleRefresh);
    $('workspace-tab').addEventListener('click', scheduleRefresh);
    document.addEventListener('target-schedule-change',scheduleRefresh);
    refresh();
});
