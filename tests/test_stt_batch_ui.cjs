const fs = require('node:fs'), vm = require('node:vm'), assert = require('node:assert/strict');
const source = fs.readFileSync(require.resolve('../web/script.js'), 'utf8');
const code = source.slice(source.indexOf('    async function transcribeVideoCard('), source.indexOf('    const batchSttButton ='));
function setup() {
    const nodes = Object.fromEntries(['.local-stt-btn', '.local-stt-state', '.local-stt-progress', '.local-stt-elapsed', '.script-input'].map(k => [k, {value: '', disabled: k === '.local-stt-btn', dataset: {}}]));
    const card = {isConnected: true, querySelector: k => nodes[k]};
    let resolve, saved = 0, request;
    const response = new Promise(r => resolve = r);
    const activity = {};
    const context = {cardContentActivity: () => activity, refreshVideoContentState() {}, videoField: (card, selector) => card.querySelector(selector), performance: {now: () => 0}, setInterval: () => 1, clearInterval() {},
        fetch: async (url, options) => {request = JSON.parse(options.body); return {ok: true, json: () => response};},
        scheduleDraftSave: async () => saved++};
    vm.createContext(context); vm.runInContext(code, context);
    return {nodes, card, resolve, context, saved: () => saved, request: () => request};
}
(async () => {
    let test = setup(), video = {filename: 'en.mp4', script: ''};
    let task = test.context.transcribeVideoCard(test.card, video, 'signed-proof');
    test.nodes['.script-input'].value = 'User edit while GPU runs';
    test.resolve({success: true, transcript: 'New output'});
    assert((await task).skipped);
    assert.equal(test.nodes['.script-input'].value, 'User edit while GPU runs');
    assert.equal(test.saved(), 0);
    assert.equal(test.nodes['.local-stt-elapsed'].textContent, 'Đã bỏ qua');
    assert.equal(test.nodes['.local-stt-btn'].disabled, false);

    test = setup(); video = {filename: 'en.mp4', script: ''};
    task = test.context.transcribeVideoCard(test.card, video, 'signed-proof');
    test.resolve({success: true, transcript: 'Original English', timing: {language: 'en', language_probability: .99}});
    await task;
    assert.equal(test.request().preparation, 'signed-proof');
    assert.equal(video.script, 'Original English');
    assert.equal(test.saved(), 1);
    assert(test.nodes['.local-stt-state'].textContent.includes('EN · 99%'));

    test = setup(); test.nodes['.script-input'].value = 'Existing transcript';
    assert((await test.context.transcribeVideoCard(test.card, video, 'proof')).skipped);
    assert.equal(test.request(), undefined);

    test = setup(); task = test.context.transcribeVideoCard(test.card, video, 'expired');
    test.resolve({success: false, error: 'Preparation expired'});
    await assert.rejects(task, /Preparation expired/);
    assert.equal(test.nodes['.local-stt-btn'].disabled, false);
    console.log('STT UI: preparation forwarding, no overwrite during inference, existing script skip, success save, failure cleanup PASS');
})().catch(error => {console.error(error); process.exitCode = 1;});
