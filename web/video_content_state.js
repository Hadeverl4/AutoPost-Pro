(function (root) {
    'use strict';
    function derive({script = '', descriptions = [], titleReady = true, stt = '', ai = '', failed = false}) {
        const scriptReady = Boolean(script.trim());
        const filled = descriptions.filter(value => Boolean(value.trim())).length;
        const descriptionReady = descriptions.length > 0 && filled === descriptions.length;
        let state = 'empty', label = 'Chưa có nội dung';
        if (failed || stt === 'error' || ai === 'error') { state = 'error'; label = 'Có lỗi cần xử lý'; }
        else if (stt === 'running' || ai === 'running') { state = 'working'; label = ai === 'running' ? 'Đang tạo mô tả AI' : 'Đang xử lý STT'; }
        else if (scriptReady && descriptionReady && titleReady) { state = 'complete'; label = 'Đã đủ nội dung'; }
        else if (scriptReady) { state = 'transcribed'; label = stt === 'done' ? 'STT đã hoàn tất' : 'Đã có kịch bản'; }
        else if (filled) { label = 'Nội dung chưa đầy đủ'; }
        return {state, label, scriptReady, descriptionReady, filled, total: descriptions.length};
    }
    if (typeof module === 'object' && module.exports) module.exports = {derive};
    else root.AutoPostVideoContentState = {derive};
})(typeof window === 'undefined' ? globalThis : window);
