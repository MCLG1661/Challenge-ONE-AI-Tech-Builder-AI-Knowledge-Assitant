import {config,operation,provider,orderId,safeId,money,readBody,reply} from './_billing.js';
const paid=new Set(['PAYMENT_CONFIRMED','PAYMENT_RECEIVED']);
const reversed=new Set(['PAYMENT_REFUNDED','PAYMENT_CHARGEBACK_REQUESTED']);
const good=new Set(['CONFIRMED','RECEIVED']);
const bad=new Set(['REFUNDED','REFUND_REQUESTED','CHARGEBACK_REQUESTED','CHARGEBACK_DISPUTE','AWAITING_CHARGEBACK_REVERSAL']);
function equal(a,b){if(typeof a!=='string'||a.length!==b.length)return false;let x=0;for(let i=0;i<a.length;i++)x|=a.charCodeAt(i)^b.charCodeAt(i);return x===0}
export async function onRequestPost({request,env}){
 try{
  const c=await config(env);
  if(!equal(request.headers.get('asaas-access-token'),c.hook))return reply({error:'denied'},401);
  const x=await readBody(request,262144),event=x.event;
  if(typeof x.id!=='string'||!x.id||x.id.length>256||typeof event!=='string')return reply({error:'invalid'},400);
  const op=(name,d)=>operation(c,null,name,d);
  if(event.startsWith('CHECKOUT_')){
    const p=x.checkout;if(!safeId(p?.id))return reply({ignored:true});
    const o=await op('match',{order_id:orderId(p.externalReference),checkout_id:p.id});if(!o.matched)return reply({ignored:true});
    if(['CHECKOUT_EXPIRED','CHECKOUT_CANCELED'].includes(event))await op('expire',{order_id:o.id,checkout_id:p.id});
    else if(['CHECKOUT_CREATED','CHECKOUT_PAID'].includes(event))await op('attach',{order_id:o.id,checkout_id:p.id});
    return reply({ok:true});
  }
  if(event.startsWith('SUBSCRIPTION_')){
   const s=x.subscription;if(!safeId(s?.id)||!s.id.startsWith('sub_'))return reply({ignored:true});
   if(s.externalReference&&!orderId(s.externalReference))return reply({ignored:true});
   if(['SUBSCRIPTION_INACTIVATED','SUBSCRIPTION_DELETED'].includes(event)){
    const o=await op('match',{order_id:orderId(s.externalReference),subscription_id:s.id});if(o.matched&&o.subscription_id===s.id)await op('close',{order_id:o.id,subscription_id:s.id});return reply({ok:true});
   }
   if(event==='SUBSCRIPTION_CREATED'){
    const sub=await provider(c,'/subscriptions/'+encodeURIComponent(s.id));
    const ref=orderId(sub.externalReference);if(!ref)return reply({ignored:true});
    const o=await op('match',{order_id:ref,subscription_id:s.id});
    if(o.matched&&sub.id===s.id&&money(sub.value)===o.cents&&sub.cycle==='MONTHLY')await op('bind',{order_id:o.id,subscription_id:s.id});
   }
   return reply({ok:true});
  }
  if(!paid.has(event)&&!reversed.has(event))return reply({ignored:true});
  const p=x.payment;
  if(!safeId(p?.id)||!p.id.startsWith('pay_'))return reply({ignored:true});
  // Other product references are never used to grant Knowledge entitlement.
  if(p.externalReference&&!orderId(p.externalReference))return reply({ignored:true});
  const payment=await provider(c,'/payments/'+encodeURIComponent(p.id));
  if(payment.id!==p.id||!safeId(payment.subscription)||!payment.subscription.startsWith('sub_'))return reply({ignored:true});
  const sid=payment.subscription,sub=await provider(c,'/subscriptions/'+encodeURIComponent(sid));
  if(sub.id!==sid)return reply({ignored:true});
  const a=orderId(payment.externalReference),b=orderId(sub.externalReference);
  if(a&&b&&a!==b)throw Error('reference_conflict');
  const cid=safeId(payment.checkoutSession)?payment.checkoutSession:null;
  const o=await op('match',{order_id:a||b,checkout_id:cid,subscription_id:sid});
  if(!o.matched)return reply({ignored:true});
  if(paid.has(event)&&good.has(payment.status)&&payment.deleted!==true&&money(payment.value)===o.cents&&money(sub.value)===o.cents&&sub.cycle==='MONTHLY'){
   await op('paid',{order_id:o.id,checkout_id:cid,subscription_id:sid,payment_id:payment.id,cents:o.cents});
  }else if(reversed.has(event)&&bad.has(payment.status)){
   await op('revoke',{order_id:o.id,subscription_id:sid,payment_id:payment.id});
  }
  return reply({ok:true});
 }catch{return reply({error:'retry'},503)}
}
