"""Static local workspace. Tokens stay in page memory; output uses textContent."""
HTML = """<!doctype html><html lang="pt-BR"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Prime Knowledge Intelligence</title>
<style>:root{color-scheme:light;--navy:#14213d;--blue:#2563eb;--cyan:#38bdf8;--muted:#475569}*{box-sizing:border-box}html{scroll-behavior:smooth}body{font:16px system-ui,sans-serif;background:#f3f6fb;color:var(--navy);margin:0;line-height:1.55}aside{position:fixed;inset:0 auto 0 0;width:244px;background:#101b2e;color:#e2e8f0;padding:28px 20px;overflow:auto}aside strong{font-size:24px;color:white}aside small{color:#b8c8db}nav{display:grid;gap:8px;margin-top:32px}nav a{padding:12px;border-radius:10px;color:#e2e8f0;text-decoration:none}nav a:hover,nav a:focus-visible,nav a[aria-current]{background:#25456d;color:white}main{max-width:1450px;margin-left:244px;padding:28px clamp(18px,4vw,48px)}header{background:radial-gradient(ellipse at top right,#176b83,transparent 65%),linear-gradient(120deg,#14213d,#203e70);color:white;padding:clamp(24px,4vw,44px);border-radius:24px}header h1{font-size:clamp(26px,4vw,42px);line-height:1.15;margin:12px 0}header p{color:#dbeafe}header a{color:#bae6fd} .eyebrow{font-size:12px;font-weight:700;letter-spacing:.13em;color:#7dd3fc}section{background:white;padding:clamp(18px,3vw,26px);margin:20px 0;border:1px solid #dce5ef;border-radius:18px;box-shadow:0 8px 24px #14213d08;min-width:0;scroll-margin-top:20px}h2{font-size:21px;margin:0 0 12px}label{display:block;margin:12px 0;font-weight:600;font-size:14px}input,textarea,select{width:100%;padding:12px;border:1px solid #aab8c7;border-radius:9px;font:inherit;color:#14213d;background:white;margin-top:5px;min-width:0}textarea{min-height:100px;resize:vertical}button{background:#2563eb;color:white;padding:12px 20px;border:0;border-radius:10px;cursor:pointer;font:inherit;font-weight:650;min-height:44px}button:disabled{opacity:.6;cursor:wait}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f1f5f9;padding:18px;border-radius:10px;min-height:70px;font-size:14px}small,.muted{color:var(--muted)}.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:18px}.grid section{margin:0}.wide{grid-column:1/-1}.feedback{border-left:4px solid #2563eb;background:#eff6ff}.feedback summary{cursor:pointer;font-weight:700;color:#1748a0}.feedback input[type=checkbox]{width:auto;margin-right:8px}.feedback a{color:#1748a0}footer{padding:12px 0;color:#475569}footer a{color:#1748a0}:focus-visible{outline:3px solid #0284c7;outline-offset:3px}@media(max-width:800px){aside{position:static;width:auto;padding:16px}nav{display:flex;flex-wrap:wrap;margin-top:12px;gap:4px}nav a{font-size:13px;padding:9px}main{margin:0;padding:16px}.grid{grid-template-columns:1fr}.wide{grid-column:auto}}@media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}}</style><body><aside><strong>PKI</strong><br><small>Prime Knowledge Intelligence</small><nav aria-label="Navegação"><a href="#context">Contexto</a><a href="#query">Consultar</a><a href="#results">Resultados</a><a href="#documents">Documentos</a><a href="#operational">Memória</a></nav></aside><main><header><select id="locale" aria-label="Idioma / Language" style="width:auto"><option>PT</option><option>EN</option></select><span class="eyebrow">PRIME / KNOWLEDGE WORKSPACE</span><h1>Conhecimento que gera continuidade.</h1><p>Prime Knowledge Intelligence · Workspace local de conhecimento e memória operacional.</p><a href="https://primeperformancedigital.com.br/" target="_blank" rel="noopener noreferrer">A solution by Prime Performance Digital</a></header>
<section id="context"><h2>Contexto de trabalho</h2><small>Informe suas credenciais e o projeto autorizado.</small><div class="grid"><label>Token de acesso<input id="token" type="password" autocomplete="off"></label><label>Projeto<input id="project"></label></div></section>
<section id="query"><h2>Consultar conhecimento</h2><label>Pergunta<textarea id="question"></textarea></label><button id="ask">Consultar</button></section>
<section id="results"><h2>Resultado e fontes</h2><pre id="result" role="status" aria-live="polite"></pre></section><div class="grid"><section id="documents"><h2>Adicionar documento</h2><small>Insira texto ou selecione PDF, DOCX, TXT ou MD.</small><label>Arquivo<input id="file" type="file" accept=".txt,.md,.pdf,.docx"></label><label>Nome<input id="name"></label><label>Texto<textarea id="document"></textarea></label><button id="upload">Registrar documento</button></section>
<section id="operational"><h2>Memória operacional</h2><label>Tipo<select id="kind"><option value="decision">Decisão</option><option value="checkpoint">Checkpoint</option><option value="pending">Pendência</option></select></label><label>Conteúdo<textarea id="content"></textarea></label><label>Fonte<input id="source"></label><button id="memory">Registrar memória</button></section>
</div><section class="feedback"><h2>Ajude-nos a evoluir o PKI</h2><p>Encontrou um problema ou tem uma sugestão?</p><details><summary>Enviar feedback</summary><p class="muted">Não inclua tokens, documentos, perguntas ou dados confidenciais. O envio será concluído no seu aplicativo de e-mail.</p><label>Categoria<select id="feedbackCategory"><option>Erro funcional</option><option>Navegação</option><option>Responsividade</option><option>Sugestão</option></select></label><label>Descrição<textarea id="feedbackDescription" maxlength="1500"></textarea></label><label><input type="checkbox" id="feedbackConsent">Autorizo o uso do relato para suporte e melhoria.</label><button id="feedbackSend">Abrir e-mail para enviar</button><p id="feedbackStatus" role="status"></p></details></section><footer><a href="https://primeperformancedigital.com.br/" target="_blank" rel="noopener noreferrer">Prime Performance Digital</a> · Workspace local</footer></main>
<script>
const el=id=>document.getElementById(id), val=id=>el(id).value;

const copy = {
  "Contexto": "Context",
  "Consultar": "Ask",
  "Resultados": "Results",
  "Documentos": "Documents",
  "Memória": "Memory",
  "Conhecimento que gera continuidade.": "Knowledge that keeps work moving.",
  "Prime Knowledge Intelligence · Workspace local de conhecimento e memória operacional.": "Prime Knowledge Intelligence · Local workspace for knowledge and operational memory.",
  "Contexto de trabalho": "Work context",
  "Informe suas credenciais e o projeto autorizado.": "Enter your credentials and authorized project.",
  "Token de acesso": "Access token",
  "Projeto": "Project",
  "Consultar conhecimento": "Search the knowledge base",
  "Pergunta": "Question",
  "Resultado e fontes": "Result and sources",
  "Adicionar documento": "Add document",
  "Insira texto ou selecione PDF, DOCX, TXT ou MD.": "Enter text or select a PDF, DOCX, TXT or MD file.",
  "Arquivo": "File",
  "Nome": "Name",
  "Texto": "Text",
  "Registrar documento": "Register document",
  "Memória operacional": "Operational memory",
  "Tipo": "Type",
  "Decisão": "Decision",
  "Pendência": "Pending item",
  "Conteúdo": "Content",
  "Fonte": "Source",
  "Registrar memória": "Save memory",
  "Ajude-nos a evoluir o PKI": "Help us improve PKI",
  "Encontrou um problema ou tem uma sugestão?": "Found a problem or have a suggestion?",
  "Enviar feedback": "Send feedback",
  "Não inclua tokens, documentos, perguntas ou dados confidenciais. O envio será concluído no seu aplicativo de e-mail.": "Do not include tokens, documents, questions or confidential data. Finish sending in your email app.",
  "Categoria": "Category",
  "Erro funcional": "Functional error",
  "Navegação": "Navigation",
  "Responsividade": "Responsiveness",
  "Sugestão": "Suggestion",
  "Descrição": "Description",
  "Autorizo o uso do relato para suporte e melhoria.": "I authorize use of this feedback for support and improvement.",
  "Abrir e-mail para enviar": "Open email to send",
  "· Workspace local": "· Local workspace"
};
const locale = el('locale');
const tr = (pt,en) => locale.value === 'EN' ? en : pt;
const texts = [];
const walker = document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);
while (walker.nextNode()) {
 const node=walker.currentNode, key=node.data.trim();
 if(Object.hasOwn(copy,key)) texts.push([node,node.data,node.data.replace(key,copy[key])]);
}
function applyLanguage(){
 document.documentElement.lang=tr('pt-BR','en');
 document.querySelector('nav').setAttribute('aria-label',tr('Navegação','Navigation'));
 texts.forEach(([node,pt,en])=>node.data=tr(pt,en));
 el('feedbackStatus').textContent='';
}
try {locale.value=sessionStorage.getItem('pki.locale')==='EN'?'EN':'PT';} catch {}
locale.onchange=()=>{try {sessionStorage.setItem('pki.locale',locale.value);} catch {} applyLanguage();};
applyLanguage();
async function send(path,data){
 const out=el('result');out.textContent=tr('Processando...','Processing...');
 try{
 const res=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json','X-PKI-Language':locale.value,'Authorization':'Bearer '+val('token')},body:JSON.stringify({project:val('project'),...data})});
 const result=await res.json();if(result.error && locale.value==='PT'){
 const errors={'Invalid credentials':'Credenciais inválidas','Rate limit exceeded':'Limite de solicitações excedido','Invalid request':'Solicitação inválida','Access denied':'Acesso negado','Invalid data':'Dados inválidos','Operation failed':'Falha na operação','Body too large':'Conteúdo muito grande'};
 out.textContent=errors[result.error] || result.error;
 }else if(path==='/ask' && result.sources && locale.value==='PT'){
 out.textContent=JSON.stringify({Consulta:result.trace,Resposta:result.text,Afirmações:result.claims,Fontes:result.sources.map(s=>({Fonte:s.source,Trecho:s.chunk,Texto:s.text,Pontuação:s.score})),Estado:result.status==='answered'?'Respondida':result.status==='review'?'Revisão humana necessária':'Evidência insuficiente'},null,2);
 }else out.textContent=JSON.stringify(result,null,2);
 }catch(e){out.textContent=tr('Falha de comunicação.','Communication failed.');}
}
el('ask').onclick=()=>send('/ask',{question:val('question')});
el('memory').onclick=()=>send('/memory',{kind:val('kind'),content:val('content'),source:val('source')});
el('file').onchange=async()=>{const f=el('file').files[0];if(!f)return;if(f.size>180000){el('result').textContent=tr('Arquivo excede limite local.','File exceeds the local size limit.');return;}el('name').value=f.name;el('document').value='';};
el('upload').onclick=async()=>{const f=el('file').files[0];if(f){if(f.size>180000){el('result').textContent=tr('Arquivo excede limite local.','File exceeds the local size limit.');return;}const bytes=new Uint8Array(await f.arrayBuffer());let binary='';for(const byte of bytes)binary+=String.fromCharCode(byte);return send('/upload',{name:f.name,file:btoa(binary)});}const words=val('document').trim().split(/\\s+/);const chunks=[];for(let i=0;i<words.length;i+=370){chunks.push(words.slice(i,i+450).join(' '));if(i+450>=words.length)break;}send('/documents',{name:val('name'),chunks});};
el('feedbackSend').onclick=()=>{const description=val('feedbackDescription').trim();if(!description||!el('feedbackConsent').checked){el('feedbackStatus').textContent=tr('Preencha a descrição e autorize o uso do relato.','Enter a description and authorize the use of your feedback.');return;}location.href='mailto:contato@primeperformancedigital.com.br?subject='+encodeURIComponent('[PKI] Feedback')+'&body='+encodeURIComponent(tr('Categoria: ','Category: ')+val('feedbackCategory')+tr('\\nDescrição: ','\\nDescription: ')+description);};
</script></body></html>"""

def with_ui(api):
    def app(environ,start_response):
        if environ.get("PATH_INFO")=="/" and environ.get("REQUEST_METHOD")=="GET":
            payload=HTML.encode("utf-8")
            start_response("200 OK",[("Content-Type","text/html; charset=utf-8"),
                ("Content-Length",str(len(payload))),("Cache-Control","no-store"),
                ("X-Content-Type-Options","nosniff"),("X-Frame-Options","DENY"),
                ("Content-Security-Policy","default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")])
            return [payload]
        return api(environ,start_response)
    return app
