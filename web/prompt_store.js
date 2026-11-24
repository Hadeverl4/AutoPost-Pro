(function (root) {
    'use strict';
    let state = {library: [], profiles: {}}, loading, writes = Promise.resolve(), pending = 0;
    const status = (message, error = false) => document.dispatchEvent(new CustomEvent('prompt-store-status', {detail: {message, error}}));
    async function request(patch) {
        const body = patch ? JSON.stringify(patch) : '';
        const response = await fetch('/api/prompt-library', patch ? {
            method: 'POST', headers: {'Content-Type': 'application/json'}, body, keepalive: new TextEncoder().encode(body).length < 60000,
        } : {});
        const result = await response.json();
        if (!response.ok || !result.success) throw new Error(result.error || 'Không lưu được prompt.');
        return {library: result.library, profiles: result.profiles};
    }
    function ready() {
        if (!loading) loading = (async () => {
            state = await request();
            const migration = {profiles: {}};
            try {
                if (!state.library.length) {
                    const old = JSON.parse(localStorage.getItem('autopost.promptLibrary.v1') || '[]');
                    if (Array.isArray(old) && old.length) migration.library = old;
                }
                for (let i = 0; i < localStorage.length; i++) {
                    const key = localStorage.key(i);
                    if (!key.startsWith('savedAiPrompt_')) continue;
                    const profile = key.slice('savedAiPrompt_'.length);
                    if (!state.profiles[profile]) migration.profiles[profile] = {text: localStorage.getItem(key), locked: false};
                }
                const generic = localStorage.getItem('savedAiPrompt');
                if (generic && !state.profiles.browser_profile && !migration.profiles.browser_profile) migration.profiles.browser_profile = {text: generic, locked: false};
            } catch (_) { /* No legacy browser data is required. */ }
            if (migration.library || Object.keys(migration.profiles).length) state = await request(migration);
            status('Đã tải prompt từ dữ liệu ứng dụng');
            return state;
        })().catch(error => {loading = null; status(error.message, true); throw error;});
        return loading.then(() => state);
    }
    function save(patch) {
        pending++;
        status('Đang lưu prompt…');
        const operation = writes.catch(() => {}).then(async () => {
            await ready();
            state = await request(typeof patch === 'function' ? patch() : patch);
        });
        writes = operation;
        return operation.then(() => {if (--pending === 0) status('Đã lưu vào dữ liệu ứng dụng');}, error => {
            pending--; status(error.message, true); throw error;
        });
    }
    root.AutoPostPromptStore = {
        ready, snapshot: () => state,
        load: async () => {await ready(); await writes.catch(() => {}); return state;},
        saveLibrary: library => save({library: JSON.parse(JSON.stringify(library))}),
        saveLibraryAndProfile: (library, profile, draft) => {
            const captured = {library: JSON.parse(JSON.stringify(library)), draft: {...draft}};
            return save(() => ({library: captured.library, profiles: {[profile]: {...state.profiles[profile], ...captured.draft}}}));
        },
        saveProfile: (profile, draft) => {
            // Capture profile at event time; resolve metadata at write time.
            const captured = {...draft};
            return save(() => ({profiles: {[profile]: {...state.profiles[profile], ...captured}}}));
        },
    };
})(window);
