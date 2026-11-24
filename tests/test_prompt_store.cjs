const fs = require('node:fs'), vm = require('node:vm'), assert = require('node:assert/strict');
const source = fs.readFileSync(require.resolve('../web/prompt_store.js'), 'utf8');
const clone = value => JSON.parse(JSON.stringify(value));
function client(server, legacy = {}, failLoad = false) {
    const posts = [], statuses = [];
    const context = {TextEncoder, window: {}, document: {dispatchEvent: event => statuses.push(event.detail)},
        CustomEvent: class {constructor(name, data) {this.detail = data.detail;}},
        localStorage: {length: Object.keys(legacy).length, key: i => Object.keys(legacy)[i], getItem: key => legacy[key] || null},
        fetch: async (url, options) => {
            if (!options.method && failLoad) throw Error('offline');
            if (options.method) {
                const patch = JSON.parse(options.body); posts.push(patch);
                if (patch.library) server.library = patch.library;
                Object.assign(server.profiles, patch.profiles || {});
            }
            return {ok: true, json: async () => ({success: true, ...clone(server)})};
        }};
    vm.runInNewContext(source, context);
    return {store: context.window.AutoPostPromptStore, posts, statuses};
}
(async () => {
    const server = {library: [], profiles: {}};
    let app = client(server, {'autopost.promptLibrary.v1': JSON.stringify([{id:'p1',name:'Legacy',text:'Old',locked:false}]), savedAiPrompt_browser_profile:'Legacy draft'});
    await app.store.ready();
    assert.equal(server.library[0].name, 'Legacy');
    assert.equal(server.profiles.browser_profile.text, 'Legacy draft');
    await Promise.all([
        app.store.saveProfile('browser_profile', {selected:'p1',name:'Selected'}),
        app.store.saveProfile('browser_profile', {text:'New text',locked:true}),
        app.store.saveProfile('other', {text:'Other text'}),
    ]);
    assert.equal(server.profiles.browser_profile.selected, 'p1');
    assert.equal(server.profiles.browser_profile.name, 'Selected');
    assert.equal((await app.store.ready()).profiles.browser_profile.text, 'New text');
    assert.equal(server.profiles.other.text, 'Other text');
    const pendingSave = app.store.saveLibraryAndProfile(server.library, 'browser_profile', {name:'Captured',text:'Last before switching'});
    const switched = await app.store.load();
    await pendingSave;
    assert.equal(switched.profiles.browser_profile.text, 'Last before switching');
    app = client(server); // Fresh browser context; no localStorage.
    assert.equal((await app.store.ready()).profiles.browser_profile.locked, true);
    await app.store.saveProfile('browser_profile', {text:''});
    assert.equal((await app.store.ready()).profiles.browser_profile.text, '');
    const unavailable = client(server, {}, true);
    await assert.rejects(unavailable.store.ready(), /offline/);
    await assert.rejects(unavailable.store.saveProfile('x', {text:'do not overwrite'}), /offline/);
    assert.equal(unavailable.posts.length, 0);
    console.log('Prompt store: legacy migration, serialized draft merging, fresh-context restore, current profile state, empty draft and load failure PASS');
})().catch(error => {console.error(error); process.exitCode=1;});
