(function (root) {
    'use strict';
    let active = null;
    const unresolved = new Map();
    const wait = ms => new Promise(resolve => setTimeout(resolve, ms));
    function failure(message, code) { const error = new Error(message); error.code = code; return error; }
    async function request(url, options = {}) {
        const controller = new AbortController();
        const timer = setTimeout(() => controller.abort(), 15000);
        try {
            const response = await fetch(url, {...options, signal: controller.signal});
            const data = await response.json();
            if (!response.ok) {
                if (response.status >= 500) throw new Error('Server tạm thời chưa phản hồi.');
                throw failure(data.detail || data.error || 'Không thể theo dõi tác vụ AI.', response.status === 404 ? 'JOB_LOST' : 'TRACKING_LOST');
            }
            return data;
        } finally { clearTimeout(timer); }
    }
    async function reliable(url, options, onProgress) {
        for (let attempt = 0; attempt < 8; attempt++) {
            try { return await request(url, options); }
            catch (error) {
                if (error.code) throw error;
                onProgress({phase: 'reconnecting'});
                if (attempt === 7) throw failure('Mất kết nối theo dõi AI. Tác vụ có thể vẫn chạy; kết nối lại trước khi chạy bổ sung.', 'TRACKING_LOST');
                await wait(Math.min(10000, 1000 * 2 ** attempt));
            }
        }
    }
    async function generate(video, prompt, {shouldStop = () => false, onProgress = () => {}} = {}) {
        if (active) throw failure('Đang có tác vụ AI cần theo dõi.', 'TRACKING_LOST');
        active = {id: null};
        const payload = JSON.stringify({video, prompt});
        let fingerprint = payload;
        if (root.crypto?.subtle) {
            try {
                const bytes = await root.crypto.subtle.digest('SHA-256', new TextEncoder().encode(payload));
                fingerprint = Array.from(new Uint8Array(bytes), value => value.toString(16).padStart(2,'0')).join('');
            } catch (_) {}
        }
        let previous;
        try { previous = JSON.parse(root.sessionStorage?.getItem('autopost.pendingAiJob') || 'null'); } catch (_) {}
        const requestId = unresolved.get(fingerprint) || (previous?.fingerprint === fingerprint ? previous.requestId : null) ||
            root.crypto?.randomUUID?.() || `${Date.now()}-${Math.random().toString(36).slice(2)}`;
        unresolved.set(fingerprint, requestId);
        // Store only a digest and opaque ID, never the script or prompt.
        if (fingerprint !== payload) try { root.sessionStorage?.setItem('autopost.pendingAiJob', JSON.stringify({fingerprint, requestId})); } catch (_) {}
        let terminal = false;
        try {
            const submitted = await reliable('/api/ai-jobs', {
                method: 'POST', headers: {'Content-Type':'application/json'},
                body: JSON.stringify({request_id: requestId, video, prompt}),
            }, onProgress);
            active.id = submitted.job.job_id;
            let job = submitted.job, cancelSent = false;
            while (true) {
                if (shouldStop() && !cancelSent) {
                    await reliable(`/api/ai-jobs/${active.id}/cancel`, {method:'POST'}, onProgress);
                    cancelSent = true;
                }
                onProgress(job);
                if (job.status === 'completed') { terminal = true; return {success:true, ...job.result}; }
                if (job.status === 'stopped') { terminal = true; throw new Error('STOPPED'); }
                if (job.status === 'failed') { terminal = true; throw failure(job.error || 'Tạo nội dung AI thất bại.', job.error_code); }
                await wait(1200);
                job = (await reliable(`/api/ai-jobs/${active.id}`, {}, onProgress)).job;
            }
        } finally {
            active = null;
            if (terminal) {
                unresolved.delete(fingerprint);
                try { root.sessionStorage?.removeItem('autopost.pendingAiJob'); } catch (_) {}
            }
        }
    }
    async function cancelActive() {
        if (active?.id) return reliable(`/api/ai-jobs/${active.id}/cancel`, {method:'POST'}, () => {});
    }
    const api = {generate, cancelActive};
    if (typeof module === 'object' && module.exports) module.exports = api;
    else root.AutoPostAIJobs = api;
})(typeof window === 'undefined' ? globalThis : window);
