import {SITE,HOOK,config,digest,events,rpc,operation,provider,bodyToken,readBody,ownHook,checkoutPayload,checkoutUrl,safeId,reply} from './_billing.js';
import {PROJECT_KEY} from '../../src/config.js';
import {uuid,validEmail} from '../../src/core.js';
export async function onRequestPost({request,env}){
 let adminSetup=false,step='request',action;
 try{
  if(request.headers.get('Origin')!==SITE||new URL(request.url).origin!==SITE)return reply({error:'denied'},403);
  ({action}=await readBody(request));
  step='auth_token';const token=bodyToken(request);
  if(action==='setup'){
   // Authenticate the administrator using the project's already-public key, before revealing diagnostic status.
   const auth={key:PROJECT_KEY};
   step='auth_release';if(await rpc(auth,token,'ka_release_state')!=='production')return reply({error:'denied'},403);
   step='auth_admin';if(await rpc(auth,token,'ka_is_admin')!==true)return reply({error:'denied'},403);
   adminSetup=true;
   if(env.KA_PRODUCTION_ENABLED!=='true')return reply({error:'setup_KA_PRODUCTION_ENABLED'},422);
   if(env.KA_ASAAS_PRODUCTION_AUTHORIZED!=='true')return reply({error:'setup_KA_ASAAS_PRODUCTION_AUTHORIZED'},422);
   if(env.KA_SUPABASE_PUBLISHABLE_KEY!==PROJECT_KEY)return reply({error:'setup_KA_SUPABASE_PUBLISHABLE_KEY'},422);
   if(typeof env.KA_ASAAS_PRODUCTION_API_KEY!=='string'||!env.KA_ASAAS_PRODUCTION_API_KEY.startsWith('$aact_prod_')||env.KA_ASAAS_PRODUCTION_API_KEY.length<20)return reply({error:'setup_KA_ASAAS_PRODUCTION_API_KEY'},422);
   step='config';const c=await config(env);
   step='list_webhooks';const w=await ownHook(c);
   const settings={url:HOOK,enabled:true,authToken:c.hook,events,sendType:'SEQUENTIALLY',interrupted:false};
   let hookId;
   if(w){
    hookId=w.id;
    step='update_webhook';await provider(c,'/webhooks/'+encodeURIComponent(hookId),'PUT',settings);
   }else{
    // A durable reservation prevents duplicate creation across tabs or ambiguous provider failures.
    step='claim_webhook';const hold=await rpc(c,token,'ka_webhook_provision_reservation',{action:'claim'});
    if(!hold.claimed)return reply({error:'setup_webhook_creation_pending'},422);
    if(!uuid(hold.id)||!validEmail(hold.email))throw Error('reservation');
    step='create_webhook';let created;
    try{created=await provider(c,'/webhooks','POST',{...settings,name:'Prime Knowledge Assistant Produção',email:hold.email,apiVersion:3})}
    catch(e){
     // Only definitive request rejections release the reservation. Uncertain results never retry blindly.
     if([400,401,403,422].includes(e.status))await rpc(c,token,'ka_webhook_provision_reservation',{action:'release',claim:hold.id});
     throw e;
    }
    if(!safeId(created?.id))throw Error('webhook');
    hookId=created.id;
   }
   step='verify_webhook';const verified=await provider(c,'/webhooks/'+encodeURIComponent(hookId));
   if(verified.id!==hookId||verified.url!==HOOK||verified.enabled!==true)throw Error('webhook');
   step='register_webhook';if(await rpc(c,token,'ka_checkout_configure',{digest_hex:await digest(c.proof),hook:hookId})!==true)throw Error('database');
   return reply({ready:true});
  }
  const c=await config(env);
  if(await rpc(c,token,'ka_release_state')!=='production')return reply({error:'denied'},403);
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
 }catch(e){
  if(adminSetup){
   if(e.message==='knowledge_webhook_not_unique')return reply({error:'knowledge_webhook_not_unique'},422);
   const status=Number.isInteger(e.status)&&e.status>=400&&e.status<=599?'_'+e.status:'';
   return reply({error:'setup_'+step+status},422);
  }
  if(action==='setup'&&['auth_token','auth_release','auth_admin'].includes(step)){
   const status=Number.isInteger(e.status)&&e.status>=400&&e.status<=599?'_'+e.status:'';
   return reply({error:'setup_'+step+status},step==='auth_token'?401:502);
  }
  return reply({error:'unable_to_complete'},422);
 }
}
