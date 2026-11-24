/* Publishing statistics on the activity page, from the durable local publish history.
   Refreshes when the page is shown, while it stays visible, and when the identity changes. */
(function () {
    'use strict';
    const page = document.getElementById('activity-page');
    const feed = document.getElementById('activity-feed');
    if (!page || !feed) return;
    const platformNames = {youtube:'YouTube', tiktok:'TikTok', facebook:'Facebook', instagram:'Instagram', x:'X', threads:'Threads'};
    const modeNames = {api:'API chính thức', browser:'Tự động hóa trình duyệt'};
    const el = (tag, text, cls) => { const node = document.createElement(tag); if (text !== undefined) node.textContent = text; if (cls) node.className = cls; return node; };
    const number = value => Number(value || 0).toLocaleString('vi-VN');
    const percent = value => value === null || value === undefined ? '—' : `${Number(value).toLocaleString('vi-VN', {maximumFractionDigits: 1})}%`;
    const seconds = value => value === null || value === undefined ? '—' : value < 60 ? `${Math.round(value)} giây` : `${(value / 60).toLocaleString('vi-VN', {maximumFractionDigits: 1})} phút`;
    const pad = value => String(value).padStart(2, '0');
    const time = value => { const date = new Date(value); return Number.isNaN(date.getTime()) ? String(value || '')
        : `${pad(date.getHours())}:${pad(date.getMinutes())} ${pad(date.getDate())}/${pad(date.getMonth() + 1)}`; };

    const root = el('details', undefined, 'publish-stats');
    root.id = 'publish-stats'; root.open = true;
    const summary = el('summary');
    summary.append(el('span', 'Thống kê đăng bài', 'publish-stats-title'));
    const status = el('span', 'Đang tải…', 'publish-stats-status'); status.setAttribute('role', 'status');
    summary.append(status);
    const body = el('div', undefined, 'publish-stats-body');
    root.append(summary, body);
    feed.before(root);

    let loading = false, timer = null, lastKey = '';

    function tile(label, value, note, tone) {
        const node = el('div', undefined, 'publish-stats-tile');
        if (tone) node.dataset.tone = tone;
        node.append(el('span', label), el('strong', value), el('small', note || ' '));
        return node;
    }

    function table(caption, headers, rows) {
        const wrap = el('div', undefined, 'publish-stats-table-wrap');
        const tableNode = el('table', undefined, 'publish-stats-table');
        tableNode.append(el('caption', caption));
        const head = el('tr'); headers.forEach((text, index) => { const th = el('th', text); th.scope = 'col'; if (index) th.className = 'num'; head.append(th); });
        const thead = el('thead'); thead.append(head);
        const tbody = el('tbody');
        rows.forEach(cells => { const tr = el('tr'); cells.forEach((text, index) => { const cell = el(index ? 'td' : 'th', text); if (index) cell.className = 'num'; else cell.scope = 'row'; tr.append(cell); }); tbody.append(tr); });
        tableNode.append(thead, tbody); wrap.append(tableNode);
        return wrap;
    }

    // Single series (attempts per day); breakdown appears in the hover/focus tooltip.
    function dailyChart(days) {
        const box = el('figure', undefined, 'publish-stats-chart');
        box.append(el('figcaption', 'Lượt đăng 7 ngày gần nhất'));
        const plot = el('div', undefined, 'publish-stats-bars');
        plot.setAttribute('role', 'list');
        const tip = el('div', undefined, 'publish-stats-tip'); tip.hidden = true; tip.setAttribute('role', 'tooltip');
        const max = Math.max(1, ...days.map(day => day.total));
        days.forEach(day => {
            const date = new Date(day.date + 'T00:00:00');
            const label = date.toLocaleDateString('vi-VN', {weekday:'short', day:'2-digit', month:'2-digit'});
            const column = el('div', undefined, 'publish-stats-bar'); column.setAttribute('role', 'listitem'); column.tabIndex = 0;
            const detail = `${label}: ${number(day.total)} lượt · ${number(day.success)} thành công (API) · ${number(day.submitted)} đã gửi · ${number(day.failed)} thất bại`;
            column.setAttribute('aria-label', detail);
            const track = el('div', undefined, 'publish-stats-bar-track');
            const fill = el('div', undefined, 'publish-stats-bar-fill');
            fill.style.height = day.total ? `${Math.max(4, Math.round(100 * day.total / max))}%` : '0';
            track.append(el('span', day.total ? number(day.total) : '', 'publish-stats-bar-value'), fill);
            const short = `${String(date.getDate()).padStart(2, '0')}/${String(date.getMonth() + 1).padStart(2, '0')}`;
            column.append(track, el('span', short, 'publish-stats-bar-label'));
            const show = () => {
                tip.replaceChildren(el('strong', label), el('span', `${number(day.total)} lượt`), el('span', `Thành công (API): ${number(day.success)}`),
                    el('span', `Đã gửi (trình duyệt): ${number(day.submitted)}`), el('span', `Thất bại: ${number(day.failed)}`));
                tip.hidden = false;
                const left = column.offsetLeft + column.offsetWidth / 2;
                tip.style.left = `${Math.min(Math.max(left, 80), plot.clientWidth - 80)}px`;
            };
            column.addEventListener('mouseenter', show); column.addEventListener('focus', show);
            column.addEventListener('mouseleave', () => { tip.hidden = true; }); column.addEventListener('blur', () => { tip.hidden = true; });
            plot.append(column);
        });
        plot.append(tip);
        box.append(plot);
        return box;
    }

    function render(stats) {
        const totals = stats.totals || {};
        body.replaceChildren();
        if (!totals.total) {
            body.append(el('p', 'Chưa có lượt đăng nào. Thống kê xuất hiện sau lô đăng đầu tiên và được lưu lại khi tắt ứng dụng.', 'publish-stats-empty'));
            return;
        }
        const tiles = el('div', undefined, 'publish-stats-tiles');
        tiles.append(
            tile('Tổng lượt đăng', number(totals.total), `${number(totals.jobs)} lô đăng`),
            tile('Tỉ lệ thành công', percent(totals.success_rate), 'Không tính lượt chưa chạy'),
            tile('Thành công qua API', number(totals.success), 'Nền tảng đã xác nhận'),
            tile('Đã gửi qua trình duyệt', number(totals.submitted), 'Cần kiểm tra trên nền tảng'),
            tile('Thất bại', number(totals.failed), totals.failed ? 'Xem lỗi gần đây bên dưới' : 'Không có lỗi', totals.failed ? 'critical' : ''),
            tile('Bị gián đoạn', number(totals.interrupted), totals.interrupted ? 'App tắt khi đang đăng' : 'Không có', totals.interrupted ? 'warning' : ''),
        );
        body.append(tiles);
        const grid = el('div', undefined, 'publish-stats-grid');
        grid.append(dailyChart(stats.daily || []));
        const modes = Object.entries(stats.modes || {}).map(([mode, row]) => [modeNames[mode] || mode, number(row.total), number(row.success), number(row.submitted), number(row.failed), percent(row.success_rate), seconds(row.average_seconds)]);
        grid.append(table('Theo chế độ xuất bản', ['Chế độ', 'Lượt', 'Thành công', 'Đã gửi', 'Thất bại', 'Tỉ lệ', 'TG trung bình'], modes));
        const platforms = Object.entries(stats.platforms || {}).map(([platform, row]) => [platformNames[platform] || platform, number(row.total), number(row.success), number(row.submitted), number(row.failed), percent(row.success_rate)]);
        grid.append(table('Theo nền tảng', ['Nền tảng', 'Lượt', 'Thành công', 'Đã gửi', 'Thất bại', 'Tỉ lệ'], platforms));
        body.append(grid);
        const notes = el('div', undefined, 'publish-stats-notes');
        if ((stats.recent_failures || []).length) {
            const list = el('ul', undefined, 'publish-stats-failures');
            stats.recent_failures.forEach(item => list.append(el('li', `${time(item.time)} · ${platformNames[item.platform] || item.platform} · ${item.account_name || ''} · ${item.filename}: ${item.error || 'Không rõ lỗi'}`)));
            notes.append(el('h4', 'Lỗi gần đây'), list);
        }
        if ((stats.interrupted_jobs || []).length) {
            notes.append(el('p', `Có ${number(totals.interrupted)} lượt bị gián đoạn do ứng dụng tắt khi đang đăng. App không tự đăng lại để tránh trùng bài; hãy kiểm tra trên nền tảng trước khi đăng lại.`, 'publish-stats-warning'));
        }
        if (notes.childElementCount) body.append(notes);
    }

    async function refresh() {
        const command = window.AutoPostPublishingWorkflow?.command;
        if (loading || page.hidden || !command) return;
        loading = true;
        try {
            const data = await command('stats', {});
            const key = JSON.stringify(data.stats);
            if (key !== lastKey) { lastKey = key; render(data.stats); }
            status.textContent = `Cập nhật ${new Date().toLocaleTimeString('vi-VN', {hour:'2-digit', minute:'2-digit'})}`;
        } catch (error) {
            lastKey = '';
            body.replaceChildren(el('p', error?.message || 'Chưa đọc được thống kê.', 'publish-stats-empty'));
            status.textContent = 'Chưa cập nhật';
        } finally { loading = false; }
    }

    function schedule() {
        clearInterval(timer); timer = null;
        if (page.hidden) return;
        refresh();
        timer = setInterval(refresh, 15000);
    }
    new MutationObserver(schedule).observe(page, {attributes: true, attributeFilter: ['hidden']});
    document.addEventListener('autopost-identity', () => { lastKey = ''; schedule(); });
    window.AutoPostPublishStats = {refresh};
    schedule();
})();
