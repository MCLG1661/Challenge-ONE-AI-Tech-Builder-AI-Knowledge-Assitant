import './style.css';
import {Api,validEmail,validPassword,validCode,jwt,retrieve,uuid} from './core.js';
import {PROJECT_KEY} from './config.js';
import {extract} from './extract.js';
const api=new Api(PROJECT_KEY);
const production=import.meta.env.VITE_KA_PRODUCTION_ENABLED==='true';
const app=document.querySelector('#app');
let token=null, lang='PT', authMode='login', notice='', noticeType='', rendering=0, workspaceResult=[], adminPage=1, privacyPage=1, historyPage=1;
const t=(pt,en)=>lang==='EN'?en:pt;
// Isolated password-recovery context, in memory only. Never used as the customer/admin session.
let recoverySession=null;
function el(tag,text,attrs={}){
  const n=document.createElement(tag); if(text!==undefined&&text!==null)n.textContent=String(text);
  for(const [k,v] of Object.entries(attrs)){if(k==='class')n.className=v;else if(k in n)n[k]=v;else n.setAttribute(k,v)}
  return n;
}
const put=(parent,tag,text,attrs)=>{const n=el(tag,text,attrs);parent.append(n);return n};
function input(p,label,attrs={}){const l=put(p,'label',label);const n=el('input',null,attrs);l.append(n);return n;}
function select(p,label,options,value){const l=put(p,'label',label);const n=put(l,'select');for(const [v,text] of options){put(n,'option',text,{value:v})}n.value=value;return n}
function textArea(p,label,attrs){const l=put(p,'label',label);const n=put(l,'textarea',null,attrs);return n}
function check(p,label){const l=put(p,'label');const n=put(l,'input',null,{type:'checkbox'});l.append(document.createTextNode(label));return n}
function pageInput(p,label,v,cb){const n=input(p,label,{type:'number',min:1,max:2001,value:v});n.addEventListener('change',()=>{const x=Number(n.value);if(Number.isInteger(x)&&x>=1&&x<=2001){cb(x);render()}})}
function section(p,title){const n=put(p,'section');put(n,'h2',title);return n}
function details(p,title){const d=put(p,'details');put(d,'summary',title);return d}
function errorText(e){
  if(e?.code==='insufficient_aal')return t('A alteração da senha exige o código do autenticador em duas etapas.','Password changes require two-factor authentication.');
  if(['mfa_verification_failed','mfa_challenge_expired','mfa_verification_rejected'].includes(e?.code))return t('Código do autenticador inválido ou vencido. Digite o código atual do aplicativo.','Invalid or expired authenticator code. Enter the current app code.');
  if(e?.message==='validation')return t('Confira o e-mail, os códigos, a nova senha (mínimo 12 caracteres) e a confirmação.','Check the email, codes, new password (minimum 12 characters), and confirmation.');
  if(e?.status===429)return t('Limite de tentativas atingido. Aguarde antes de tentar novamente.','Too many attempts. Wait before trying again.');
  if(e?.code==='same_password')return t('Esta já é a senha atual. Entre com ela.','This is already your current password. Sign in with it.');
  if(e?.code==='otp_expired')return t('Código inválido ou vencido. Use o código mais recente.','Invalid or expired code. Use the latest code.');
  if(e?.code==='weak_password')return t('A senha não atende aos requisitos de segurança.','Password does not meet security requirements.');
  return t('Não foi possível concluir. Revise os dados, permissões e limites.','Unable to complete. Check details, permissions and limits.');
}
function report(message,type='success'){notice=message;noticeType=type}
const rpc=(name,args)=>api.rpc(token,name,args);
function button(p,label,fn,{disabled=false,secondary=false}={}){
  const n=put(p,'button',label,{type:'button',disabled,class:secondary?'secondary':''});
  n.addEventListener('click',async()=>{if(n.disabled)return;const all=[...app.querySelectorAll('button')].filter(x=>!x.disabled);all.forEach(x=>x.disabled=true);try{await fn()}catch(e){if(e?.status===401){token=null;workspaceResult=[]}report(errorText(e),'error');await render()}finally{all.forEach(x=>{if(x.isConnected)x.disabled=false})}});return n;
}
async function finishRecovery(){
  const state=recoverySession;if(!state)throw Error('session');
  // The browser may only elevate a recovery session via a previously verified factor.
  await api.call('/auth/v1/user',{password:state.password},state.token,'PUT');
  const session=state.token;state.password='';recoverySession=null;authMode='login';
  await api.logout(session);report(t('Senha atualizada. Entre novamente.','Password updated. Sign in again.'));await render();
}
async function cancelRecovery(){
  if(recoverySession){const s=recoverySession;recoverySession=null;s.password='';await api.logout(s.token);}
  authMode='recovery';notice='';await render();
}
function recoveryMfaView(){
  const p=section(app,t('Confirme a recuperação em duas etapas','Confirm two-factor recovery'));
  const s=recoverySession;
  put(p,'p',t('O código de e-mail já foi validado. Agora use o código de seis dígitos do autenticador que você cadastrou anteriormente. A senha ainda não foi alterada.','The email code has been verified. Now use the six-digit code from your previously enrolled authenticator. Your password has not changed yet.'));
  if(!s.elevated){
    const factor=select(p,t('Autenticador','Authenticator'),s.factors.map((f,i)=>[f.id,f.friendly_name||t('Autenticador '+(i+1),'Authenticator '+(i+1))]),s.factors[0].id);
    const one=input(p,t('Código do autenticador (6 dígitos)','Authenticator code (6 digits)'),{inputMode:'numeric',maxLength:6,autocomplete:'one-time-code'});
    button(p,t('Validar código e alterar senha','Verify code and change password'),async()=>{
      if(!s.factors.some(f=>f.id===factor.value)||! /^[0-9]{6}$/.test(one.value.trim()))throw Error('validation');
      try{
        const base='/auth/v1/factors/'+factor.value;
        const challenge=await api.call(base+'/challenge',{},s.token);
        if(!uuid(challenge?.id))throw Error('mfa');
        const verified=await api.call(base+'/verify',{challenge_id:challenge.id,code:one.value.trim()},s.token);
        if(!jwt(verified?.access_token))throw Error('mfa');
        s.token=verified.access_token;s.elevated=true;
      }catch(e){if(e?.status===401){await cancelRecovery()}throw e}
      try{await finishRecovery()}catch(e){s.password='';if(e?.code==='same_password'){await cancelRecovery();authMode='login'}throw e}
    });
  }else{
    const pass=input(p,t('Nova senha (mín. 12 caracteres)','New password (min. 12 characters)'),{type:'password',maxLength:128,required:true,autocomplete:'new-password'});
    const confirm=input(p,t('Confirmar senha','Confirm password'),{type:'password',maxLength:128,required:true,autocomplete:'new-password'});
    button(p,t('Alterar senha','Change password'),async()=>{
      if(!validPassword(pass.value)||pass.value!==confirm.value)throw Error('validation');
      s.password=pass.value;
      try{await finishRecovery()}catch(e){s.password='';if(e?.status===401||e?.code==='same_password'){await cancelRecovery();authMode='login'}throw e}
    });
  }
  button(p,t('Cancelar recuperação','Cancel recovery'),cancelRecovery,{secondary:true});
}
function authView(){
  const p=section(app,t('Acesso','Access'));
  const mode=select(p,t('Opção de acesso','Access option'),[
    ['login',t('Entrar','Sign in')],['signup',t('Cadastrar','Sign up')],['verify',t('Confirmar e-mail','Verify email')],
    ['recovery',t('Recuperar senha','Forgot password')],['reset',t('Redefinir senha','Reset password')]],authMode);
  mode.addEventListener('change',()=>{authMode=mode.value;notice='';render()});
  const form=put(p,'form');form.addEventListener('submit',e=>{e.preventDefault();go.click()});
  const email=input(form,t('E-mail','Email'),{type:'email',maxLength:254,required:true,autocomplete:'email'});
  const pass=['login','signup','reset'].includes(authMode)?input(form,authMode==='login'?t('Senha','Password'):t('Nova senha (mín. 12 caracteres)','New password (min. 12 characters)'),{type:'password',maxLength:128,required:true,autocomplete:authMode==='login'?'current-password':'new-password'}):null;
  const confirm=['signup','reset'].includes(authMode)?input(form,t('Confirmar senha','Confirm password'),{type:'password',maxLength:128,required:true,autocomplete:'new-password'}):null;
  const code=['verify','reset'].includes(authMode)?input(form,t('Código do e-mail','Email code'),{maxLength:10,inputMode:'numeric',autocomplete:'one-time-code'}):null;
  const go=button(form,t('Continuar','Continue'),async()=>{
    const e=email.value.trim(),pw=pass?.value;
    if(!validEmail(e)||(['signup','reset'].includes(authMode)&&(!validPassword(pw)||pw!==confirm.value))||(authMode==='login'&&!pw)||(code&&!validCode(code.value.trim())))throw new Error('validation');
    if(authMode==='login'){
      const data=await api.call('/auth/v1/token?grant_type=password',{email:e,password:pw});
      if(!jwt(data?.access_token))throw new Error('session');
      token=data.access_token;report(t('Sessão iniciada.','Signed in.'));
    }else if(authMode==='signup'||authMode==='recovery'){
      try{await api.call(authMode==='signup'?'/auth/v1/signup':'/auth/v1/recover',authMode==='signup'?{email:e,password:pw}:{email:e})}
      catch(err){if(![400,404,422].includes(err?.status))throw err}
      report(t('Se elegível, você receberá instruções por e-mail.','If eligible, you will receive email instructions.'));
    }else{
      const data=await api.call('/auth/v1/verify',{email:e,token:code.value.trim(),type:authMode==='reset'?'recovery':'email'});
      if(!jwt(data?.access_token))throw new Error('session');
      if(authMode==='reset'){
        // A recovery OTP starts an AAL1 session; Supabase requires AAL2 for
        // password changes when a verified MFA factor exists.
        let retained=false;
        try{
          const user=await api.call('/auth/v1/user',undefined,data.access_token,'GET');
          const factors=(user?.factors||[]).filter(x=>x.factor_type==='totp'&&x.status==='verified'&&uuid(x.id));
          if(factors.length){
            recoverySession={token:data.access_token,password:pw,factors,elevated:false};
            retained=true;notice='';await render();return;
          }
          await api.call('/auth/v1/user',{password:pw},data.access_token,'PUT');
        }finally{if(!retained)await api.logout(data.access_token)}
        report(t('Senha atualizada. Entre novamente.','Password updated. Sign in again.'));
      }else{
        await api.logout(data.access_token);
        report(t('E-mail confirmado. Entre agora.','Email verified. Sign in now.'));
      }
      authMode='login';
    }
    await render();
  });
}
function statusLabel(s){return ({approved:t('Aprovado','Approved'),pending:t('Aguardando aprovação','Pending approval'),blocked:t('Bloqueado','Blocked'),trialing:t('Demonstração','Trial'),active:t('Ativo','Active'),past_due:t('Pagamento pendente','Past due'),paused:t('Pausado','Paused'),canceled:t('Cancelado','Canceled'),expired:t('Expirado','Expired'),in_progress:t('Em análise','In review'),resolved:t('Concluído','Resolved')})[s]||s}
const kinds=()=>[['access_export',t('Acesso ou exportação','Access or export')],['correction',t('Correção','Correction')],['deletion',t('Exclusão','Deletion')],['consent_withdrawal',t('Revogação de consentimento','Withdraw consent')],['other',t('Outro direito','Other right')]];
async function mfa(p,user){
  const box=section(p,t('Autenticação administrativa em duas etapas','Administrator two-factor authentication'));
  const verified=(user.factors||[]).filter(x=>x.factor_type==='totp'&&x.status==='verified'&&uuid(x.id));
  let factor=verified[0]?.id;
  const code=input(box,t('Código de seis dígitos do autenticador','Six digit authenticator code'),{inputMode:'numeric',maxLength:6,autocomplete:'one-time-code'});
  if(!factor)button(box,t('Configurar autenticador','Set up authenticator'),async()=>{
    const f=await api.call('/auth/v1/factors',{factor_type:'totp',issuer:'Prime Knowledge Assistant'},token);
    if(!uuid(f?.id)||! /^[A-Z2-7]{16,128}$/.test(f?.totp?.secret))throw new Error('mfa');
    factor=f.id;put(box,'p',t('Adicione a chave abaixo ao Google Authenticator ou equivalente. Não compartilhe esta chave.','Add the key below to your authenticator. Do not share it.'),{class:'notice'});put(box,'pre',f.totp.secret);
  });
  button(box,t('Validar código','Verify code'),async()=>{
    if(!uuid(factor)||! /^[0-9]{6}$/.test(code.value))throw new Error('mfa');
    const base='/auth/v1/factors/'+factor;
    const c=await api.call(base+'/challenge',{},token);
    if(!uuid(c?.id))throw new Error('mfa');
    const r=await api.call(base+'/verify',{challenge_id:c.id,code:code.value},token);
    if(!jwt(r?.access_token))throw new Error('mfa');token=r.access_token;await render();
  });
}
async function billingAction(action){
 const res=await fetch('/api/checkout',{method:'POST',headers:{Authorization:'Bearer '+token,'Content-Type':'application/json'},body:JSON.stringify({action}),redirect:'error',cache:'no-store'});
 let result;
 try{result=await res.json()}catch{if(action==='setup')throw Error('setup_response_'+res.status);throw Error('payment')}
 if(!res.ok){
  if(result.error==='knowledge_webhook_not_unique')throw Error('knowledge_webhook_not_unique');
  if(action==='setup'&&/^setup_(KA_PRODUCTION_ENABLED|KA_ASAAS_PRODUCTION_AUTHORIZED|KA_SUPABASE_PUBLISHABLE_KEY|KA_ASAAS_PRODUCTION_API_KEY|auth_token|auth_release|auth_admin|config|list_webhooks|claim_webhook|create_webhook|webhook_creation_pending|update_webhook|verify_webhook|register_webhook)(_[45][0-9]{2})?$/.test(result.error||''))throw Error(result.error);
  if(action==='setup')throw Error('setup_response_'+res.status);
  throw Error('payment')
 }
 return result;
}
async function customerPrivacy(parent,commercial,account){
  const p=details(parent,t('Plano e privacidade','Plan and privacy'));
  put(p,'p',t('Plano atual: ','Current plan: ')+(account.plan||'—'));
  if(commercial.subscription_status)put(p,'p',statusLabel(commercial.subscription_status));
  if(commercial.period_end)put(p,'p',t('Fim do período: ','Period ends: ')+new Date(commercial.period_end).toLocaleString(lang==='EN'?'en-US':'pt-BR'));
  if(production&&commercial.enabled){
    put(p,'p',t('Starter mensal: ','Monthly Starter: ')+new Intl.NumberFormat('pt-BR',{style:'currency',currency:'BRL'}).format(commercial.price_cents/100));
    let state=null;try{state=await rpc('ka_checkout_status')}catch{}
    if(state?.ready&&state.eligible){
      if(state.has_subscription){
        put(p,'p',t('Renovação mensal pelo Asaas.','Monthly renewal through Asaas.'));
        button(p,t('Cancelar renovação','Cancel renewal'),async()=>{
          if(!window.confirm(t('Cancelar novas cobranças recorrentes? O período já pago será preservado.','Cancel future recurring charges? Your paid period will be preserved.')))return;
          await billingAction('cancel_subscription');report(t('Renovação cancelada.','Renewal canceled.'));await render();
        },{secondary:true});
      }else if(state.state==='reserved'||state.state==='active'){
        put(p,'p',t('Checkout em processamento. Aguarde a confirmação.','Checkout in progress. Await confirmation.'));
      }else{
        put(p,'p',t('Cartão de crédito, cobrança mensal recorrente pelo Asaas por até 12 meses, cancelável. O acesso pago depende da confirmação do pagamento.','Credit card, monthly recurring charges through Asaas for up to 12 months, cancellable. Paid access requires payment confirmation.'));
        const agree=check(p,t('Autorizo iniciar a contratação da assinatura mensal.','I authorize starting the monthly subscription checkout.'));
        button(p,state.state==='open'?t('Continuar pagamento no Asaas','Continue payment on Asaas'):t('Assinar Starter no Asaas','Subscribe to Starter on Asaas'),async()=>{
          if(!agree.checked)throw Error('confirmation');
          const result=await billingAction('create_checkout');const url=new URL(result.url);
          if(url.origin!=='https://asaas.com'||url.pathname!=='/checkoutSession/show'||!uuid(url.searchParams.get('id')))throw Error('payment');
          location.assign(url.href);
        },{disabled:account.plan==='starter'&&commercial.period_end&&new Date(commercial.period_end)>new Date()});
      }
    }else put(p,'p',t('Pagamento através do Asaas após contato com a Prime.','Payment through Asaas after contacting Prime.'));
  }
  const k=select(p,t('Tipo de solicitação','Request type'),kinds(),'access_export');
  button(p,t('Registrar solicitação','Submit request'),async()=>{await rpc('ka_privacy_request',{kind:k.value});report(t('Solicitação registrada.','Request recorded.'));await render()});
  for(const row of await rpc('ka_privacy_mine'))put(p,'p',kinds().find(([k])=>k===row.kind)?.[1]+' · '+statusLabel(row.state)+' · '+row.created_at,{class:'muted'});
  const part=select(p,t('Seção da exportação','Export section'),[['account',t('Conta','Account')],['documents',t('Documentos','Documents')],['excerpts',t('Trechos','Excerpts')],['queries',t('Consultas','Queries')],['usage',t('Consumo','Usage')],['privacy',t('Privacidade','Privacy')]],'account');
  const page=input(p,t('Página da exportação','Export page'),{type:'number',min:1,max:5001,value:1});
  button(p,t('Baixar JSON','Download JSON'),async()=>{
    const n=Number(page.value);if(!Number.isInteger(n)||n<1||n>5001)throw new Error('page');
    const rows=await rpc('ka_privacy_export',{section:part.value,page_offset:(n-1)*20});
    const url=URL.createObjectURL(new Blob([JSON.stringify(rows,null,2)],{type:'application/json'}));const a=el('a',null,{href:url,download:'prime-'+part.value+'-'+n+'.json'});a.click();setTimeout(()=>URL.revokeObjectURL(url),1500);
  });
  const remove=check(p,t('Confirmo a exclusão irreversível do meu histórico.','I confirm permanent removal of my query history.'));
  button(p,t('Excluir meu histórico','Delete my history'),async()=>{if(!remove.checked)throw new Error('confirmation');await rpc('ka_privacy_clear_history');workspaceResult=[];report(t('Histórico excluído; consumo registrado permanece.','History removed; recorded usage remains.'));await render()},{secondary:true});
}
async function workspace(parent,account){
  const aid=account.id;
  const [usage,records]=await Promise.all([rpc('ka_workspace_usage',{aid}),rpc('ka_workspace_library',{aid})]);
  if(!Array.isArray(records)||records.length>180)throw new Error('library');
  const p=section(parent,t('Base documental privada','Private document library'));
  put(p,'p',t('Somente trechos extraídos são armazenados. A extração e a busca por palavras-chave ocorrem no navegador. Conserve os originais.','Only extracted excerpts are stored. Extraction and keyword retrieval run in the browser. Keep originals.'),{class:'muted'});
  const metrics=put(p,'div',null,{class:'metrics'});
  for(const [label,key] of [[t('Consultas no período','Queries this period'),'queries'],[t('Documentos','Documents'),'documents'],[t('Trechos','Excerpts'),'chunks']]){const d=put(metrics,'div',null,{class:'metric'});put(d,'span',label,{class:'muted'});put(d,'strong',usage[key+'_used']+'/'+usage[key+'_limit'])}
  const file=input(p,t('Documento (até 5 MB)','Document (up to 5 MB)'),{type:'file',accept:'.pdf,.docx,.txt,.md'});
  const permission=check(p,t('Confirmo que tenho autorização para armazenar os trechos deste documento.','I confirm that I am authorized to store excerpts from this document.'));
  button(p,t('Adicionar documento','Add document'),async()=>{
    if(!file.files?.length||!permission.checked)throw new Error('validation');
    const dataset=await extract(file.files[0]);
    const result=await rpc('ka_workspace_add',{aid,...dataset});
    if(typeof result?.created!=='boolean')throw new Error('response');
    report(result.created?t('Documento adicionado.','Document added.'):t('Documento já existente.','Document already exists.'));workspaceResult=[];await render();
  });
  const docs=[...new Map(records.map(r=>[r.document_id,r.name]))];
  if(docs.length){const d=details(p,t('Gerenciar documentos','Manage documents'));const item=select(d,t('Documento','Document'),docs,docs[0][0]);const consent=check(d,t('Confirmo que desejo remover os trechos e o histórico vinculado.','I confirm removal of excerpts and associated history.'));button(d,t('Excluir documento','Delete document'),async()=>{if(!consent.checked)throw new Error('confirmation');await rpc('ka_workspace_delete',{aid,did:item.value});workspaceResult=[];report(t('Documento removido.','Document removed.'));await render()},{secondary:true})}
  const q=section(parent,t('Consultar documentos','Search documents'));
  put(q,'p',t('Consulta local por palavras-chave com referência aos trechos. Sem envio de documentos à IA generativa externa.','Local keyword retrieval with excerpt references. Documents are not sent to external generative AI.'),{class:'muted'});
  const question=textArea(q,t('Pergunta','Question'),{maxLength:2000});
  button(q,t('Consultar','Search'),async()=>{
    const value=question.value.trim();if(!value)throw new Error('question');
    const request_id=crypto.randomUUID();workspaceResult=[];
    if(await rpc('ka_workspace_reserve',{aid,request_id,query_text:value})!==true)throw new Error('reserve');
    try{
      const fresh=await rpc('ka_workspace_library',{aid});
      const picked=retrieve(value,fresh);const chunk_ids=picked.map(r=>r.chunk_id);
      const result=await rpc('ka_workspace_finish',{aid,request_id,chunk_ids,failed:false});
      if(!Array.isArray(result)||JSON.stringify(result.map(r=>r.chunk_id))!==JSON.stringify(chunk_ids))throw new Error('reference');
      workspaceResult=picked;report(picked.length?t('Consulta concluída.','Search complete.'):t('Nenhum trecho encontrado.','No matching excerpts.'));await render();
    }catch(e){try{await rpc('ka_workspace_finish',{aid,request_id,chunk_ids:[],failed:true})}catch{}throw e}
  },{disabled:!docs.length||usage.queries_used>=usage.queries_limit});
  const available=new Set(records.map(r=>r.chunk_id));for(const [i,r] of workspaceResult.filter(x=>available.has(x.chunk_id)).entries()){
    const d=details(q,'['+(i+1)+'] '+r.name+' · '+t('trecho ','excerpt ')+r.ordinal+(r.page?' · '+t('pág. ','p. ')+r.page:''));if(i===0)d.open=true;put(d,'pre',r.content);
  }
  const h=details(q,t('Histórico individual','Individual history'));pageInput(h,t('Página','Page'),historyPage,x=>historyPage=x);
  for(const item of await rpc('ka_workspace_history',{aid,page_offset:(historyPage-1)*20})){
    const card=put(h,'div',null,{class:'card'});put(card,'p',item.question);put(card,'p',item.created_at+' · '+item.status,{class:'muted'});if(item.answer)put(card,'pre',item.answer);
    for(const r of item.source_refs||[])put(card,'p',r.name+' · '+t('trecho ','excerpt ')+r.ordinal+(r.page?' · '+t('pág. ','p. ')+r.page:''),{class:'muted'});
  }
}
async function admin(parent,commercial){
  const p=section(parent,t('Administração de clientes','Customer administration'));put(p,'p',t('Apenas metadados de contas, sem acesso a documentos de clientes.','Account metadata only; no customer document access.'),{class:'muted'});pageInput(p,t('Página','Page'),adminPage,x=>adminPage=x);
  if(production)button(p,t('Ativar checkout do Knowledge (sem cobrança)','Enable Knowledge checkout (no charge)'),async()=>{
    try{const r=await billingAction('setup');if(r.ready!==true)throw Error('payment');
      report(t('Checkout ativado. Somente o webhook do Knowledge foi configurado. Nenhuma cobrança criada.','Checkout enabled. Only the Knowledge webhook was configured. No charge created.'));await render();
    }catch(e){report(e.message==='knowledge_webhook_not_unique'?t('Webhook do Knowledge não identificado de forma única na conta Asaas. Nenhum webhook criado ou alterado.','Knowledge webhook was not uniquely identified. No webhook created or changed.'):t('Falha na ativação do checkout. Código: ','Checkout setup failed. Code: ')+(/^setup_[A-Za-z0-9_]+$/.test(e.message)?e.message:'setup_network'),'error');await render();}
  });
  if(production)button(p,t('Validar conexão Asaas (sem cobrança)','Validate Asaas connection (no charge)'),async()=>{
    try{
      const response=await fetch('/api/asaas-status',{method:'POST',headers:{Authorization:'Bearer '+token},redirect:'error',cache:'no-store'});
      const result=await response.json();
      const ok=response.ok&&result.connected===true;
      report(ok?t('Asaas Produção: conexão validada. Nenhuma cobrança criada.','Asaas Production: connection validated. No charge created.'):t('Asaas não validado. Confira as variáveis de produção e a chave exclusiva na Cloudflare.','Asaas not validated. Check production variables and dedicated key in Cloudflare.'),ok?'success':'error');
    }catch{report(t('Não foi possível validar a conexão Asaas.','Could not validate the Asaas connection.'),'error')}
    await render();
  },{secondary:true});
  for(const a of await rpc('ka_admin_list',{page_offset:(adminPage-1)*50})){
    const card=put(p,'div',null,{class:'card'});put(card,'h3',a.name);put(card,'p',statusLabel(a.status));put(card,'p',a.id,{class:'muted'});
    for(const [s,label] of [['approved',t('Aprovar','Approve')],['blocked',t('Bloquear','Block')]])button(card,label,async()=>{await rpc('ka_admin_set_status',{target_account:a.id,desired_status:s});report(t('Situação atualizada.','Account updated.'));await render()},{disabled:a.status===s,secondary:true});
    if(production&&commercial.enabled){
      const b=details(card,t('Assinatura e conciliação Asaas','Subscription and Asaas reconciliation'));
      put(b,'p',t('Cobrança avulsa no Asaas, com esta referência exata. Não cobre um período ainda vigente.','Detached Asaas payment with this exact reference. Do not charge an active period.'),{class:'muted'});
      put(b,'pre','PRIME-KA STARTER | '+a.id);
      put(b,'p',t('Valor esperado: ','Expected amount: ')+new Intl.NumberFormat('pt-BR',{style:'currency',currency:'BRL'}).format(commercial.price_cents/100));
      const ref=input(b,t('Identificador da cobrança Asaas (pay_...)','Asaas payment ID (pay_...)'),{maxLength:104});
      const payer=check(b,t('Conferi o titular e autorizo a conciliação.','I verified the payer and authorize reconciliation.'));
      button(b,t('Verificar pagamento e ativar período','Verify payment and activate period'),async()=>{
        if(!payer.checked||!/^pay_[\w-]{1,100}$/.test(ref.value.trim()))throw new Error('confirmation');
        const response=await fetch('/api/reconcile',{method:'POST',headers:{Authorization:'Bearer '+token,'Content-Type':'application/json'},body:JSON.stringify({aid:a.id,payment_id:ref.value.trim(),confirmed:true}),redirect:'error',cache:'no-store'});
        if(!response.ok)throw new Error('payment');const r=await response.json();
        if(typeof r.created!=='boolean')throw new Error('payment');report(r.created?t('Pagamento confirmado e período ativado.','Payment confirmed and period activated.'):t('Pagamento já registrado; nenhuma alteração.','Payment already recorded; no change.'));await render();
      },{disabled:a.status!=='approved'});
      if(a.plan_code==='starter'){const s=select(b,t('Alterar acesso','Change access'),['paused','past_due','canceled','active'].map(x=>[x,statusLabel(x)]),'paused');button(b,t('Aplicar (não altera cobrança Asaas)','Apply (does not alter Asaas charge)'),async()=>{await rpc('ka_admin_pause_paid',{aid:a.id,desired:s.value});await render()},{secondary:true})}
    }
  }
  const q=details(p,t('Solicitações de privacidade','Privacy requests'));pageInput(q,t('Página','Page'),privacyPage,x=>privacyPage=x);
  for(const r of await rpc('ka_privacy_admin_list',{page_offset:(privacyPage-1)*50})){
    const card=put(q,'div',null,{class:'card'});put(card,'p',r.name+' · '+(kinds().find(([k])=>k===r.kind)?.[1]||r.kind)+' · '+statusLabel(r.state));put(card,'p',r.created_at,{class:'muted'});
    if(r.state==='pending')button(card,t('Iniciar análise','Start review'),async()=>{await rpc('ka_privacy_admin_update',{rid:r.id,desired:'in_progress'});await render()});
    else if(r.state==='in_progress'){const confirm=check(card,t('Atendimento e comunicação concluídos.','Request fulfilled and communicated.'));button(card,t('Registrar conclusão','Mark resolved'),async()=>{if(!confirm.checked)throw new Error('confirmation');await rpc('ka_privacy_admin_update',{rid:r.id,desired:'resolved'});await render()})}
  }
}
async function render(){
  const epoch=++rendering;app.replaceChildren();document.documentElement.lang=lang==='EN'?'en':'pt-BR';
  const top=put(app,'div',null,{class:'top'});const language=select(top,'Idioma / Language',[['PT','PT'],['EN','EN']],lang);language.addEventListener('change',()=>{lang=language.value;render()});
  if(token)button(top,t('Sair','Sign out'),async()=>{const previous=token;token=null;workspaceResult=[];notice='';await api.logout(previous);await render()},{secondary:true});
  const header=put(app,'header');put(header,'small','PRIME PERFORMANCE DIGITAL');put(header,'h1','AI Knowledge Assistant');put(header,'span',t('Área do cliente','Customer workspace'));
  put(app,'p',production?t('Piloto comercial · Busca local por palavras-chave.','Commercial pilot · Local keyword search.'):t('Ambiente de desenvolvimento · Não envie documentos reais.','Development environment · Do not upload real documents.'),{class:'muted'});
  if(notice)put(app,'p',notice,{class:'notice '+noticeType,role:'status'});
  if(!token){if(recoverySession)recoveryMfaView();else authView();footer();return}
  const pending=put(app,'p',t('Carregando sua conta…','Loading your account…'),{class:'muted'});
  const body=el('div');
  try{
    const user=await api.call('/auth/v1/user',undefined,token,'GET');
    if(!user?.id||!user.email_confirmed_at)throw Object.assign(new Error('session'),{status:401});
    const [mode,account,isAdmin,commercial]=await Promise.all([rpc('ka_release_state'),rpc('ka_my_account'),rpc('ka_is_admin'),rpc('ka_commercial_status')]);
    if(mode!==(production?'production':'development')){put(body,'p',t('Ambiente não autorizado. Nenhum documento ou pagamento foi acessado.','Environment not authorized. No documents or payments accessed.'),{class:'notice error'});}
    else{
      const p=section(body,t('Minha conta','My account'));
      if(!account){const name=input(p,t('Nome do cliente ou empresa','Customer or company name'),{maxLength:120});button(p,t('Solicitar acesso','Request access'),async()=>{const value=name.value.trim();if(value.length<2||value.length>120)throw new Error('name');await rpc('ka_enroll',{account_name:value});await render()})}
      else{put(p,'h3',account.name);put(p,'p',statusLabel(account.status));put(p,'p',account.access_granted?t('Acesso autorizado.','Access authorized.'):account.status==='pending'?t('Aguarde a aprovação administrativa.','Await administrative approval.'):t('Acesso indisponível.','Access unavailable.'),{class:'notice '+(account.access_granted?'success':'')});if(account.trial_ends_at)put(p,'p',t('Término da demonstração: ','Trial ends: ')+new Date(account.trial_ends_at).toLocaleString(lang==='EN'?'en-US':'pt-BR'),{class:'muted'});await customerPrivacy(body,commercial,account);if(account.access_granted)await workspace(body,account)}
      if(isAdmin)await admin(body,commercial);
      else if(production&&await rpc('ka_operator_mfa_required')){
        const panel=details(body,t('Administração de clientes','Customer administration'));
        await mfa(panel,user);
      }
    }
    if(epoch===rendering&&token){pending.replaceWith(body);footer()}
  }catch(e){if(epoch!==rendering)return;if(e?.status===401||e?.status===403){token=null;workspaceResult=[];report(t('Sessão encerrada. Entre novamente.','Session ended. Sign in again.'),'error');return render()}pending.textContent=errorText(e);pending.className='notice error';footer()}
}
function footer(){const f=put(app,'footer');put(f,'a','Prime Performance Digital',{href:'https://primeperformancedigital.com.br/',rel:'noopener noreferrer'});}
render();
