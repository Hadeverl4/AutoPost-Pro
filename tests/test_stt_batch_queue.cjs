const assert = require('node:assert/strict');
const {run} = require('../web/stt_batch_queue.js');
const deferred = () => {let resolve; const promise = new Promise(r => resolve = r); return {promise, resolve};};

(async () => {
    const items = ['vi', 'en', 'vi', 'ja', 'en'].map((language, id) => ({language, id}));
    const gpuStarted = deferred(), cpuAhead = deferred(), releaseGpu = deferred();
    const order = []; let concurrent = 0, maxConcurrent = 0;
    const job = run(items, {
        prepare: async item => {
            if (item.id === 1) { await gpuStarted.promise; cpuAhead.resolve(); }
            return {language: item.language};
        },
        transcribe: async item => {
            concurrent++; maxConcurrent = Math.max(maxConcurrent, concurrent);
            order.push(item.id);
            if (item.id === 0) { gpuStarted.resolve(); await releaseGpu.promise; }
            concurrent--;
        },
    });
    await cpuAhead.promise;
    assert.deepEqual(order, [0]); // CPU reached next file while GPU is still blocked.
    releaseGpu.resolve();
    assert.deepEqual(await job, {completed: 5, failed: 0, skipped: 0});
    assert.deepEqual(order, [0, 2, 1, 4, 3]);
    assert.equal(maxConcurrent, 1);

    const failures = [], processed = [];
    const result = await run([0, 1, 2, 3], {
        prepare: async id => {if (id === 0) throw Error('detect'); return {language: id === 3 ? 'en' : 'vi'};},
        transcribe: async id => {processed.push(id); if (id === 1) throw Error('transcribe'); return {skipped: id === 2};},
        onEvent: (event, id) => {if (event === 'failed') failures.push(id);},
    });
    assert.deepEqual(result, {completed: 1, failed: 2, skipped: 1});
    assert.deepEqual(processed, [1, 2, 3]);
    assert.deepEqual(failures, [0, 1]);
    const dynamicOrder = [];
    await run(items, {
        prepare: async item => {await new Promise(resolve => setImmediate(resolve)); return {language: item.language};},
        transcribe: async item => {dynamicOrder.push(item.id);},
    });
    assert.deepEqual(dynamicOrder, [0, 2, 1, 4, 3]);
    assert.deepEqual(await run([0, 1], {prepare: async () => {throw Error('detect');}, transcribe: async () => {throw Error('must not run');}}), {completed: 0, failed: 2, skipped: 0});
    assert.deepEqual(await run([], {prepare() {}, transcribe() {}}), {completed: 0, failed: 0, skipped: 0});
    console.log('STT queue: grouping, stable order, CPU/GPU overlap, single consumer, failures, skips, empty batch PASS');
})().catch(error => {console.error(error); process.exitCode = 1;});
