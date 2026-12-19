import {PROJECT_URL,uuid,jwt,verifiedReceipt} from '../../src/core.js';
import {trustedOrigin} from './_billing.js';
export async function onRequestPost({request,env}) {
  const reply=(result,status=200)=>Response.json(result,{status,headers:{'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'}});
  try {
    if(!trustedOrigin(request))return reply({error:'denied'},403);
    const token=(request.headers.get('Authorization')||'').replace(/^Bearer /,'');
    const key=env.KA_SUPABASE_PUBLISHABLE_KEY,asaas=env.KA_ASAAS_PRODUCTION_API_KEY;
    if(env.KA_PRODUCTION_ENABLED!=='true'||env.KA_ASAAS_PRODUCTION_AUTHORIZED!=='true'||!jwt(token)||!/^sb_publishable_[\w-]+$/.test(key||'')||!asaas||asaas.length<20)return reply({error:'unavailable'},403);
    if(Number(request.headers.get('Content-Length'))>2048)return reply({error:'invalid'},400);
    const raw=await request.text();if(raw.length>2048)return reply({error:'invalid'},400);
    const {aid,payment_id,confirmed}=JSON.parse(raw);
    if(!uuid(aid)||!/^pay_[\w-]{1,100}$/.test(payment_id)||confirmed!==true)return reply({error:'invalid'},400);
    const rpc=async(name,body={})=>{
      const r=await fetch(PROJECT_URL+'/rest/v1/rpc/'+name,{method:'POST',headers:{apikey:key,Authorization:'Bearer '+token,'Content-Type':'application/json'},body:JSON.stringify(body),redirect:'manual',signal:AbortSignal.timeout(12000)});
      if(!r.ok)throw new Error('denied');return r.json();
    };
    if(await rpc('ka_release_state')!=='production'||await rpc('ka_is_admin')!==true)return reply({error:'denied'},403);
    const price=await rpc('ka_commercial_status');
    if(!price?.enabled||!Number.isInteger(price.price_cents))return reply({error:'unavailable'},403);
    const receipt=await fetch('https://api.asaas.com/v3/payments/'+payment_id,{headers:{access_token:asaas,Accept:'application/json','User-Agent':'PrimeKnowledgeAssistant/1.0'},redirect:'manual',signal:AbortSignal.timeout(15000)});
    if(!receipt.ok)return reply({error:'provider'},422);
    const response=await receipt.text();if(response.length>1_000_000)return reply({error:'provider'},422);
    if(!verifiedReceipt(JSON.parse(response),payment_id,aid,price.price_cents))return reply({error:'invalid_receipt'},422);
    const created=await rpc('ka_admin_activate_paid',{aid,ref:payment_id,amount_cents:price.price_cents});
    if(typeof created!=='boolean')return reply({error:'failed'},502);
    return reply({created});
  }catch{return reply({error:'failed'},422)}
}
