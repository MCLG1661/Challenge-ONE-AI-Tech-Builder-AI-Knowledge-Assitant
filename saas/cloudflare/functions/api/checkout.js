import {SITE,HOOK,config,digest,events,rpc,operation,provider,bodyToken,readBody,ownHook,checkoutPayload,checkoutUrl,safeId,reply} from './_billing.js';
export async function onRequestPost({request,env}){
 try{
  if(request.headers.get('Origin')!==SITE||new URL(request.url).origin!==SITE)return reply({error:'denied'},403);
  const c=await config(env),token=bodyToken(request),{action}=await readBody(request);
  if(await rpc(c,token,'ka_release_state')!=='production')return reply({error:'denied'},403);
  if(action==='setup'){
   if(await rpc(c,token,'ka_is_admin')!==true)return reply({error:'denied'},403);
   // Update exactly one existing Knowledge webhook, never create another.
   const w=await ownHook(c),updated=await provider(c,'/webhooks/'+encodeURIComponent(w.id),'PUT',{url:HOOK,enabled:true,authToken:c.hook,events,sendType:'SEQUENTIALLY',interrupted:false});
   if(updated.id!==w.id||updated.url!==HOOK||updated.enabled!==true)throw Error('webhook');
   if(await rpc(c,token,'ka_checkout_configure',{digest_hex:await digest(c.proof),hook:w.id})!==true)throw Error('database');
   return reply({ready:true});
  }
  const state=await rpc(c,token,'ka_checkout_status');
  if(!state.ready||!state.eligible)return reply({error:'unavailable'},403);
  if(action==='create_checkout'){
   const o=await operation(c,token,'reserve',{});
   if(o.state==='open'&&o.checkout_id)return reply({url:checkoutUrl(o.checkout_id)});
   if(o.state!=='new')return reply({error:'already_pending_or_active'},409);
   let created;
   try{created=await provider(c,'/checkouts','POST',checkoutPayload(o.id,o.cents))}
   catch(e){if([400,401,403,422].includes(e.status))await operation(c,token,'expire',{order_id:o.id});throw e}
   const url=checkoutUrl(created.id);
   const linked=await operation(c,token,'attach',{order_id:o.id,checkout_id:created.id});if(!linked.matched)throw Error('database');
   return reply({url});
  }
  if(action==='cancel_subscription'){
   if(!state.has_subscription||!safeId(state.subscription_id))return reply({error:'no_subscription'},409);
   const matched=await operation(c,token,'match',{subscription_id:state.subscription_id});
   if(!matched.matched)throw Error('database');
   await provider(c,'/subscriptions/'+encodeURIComponent(state.subscription_id),'DELETE');
   await operation(c,token,'close',{subscription_id:state.subscription_id});
   return reply({canceled:true});
  }
  return reply({error:'invalid'},400);
 }catch(e){return reply({error:e.message==='knowledge_webhook_not_unique'?'knowledge_webhook_not_unique':'unable_to_complete'},422)}
}
