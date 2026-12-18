// The database remains the source of authorization. No private key is shipped.
export const PROJECT_URL = 'https://qxixnudfdpcevdscyqfz.supabase.co';
export const validEmail = x=>typeof x==='string'&&x.length<=254&&/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(x);
export const validPassword = x=>typeof x==='string'&&x.length>=12&&x.length<=128;
export const validCode = x=>/^[0-9]{6,10}$/.test(x);
export const uuid = x=>typeof x==='string'&&/^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/.test(x);
export const jwt = x=>typeof x==='string'&&/^[\w-]+\.[\w-]+\.[\w-]+$/.test(x);
export function chunkPages(pages, pdf) {
  let wordsTotal=0; const chunks=[];
  for (let page=0;page<pages.length;page++) {
    const words=pages[page].trim().split(/\s+/u).filter(Boolean);
    wordsTotal+=words.length;
    if(wordsTotal>12600) throw new Error('document_limit');
    for(let n=0;n<words.length;n+=70) {
      const content=words.slice(n,n+85).join(' ');
      if(chunks.length>=180||content.length>8000) throw new Error('document_limit');
      chunks.push({content,page:pdf?page+1:null});
      if(n+85>=words.length) break;
    }
  }
  if(!chunks.length) throw new Error('no_text');
  return chunks;
}
const tokenize=s=>String(s).normalize('NFD').replace(/\p{M}/gu,'').toLowerCase().match(/[\p{L}\p{N}]{3,}/gu)||[];
const stop=new Set('que qual quais como para com por uma uns dos das nos nas seu sua seus suas este esta isso isto pelo pela em nao the and what which how are for with from into this that those these was were you your'.split(' '));
export function retrieve(question,records) {
  const terms=[...new Set(tokenize(question).filter(x=>!stop.has(x)))];
  const rows=records.map(record=>({record,tokens:tokenize(record.content)}));
  const df=new Map(terms.map(t=>[t,rows.filter(r=>r.tokens.includes(t)).length]));
  // BM25-style lexical ranking, computed inside the browser; not semantic AI.
  return rows.map(({record,tokens})=>{
    const score=terms.reduce((sum,t)=>{
      const tf=tokens.filter(x=>x===t).length;
      return sum+(tf?Math.log(1+(rows.length-df.get(t)+0.5)/(df.get(t)+0.5))*tf/(tf+1.2):0);
    },0);
    return {record,score};
  }).filter(x=>x.score>0).sort((a,b)=>b.score-a.score).slice(0,5).map(x=>x.record);
}
export class Api {
  constructor(key) {
    if(!/^sb_publishable_[A-Za-z0-9_-]+$/.test(key))throw new Error('config');
    this.key=key;
  }
  async call(path,body,token,method='POST'){
    if(token&&!jwt(token))throw new Error('session');
    const res=await fetch(PROJECT_URL+path,{method,headers:{apikey:this.key,Accept:'application/json',...(body!==undefined?{'Content-Type':'application/json'}:{}),...(token?{Authorization:'Bearer '+token}:{})},body:body===undefined?undefined:JSON.stringify(body),cache:'no-store',redirect:'error',referrerPolicy:'no-referrer',signal:AbortSignal.timeout(20000)});
    if(!res.ok){let payload={};try{payload=await res.json()}catch{};const e=new Error('api');e.status=res.status;e.code=payload.error_code||payload.code;throw e;}
    const result=await res.text();if(result.length>2_000_000)throw new Error('response');return result?JSON.parse(result):null;
  }
  rpc(token,name,body={}){if(!jwt(token))throw new Error('session');return this.call('/rest/v1/rpc/'+name,body,token)}
  async logout(token){if(token)try{await this.call('/auth/v1/logout?scope=local',undefined,token)}catch{}}
}
export function verifiedReceipt(payload,id,account,cents){
  if(!/^pay_[\w-]{1,100}$/.test(id)||!uuid(account)||!Number.isInteger(cents)||cents<100||cents>10_000_000)return false;
  if(!payload||payload.id!==id||payload.status!=='RECEIVED'||payload.deleted!==false||payload.subscription||payload.installment)return false;
  if(payload.refunds!=null&&(!Array.isArray(payload.refunds)||payload.refunds.length))return false;
  const reference='PRIME-KA STARTER | '+account;
  if((payload.externalReference==null||payload.externalReference==='')?payload.description!==reference:payload.externalReference!==reference)return false;
  return typeof payload.value==='number'&&Number.isFinite(payload.value)&&Math.abs(payload.value*100-cents)<1e-8;
}
