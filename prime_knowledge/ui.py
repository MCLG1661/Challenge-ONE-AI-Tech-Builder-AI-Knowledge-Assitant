"""Static local workspace. Tokens stay in page memory; output uses textContent."""
HTML = """<!doctype html><html lang="pt-BR"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Prime Knowledge Intelligence</title>
<style>
body{font:16px system-ui;background:#f3f6fa;color:#172b42;margin:0}main{max-width:900px;margin:auto;padding:24px}section{background:white;padding:20px;margin:16px 0;border-radius:12px}label{display:block;margin:10px 0}input,textarea,select{box-sizing:border-box;width:100%;padding:10px;border:1px solid #aab8c7;border-radius:5px;font:inherit}button{background:#174d72;color:white;padding:10px 18px;border:0;border-radius:5px;cursor:pointer}pre{white-space:pre-wrap;overflow-wrap:anywhere}small{color:#526477}
</style><main><h1>Prime Knowledge Intelligence</h1><p>Workspace local de conhecimento e memória operacional.</p>
<section><label>Token de acesso<input id="token" type="password" autocomplete="off"></label><label>Projeto<input id="project"></label></section>
<section><h2>Consultar conhecimento</h2><label>Pergunta<textarea id="question"></textarea></label><button id="ask">Consultar</button></section>
<section><h2>Adicionar documento</h2><small>Insira texto ou selecione PDF, DOCX, TXT ou MD.</small><label>Arquivo<input id="file" type="file" accept=".txt,.md,.pdf,.docx"></label><label>Nome<input id="name"></label><label>Texto<textarea id="document"></textarea></label><button id="upload">Registrar documento</button></section>
<section><h2>Memória operacional</h2><label>Tipo<select id="kind"><option value="decision">Decisão</option><option value="checkpoint">Checkpoint</option><option value="pending">Pendência</option></select></label><label>Conteúdo<textarea id="content"></textarea></label><label>Fonte<input id="source"></label><button id="memory">Registrar memória</button></section>
<section><h2>Resultado e fontes</h2><pre id="result" role="status" aria-live="polite"></pre></section></main>
<script>
const el=id=>document.getElementById(id), val=id=>el(id).value;
async function send(path,data){
 const out=el('result');out.textContent='Processando...';
 try{
 const res=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json','Authorization':'Bearer '+val('token')},body:JSON.stringify({project:val('project'),...data})});
 const result=await res.json();out.textContent=JSON.stringify(result,null,2);
 }catch(e){out.textContent='Falha de comunicação.';}
}
el('ask').onclick=()=>send('/ask',{question:val('question')});
el('memory').onclick=()=>send('/memory',{kind:val('kind'),content:val('content'),source:val('source')});
el('file').onchange=async()=>{const f=el('file').files[0];if(!f)return;if(f.size>180000){el('result').textContent='Arquivo excede limite local.';return;}el('name').value=f.name;el('document').value='';};
el('upload').onclick=async()=>{const f=el('file').files[0];if(f){if(f.size>180000){el('result').textContent='Arquivo excede limite local.';return;}const bytes=new Uint8Array(await f.arrayBuffer());let binary='';for(const byte of bytes)binary+=String.fromCharCode(byte);return send('/upload',{name:f.name,file:btoa(binary)});}const words=val('document').trim().split(/\\s+/);const chunks=[];for(let i=0;i<words.length;i+=370){chunks.push(words.slice(i,i+450).join(' '));if(i+450>=words.length)break;}send('/documents',{name:val('name'),chunks});};
</script></html>"""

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
