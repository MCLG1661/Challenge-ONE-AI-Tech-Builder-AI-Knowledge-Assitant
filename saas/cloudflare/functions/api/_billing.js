import {PROJECT_URL,uuid,jwt} from '../../src/core.js';
export const SITE='https://prime-knowledge-assistant.pages.dev';
export const STREAMLIT_SITE='https://prime-knowledge-assistant.streamlit.app';
export const HOOK=SITE+'/api/asaas-webhook';
export const trustedOrigin=req=>new URL(req.url).origin===SITE&&[SITE,STREAMLIT_SITE].includes(req.headers.get('Origin'));
const ROOT='https://api.asaas.com/v3';
const encoder=new TextEncoder();
const hex=b=>Array.from(new Uint8Array(b),n=>n.toString(16).padStart(2,'0')).join('');
export const digest=async v=>hex(await crypto.subtle.digest('SHA-256',encoder.encode(v)));
export const reference=id=>'PKA-ORDER:'+id;
export const orderId=ref=>typeof ref==='string'&&ref.startsWith('PKA-ORDER:')&&uuid(ref.slice(10))?ref.slice(10):null;
export const safeId=x=>typeof x==='string'&&/^[A-Za-z0-9_-]{1,128}$/.test(x);
export const money=x=>typeof x==='number'&&Number.isFinite(x)?Math.round(x*100):null;
export const reply=(x,status=200)=>Response.json(x,{status,headers:{'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'}});
export const events=['CHECKOUT_CREATED','CHECKOUT_PAID','CHECKOUT_CANCELED','CHECKOUT_EXPIRED','SUBSCRIPTION_CREATED','SUBSCRIPTION_INACTIVATED','SUBSCRIPTION_DELETED','PAYMENT_CONFIRMED','PAYMENT_RECEIVED','PAYMENT_REFUNDED','PAYMENT_CHARGEBACK_REQUESTED'];
export async function config(env){
 const key=env.KA_SUPABASE_PUBLISHABLE_KEY,asaas=env.KA_ASAAS_PRODUCTION_API_KEY;
 if(env.KA_PRODUCTION_ENABLED!=='true'||env.KA_ASAAS_PRODUCTION_AUTHORIZED!=='true'||!/^sb_publishable_[\w-]+$/.test(key||'')||typeof asaas!=='string'||asaas.length<20)throw Error('configuration');
 const hmac=await crypto.subtle.importKey('raw',encoder.encode(asaas),{name:'HMAC',hash:'SHA-256'},false,['sign']);
 const derive=async label=>hex(await crypto.subtle.sign('HMAC',hmac,encoder.encode(label)));
 return {key,asaas,proof:await derive('Prime-KA:database-scoped-checkout:v1'),hook:await derive('Prime-KA:Asaas-webhook:v1')};
}
// Workers compatibility: do not follow redirects; non-2xx responses are rejected below.
export async function rpc(c,token,name,body={}){
 const res=await fetch(PROJECT_URL+'/rest/v1/rpc/'+name,{method:'POST',headers:{apikey:c.key,...(token?{Authorization:'Bearer '+token}:{}),'Content-Type':'application/json'},body:JSON.stringify(body),redirect:'manual',signal:AbortSignal.timeout(12000)});
 if(!res.ok){const e=Error('database');e.status=res.status;throw e}return res.json();
}
export const operation=(c,token,op,d)=>rpc(c,token,'ka_checkout_operation',{proof:c.proof,op,d});
export async function provider(c,path,method='GET',data){
 const res=await fetch(ROOT+path,{method,headers:{access_token:c.asaas,'User-Agent':'PrimeKnowledgeAssistant/1.0',Accept:'application/json',...(data?{'Content-Type':'application/json'}:{})},...(data?{body:JSON.stringify(data)}:{}),redirect:'manual',signal:AbortSignal.timeout(18000)});
 if(!res.ok){let e=Error('provider');e.status=res.status;throw e}
 const raw=await res.text();if(raw.length>1000000)throw Error('provider');return JSON.parse(raw);
}
export function bodyToken(req){const token=(req.headers.get('Authorization')||'').replace(/^Bearer /,'');if(!jwt(token))throw Error('denied');return token}
export async function readBody(req,max=8192){if(Number(req.headers.get('Content-Length'))>max)throw Error('size');const raw=await req.text();if(raw.length>max)throw Error('size');return JSON.parse(raw)}
export function isKnowledgeWebhook(w){return safeId(w?.id)&&typeof w?.name==='string'&&/knowledge/i.test(w.name)&&!/careercompass/i.test(w.name)&&typeof w.url==='string'&&!w.url.includes('rjnpswhsifldahkrkngv')&&!/careercompass/i.test(w.url)}
export async function ownHook(c){
 const all=[];let offset=0,complete=false;
 for(let page=0;page<5;page++){const x=await provider(c,'/webhooks?limit=100&offset='+offset);if(!Array.isArray(x.data)||typeof x.hasMore!=='boolean')throw Error('provider');all.push(...x.data);if(!x.hasMore){complete=true;break}offset+=x.data.length;if(!x.data.length||page===4)throw Error('pagination')}
 if(!complete)throw Error('pagination');
 const found=all.filter(isKnowledgeWebhook);
 if(found.length===1)return found[0];
 // Only create when absence is certain; another recognized project is not a candidate.
 if(found.length===0&&(all.length===0||(all.length===1&&safeId(all[0]?.id)&&/careercompass/i.test(all[0]?.name||'')&&typeof all[0]?.url==='string'&&(all[0].url.includes('rjnpswhsifldahkrkngv')||/careercompass/i.test(all[0].url)))))return null;
 throw Error('knowledge_webhook_not_unique');
}
export function checkoutPayload(id,cents,clock=new Date()){
 if(!uuid(id)||!Number.isInteger(cents)||cents<=0)throw Error('invalid');
 const tomorrow=new Date(clock.getTime()+86400000);
 const end=new Date(tomorrow);end.setUTCFullYear(end.getUTCFullYear()+1);
 const date=x=>x.toISOString().slice(0,10);
 return {billingTypes:['CREDIT_CARD'],chargeTypes:['RECURRENT'],minutesToExpire:60,externalReference:reference(id),callback:{successUrl:STREAMLIT_SITE,cancelUrl:STREAMLIT_SITE,expiredUrl:STREAMLIT_SITE},items:[{name:'Prime Knowledge Assistant Starter',description:'Plano Starter mensal — Prime Knowledge Assistant',quantity:1,value:cents/100}],subscription:{cycle:'MONTHLY',nextDueDate:date(tomorrow),endDate:date(end)}};
}
export const checkoutUrl=id=>{if(!uuid(id))throw Error('invalid_checkout');return 'https://asaas.com/checkoutSession/show?id='+encodeURIComponent(id)};
