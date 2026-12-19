import {PROJECT_URL,jwt} from '../../src/core.js';
import {trustedOrigin} from './_billing.js';
// Operator-only production connectivity check. No payment or database record is created or modified.
export async function onRequestPost({request,env}) {
  const reply=(result,status=200)=>Response.json(result,{status,headers:{'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'}});
  try {
    if(!trustedOrigin(request))return reply({connected:false},403);
    const token=(request.headers.get('Authorization')||'').replace(/^Bearer /,'');
    const key=env.KA_SUPABASE_PUBLISHABLE_KEY,asaas=env.KA_ASAAS_PRODUCTION_API_KEY;
    if(env.KA_PRODUCTION_ENABLED!=='true'||env.KA_ASAAS_PRODUCTION_AUTHORIZED!=='true'||!jwt(token)||!/^sb_publishable_[\w-]+$/.test(key||'')||typeof asaas!=='string'||asaas.length<20)return reply({connected:false},403);
    const rpc=async name=>{
      const r=await fetch(PROJECT_URL+'/rest/v1/rpc/'+name,{method:'POST',headers:{apikey:key,Authorization:'Bearer '+token,'Content-Type':'application/json'},body:'{}',redirect:'manual',signal:AbortSignal.timeout(12000)});
      if(!r.ok)throw new Error('denied');return r.json();
    };
    if(await rpc('ka_release_state')!=='production'||await rpc('ka_is_admin')!==true)return reply({connected:false},403);
    const url=new URL('https://api.asaas.com/v3/payments');
    url.searchParams.set('limit','1');
    url.searchParams.set('externalReference','PRIME-KA CONNECTION CHECK');
    const response=await fetch(url,{method:'GET',headers:{access_token:asaas,Accept:'application/json','User-Agent':'PrimeKnowledgeAssistant/1.0'},redirect:'manual',signal:AbortSignal.timeout(15000)});
    if(response.body)await response.body.cancel();
    return response.status===200?reply({connected:true}):reply({connected:false},422);
  }catch{return reply({connected:false},422)}
}
