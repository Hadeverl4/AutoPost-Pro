(function (root) {
    'use strict';
    // One normal pass, then one bounded recovery pass containing only failures.
    async function run(items, {generate, shouldStop = () => false, onEvent = () => {}, wait = ms => new Promise(resolve => setTimeout(resolve, ms))}) {
        const result = {completed: 0, recovered: 0, failed: [], stopped: false};
        let pending = [...items], calls = 0;
        for (let round = 0; round < 2 && pending.length; round++) {
            const failures = [];
            for (const item of pending) {
                if (shouldStop()) { result.stopped = true; return result; }
                if (calls++) await wait(round ? 10000 : 5000);
                if (shouldStop()) { result.stopped = true; return result; }
                onEvent('running', item, {round});
                try {
                    await generate(item, {recovery: round > 0});
                    if (shouldStop()) { onEvent('stopped', item); result.stopped = true; return result; }
                    result.completed++;
                    if (round) result.recovered++;
                    onEvent('completed', item, {round});
                } catch (error) {
                    if (shouldStop() || error.message === 'STOPPED') {
                        onEvent('stopped', item); result.stopped = true; return result;
                    }
                    failures.push(item);
                    onEvent('failed', item, error);
                    if (['AUTH_OR_PERMISSION', 'REQUEST_REJECTED', 'QUOTA_EXHAUSTED', 'BILLING_REQUIRED', 'TRACKING_LOST', 'JOB_LOST'].includes(error.code)) throw error;
                }
            }
            pending = failures;
        }
        result.failed = pending;
        return result;
    }
    if (typeof module === 'object' && module.exports) module.exports = {run};
    else root.AutoPostAiContentQueue = {run};
})(typeof window === 'undefined' ? globalThis : window);
