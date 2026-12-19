import {test} from 'node:test';
import assert from 'node:assert/strict';
import {checkoutPayload,checkoutUrl,orderId,reference,isKnowledgeWebhook,events,rpc,provider} from '../functions/api/_billing.js';
const id='89fe6b00-1234-4abc-8def-123456789abc';
test('dedicated recurring checkout uses exact server cents and prefix',()=>{const p=checkoutPayload(id,3990,new Date('2026-12-18T12:00:00Z'));assert.equal(p.externalReference,reference(id));assert.equal(orderId(p.externalReference),id);assert.equal(p.items[0].value,39.90);assert.deepEqual(p.chargeTypes,['RECURRENT']);assert.equal(p.subscription.cycle,'MONTHLY');assert.equal(orderId(id),null)});
test('existing webhook selection excludes CareerCompass',()=>{assert.equal(isKnowledgeWebhook({id:'webhook_1',name:'Prime Knowledge Assistant Produção',url:'https://prime-knowledge-assistant.pages.dev/api/asaas-webhook'}),true);assert.equal(isKnowledgeWebhook({id:'webhook_2',name:'CareerCompass Knowledge',url:'https://example.com/'}),false);assert.equal(isKnowledgeWebhook({id:'webhook_3',name:'Knowledge',url:'https://rjnpswhsifldahkrkngv.supabase.co/functions/v1/asaas-webhook'}),false)});
test('callback cannot control destination and settlements required',()=>{assert.equal(checkoutUrl(id),'https://asaas.com/checkoutSession/show?id='+id);assert.throws(()=>checkoutUrl('https://example.com'));assert.ok(events.includes('PAYMENT_RECEIVED'));assert.ok(events.includes('PAYMENT_REFUNDED'))});

test('server API requests remain compatible with Workers and reject redirects',async t=>{
  const cfg={key:'sb_publishable_TEST_ONLY',asaas:'TEST_FIXTURE_NOT_A_REAL_KEY'};
  let redirect=false;
  const mock=t.mock.method(globalThis,'fetch',async (url,options)=>{
    assert.equal(options.redirect,'manual');
    return redirect?new Response(null,{status:302,headers:{Location:'https://example.invalid/'}}):Response.json({ok:true});
  });
  assert.deepEqual(await rpc(cfg,'test.header.signature','ka_release_state'),{ok:true});
  assert.deepEqual(await provider(cfg,'/webhooks'),{ok:true});
  redirect=true;
  await assert.rejects(rpc(cfg,'test.header.signature','ka_release_state'),e=>e.status===302);
  await assert.rejects(provider(cfg,'/webhooks'),e=>e.status===302);
  assert.equal(mock.mock.callCount(),4);
});

import {onRequestPost} from '../functions/api/checkout.js';
import {PROJECT_KEY} from '../src/config.js';
import {SITE,HOOK,STREAMLIT_SITE,trustedOrigin} from '../functions/api/_billing.js';
const cc={id:'wh_cc',name:'CareerCompass Production',url:'https://rjnpswhsifldahkrkngv.supabase.co/functions/v1/asaas-webhook'};
const knowledge={id:'wh_ka',name:'Prime Knowledge Assistant Produção',url:HOOK,enabled:true};
async function setup(t,{initial=[],held=true,createError=0,admin=true}={}){
 const calls=[],list=[...initial];
 t.mock.method(globalThis,'fetch',async(url,options)=>{
  const path=new URL(url).pathname,method=options.method,body=options.body?JSON.parse(options.body):null;
  calls.push({path,method,body});
  if(path.endsWith('/ka_release_state'))return Response.json('production');
  if(path.endsWith('/ka_is_admin'))return Response.json(admin);
  if(path.endsWith('/ka_webhook_provision_reservation'))return Response.json(body.action==='claim'?{claimed:held,id,email:'test@example.invalid'}:{released:true});
  if(path.endsWith('/ka_checkout_configure'))return Response.json(body.hook===knowledge.id);
  if(path==='/v3/webhooks'&&method==='GET')return Response.json({hasMore:false,data:list});
  if(path==='/v3/webhooks'&&method==='POST'){
   if(createError===500)throw Error('uncertain');
   if(createError)return Response.json({}, {status:createError});
   assert.equal(body.name,knowledge.name);assert.equal(body.url,HOOK);assert.equal(body.email,'test@example.invalid');assert.equal(body.apiVersion,3);assert.equal(body.enabled,true);assert.equal(body.interrupted,false);assert.equal(body.authToken.length,64);
   list.push(knowledge);return Response.json(knowledge);
  }
  if(path==='/v3/webhooks/'+knowledge.id)return Response.json(knowledge);
  throw Error('unexpected request '+path);
 });
 const req=new Request(SITE+'/api/checkout',{method:'POST',headers:{Origin:SITE,Authorization:'Bearer test.header.signature','Content-Type':'application/json'},body:JSON.stringify({action:'setup'})});
 const env={KA_PRODUCTION_ENABLED:'true',KA_ASAAS_PRODUCTION_AUTHORIZED:'true',KA_SUPABASE_PUBLISHABLE_KEY:PROJECT_KEY,KA_ASAAS_PRODUCTION_API_KEY:'$aact_prod_TEST_FIXTURE_ONLY'};
 const result=await onRequestPost({request:req,env});
 assert.ok(!calls.some(x=>x.path.includes('/checkouts')||x.path.endsWith('/'+cc.id)));
 return {code:result.status,json:await result.json(),calls};
}
test('empty account creates and verifies exactly one Knowledge webhook',async t=>{const x=await setup(t);assert.deepEqual(x.json,{ready:true});assert.equal(x.calls.filter(c=>c.path==='/v3/webhooks'&&c.method==='POST').length,1)});
test('recognized CareerCompass is untouched and Knowledge is created once',async t=>{const x=await setup(t,{initial:[cc]});assert.deepEqual(x.json,{ready:true});assert.equal(x.calls.filter(c=>c.path==='/v3/webhooks'&&c.method==='POST').length,1)});
test('existing Knowledge is reused; no creation',async t=>{const x=await setup(t,{initial:[cc,knowledge]});assert.deepEqual(x.json,{ready:true});assert.equal(x.calls.filter(c=>c.path==='/v3/webhooks'&&c.method==='POST').length,0)});
test('ambiguous account does not create or edit anything',async t=>{const x=await setup(t,{initial:[{id:'other',name:'Other',url:'https://example.invalid/'}]});assert.equal(x.json.error,'knowledge_webhook_not_unique');assert.ok(!x.calls.some(c=>c.path.startsWith('/v3/webhooks')&&c.method!=='GET'))});
test('durable reservation blocks another creation attempt',async t=>{const x=await setup(t,{held:false});assert.equal(x.json.error,'setup_webhook_creation_pending');assert.ok(!x.calls.some(c=>c.path==='/v3/webhooks'&&c.method==='POST'))});
test('definitive rejection releases reservation',async t=>{const x=await setup(t,{createError:400});assert.equal(x.json.error,'setup_create_webhook_400');assert.ok(x.calls.some(c=>c.body?.action==='release'))});
test('uncertain failure does not release reservation',async t=>{const x=await setup(t,{createError:500});assert.equal(x.json.error,'setup_create_webhook');assert.ok(!x.calls.some(c=>c.body?.action==='release'))});
test('non-admin cannot list or provision webhooks',async t=>{const x=await setup(t,{admin:false});assert.equal(x.code,403);assert.ok(!x.calls.some(c=>c.path.startsWith('/v3/')))});

test('Streamlit is an authorized first-party origin; unrelated origins are rejected',()=>{
 assert.equal(trustedOrigin(new Request(SITE+'/api/checkout',{headers:{Origin:STREAMLIT_SITE}})),true);
 assert.equal(trustedOrigin(new Request(SITE+'/api/checkout',{headers:{Origin:'https://example.invalid'}})),false);
 assert.equal(trustedOrigin(new Request('https://example.invalid/api/checkout',{headers:{Origin:STREAMLIT_SITE}})),false);
 assert.deepEqual(checkoutPayload(id,3990).callback,{successUrl:STREAMLIT_SITE,cancelUrl:STREAMLIT_SITE,expiredUrl:STREAMLIT_SITE});
});
