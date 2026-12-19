import test from 'node:test';
import assert from 'node:assert/strict';
import {onRequestPost} from '../functions/api/asaas-status.js';
const env={KA_PRODUCTION_ENABLED:'true',KA_ASAAS_PRODUCTION_AUTHORIZED:'true',KA_SUPABASE_PUBLISHABLE_KEY:'sb_publishable_TEST_ONLY',KA_ASAAS_PRODUCTION_API_KEY:'TEST_FIXTURE_NOT_A_REAL_KEY'};
const origin='https://example.test';
const request=(o=origin,token='test.header.signature')=>new Request(origin+'/api/asaas-status',{method:'POST',headers:{Origin:o,Authorization:'Bearer '+token}});
test('denies wrong origin, missing key and invalid token before network access',async t=>{
  const mock=t.mock.method(globalThis,'fetch',async()=>{throw Error('unexpected network request')});
  for(const [req,e] of [[request('https://wrong.test'),env],[request(),{...env,KA_ASAAS_PRODUCTION_API_KEY:''}],[request(origin,'bad'),env]]){
    const r=await onRequestPost({request:req,env:e});assert.equal(r.status,403);assert.deepEqual(await r.json(),{connected:false});
  }
  assert.equal(mock.mock.callCount(),0);
});
test('denies non-admin prior to Asaas request',async t=>{
  const mock=t.mock.method(globalThis,'fetch',async url=>String(url).endsWith('ka_release_state')?Response.json('production'):Response.json(false));
  const r=await onRequestPost({request:request(),env});assert.equal(r.status,403);assert.equal(mock.mock.callCount(),2);
});
test('verified operator performs only a filtered GET to Asaas and returns no provider data',async t=>{
  const mock=t.mock.method(globalThis,'fetch',async (url,options)=>{
    if(String(url).endsWith('ka_release_state'))return Response.json('production');
    if(String(url).endsWith('ka_is_admin'))return Response.json(true);
    const target=new URL(url);assert.equal(target.origin,'https://api.asaas.com');assert.equal(target.pathname,'/v3/payments');assert.equal(target.searchParams.get('externalReference'),'PRIME-KA CONNECTION CHECK');assert.equal(options.method,'GET');assert.equal(options.body,undefined);
    return Response.json({data:[{private:'must not be returned'}]});
  });
  const r=await onRequestPost({request:request(),env});assert.equal(r.status,200);assert.deepEqual(await r.json(),{connected:true});assert.equal(mock.mock.callCount(),3);
});
test('provider failure returns a generic negative result',async t=>{
  t.mock.method(globalThis,'fetch',async url=>String(url).endsWith('ka_release_state')?Response.json('production'):String(url).endsWith('ka_is_admin')?Response.json(true):Response.json({error:'private error'}, {status:401}));
  const r=await onRequestPost({request:request(),env});assert.equal(r.status,422);assert.deepEqual(await r.json(),{connected:false});
});

test('a redirect from Supabase is rejected without requesting Asaas',async t=>{
  const mock=t.mock.method(globalThis,'fetch',async (url,options)=>{
    assert.equal(options.redirect,'manual');
    assert.equal(new URL(url).hostname.endsWith('.supabase.co'),true);
    return new Response(null,{status:302,headers:{Location:'https://example.invalid/'}});
  });
  const r=await onRequestPost({request:request(),env});
  assert.equal(r.status,422);assert.deepEqual(await r.json(),{connected:false});assert.equal(mock.mock.callCount(),1);
});
