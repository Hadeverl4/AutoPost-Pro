(function (root) {
    function install(card, index) {
        const modal = card.querySelector('.video-detail-modal');
        const body = modal.querySelector('.video-detail-scroll');
        const progress = body.querySelector('.video-detail-progress-card');
        const schedule = body.querySelector('.schedule-detail-section');
        const script = body.querySelector('.script-input').closest('.video-detail-section');
        const platforms = body.querySelector('.platforms-group').closest('.video-detail-section');
        const content = body.querySelector('.platform-content-grid');
        const quality = body.querySelector('.quality-analysis');
        const tabs = document.createElement('div'); tabs.className = 'video-detail-tabs';
        tabs.setAttribute('role', 'tablist'); tabs.setAttribute('aria-label', 'Nội dung chi tiết video');
        const overview = document.createElement('div'); overview.className = 'video-detail-overview';
        const sidebar = document.createElement('div'); sidebar.className = 'video-detail-sidebar';
        sidebar.append(schedule, platforms, progress); overview.append(sidebar, script);
        script.classList.add('video-detail-script');
        // In the publishing workspace the ô đăng and Map own schedule, destinations and progress.
        // These old per-video copies stay in the DOM for saved drafts but are no longer shown.
        // CSS decides (body.preview-parity), because cards can be built before that class is set.
        const entries = [[['Kịch bản & lịch', 'Kịch bản'], overview], ['Nội dung', content], ['Chất lượng & SEO', quality]];
        const buttons = [], panels = [];
        function activate(target) {
            buttons.forEach((button, i) => {button.setAttribute('aria-selected', String(i === target)); button.tabIndex = i === target ? 0 : -1; panels[i].hidden = i !== target;});
            body.scrollTop = 0;
        }
        entries.forEach(([label, child], i) => {
            const button = document.createElement('button'); button.type = 'button'; button.className = 'video-detail-tab';
            button.id = `detail-tab-${index}-${i}`;
            if (Array.isArray(label)) label.forEach((text, variant) => {const span = document.createElement('span'); span.className = variant ? 'detail-tab-label-workspace' : 'detail-tab-label-legacy'; span.textContent = text; button.append(span);});
            else button.textContent = label; button.setAttribute('role', 'tab');
            const panel = document.createElement('div'); panel.id = `detail-panel-${index}-${i}`; panel.className = 'video-detail-page';
            panel.setAttribute('role', 'tabpanel'); panel.setAttribute('aria-labelledby', button.id); button.setAttribute('aria-controls', panel.id);
            panel.append(child); buttons.push(button); panels.push(panel); tabs.append(button);
            button.addEventListener('click', () => activate(i));
            button.addEventListener('keydown', event => {
                const next = event.key === 'ArrowRight' ? (i + 1) % 3 : event.key === 'ArrowLeft' ? (i + 2) % 3 : event.key === 'Home' ? 0 : event.key === 'End' ? 2 : null;
                if (next !== null) {event.preventDefault(); activate(next); buttons[next].focus();}
            });
        });
        body.replaceChildren(...panels); body.before(tabs); activate(0);
        modal.addEventListener('keydown', event => {
            if (event.key !== 'Tab') return;
            const focusable = [...modal.querySelectorAll('button:not([disabled]),input:not([disabled]),textarea:not([disabled]),select:not([disabled])')].filter(node => node.getClientRects().length && node.tabIndex !== -1);
            const first = focusable[0], last = focusable.at(-1);
            if (event.shiftKey && document.activeElement === first) {event.preventDefault(); last.focus();}
            else if (!event.shiftKey && document.activeElement === last) {event.preventDefault(); first.focus();}
        });
    }
    root.AutoPostVideoDetail = {install};
})(window);
