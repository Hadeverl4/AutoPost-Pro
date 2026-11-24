(function (root) {
    'use strict';
    async function run(items, {prepare, transcribe, onEvent = () => {}}) {
        const groups = new Map();
        const counts = {completed: 0, failed: 0, skipped: 0};
        let detectionDone = false, notify;
        const signal = () => { if (notify) { const resolve = notify; notify = null; resolve(); } };
        const producer = (async () => {
            try {
                for (const item of items) {
                    onEvent('detecting', item);
                    try {
                        const prepared = await prepare(item);
                        if (!prepared.language) throw new Error('Không xác định được ngôn ngữ.');
                        if (!groups.has(prepared.language)) groups.set(prepared.language, []);
                        groups.get(prepared.language).push({item, prepared});
                        onEvent('queued', item, prepared);
                    } catch (error) {
                        counts.failed++;
                        onEvent('failed', item, error);
                    }
                    signal();
                }
            } finally { detectionDone = true; signal(); }
        })();
        const consumer = (async () => {
            let active;
            while (true) {
                if (!active) active = groups.keys().next().value;
                const queue = groups.get(active);
                if (queue?.length) {
                    const {item, prepared} = queue.shift();
                    onEvent('transcribing', item, prepared);
                    try {
                        const result = await transcribe(item, prepared);
                        const state = result?.skipped ? 'skipped' : 'completed';
                        counts[state]++;
                        onEvent(state, item, result);
                    } catch (error) {
                        counts.failed++;
                        onEvent('failed', item, error);
                    }
                } else if (detectionDone) {
                    groups.delete(active);
                    active = groups.keys().next().value;
                    if (!active) break;
                } else {
                    // Keep the active language until all remaining files are classified.
                    await new Promise(resolve => { notify = resolve; });
                }
            }
        })();
        await Promise.all([producer, consumer]);
        return counts;
    }
    if (typeof module === 'object' && module.exports) module.exports = {run};
    else root.AutoPostSttQueue = {run};
})(typeof window === 'undefined' ? globalThis : window);
