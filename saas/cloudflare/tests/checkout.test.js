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
