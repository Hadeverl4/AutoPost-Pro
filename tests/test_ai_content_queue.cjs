const assert = require('node:assert/strict');
const {run} = require('../web/ai_content_queue.js');
(async () => {
    const calls = [], events = [];
    const result = await run(['fails-once', 'ready', 'always-fails'], {
        wait: async () => {},
        generate: async (item, {recovery}) => {
            calls.push([item, recovery]);
            if (item === 'always-fails' || item === 'fails-once' && !recovery) throw new Error('Temporary failure');
        },
        onEvent: (event, item) => events.push([event, item]),
    });
    assert.deepEqual(calls, [['fails-once',false],['ready',false],['always-fails',false],['fails-once',true],['always-fails',true]]);
    assert.equal(result.completed, 2); assert.equal(result.recovered, 1);
    assert.deepEqual(result.failed, ['always-fails']);
    assert.equal(events.filter(([event]) => event === 'failed').length, 3);
    let stopped = false, count = 0;
    const stopResult = await run([1,2,3], {
        wait: async () => {stopped = true;}, shouldStop: () => stopped,
        generate: async () => {count++;},
    });
    assert.equal(count, 1); assert(stopResult.stopped);
    await assert.rejects(run([1,2], {
        wait: async () => {}, generate: async () => {const e = new Error('Invalid key'); e.code='AUTH_OR_PERMISSION'; throw e;},
    }), /Invalid key/);
    for (const code of ['QUOTA_EXHAUSTED','BILLING_REQUIRED','TRACKING_LOST','JOB_LOST']) {
        let calls = 0;
        await assert.rejects(run([1,2], {generate: async () => {calls++; const e=new Error(code);e.code=code;throw e;}}), e=>e.code===code);
        assert.equal(calls,1);
    }
    const stopEvents = [];
    const aborted = await run([1,2], {generate: async () => {throw new Error('STOPPED');}, onEvent: event => stopEvents.push(event)});
    assert(aborted.stopped); assert.deepEqual(stopEvents, ['running','stopped']);
    console.log('AI queue: next videos continue, bounded recovery, no repeat successes, stop during delay, auth failure and server cancellation PASS');
})().catch(error => {console.error(error); process.exitCode=1;});
