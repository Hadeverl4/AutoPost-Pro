const fs = require('node:fs'), vm = require('node:vm'), assert = require('node:assert/strict');
const {webcrypto} = require('node:crypto');
const source = fs.readFileSync(require.resolve('../web/ai_job_client.js'), 'utf8');
function setup(fetch, storage = new Map()) {
    let elapsed = 0, next = 0;
    const timers = new Map();
    const context = {fetch, crypto:webcrypto, TextEncoder, Uint8Array, AbortController,
        sessionStorage:{getItem:k=>storage.get(k),setItem:(k,v)=>storage.set(k,v),removeItem:k=>storage.delete(k)},
        setTimeout:(fn, ms)=>{const id=++next;timers.set(id,fn);if(ms<15000)queueMicrotask(()=>{if(timers.delete(id)){elapsed+=ms;fn();}});return id;},
        clearTimeout:id=>timers.delete(id),
    };
    context.window=context;
    vm.createContext(context);vm.runInContext(source,context);
    return {api:context.AutoPostAIJobs, elapsed:()=>elapsed, storage};
}
const reply = (body,status=200) => ({ok:status<400,status,json:async()=>body});
(async()=>{
    let submits=0, polls=0;
    let test=setup(async(url, options)=>{
        if(url==='/api/ai-jobs'){submits++;return reply({job:{job_id:'long',status:'running',phase:'calling'}});}
        polls++;
        if(polls===2)return reply({},503);
        return reply({job:polls<62?{status:'running',phase:'waiting_retry'}:{status:'completed',result:{results:[{description:'Done'}]}}});
    });
    let result=await test.api.generate({filename:'long.mp4',script:'source'},'prompt');
    assert.equal(submits,1);assert(test.elapsed()>60000);assert.equal(result.results[0].description,'Done');

    const storage=new Map(), ids=[], created=new Set();let requests=0;
    const submitOrDisconnect=async(url,options)=>{
        if(url==='/api/ai-jobs'){
            const id=JSON.parse(options.body).request_id;ids.push(id);created.add(id);
            requests++;
            if(requests<3)throw new Error('Lost submit response after server accepted');
            return reply({job:{job_id:'dedup',status:'running'}});
        }
        throw new Error('Network disconnected during polling');
    };
    test=setup(submitOrDisconnect,storage);
    await assert.rejects(test.api.generate({filename:'retry.mp4',script:'private-source'},'private-prompt'),e=>e.code==='TRACKING_LOST');
    assert.equal(created.size,1);assert.equal(new Set(ids).size,1);
    assert(!JSON.stringify([...storage.values()]).includes('private-source'));
    const recovered=setup(async(url,options)=>{
        const id=JSON.parse(options.body).request_id;ids.push(id);created.add(id);
        return reply({job:{job_id:'dedup',status:'completed',result:{results:['Recovered existing job']}}});
    },storage);
    result=await recovered.api.generate({filename:'retry.mp4',script:'private-source'},'private-prompt');
    assert.equal(created.size,1);assert.equal(new Set(ids).size,1);assert.equal(storage.size,0);
    assert.equal(result.results[0],'Recovered existing job');

    let stop=false,cancels=0;
    test=setup(async(url)=>{
        if(url.endsWith('/cancel')){cancels++;return reply({job:{status:'stopped'}});}
        if(url==='/api/ai-jobs'){stop=true;return reply({job:{job_id:'cancel-job',status:'running'}});}
        return reply({job:{status:'stopped'}});
    });
    await assert.rejects(test.api.generate({filename:'stop.mp4'},'prompt',{shouldStop:()=>stop}),/STOPPED/);
    assert.equal(cancels,1);
    test=setup(async()=>reply({job:{job_id:'failed',status:'failed',error:'Daily quota',error_code:'QUOTA_EXHAUSTED'}}));
    await assert.rejects(test.api.generate({filename:'quota.mp4'},'prompt'),e=>e.code==='QUOTA_EXHAUSTED');
    console.log('AI job client: >60s job, reconnect same request/job, reload tracking, private payload excluded, cancellation and quota codes PASS');
})().catch(error=>{console.error(error);process.exitCode=1;});
