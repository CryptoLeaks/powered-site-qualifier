import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import test from 'node:test';
import {ActionRegistry} from '../app/agentic_site/runtime/actions.js';
import {AgentNetwork,validateNetwork} from '../app/agentic_site/runtime/kernel.js';
import {runAgent} from '../app/agentic_site/runtime/runner.js';
import {TraceBus} from '../app/agentic_site/runtime/trace.js';
import {registerActions} from '../app/agentic_site/site-actions.js';
import {registerActions as bridgeRegister} from '../app/agentic_site/bridge/bridge-actions.js';
import {qualifyDemo,qualifySite} from '../app/agentic_site/qualification.js';
import {ScriptedModel} from './agentic/scripted_model.mjs';
const BASE='http://127.0.0.1:8798/agentic/';
const networkName='site_diligence';
const config=JSON.parse(await readFile(new URL('../app/agentic_site/site_diligence.network.json',import.meta.url),'utf8'));
const manifest=JSON.parse(await readFile(new URL('../app/agentic_site/agent-manifest.json',import.meta.url),'utf8'));
const network=new AgentNetwork(config,networkName);
const scope={base:BASE,network:networkName};

// Use the actual local HTTP API. Stub ONLY the model's responses, not the tool/APIs.
const nativeFetch=globalThis.fetch;
globalThis.fetch=async (url, options)=>{
  const resolved=new URL(url,BASE);
  if(resolved.protocol==='file:' && resolved.pathname==='/v1/qualify')
    return nativeFetch(new URL('/v1/qualify',BASE),options);
  if(resolved.hostname==='127.0.0.1') return nativeFetch(resolved,options);
  throw new Error('Unexpected outgoing fetch in local test');
};
test('reference network validates and only declared tools are registered',async()=>{
 assert.deepEqual(validateNetwork(network).errors,[]);
 const actions=new ActionRegistry();
 await registerActions({register:actions.register.bind(actions,scope)});
 assert.equal(actions.catalog(scope).length,3);
});
test('public bridge exposes only fictional reads',()=>{
 const actions=[]; bridgeRegister({register:v=>actions.push(v)});
 assert.deepEqual(actions.map(x=>x.name),['get_public_examples','qualify_demo']);
 assert.ok(actions.every(x=>x.effect==='read'&&x.availability==='bridge'&&x.callerOrigins.includes('*')));
 assert.equal(actions.some(x=>x.name==='qualify_reported_site'),false);
});
test('real qualifier returns operational, future, and conflict classifications',async()=>{
 const first=await qualifyDemo('ready'),second=await qualifyDemo('future'),third=await qualifyDemo('conflict');
 assert.equal(first.ok,true);assert.equal(first.report.classification,'READY');
 assert.equal(second.report.classification,'NEEDS DEVELOPMENT');
 assert.equal(third.report.classification,'NEAR READY');
 assert.equal((await qualifyDemo('not-a-case')).ok,false);
});
test('runner orchestration makes a real calculator call',async()=>{
 const actions=new ActionRegistry();
 await registerActions({register:actions.register.bind(actions,scope)});
 const model=new ScriptedModel([{tool:'website_qualify_demo',arguments:{id:'future'}},{text:'The future-power case needs development.'}]);
 const ctx={network,manifest,actions,baseOrigin:BASE,displayOrigin:new URL(BASE).host,trace:new TraceBus(),isTop:true,frontMan:network.findFrontMan(),history:[],llm:model};
 const result=await runAgent(ctx,ctx.frontMan,'Assess future-power example',null,[]);
 assert.match(JSON.stringify(result),/needs development/i);
 const tools=model.toolResults(1);assert.equal(tools[0].status,'succeeded');
 assert.equal(tools[0].result.report.classification,'NEEDS DEVELOPMENT');
});
test('invalid input refuses without fabricated score',async()=>{
 const refusal=await qualifySite({available_mw:-2});
 assert.equal(refusal.ok,false);
 assert.equal(Object.hasOwn(refusal,'report'),false);
});
test('network outage refuses without a stale score',async()=>{
 const old=globalThis.fetch;
 try{
  globalThis.fetch=async()=>{throw Error('simulated connection loss');};
  const refusal=await qualifyDemo('ready');assert.equal(refusal.ok,false);
  assert.equal(Object.hasOwn(refusal,'report'),false);assert.match(refusal.reason,/firm MW/);
 }finally{globalThis.fetch=old;}
});
